begin;
insert into auth.users (id, aud, role, email) values
 ('c5d8b194-86bb-4725-b0d8-000000000001','authenticated','authenticated','member-rls-one@example.invalid'),
 ('c5d8b194-86bb-4725-b0d8-000000000002','authenticated','authenticated','member-rls-two@example.invalid');
insert into auth.sessions(id,user_id) values ('c5d8b194-86bb-4725-b0d8-000000000101','c5d8b194-86bb-4725-b0d8-000000000001'), ('c5d8b194-86bb-4725-b0d8-000000000102','c5d8b194-86bb-4725-b0d8-000000000002');
set local role authenticated;
select set_config('request.jwt.claim.sub','c5d8b194-86bb-4725-b0d8-000000000001',true);
select set_config('request.jwt.claims','{"session_id":"c5d8b194-86bb-4725-b0d8-000000000101"}',true);
insert into public.member_workspaces(user_id,data) values ('c5d8b194-86bb-4725-b0d8-000000000001','{"test":true}');
insert into public.member_portfolios(user_id,symbol,shares) values ('c5d8b194-86bb-4725-b0d8-000000000001','CPALL',10);
insert into public.member_stock_votes(user_id,stock_id) values ('c5d8b194-86bb-4725-b0d8-000000000001','or');
select set_config('request.jwt.claim.sub','c5d8b194-86bb-4725-b0d8-000000000002',true);
select set_config('request.jwt.claims','{"session_id":"c5d8b194-86bb-4725-b0d8-000000000102"}',true);
do $$ begin
 if (select count(*) from public.member_workspaces) <> 0 or (select count(*) from public.member_portfolios) <> 0 or (select count(*) from public.member_stock_votes) <> 0 then raise exception 'RLS leaked another user row'; end if;
 begin
  insert into public.member_workspaces(user_id,data) values ('c5d8b194-86bb-4725-b0d8-000000000001','{}') on conflict (user_id) do update set data=excluded.data;
  raise exception 'RLS allowed writing another user';
 exception when insufficient_privilege then null; end;
 if (select votes from public.member_vote_counts() where stock_id='or') < 1 then raise exception 'vote aggregation failed'; end if;
end $$;
reset role;
delete from auth.sessions where id='c5d8b194-86bb-4725-b0d8-000000000101';
set local role authenticated;
select set_config('request.jwt.claim.sub','c5d8b194-86bb-4725-b0d8-000000000001',true);
select set_config('request.jwt.claims','{"session_id":"c5d8b194-86bb-4725-b0d8-000000000101"}',true);
do $$ begin
 if (select count(*) from public.member_workspaces) <> 0 or (select count(*) from public.member_portfolios) <> 0 or (select count(*) from public.member_stock_votes) <> 0 then raise exception 'revoked session retained access'; end if;
 begin
  insert into public.member_portfolios(user_id,symbol,shares) values ('c5d8b194-86bb-4725-b0d8-000000000001','MINT',1);
  raise exception 'revoked session wrote data';
 exception when insufficient_privilege then null; end;
end $$;
rollback;
