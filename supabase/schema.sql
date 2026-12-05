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

-- 5. Connected equipment ----------------------------------------------------
-- A small computer at the site (the agent) reads PLCs and temperature monitors on the local network and sends
-- readings here through the "agent" edge function. It only ever reads from equipment. Each agent has its own
-- secret; only its SHA-256 hash is stored, and it can only send readings for its own points.
create table if not exists public.agents (
  id            uuid primary key default gen_random_uuid(),
  org_id        uuid not null references public.orgs(id) on delete cascade,
  name          text not null check (length(name) between 1 and 80),
  token_hash    text unique,
  pair_hash     text unique,
  pair_expires  timestamptz,
  paired_at     timestamptz,
  revoked_at    timestamptz,
  last_seen     timestamptz,
  last_trim     timestamptz,
  version       text,
  info          jsonb not null default '{}'::jsonb,
  created_by    uuid references auth.users(id) on delete set null,
  created_at    timestamptz not null default now()
);
create index if not exists agents_org_idx on public.agents(org_id);
create index if not exists agents_created_by_idx on public.agents(created_by);

-- A PLC, temperature module or OPC UA server the agent reads.
create table if not exists public.plc_devices (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null references public.orgs(id) on delete cascade,
  agent_id    uuid not null references public.agents(id) on delete cascade,
  name        text not null check (length(name) between 1 and 80),
  driver      text not null check (driver in ('logix', 'micro800', 'slc', 'modbus', 'opcua', 'simulate')),
  address     text not null check (length(address) between 1 and 300),
  options     jsonb not null default '{}'::jsonb,
  enabled     boolean not null default true,
  tags        jsonb,
  tags_at     timestamptz,
  status      jsonb not null default '{}'::jsonb,
  created_at  timestamptz not null default now()
);
create index if not exists plc_devices_org_idx on public.plc_devices(org_id);
create index if not exists plc_devices_agent_idx on public.plc_devices(agent_id);

-- One value read from a device (a PLC tag, a Modbus register, an OPC UA node), and what it means in the app.
create table if not exists public.plc_points (
  id           uuid primary key default gen_random_uuid(),
  org_id       uuid not null references public.orgs(id) on delete cascade,
  device_id    uuid not null references public.plc_devices(id) on delete cascade,
  tag          text not null check (length(tag) between 1 and 200),
  kind         text not null check (kind in ('temperature', 'glycol', 'level', 'pressure', 'flow', 'count', 'running',
                                             'fault', 'hours', 'press_pressure', 'press_cycle', 'number')),
  unit         text not null default '' check (length(unit) <= 20),
  target_type  text check (target_type in ('vessel', 'equipment', 'machine', 'line')),
  target_id    text check (length(target_id) <= 80),
  label        text check (length(label) <= 80),
  scale        double precision not null default 1,
  add_offset   double precision not null default 0,
  every_s      int not null default 60 check (every_s between 1 and 3600),
  deadband     double precision not null default 0 check (deadband >= 0),
  max_gap_s    int not null default 900 check (max_gap_s between 10 and 86400),
  low          double precision,
  high         double precision,
  enabled      boolean not null default true,
  created_at   timestamptz not null default now(),
  unique (device_id, tag)
);
create index if not exists plc_points_org_idx on public.plc_points(org_id);

-- The newest value of every point (the app listens to this for live numbers).
create table if not exists public.plc_latest (
  point_id    uuid primary key references public.plc_points(id) on delete cascade,
  org_id      uuid not null references public.orgs(id) on delete cascade,
  value       double precision,
  ts          timestamptz not null,
  updated_at  timestamptz not null default now()
);
create index if not exists plc_latest_org_idx on public.plc_latest(org_id);
-- when the value last changed (for an on/off signal: when the line stopped or started)
alter table public.plc_latest add column if not exists changed_at timestamptz;

-- Every reading for 30 days, then only the 15-minute summaries below.
create table if not exists public.plc_readings (
  point_id  uuid not null references public.plc_points(id) on delete cascade,
  org_id    uuid not null references public.orgs(id) on delete cascade,
  ts        timestamptz not null,
  value     double precision,
  primary key (point_id, ts)
);
create index if not exists plc_readings_ts_brin on public.plc_readings using brin (ts);
create index if not exists plc_readings_org_idx on public.plc_readings(org_id);

-- 15-minute minimum, average and maximum of every point, kept for good (about 35,000 rows a point a year).
create table if not exists public.plc_rollups (
  point_id  uuid not null references public.plc_points(id) on delete cascade,
  org_id    uuid not null references public.orgs(id) on delete cascade,
  bucket    timestamptz not null,
  n         int not null,
  vsum      double precision not null,
  vmin      double precision not null,
  vmax      double precision not null,
  primary key (point_id, bucket)
);
create index if not exists plc_rollups_org_idx on public.plc_rollups(org_id);

-- Owners and admins, or anyone whose role has full access to Setup, may connect equipment.
create or replace function public.can_edit_setup(p_org uuid)
returns boolean language plpgsql stable security definer set search_path = public, auth as $$
declare v_role text; v_email text; v_data jsonb; v_roleid text;
begin
  select role into v_role from public.org_members where org_id = p_org and user_id = auth.uid();
  if v_role in ('owner', 'admin') then return true; end if;
  if v_role is null then return false; end if;
  select lower(email) into v_email from auth.users where id = auth.uid();
  select data into v_data from public.app_state where org_id = p_org;
  select u->>'roleId' into v_roleid from jsonb_array_elements(coalesce(v_data->'users', '[]'::jsonb)) u
   where lower(u->>'email') = v_email and coalesce((u->>'active')::boolean, true) limit 1;
  if v_roleid is null then return false; end if;
  return exists (select 1 from jsonb_array_elements(coalesce(v_data->'roles', '[]'::jsonb)) r
                  where r->>'id' = v_roleid and r->'perms'->>'setup' = 'edit');
end $$;

-- Make a one-time pairing code for a new agent, or for a replacement box for an existing one. The code is
-- shown once in the app and typed on the agent; only its hash is kept, and it expires after an hour.
create or replace function public.agent_pairing_code(p_org uuid, p_name text, p_agent uuid default null)
returns text language plpgsql volatile security definer set search_path = public as $$
declare v_code text := ''; v_bytes bytea; v_alpha text := 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; i int; v_id uuid;
begin
  if not public.can_edit_setup(p_org) then raise exception 'B2B_SETUP: only people who can change Setup can connect equipment'; end if;
  v_bytes := decode(replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', ''), 'hex');
  for i in 0..9 loop
    v_code := v_code || substr(v_alpha, (get_byte(v_bytes, i) % 32) + 1, 1);
  end loop;
  if p_agent is null then
    insert into public.agents (org_id, name, created_by)
      values (p_org, coalesce(nullif(trim(p_name), ''), 'Site agent'), auth.uid()) returning id into v_id;
  else
    select id into v_id from public.agents where id = p_agent and org_id = p_org and revoked_at is null;
    if v_id is null then raise exception 'B2B_SETUP: that agent is not part of this company'; end if;
  end if;
  update public.agents
     set pair_hash = encode(sha256(convert_to(v_code, 'UTF8')), 'hex'), pair_expires = now() + interval '1 hour'
   where id = v_id;
  return substr(v_code, 1, 5) || '-' || substr(v_code, 6, 5);
end $$;

-- Disconnect an agent for good: its secret stops working at once.
create or replace function public.revoke_agent(p_agent uuid)
returns void language plpgsql volatile security definer set search_path = public as $$
declare v_org uuid;
begin
  select org_id into v_org from public.agents where id = p_agent;
  if v_org is null or not public.can_edit_setup(v_org) then raise exception 'B2B_SETUP: not allowed'; end if;
  update public.agents set revoked_at = now(), token_hash = null, pair_hash = null, pair_expires = null where id = p_agent;
  update public.plc_devices set enabled = false where agent_id = p_agent;
end $$;

-- Store a batch of readings from one agent: [[point_id, epoch_ms, value], ...]. Points that aren't this
-- agent's are ignored, repeats of a reading already stored are skipped, the newest value of each point is
-- kept in plc_latest, and the 15-minute summaries are updated from the new readings only. Raw readings older
-- than 30 days are trimmed about once an hour. Called only by the agent edge function (service role).
create or replace function public.plc_ingest(p_agent uuid, p_rows jsonb)
returns int language plpgsql volatile security definer set search_path = public as $$
declare v_org uuid; v_n int; v_trim timestamptz;
begin
  select org_id, last_trim into v_org, v_trim from public.agents where id = p_agent and revoked_at is null and token_hash is not null;
  if v_org is null then raise exception 'B2B_AGENT: unknown agent'; end if;
  with raw as (
    select (r->>0)::uuid as point_id,
           to_timestamp((r->>1)::double precision / 1000.0) as ts,
           case when jsonb_typeof(r->2) = 'number' then (r->>2)::double precision end as value
      from jsonb_array_elements(p_rows) r
     where jsonb_typeof(r) = 'array' and jsonb_array_length(r) = 3
  ), mine as (
    select raw.* from raw
      join public.plc_points p on p.id = raw.point_id
      join public.plc_devices d on d.id = p.device_id
     where d.agent_id = p_agent and p.org_id = v_org
       and raw.ts > now() - interval '30 days' and raw.ts < now() + interval '5 minutes'
       and (raw.value is null or raw.value between -1e12 and 1e12)
  ), ins as (
    insert into public.plc_readings (point_id, org_id, ts, value)
    select distinct on (point_id, ts) point_id, v_org, ts, value from mine order by point_id, ts
    on conflict (point_id, ts) do nothing
    returning point_id, ts, value
  ), roll as (
    insert into public.plc_rollups as r (point_id, org_id, bucket, n, vsum, vmin, vmax)
    select point_id, v_org, to_timestamp(floor(extract(epoch from ts) / 900) * 900), count(*), sum(value), min(value), max(value)
      from ins where value is not null group by 1, 3
    on conflict (point_id, bucket) do update
      set n = r.n + excluded.n, vsum = r.vsum + excluded.vsum,
          vmin = least(r.vmin, excluded.vmin), vmax = greatest(r.vmax, excluded.vmax)
    returning 1
  ), runs as (
    -- per point: the newest reading, when its value started (within this batch), and the batch's first reading
    select point_id, value, ts, run_start, first_ts from (
      select point_id, value, ts,
             min(ts) over (partition by point_id, grp) as run_start,
             min(ts) over (partition by point_id) as first_ts,
             row_number() over (partition by point_id order by ts desc) as rn
        from (select point_id, value, ts, sum(chg) over (partition by point_id order by ts) as grp
                from (select point_id, value, ts,
                             case when value is distinct from lag(value) over (partition by point_id order by ts) then 1 else 0 end as chg
                        from ins) a) b) c
     where rn = 1
  ), last as (
    insert into public.plc_latest as l (point_id, org_id, value, ts, changed_at, updated_at)
    select point_id, v_org, value, ts, run_start, now() from runs
    on conflict (point_id) do update set value = excluded.value, ts = excluded.ts, updated_at = now(),
      changed_at = case
        when excluded.value is not distinct from l.value
             and excluded.changed_at = (select r.first_ts from runs r where r.point_id = excluded.point_id)
          then coalesce(l.changed_at, l.ts)  -- same value all along: it changed when it did before
        else excluded.changed_at end
      where excluded.ts >= l.ts
    returning 1
  )
  select count(*) into v_n from ins;
  update public.agents set last_seen = now() where id = p_agent;
  if v_n > 0 and to_regprocedure('public.plc_eval_alarms(uuid,uuid)') is not null then
    perform public.plc_eval_alarms(v_org, p_agent);
  end if;
  if v_trim is null or v_trim < now() - interval '1 hour' then
    delete from public.plc_readings where org_id = v_org and ts < now() - interval '30 days';
    update public.agents set last_trim = now() where id = p_agent;
  end if;
  return v_n;
end $$;

revoke all on function public.can_edit_setup(uuid) from public, anon;
revoke all on function public.agent_pairing_code(uuid, text, uuid) from public, anon;
revoke all on function public.revoke_agent(uuid) from public, anon;
revoke all on function public.plc_ingest(uuid, jsonb) from public, anon, authenticated;
grant execute on function public.can_edit_setup(uuid) to authenticated;  -- used by the row level security policies below
grant execute on function public.agent_pairing_code(uuid, text, uuid) to authenticated;
grant execute on function public.revoke_agent(uuid) to authenticated;
grant execute on function public.plc_ingest(uuid, jsonb) to service_role;

alter table public.agents enable row level security;
alter table public.plc_devices enable row level security;
alter table public.plc_points enable row level security;
alter table public.plc_latest enable row level security;
alter table public.plc_readings enable row level security;
alter table public.plc_rollups enable row level security;

-- Everyone in the company sees its agents (but never their secrets), devices, points and readings.
-- People who can change Setup add, change and remove devices and points. Agents themselves are created and
-- paired only through the functions above; readings arrive only through plc_ingest.
drop policy if exists "members read agents" on public.agents;
create policy "members read agents" on public.agents for select to authenticated using (public.is_member(org_id));
drop policy if exists "setup renames agents" on public.agents;
create policy "setup renames agents" on public.agents for update to authenticated
  using (public.can_edit_setup(org_id)) with check (public.can_edit_setup(org_id));
revoke all on public.agents from anon, authenticated;
grant select (id, org_id, name, pair_expires, paired_at, revoked_at, last_seen, version, info, created_at) on public.agents to authenticated;
grant update (name) on public.agents to authenticated;

drop policy if exists "members read devices" on public.plc_devices;
create policy "members read devices" on public.plc_devices for select to authenticated using (public.is_member(org_id));
drop policy if exists "setup adds devices" on public.plc_devices;
create policy "setup adds devices" on public.plc_devices for insert to authenticated
  with check (public.can_edit_setup(org_id)
              and exists (select 1 from public.agents a where a.id = agent_id and a.org_id = plc_devices.org_id and a.revoked_at is null));
drop policy if exists "setup changes devices" on public.plc_devices;
create policy "setup changes devices" on public.plc_devices for update to authenticated
  using (public.can_edit_setup(org_id))
  with check (public.can_edit_setup(org_id)
              and exists (select 1 from public.agents a where a.id = agent_id and a.org_id = plc_devices.org_id));
drop policy if exists "setup removes devices" on public.plc_devices;
create policy "setup removes devices" on public.plc_devices for delete to authenticated using (public.can_edit_setup(org_id));
revoke all on public.plc_devices from anon, authenticated;
grant select, delete on public.plc_devices to authenticated;
grant insert (org_id, agent_id, name, driver, address, options, enabled) on public.plc_devices to authenticated;
grant update (name, driver, address, options, enabled) on public.plc_devices to authenticated;

drop policy if exists "members read points" on public.plc_points;
create policy "members read points" on public.plc_points for select to authenticated using (public.is_member(org_id));
drop policy if exists "setup adds points" on public.plc_points;
create policy "setup adds points" on public.plc_points for insert to authenticated
  with check (public.can_edit_setup(org_id)
              and exists (select 1 from public.plc_devices d where d.id = device_id and d.org_id = plc_points.org_id));
drop policy if exists "setup changes points" on public.plc_points;
create policy "setup changes points" on public.plc_points for update to authenticated
  using (public.can_edit_setup(org_id)) with check (public.can_edit_setup(org_id));
drop policy if exists "setup removes points" on public.plc_points;
create policy "setup removes points" on public.plc_points for delete to authenticated using (public.can_edit_setup(org_id));
revoke all on public.plc_points from anon, authenticated;
grant select, delete on public.plc_points to authenticated;
grant insert (org_id, device_id, tag, kind, unit, target_type, target_id, label, scale, add_offset, every_s, deadband, max_gap_s, low, high, enabled)
  on public.plc_points to authenticated;
grant update (tag, kind, unit, target_type, target_id, label, scale, add_offset, every_s, deadband, max_gap_s, low, high, enabled)
  on public.plc_points to authenticated;

drop policy if exists "members read latest" on public.plc_latest;
create policy "members read latest" on public.plc_latest for select to authenticated using (public.is_member(org_id));
drop policy if exists "members read readings" on public.plc_readings;
create policy "members read readings" on public.plc_readings for select to authenticated using (public.is_member(org_id));
drop policy if exists "members read rollups" on public.plc_rollups;
create policy "members read rollups" on public.plc_rollups for select to authenticated using (public.is_member(org_id));
revoke all on public.plc_latest, public.plc_readings, public.plc_rollups from anon, authenticated;
grant select on public.plc_latest, public.plc_readings, public.plc_rollups to authenticated;

-- Live numbers: the app listens for changes to plc_latest (row level security still applies).
do $$ begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime')
     and not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'plc_latest') then
    alter publication supabase_realtime add table public.plc_latest;
  end if;
end $$;

-- 6. Equipment alerts by email -------------------------------------------------
-- When a reading goes out of its alert range, a fault comes on, or a box or PLC stops reporting, an alert is
-- recorded here and the "alerts" edge function emails the people chosen in Setup → Connected equipment.
alter table public.plc_points add column if not exists target_name text check (length(target_name) <= 80);
grant insert (target_name) on public.plc_points to authenticated;
grant update (target_name) on public.plc_points to authenticated;
alter table public.agents add column if not exists offline_since timestamptz;
alter table public.plc_devices add column if not exists down_since timestamptz;

create table if not exists public.alert_settings (
  org_id      uuid primary key references public.orgs(id) on delete cascade,
  recipients  text[] not null default '{}' check (cardinality(recipients) <= 50),
  out_of_range boolean not null default true,   -- tank temperatures and anything else with an alert range
  faults      boolean not null default true,
  offline     boolean not null default true,    -- a box or a PLC stops reporting
  recovered   boolean not null default true,    -- email again when it's back to normal
  app_url     text check (length(app_url) <= 300),
  time_zone   text check (length(time_zone) <= 64),
  updated_by  uuid references auth.users(id) on delete set null,
  updated_at  timestamptz not null default now()
);
create index if not exists alert_settings_updated_by_idx on public.alert_settings(updated_by);

create table if not exists public.plc_alerts (
  id           bigint generated always as identity primary key,
  org_id       uuid not null references public.orgs(id) on delete cascade,
  point_id     uuid references public.plc_points(id) on delete cascade,
  agent_id     uuid references public.agents(id) on delete cascade,
  device_id    uuid references public.plc_devices(id) on delete cascade,
  kind         text not null check (kind in ('high', 'low', 'fault', 'normal', 'offline', 'online', 'device_down', 'device_up')),
  value        double precision,
  limit_value  double precision,
  at           timestamptz not null default now(),
  emailed_at   timestamptz,
  email_to     int,
  email_error  text,
  attempts     int not null default 0
);
create index if not exists plc_alerts_org_idx on public.plc_alerts(org_id, at desc);
create index if not exists plc_alerts_pending_idx on public.plc_alerts(org_id) where emailed_at is null and attempts < 5;
create index if not exists plc_alerts_point_idx on public.plc_alerts(point_id);
create index if not exists plc_alerts_agent_idx on public.plc_alerts(agent_id);
create index if not exists plc_alerts_device_idx on public.plc_alerts(device_id);

-- where each point stands, so an alert goes out once when it crosses a line, not with every reading
create table if not exists public.plc_alarm_state (
  point_id  uuid primary key references public.plc_points(id) on delete cascade,
  org_id    uuid not null references public.orgs(id) on delete cascade,
  state     text not null check (state in ('high', 'low', 'fault', 'normal')),
  since     timestamptz not null
);
create index if not exists plc_alarm_state_org_idx on public.plc_alarm_state(org_id);

-- Check the points that just got a new value. A point in alarm stays in alarm until it is back inside its range
-- by a little (0.3 of a degree for temperatures), so a reading hovering on the line doesn't send a stream of
-- emails.
create or replace function public.plc_eval_alarms(p_org uuid, p_agent uuid)
returns int language plpgsql volatile security definer set search_path = public as $$
declare r record; v_state text; v_margin double precision; n int := 0;
begin
  for r in select p.id, p.kind, p.low, p.high, l.value, l.ts, s.state as old_state
             from public.plc_latest l
             join public.plc_points p on p.id = l.point_id
             join public.plc_devices d on d.id = p.device_id
             left join public.plc_alarm_state s on s.point_id = p.id
            where d.agent_id = p_agent and p.org_id = p_org and l.updated_at = now() and p.enabled
              and (p.kind = 'fault' or p.low is not null or p.high is not null) loop
    v_margin := case when r.kind in ('temperature', 'glycol') then 0.3 else 0 end;
    v_state := case
      when r.value is null then coalesce(r.old_state, 'normal')
      when r.kind = 'fault' then case when r.value <> 0 then 'fault' else 'normal' end
      when r.high is not null and r.value > r.high then 'high'
      when r.low is not null and r.value < r.low then 'low'
      when r.old_state = 'high' and r.high is not null and r.value > r.high - v_margin then 'high'
      when r.old_state = 'low' and r.low is not null and r.value < r.low + v_margin then 'low'
      else 'normal' end;
    if r.old_state is null then
      insert into public.plc_alarm_state (point_id, org_id, state, since) values (r.id, p_org, v_state, r.ts);
      if v_state <> 'normal' then
        insert into public.plc_alerts (org_id, point_id, kind, value, limit_value, at)
        values (p_org, r.id, v_state, r.value, case v_state when 'high' then r.high when 'low' then r.low end, r.ts);
        n := n + 1;
      end if;
    elsif v_state <> r.old_state then
      update public.plc_alarm_state set state = v_state, since = r.ts where point_id = r.id;
      insert into public.plc_alerts (org_id, point_id, kind, value, limit_value, at)
      values (p_org, r.id, v_state, r.value, case v_state when 'high' then r.high when 'low' then r.low end, r.ts);
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;

-- Every few minutes (pg_cron): boxes that stopped checking in, and PLCs a box can't reach.
create or replace function public.plc_sweep()
returns int language plpgsql volatile security definer set search_path = public as $$
declare n int := 0; k int;
begin
  with gone as (
    update public.agents set offline_since = coalesce(last_seen, now())
     where paired_at is not null and revoked_at is null and offline_since is null
       and (last_seen is null or last_seen < now() - interval '10 minutes')
    returning id, org_id, offline_since)
  insert into public.plc_alerts (org_id, agent_id, kind, at) select org_id, id, 'offline', offline_since from gone;
  get diagnostics k = row_count; n := n + k;
  with back as (
    update public.agents set offline_since = null
     where offline_since is not null and revoked_at is null and last_seen >= now() - interval '10 minutes'
    returning id, org_id, last_seen)
  insert into public.plc_alerts (org_id, agent_id, kind, at) select org_id, id, 'online', last_seen from back;
  get diagnostics k = row_count; n := n + k;
  -- a PLC counts as down when its box is online but has said for 10 minutes that it can't reach it
  with down as (
    update public.plc_devices d set down_since = now()
      from public.agents a
     where a.id = d.agent_id and a.offline_since is null and a.revoked_at is null and d.enabled and d.down_since is null
       and d.status->>'ok' = 'false' and (d.status->>'at')::timestamptz > now() - interval '5 minutes'
       and not exists (select 1 from public.plc_latest l join public.plc_points p on p.id = l.point_id
                        where p.device_id = d.id and l.ts > now() - interval '10 minutes')
    returning d.id, d.org_id)
  insert into public.plc_alerts (org_id, device_id, kind) select org_id, id, 'device_down' from down;
  get diagnostics k = row_count; n := n + k;
  with up as (
    update public.plc_devices d set down_since = null
     where d.down_since is not null and (d.status->>'ok' = 'true' or not d.enabled)
    returning d.id, d.org_id)
  insert into public.plc_alerts (org_id, device_id, kind) select org_id, id, 'device_up' from up;
  get diagnostics k = row_count; n := n + k;
  delete from public.plc_alerts where at < now() - interval '400 days';
  return n;
end $$;

revoke all on function public.plc_eval_alarms(uuid, uuid) from public, anon, authenticated;
revoke all on function public.plc_sweep() from public, anon, authenticated;
grant execute on function public.plc_eval_alarms(uuid, uuid) to service_role;
grant execute on function public.plc_sweep() to service_role;

alter table public.alert_settings enable row level security;
alter table public.plc_alerts enable row level security;
alter table public.plc_alarm_state enable row level security;
drop policy if exists "members read alert settings" on public.alert_settings;
create policy "members read alert settings" on public.alert_settings for select to authenticated using (public.is_member(org_id));
drop policy if exists "setup adds alert settings" on public.alert_settings;
create policy "setup adds alert settings" on public.alert_settings for insert to authenticated with check (public.can_edit_setup(org_id));
drop policy if exists "setup changes alert settings" on public.alert_settings;
create policy "setup changes alert settings" on public.alert_settings for update to authenticated
  using (public.can_edit_setup(org_id)) with check (public.can_edit_setup(org_id));
revoke all on public.alert_settings from anon, authenticated;
grant select on public.alert_settings to authenticated;
grant insert (org_id, recipients, out_of_range, faults, offline, recovered, app_url, time_zone, updated_by, updated_at) on public.alert_settings to authenticated;
grant update (recipients, out_of_range, faults, offline, recovered, app_url, time_zone, updated_by, updated_at) on public.alert_settings to authenticated;
drop policy if exists "members read alerts" on public.plc_alerts;
create policy "members read alerts" on public.plc_alerts for select to authenticated using (public.is_member(org_id));
revoke all on public.plc_alerts from anon, authenticated;
grant select on public.plc_alerts to authenticated;
drop policy if exists "members read alarm state" on public.plc_alarm_state;
create policy "members read alarm state" on public.plc_alarm_state for select to authenticated using (public.is_member(org_id));
revoke all on public.plc_alarm_state from anon, authenticated;
grant select on public.plc_alarm_state to authenticated;

-- Turn on the scheduler and outgoing HTTP where the database has them (every Supabase project does).
do $$ begin
  if exists (select 1 from pg_available_extensions where name = 'pg_cron') then create extension if not exists pg_cron; end if;
  if exists (select 1 from pg_available_extensions where name = 'pg_net') then create extension if not exists pg_net with schema extensions; end if;
end $$;

-- Run once per project when it's set up (the runbook does this): makes a random key, keeps it only in the
-- database's vault, and has pg_cron call the "alerts" function with it every five minutes. The edge functions read
-- the key from the vault too (alerts_cron_key), so it is never copied anywhere. Safe to run again: it makes a new key.
drop function if exists public.schedule_alert_sweep(text, text);
create or replace function public.schedule_alert_sweep(p_project_url text)
returns text language plpgsql volatile security definer set search_path = public, extensions as $$
declare v_key text := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
begin
  if p_project_url !~ '^https://[a-z0-9]{20}\.supabase\.co$' then raise exception 'B2B_SETUP: project address should be https://<ref>.supabase.co'; end if;
  delete from vault.secrets where name in ('b2b_alerts_url', 'b2b_alerts_key');
  perform vault.create_secret(p_project_url || '/functions/v1/alerts', 'b2b_alerts_url');
  perform vault.create_secret(v_key, 'b2b_alerts_key');
  perform cron.unschedule(jobid) from cron.job where jobname = 'b2b-equipment-alerts';
  perform cron.schedule('b2b-equipment-alerts', '*/5 * * * *', $job$
    select net.http_post(
      url := (select decrypted_secret from vault.decrypted_secrets where name = 'b2b_alerts_url'),
      headers := jsonb_build_object('Content-Type', 'application/json',
                                    'x-b2b-cron', (select decrypted_secret from vault.decrypted_secrets where name = 'b2b_alerts_key')),
      body := '{"action":"sweep"}'::jsonb, timeout_milliseconds := 15000);
  $job$);
  return 'scheduled';
end $$;
revoke all on function public.schedule_alert_sweep(text) from public, anon, authenticated, service_role;

-- The key above, for the edge functions only (service role).
create or replace function public.alerts_cron_key()
returns text language plpgsql stable security definer set search_path = public as $$
declare v text;
begin
  execute $q$select decrypted_secret from vault.decrypted_secrets where name = 'b2b_alerts_key'$q$ into v;
  return v;
exception when others then return null;
end $$;
revoke all on function public.alerts_cron_key() from public, anon, authenticated;
grant execute on function public.alerts_cron_key() to service_role;

-- 7. Remote support -------------------------------------------------------------
-- A box can carry a WireGuard tunnel to the support hub. It stays closed unless someone who can change Setup opens
-- it for a while from the app; the box closes it again when the time is up. Who opened it and when is kept.
alter table public.agents add column if not exists support_until timestamptz;
alter table public.agents add column if not exists support_by uuid references auth.users(id) on delete set null;
alter table public.agents add column if not exists support_set_at timestamptz;
create index if not exists agents_support_by_idx on public.agents(support_by);
grant select (support_until, support_by, support_set_at) on public.agents to authenticated;

create or replace function public.set_agent_support(p_agent uuid, p_hours int)
returns timestamptz language plpgsql volatile security definer set search_path = public as $$
declare v_org uuid; v_until timestamptz;
begin
  select org_id into v_org from public.agents where id = p_agent and revoked_at is null;
  if v_org is null or not public.can_edit_setup(v_org) then raise exception 'B2B_SETUP: only people who can change Setup can allow remote support'; end if;
  if p_hours is null or p_hours < 0 or p_hours > 72 then raise exception 'B2B_SETUP: allow support for 0 to 72 hours'; end if;
  v_until := case when p_hours = 0 then null else now() + make_interval(hours => p_hours) end;
  update public.agents set support_until = v_until, support_by = auth.uid(), support_set_at = now() where id = p_agent;
  return v_until;
end $$;
revoke all on function public.set_agent_support(uuid, int) from public, anon;
grant execute on function public.set_agent_support(uuid, int) to authenticated;
