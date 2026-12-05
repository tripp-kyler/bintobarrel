\set ON_ERROR_STOP 1
insert into auth.users values ('00000000-0000-0000-0000-00000000000a','owner@x.test'),('00000000-0000-0000-0000-00000000000b','crew@x.test'),
  ('00000000-0000-0000-0000-00000000000c','stranger@x.test'),('00000000-0000-0000-0000-00000000000d','setup@x.test');
set request.uid = '00000000-0000-0000-0000-00000000000a';
select public.create_org('Test Cider') as org \gset
insert into org_members values (:'org','00000000-0000-0000-0000-00000000000b','member'), (:'org','00000000-0000-0000-0000-00000000000d','member');
select public.save_state(:'org', '{"users":[{"id":"u1","email":"owner@x.test","roleId":"owner"},{"id":"u2","email":"crew@x.test","roleId":"cellar"},{"id":"u4","email":"setup@x.test","roleId":"maint"}],
  "roles":[{"id":"owner","perms":{"users":"edit","setup":"edit"}},{"id":"cellar","perms":{"setup":"view"}},{"id":"maint","perms":{"setup":"edit"}}]}', 0) > 0 as saved;
-- a second company, to prove nothing crosses over
set request.uid = '00000000-0000-0000-0000-00000000000c';
select public.create_org('Other Cider') as org2 \gset

set role authenticated;
set request.uid = '00000000-0000-0000-0000-00000000000a';
select public.agent_pairing_code(:'org', 'Cellar PC') as code \gset
select :'code' ~ '^[A-Z2-9]{5}-[A-Z2-9]{5}$' as code_format_ok;
-- crew without Setup access can't make a code; a role with Setup edit can
set request.uid = '00000000-0000-0000-0000-00000000000b';
do $$ begin perform public.agent_pairing_code((select id from orgs where name='Test Cider'), 'x'); raise exception 'SHOULD HAVE FAILED';
  exception when others then if sqlerrm not like 'B2B_SETUP%' then raise; end if; raise notice 'crew blocked from pairing: ok'; end $$;
set request.uid = '00000000-0000-0000-0000-00000000000d';
select public.agent_pairing_code(:'org', 'Spare') is not null as setup_role_can_pair;
-- the stranger (owner of the other company) can't make codes for this one
set request.uid = '00000000-0000-0000-0000-00000000000c';
do $$ begin perform public.agent_pairing_code((select org_id from org_members where user_id='00000000-0000-0000-0000-00000000000a'), 'x'); raise exception 'SHOULD HAVE FAILED';
  exception when others then if sqlerrm not like 'B2B_SETUP%' then raise; end if; raise notice 'other company blocked from pairing: ok'; end $$;
-- nobody can read secrets
set request.uid = '00000000-0000-0000-0000-00000000000a';
do $$ begin perform token_hash from agents; raise exception 'SHOULD HAVE FAILED';
  exception when insufficient_privilege then raise notice 'token_hash unreadable: ok'; end $$;
do $$ begin perform pair_hash from agents; raise exception 'SHOULD HAVE FAILED';
  exception when insufficient_privilege then raise notice 'pair_hash unreadable: ok'; end $$;
select count(*) = 2 as owner_sees_two_agents from (select id, name from agents) x;
reset role;

-- the edge function pairs the agent (service role)
select id as agent from agents where pair_hash = encode(sha256(convert_to(replace(:'code','-',''),'UTF8')),'hex') and pair_expires > now() \gset
update agents set token_hash = encode(sha256('secret-token'::bytea),'hex'), pair_hash = null, pair_expires = null, paired_at = now() where id = :'agent';

-- owner adds a device and points through the API
set role authenticated;
set request.uid = '00000000-0000-0000-0000-00000000000a';
insert into plc_devices (org_id, agent_id, name, driver, address) values (:'org', :'agent', 'Cellar PLC', 'logix', '10.0.5.20') returning id as dev \gset
insert into plc_points (org_id, device_id, tag, kind, unit, target_type, target_id) values (:'org', :'dev', 'Tank12_Temp', 'temperature', '°F', 'vessel', 'T-12') returning id as p1 \gset
insert into plc_points (org_id, device_id, tag, kind) values (:'org', :'dev', 'Line_Running', 'running') returning id as p2 \gset
-- crew can't add points; the other company's owner can't add a device to this agent
set request.uid = '00000000-0000-0000-0000-00000000000b';
do $$ begin insert into plc_points (org_id, device_id, tag, kind) select org_id, id, 'X', 'number' from plc_devices limit 1; raise exception 'SHOULD HAVE FAILED';
  exception when insufficient_privilege then raise notice 'crew blocked from adding points: ok'; end $$;
set request.uid = '00000000-0000-0000-0000-00000000000c';
set test.agent = :'agent'; set test.org = :'org'; set test.org2 = :'org2'; set test.dev = :'dev';
-- using this company's agent from the other company's org
do $$ begin insert into plc_devices (org_id, agent_id, name, driver, address) values (current_setting('test.org2')::uuid, current_setting('test.agent')::uuid, 'sneaky', 'logix', '1.2.3.4'); raise exception 'SHOULD HAVE FAILED';
  exception when insufficient_privilege then raise notice 'other company blocked from using this agent: ok'; end $$;
-- writing straight into this company
do $$ begin insert into plc_devices (org_id, agent_id, name, driver, address) values (current_setting('test.org')::uuid, current_setting('test.agent')::uuid, 'sneaky', 'logix', '1.2.3.4'); raise exception 'SHOULD HAVE FAILED';
  exception when insufficient_privilege then raise notice 'other company blocked from adding devices here: ok'; end $$;
do $$ declare n int; begin update plc_devices set address = '6.6.6.6' where id = current_setting('test.dev')::uuid; get diagnostics n = row_count;
  if n <> 0 then raise exception 'SHOULD HAVE CHANGED NOTHING'; end if; raise notice 'other company cannot change devices here: ok'; end $$;
select count(*) = 0 as stranger_sees_no_devices from plc_devices;
reset role;

-- a point belonging to the other company
insert into agents (org_id, name, token_hash) values (:'org2', 'other', 'x2') returning id as agent2 \gset
insert into plc_devices (org_id, agent_id, name, driver, address) values (:'org2', :'agent2', 'other plc', 'logix', '1.1.1.1') returning id as dev2 \gset
insert into plc_points (org_id, device_id, tag, kind) values (:'org2', :'dev2', 'T', 'temperature') returning id as pforeign \gset

-- ingest: own points, a foreign point, a duplicate, a null, one too old, one in the future
select (extract(epoch from now())*1000)::bigint as now_ms \gset
select public.plc_ingest(:'agent', jsonb_build_array(
  jsonb_build_array(:'p1', :now_ms - 120000, 55.2), jsonb_build_array(:'p1', :now_ms - 60000, 55.8), jsonb_build_array(:'p1', :now_ms - 60000, 55.8),
  jsonb_build_array(:'p2', :now_ms - 30000, 1), jsonb_build_array(:'p2', :now_ms - 10000, null),
  jsonb_build_array(:'pforeign', :now_ms, 99), jsonb_build_array(:'p1', :now_ms - 40*86400000::bigint, 10), jsonb_build_array(:'p1', :now_ms + 3600000, 10),
  '"garbage"'::jsonb, jsonb_build_array(1,2))) as stored_should_be_4;
-- sending the same batch again stores nothing and doesn't double the summaries
select public.plc_ingest(:'agent', jsonb_build_array(jsonb_build_array(:'p1', :now_ms - 120000, 55.2), jsonb_build_array(:'p1', :now_ms - 60000, 55.8))) as resend_should_be_0;
select value = 55.8 as latest_is_newest from plc_latest where point_id = :'p1';
select sum(n) = 2 and abs(sum(vsum) - 111.0) < 1e-9 as rollup_counted_once from plc_rollups where point_id = :'p1';
select count(*) = 0 as foreign_point_ignored from plc_readings where point_id = :'pforeign';
-- an older reading arriving late doesn't replace the latest value
select public.plc_ingest(:'agent', jsonb_build_array(jsonb_build_array(:'p1', :now_ms - 600000, 50.0))) as late_should_be_1;
select value = 55.8 as latest_kept from plc_latest where point_id = :'p1';
-- changed_at moves only when the value changes
select public.plc_ingest(:'agent', jsonb_build_array(jsonb_build_array(:'p2', :now_ms - 5000, 0), jsonb_build_array(:'p2', :now_ms - 2000, 0))) as same_value_twice;
select changed_at = to_timestamp((:now_ms - 5000) / 1000.0) and ts = to_timestamp((:now_ms - 2000) / 1000.0) as changed_at_is_first_of_run from plc_latest where point_id = :'p2';
select public.plc_ingest(:'agent', jsonb_build_array(jsonb_build_array(:'p2', :now_ms - 1000, 0))) as same_value_again;
select changed_at = to_timestamp((:now_ms - 5000) / 1000.0) as changed_at_kept_when_unchanged from plc_latest where point_id = :'p2';
select public.plc_ingest(:'agent', jsonb_build_array(jsonb_build_array(:'p2', :now_ms - 800, 1), jsonb_build_array(:'p2', :now_ms - 500, 0))) as off_on_off;
select changed_at = to_timestamp((:now_ms - 500) / 1000.0) as changed_at_follows_change_inside_batch from plc_latest where point_id = :'p2';

-- crew can read readings and latest; the other company sees none
set role authenticated;
set request.uid = '00000000-0000-0000-0000-00000000000b';
select count(*) = 10 as crew_reads_readings from plc_readings;
select count(*) = 2 as crew_reads_latest from plc_latest;
set request.uid = '00000000-0000-0000-0000-00000000000c';
select count(*) = 0 as other_company_reads_nothing from plc_readings where org_id = (select org_id from org_members where user_id='00000000-0000-0000-0000-00000000000a');
-- nobody signed in can call plc_ingest
do $$ begin perform public.plc_ingest((select id from agents limit 1), '[]'); raise exception 'SHOULD HAVE FAILED';
  exception when insufficient_privilege then raise notice 'plc_ingest not callable by users: ok'; end $$;
-- revoking disconnects the agent
set request.uid = '00000000-0000-0000-0000-00000000000a';
select public.revoke_agent(:'agent');
reset role;
do $$ begin perform public.plc_ingest((select id from agents where name='Cellar PC'), '[]'); raise exception 'SHOULD HAVE FAILED';
  exception when others then if sqlerrm not like 'B2B_AGENT%' then raise; end if; raise notice 'revoked agent rejected: ok'; end $$;
select enabled = false as devices_disabled from plc_devices where id = :'dev';
