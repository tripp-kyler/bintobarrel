-- Bin to Bottle: Supabase setup
-- Paste this whole file into Supabase → SQL Editor → New query, then click Run.
-- Safe to run more than once.

-- 1. Tables -------------------------------------------------------------
create table if not exists public.orgs (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  created_by  uuid references auth.users(id) on delete set null,
  created_at  timestamptz not null default now()
);

create table if not exists public.org_members (
  org_id      uuid not null references public.orgs(id) on delete cascade,
  user_id     uuid not null references auth.users(id) on delete cascade,
  role        text not null default 'member' check (role in ('owner','admin','member')),
  created_at  timestamptz not null default now(),
  primary key (org_id, user_id)
);
create index if not exists org_members_user_idx on public.org_members(user_id);

-- The whole ciderhouse record (bins, runs, lots, orders...) lives in one JSON document per org.
create table if not exists public.app_state (
  org_id      uuid primary key references public.orgs(id) on delete cascade,
  data        jsonb not null default '{}'::jsonb,
  version     bigint not null default 0,
  updated_at  timestamptz not null default now(),
  updated_by  uuid references auth.users(id) on delete set null
);

-- Snapshots for recovering from mistakes: hourly for 2 days, then daily for 30 days (see snapshot_state).
create table if not exists public.app_state_history (
  id        bigserial primary key,
  org_id    uuid not null references public.orgs(id) on delete cascade,
  version   bigint not null,
  data      jsonb not null,
  saved_at  timestamptz not null default now(),
  saved_by  uuid references auth.users(id) on delete set null
);
create index if not exists app_state_history_org_idx on public.app_state_history(org_id, saved_at desc);

-- Every save is also kept as the list of records it changed, so other devices download only those
-- changes instead of the whole record. Kept 14 days; a device further behind downloads everything.
create table if not exists public.app_state_changes (
  org_id    uuid not null references public.orgs(id) on delete cascade,
  version   bigint not null,
  patch     jsonb not null,
  saved_by  uuid references auth.users(id) on delete set null,
  saved_at  timestamptz not null default now(),
  primary key (org_id, version)
);
create index if not exists app_state_changes_saved_idx on public.app_state_changes(org_id, saved_at);
create index if not exists app_state_changes_saved_by_idx on public.app_state_changes(saved_by);
create index if not exists app_state_updated_by_idx on public.app_state(updated_by);
create index if not exists app_state_history_saved_by_idx on public.app_state_history(saved_by);
create index if not exists orgs_created_by_idx on public.orgs(created_by);

-- One company per Supabase project. Each customer gets its own project; this single row names the company,
-- the one person allowed to set it up, and a one-time claim code (stored as a SHA-256 hash) that the
-- "claim" edge function checks. Projects without a row keep working as before.
create table if not exists public.instance_settings (
  id             boolean primary key default true check (id),
  name           text,
  owner_email    text,
  claim_hash     text,
  claim_expires  timestamptz,
  claim_attempts int not null default 0,
  claimed_at     timestamptz,
  support_email  text,
  created_at     timestamptz not null default now()
);

-- What crews send from Help → Send feedback. It stays in this company's own database; replies written
-- here show up for the person who sent it.
create table if not exists public.feedback (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null references public.orgs(id) on delete cascade,
  user_id     uuid references auth.users(id) on delete set null default auth.uid(),
  created_at  timestamptz not null default now(),
  kind        text not null check (kind in ('problem', 'idea', 'question', 'praise')),
  message     text not null check (length(message) between 1 and 4000),
  page        text,
  app_version text,
  device      text,
  status      text not null default 'new' check (status in ('new', 'seen', 'planned', 'done', 'wontfix')),
  reply       text,
  replied_at  timestamptz
);
create index if not exists feedback_org_idx on public.feedback(org_id, created_at desc);
create index if not exists feedback_user_idx on public.feedback(user_id);

-- 2. Helpers --------------------------------------------------------------
create or replace function public.is_member(p_org uuid)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.org_members where org_id = p_org and user_id = auth.uid());
$$;

-- First sign-in: create the ciderhouse and make the caller its owner. On a project set up for one company
-- (instance_settings has an owner), only that person may do it, and only once.
create or replace function public.create_org(p_name text)
returns uuid language plpgsql security definer set search_path = public as $$
declare v_org uuid; v_owner text;
begin
  if auth.uid() is null then raise exception 'Not signed in'; end if;
  if exists (select 1 from public.org_members where user_id = auth.uid()) then
    raise exception 'This account already belongs to a ciderhouse';
  end if;
  select lower(owner_email) into v_owner from public.instance_settings where id;
  if v_owner is not null then
    if exists (select 1 from public.orgs) then raise exception 'This Bin to Bottle is already set up. Ask its owner to add you.'; end if;
    if v_owner is distinct from (select lower(email) from auth.users where id = auth.uid()) then
      raise exception 'Only the person this Bin to Bottle was set up for can create the company. Ask them to add you.';
    end if;
  end if;
  insert into public.orgs (name, created_by)
    values (coalesce(nullif(trim(p_name), ''), 'My ciderhouse'), auth.uid()) returning id into v_org;
  insert into public.org_members (org_id, user_id, role) values (v_org, auth.uid(), 'owner');
  insert into public.app_state (org_id) values (v_org);
  return v_org;
end $$;

-- Owners and admins, or anyone whose role in the app has full access to users and roles, may change the
-- user list, the roles and what the facility makes. Checked against the record as it is before the save.
create or replace function public.can_manage_people(p_org uuid, p_data jsonb)
returns boolean language plpgsql stable security definer set search_path = public, auth as $$
declare v_role text; v_email text; v_roleid text;
begin
  select role into v_role from public.org_members where org_id = p_org and user_id = auth.uid();
  if v_role in ('owner', 'admin') then return true; end if;
  if v_role is null then return false; end if;
  select lower(email) into v_email from auth.users where id = auth.uid();
  select u->>'roleId' into v_roleid from jsonb_array_elements(coalesce(p_data->'users', '[]'::jsonb)) u
   where lower(u->>'email') = v_email and coalesce((u->>'active')::boolean, true) limit 1;
  if v_roleid is null then return false; end if;
  return exists (select 1 from jsonb_array_elements(coalesce(p_data->'roles', '[]'::jsonb)) r
                  where r->>'id' = v_roleid and r->'perms'->>'users' = 'edit');
end $$;

-- Hourly snapshots: every hour for the last 2 days, then the first one of each day for 30 days.
create or replace function public.snapshot_state(p_org uuid, p_version bigint, p_data jsonb)
returns void language plpgsql security definer set search_path = public as $$
declare v_last timestamptz;
begin
  select max(saved_at) into v_last from public.app_state_history where org_id = p_org;
  if v_last is null or v_last < now() - interval '1 hour' then
    insert into public.app_state_history (org_id, version, data, saved_by) values (p_org, p_version, p_data, auth.uid());
    delete from public.app_state_history h
     where h.org_id = p_org
       and (h.saved_at < now() - interval '30 days'
            or (h.saved_at < now() - interval '2 days'
                and exists (select 1 from public.app_state_history h2
                             where h2.org_id = h.org_id and h2.saved_at::date = h.saved_at::date and h2.saved_at < h.saved_at)));
  end if;
end $$;

-- Save the whole record with a version check. Returns the new version, or -1 if someone else saved first
-- (the app then merges their changes with yours and saves again). Used for the first save of a new
-- ciderhouse and by older copies of the app; current copies send only their changes with apply_patch.
create or replace function public.save_state(p_org uuid, p_data jsonb, p_version bigint)
returns bigint language plpgsql security definer set search_path = public as $$
declare v_new bigint; v_cur jsonb; v_ver bigint;
begin
  if not public.is_member(p_org) then raise exception 'Not a member of this ciderhouse'; end if;
  select data, version into v_cur, v_ver from public.app_state where org_id = p_org for update;
  if v_ver is distinct from p_version then return -1; end if;
  if v_cur is not null and v_cur <> '{}'::jsonb
     and ((v_cur->'roles') is distinct from (p_data->'roles') or (v_cur->'users') is distinct from (p_data->'users')
          or (v_cur->'facility') is distinct from (p_data->'facility'))
     and not public.can_manage_people(p_org, v_cur) then
    raise exception 'B2B_PEOPLE: only owners and admins can change users, roles and what the facility makes';
  end if;
  update public.app_state
     set data = p_data, version = version + 1, updated_at = now(), updated_by = auth.uid()
   where org_id = p_org
   returning version into v_new;
  perform public.snapshot_state(p_org, v_new, p_data);
  return v_new;
end $$;

-- Save only what changed. The patch looks like
--   {"set": [[["settings","dayStart"], "07:30"]], "unset": [["key"]],
--    "up": {"bins": [{...whole record...}]}, "del": {"bins": ["bn_123"]}, "max": {"wo": 1012}}
-- Records are matched by id and keep their place in the list; counters under "next" only go up.
-- Returns the new version. Everyone else fetches the patch from app_state_changes.
create or replace function public.apply_patch(p_org uuid, p_patch jsonb)
returns bigint language plpgsql security definer set search_path = public as $$
declare d jsonb; v bigint; k text; val jsonb; arr jsonb; p text[]; s jsonb; n int;
begin
  if not public.is_member(p_org) then raise exception 'Not a member of this ciderhouse'; end if;
  select data, version into d, v from public.app_state where org_id = p_org for update;
  if not found then raise exception 'No record for this ciderhouse yet'; end if;
  d := coalesce(d, '{}'::jsonb);

  if (exists (select 1 from jsonb_object_keys(coalesce(p_patch->'up', '{}'::jsonb)) x where x in ('users', 'roles'))
      or exists (select 1 from jsonb_object_keys(coalesce(p_patch->'del', '{}'::jsonb)) x where x in ('users', 'roles'))
      or exists (select 1 from jsonb_array_elements(coalesce(p_patch->'set', '[]'::jsonb)) e where e->0->>0 in ('users', 'roles', 'facility'))
      or exists (select 1 from jsonb_array_elements(coalesce(p_patch->'unset', '[]'::jsonb)) e where e->>0 in ('users', 'roles', 'facility')))
     and not public.can_manage_people(p_org, d) then
    raise exception 'B2B_PEOPLE: only owners and admins can change users, roles and what the facility makes';
  end if;

  -- whole values at a path, one or two levels deep
  for s in select value from jsonb_array_elements(coalesce(p_patch->'set', '[]'::jsonb)) loop
    p := array(select jsonb_array_elements_text(s->0));
    n := coalesce(array_length(p, 1), 0);
    continue when n = 0;
    if n > 1 and coalesce(jsonb_typeof(d #> p[1:n-1]), '') <> 'object' then
      d := jsonb_set(d, p[1:n-1], '{}'::jsonb, true);
    end if;
    d := jsonb_set(d, p, s->1, true);
  end loop;
  for s in select value from jsonb_array_elements(coalesce(p_patch->'unset', '[]'::jsonb)) loop
    d := d #- array(select jsonb_array_elements_text(s));
  end loop;

  -- records added or changed
  for k, val in select key, value from jsonb_each(coalesce(p_patch->'up', '{}'::jsonb)) loop
    arr := case when jsonb_typeof(d->k) = 'array' then d->k else '[]'::jsonb end;
    with e as (select x, o from jsonb_array_elements(arr) with ordinality t(x, o)),
         u as (select x, o from jsonb_array_elements(val) with ordinality t(x, o))
    select coalesce(jsonb_agg(r.x order by r.o1, r.o2), '[]'::jsonb) into arr from (
      select coalesce(u.x, e.x) as x, e.o as o1, 0::bigint as o2 from e left join u on u.x->>'id' = e.x->>'id'
      union all
      select u.x, 9223372036854775807, u.o from u where not exists (select 1 from e where e.x->>'id' = u.x->>'id')
    ) r;
    d := jsonb_set(d, array[k], arr, true);
  end loop;

  -- records removed
  for k, val in select key, value from jsonb_each(coalesce(p_patch->'del', '{}'::jsonb)) loop
    continue when jsonb_typeof(d->k) is distinct from 'array';
    select coalesce(jsonb_agg(t.x order by t.o), '[]'::jsonb) into arr
      from jsonb_array_elements(d->k) with ordinality t(x, o)
     where coalesce(t.x->>'id', '') <> all (array(select jsonb_array_elements_text(val)));
    d := jsonb_set(d, array[k], arr, true);
  end loop;

  -- counters only move up, so two people numbering at once never step backwards
  if jsonb_typeof(p_patch->'max') = 'object' then
    if jsonb_typeof(d->'next') is distinct from 'object' then d := jsonb_set(d, '{next}', '{}'::jsonb, true); end if;
    for k, val in select key, value from jsonb_each(p_patch->'max') loop
      continue when jsonb_typeof(val) <> 'number';
      d := jsonb_set(d, array['next', k], to_jsonb(greatest(coalesce((d->'next'->>k)::numeric, 0), (val #>> '{}')::numeric)), true);
    end loop;
  end if;

  v := v + 1;
  update public.app_state set data = d, version = v, updated_at = now(), updated_by = auth.uid() where org_id = p_org;
  insert into public.app_state_changes (org_id, version, patch, saved_by) values (p_org, v, p_patch, auth.uid());
  if v % 200 = 0 then delete from public.app_state_changes where org_id = p_org and saved_at < now() - interval '14 days'; end if;
  perform public.snapshot_state(p_org, v, d);
  return v;
end $$;

-- Used only by the "members" edge function (server side) to find an account by email.
create or replace function public.uid_by_email(p_email text)
returns uuid language sql stable security definer set search_path = public, auth as $$
  select id from auth.users where lower(email) = lower(trim(p_email)) limit 1;
$$;

revoke all on function public.is_member(uuid) from public, anon;
revoke all on function public.create_org(text) from public, anon;
revoke all on function public.save_state(uuid, jsonb, bigint) from public, anon;
revoke all on function public.apply_patch(uuid, jsonb) from public, anon;
revoke all on function public.can_manage_people(uuid, jsonb) from public, anon, authenticated;
revoke all on function public.snapshot_state(uuid, bigint, jsonb) from public, anon, authenticated;
revoke all on function public.uid_by_email(text) from public, anon, authenticated;
grant execute on function public.is_member(uuid) to authenticated;
grant execute on function public.create_org(text) to authenticated;
grant execute on function public.save_state(uuid, jsonb, bigint) to authenticated;
grant execute on function public.apply_patch(uuid, jsonb) to authenticated;
grant execute on function public.uid_by_email(text) to service_role;
-- Supabase's helper that turns on row level security for new tables runs as an event trigger;
-- nobody needs to call it through the API.
do $$ begin
  if exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.proname = 'rls_auto_enable') then
    revoke execute on function public.rls_auto_enable() from public, anon, authenticated;
  end if;
end $$;

-- 3. Row level security: people only see their own ciderhouse -------------
alter table public.orgs enable row level security;
alter table public.org_members enable row level security;
alter table public.app_state enable row level security;
alter table public.app_state_history enable row level security;
alter table public.app_state_changes enable row level security;
alter table public.instance_settings enable row level security;
alter table public.feedback enable row level security;

drop policy if exists "members read org" on public.orgs;
create policy "members read org" on public.orgs for select to authenticated using (public.is_member(id));

drop policy if exists "members read members" on public.org_members;
create policy "members read members" on public.org_members for select to authenticated
  using (user_id = (select auth.uid()) or public.is_member(org_id));

drop policy if exists "members read state" on public.app_state;
create policy "members read state" on public.app_state for select to authenticated using (public.is_member(org_id));
drop policy if exists "members read changes" on public.app_state_changes;
create policy "members read changes" on public.app_state_changes for select to authenticated using (public.is_member(org_id));
drop policy if exists "members send feedback" on public.feedback;
create policy "members send feedback" on public.feedback for insert to authenticated
  with check (public.is_member(org_id) and user_id = (select auth.uid()) and status = 'new' and reply is null);
drop policy if exists "members read feedback" on public.feedback;
create policy "members read feedback" on public.feedback for select to authenticated
  using (user_id = (select auth.uid())
         or exists (select 1 from public.org_members m where m.org_id = feedback.org_id and m.user_id = (select auth.uid()) and m.role in ('owner', 'admin')));
grant select, insert on public.feedback to authenticated;
-- instance_settings has no policies and no grants: only the claim function (service role) and the SQL editor touch it.
revoke all on public.instance_settings from anon, authenticated;
-- No other insert/update/delete policies: all writes go through create_org / save_state / apply_patch / the members function.
-- app_state_history has no policies at all: read it from the SQL editor when you need to restore.

-- 4. Photo storage ---------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('photos', 'photos', false, 20971520, array['image/jpeg','image/png','image/webp','image/gif'])
on conflict (id) do nothing;

drop policy if exists "b2b members read photos" on storage.objects;
create policy "b2b members read photos" on storage.objects for select to authenticated
  using (bucket_id = 'photos' and (storage.foldername(name))[1] in
         (select org_id::text from public.org_members where user_id = auth.uid()));

drop policy if exists "b2b members add photos" on storage.objects;
create policy "b2b members add photos" on storage.objects for insert to authenticated
  with check (bucket_id = 'photos' and (storage.foldername(name))[1] in
         (select org_id::text from public.org_members where user_id = auth.uid()));

drop policy if exists "b2b members delete photos" on storage.objects;
create policy "b2b members delete photos" on storage.objects for delete to authenticated
  using (bucket_id = 'photos' and (storage.foldername(name))[1] in
         (select org_id::text from public.org_members where user_id = auth.uid()));
