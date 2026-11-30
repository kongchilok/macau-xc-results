-- 修補：公開函數回傳的號碼布雜湊 k 改用伺服器密鑰（HMAC-SHA256）
-- 須在 006_roster_public.sql 及 009_live_dns.sql 之後執行；可重複執行（密鑰只產生一次）
-- 原因：舊做法 left(md5(event || ':' || bib), 12) 沒有密鑰，號碼布只有數百個，任何人逐個計算即可還原
--       「姓名 → 號碼布」，再以「號碼布＋姓名」查到該學生的相片及紀念卡成績
-- 改動：
--   * 新表 xc_live_salt（一行密鑰，在資料庫內產生，不寫入 repo；公眾及一般登入者不可讀）
--   * xc_live_feed、xc_live_roster_public 的 k 改用該密鑰；兩者算法相同，公眾頁照舊以 k 對應，前端無須改動
-- ⚠ 重新執行 005、006 或 009 會把舊算法覆蓋回去，之後必須再執行本檔

create table if not exists public.xc_live_salt (
  id boolean primary key default true check (id),
  salt text not null default encode(extensions.gen_random_bytes(32), 'hex')
);
alter table public.xc_live_salt enable row level security;
revoke all on public.xc_live_salt from public, anon, authenticated;
insert into public.xc_live_salt (id) values (true) on conflict (id) do nothing;

create or replace function public.xc_live_feed(p_event text, p_since bigint default 0)
returns json
language sql
stable
security definer
set search_path = ''
as $$
  select json_build_object(
    'now', (extract(epoch from clock_timestamp()) * 1000)::bigint,
    'heats', coalesce((select json_agg(json_build_object('cat', h.cat, 'heat', h.heat, 'start_ms', h.start_ms, 'status', h.status, 'rev', h.rev))
                       from public.xc_live_heats h where h.event = p_event and h.rev > coalesce(p_since, 0)), '[]'::json),
    'entries', coalesce((select json_agg(json_build_object('id', e.id, 'cat', e.cat, 'heat', e.heat, 'abbr', e.abbr, 'pid', e.pid,
                                                          'k', case when e.bib is null then null else left(encode(extensions.hmac(e.event || ':' || e.bib::text, s.salt, 'sha256'), 'hex'), 12) end,
                                                          'name', e.name, 'fin', e.fin, 'force', e.force, 'dns', e.dns,
                                                          'at_ms', e.at_ms, 'seq', e.seq, 'deleted', e.deleted, 'rev', e.rev) order by e.rev)
                         from public.xc_live_entries e cross join public.xc_live_salt s
                         where e.event = p_event and e.rev > coalesce(p_since, 0)), '[]'::json)
  );
$$;
revoke all on function public.xc_live_feed(text, bigint) from public;
grant execute on function public.xc_live_feed(text, bigint) to anon, authenticated;

create or replace function public.xc_live_roster_public(p_event text)
returns json
language sql
stable
security definer
set search_path = ''
as $$
  select coalesce(json_agg(json_build_object('k', left(encode(extensions.hmac(r.event || ':' || r.bib::text, s.salt, 'sha256'), 'hex'), 12), 'cat', r.cat, 'heat', r.heat,
                                             'abbr', r.abbr, 'pid', r.pid, 'name', r.name)
                           order by r.cat, r.heat nulls first, r.abbr, r.name), '[]'::json)
  from public.xc_live_roster r cross join public.xc_live_salt s
  where r.event = p_event;
$$;
revoke all on function public.xc_live_roster_public(text) from public;
grant execute on function public.xc_live_roster_public(text) to anon, authenticated;
