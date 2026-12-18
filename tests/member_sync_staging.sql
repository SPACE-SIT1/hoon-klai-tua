-- Run only in a test project; all temporary data is rolled back.
begin;
insert into auth.users(id,aud,role,email) values ('c5d8b194-86bb-4725-b0d8-000000000031','authenticated','authenticated','sync-test@example.invalid');
insert into auth.sessions(id,user_id) values ('c5d8b194-86bb-4725-b0d8-000000000131','c5d8b194-86bb-4725-b0d8-000000000031');
set local role authenticated;
select set_config('request.jwt.claim.sub','c5d8b194-86bb-4725-b0d8-000000000031',true);
select set_config('request.jwt.claims','{"session_id":"c5d8b194-86bb-4725-b0d8-000000000131"}',true);
insert into public.member_workspaces(user_id,data,version) values ('c5d8b194-86bb-4725-b0d8-000000000031','{"watch":"first"}','c5d8b194-86bb-4725-b0d8-000000000201');
do $$ declare touched integer; begin
  begin
    insert into public.member_workspaces(user_id,data) values ('c5d8b194-86bb-4725-b0d8-000000000031','{}');
    raise exception 'duplicate first save accepted';
  exception when unique_violation then null; end;
  update public.member_workspaces set data='{"watch":"new"}', version='c5d8b194-86bb-4725-b0d8-000000000202' where user_id=auth.uid() and version='c5d8b194-86bb-4725-b0d8-000000000201';
  get diagnostics touched = row_count;
  if touched <> 1 then raise exception 'current revision rejected'; end if;
  update public.member_workspaces set data='{"watch":"stale"}', version='c5d8b194-86bb-4725-b0d8-000000000203' where user_id=auth.uid() and version='c5d8b194-86bb-4725-b0d8-000000000201';
  get diagnostics touched = row_count;
  if touched <> 0 or (select data->>'watch' from public.member_workspaces where user_id=auth.uid()) <> 'new' then raise exception 'stale revision overwrote data'; end if;
end $$;
rollback;
