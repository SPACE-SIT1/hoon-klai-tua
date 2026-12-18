-- Run only in a test project. Everything is rolled back, including Auth users.
begin;
insert into auth.users(id, aud, role, email, encrypted_password) values
  ('c5d8b194-86bb-4725-b0d8-000000000021','authenticated','authenticated','delete-test-a@example.invalid',extensions.crypt('ephemeral-password',extensions.gen_salt('bf'))),
  ('c5d8b194-86bb-4725-b0d8-000000000022','authenticated','authenticated','delete-test-b@example.invalid',extensions.crypt('ephemeral-password',extensions.gen_salt('bf')));
insert into auth.sessions(id,user_id) values
  ('c5d8b194-86bb-4725-b0d8-000000000121','c5d8b194-86bb-4725-b0d8-000000000021'),
  ('c5d8b194-86bb-4725-b0d8-000000000122','c5d8b194-86bb-4725-b0d8-000000000022');
set local role authenticated;
select set_config('request.jwt.claim.sub','c5d8b194-86bb-4725-b0d8-000000000021',true);
select set_config('request.jwt.claims','{"session_id":"c5d8b194-86bb-4725-b0d8-000000000121"}',true);
do $$ begin
  for i in 1..5 loop
    if public.member_delete_account('wrong') <> 'invalid_credentials' then raise exception 'wrong password accepted'; end if;
  end loop;
  if public.member_delete_account('ephemeral-password') <> 'rate_limited' then raise exception 'rate limit failed'; end if;
  if has_table_privilege('authenticated','public.member_delete_attempts','select') then raise exception 'attempts exposed'; end if;
end $$;
select set_config('request.jwt.claim.sub','c5d8b194-86bb-4725-b0d8-000000000022',true);
select set_config('request.jwt.claims','{"session_id":"c5d8b194-86bb-4725-b0d8-000000000122"}',true);
do $$ begin
  if public.member_delete_account('ephemeral-password') <> 'deleted' then raise exception 'delete failed'; end if;
  begin
    perform public.member_delete_account('ephemeral-password');
    raise exception 'deleted session accepted';
  exception when insufficient_privilege then null; end;
end $$;
reset role;
do $$ begin
  if not exists(select 1 from auth.users where id='c5d8b194-86bb-4725-b0d8-000000000021') then raise exception 'other user deleted'; end if;
  if exists(select 1 from auth.users where id='c5d8b194-86bb-4725-b0d8-000000000022') then raise exception 'user not deleted'; end if;
end $$;
rollback;
