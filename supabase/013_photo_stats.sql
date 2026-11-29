-- 比賽相片使用統計（匿名）：查詢、找到相片、下載、分享的每日次數及裝置數
-- 須在 008_photos.sql 之後執行；可重複執行
-- 設計：
--   * 不記號碼布、姓名、IP；裝置編號是瀏覽器自行產生的隨機 UUID（localStorage xc-dev），只用來數「裝置數」
--   * 公眾只可經 xc_photo_count() 每次 +1；兩個表公眾不可讀寫，統計由管理員以 SQL 查看
--   * 日期按澳門時間

create table if not exists public.xc_photo_stats (
  day date not null,
  event text not null check (event ~ '^[a-z0-9]{1,12}$'),
  kind text not null check (kind in ('search', 'found', 'download', 'share')),
  n bigint not null default 0,
  primary key (day, event, kind)
);
create table if not exists public.xc_photo_devices (
  day date not null,
  event text not null,
  kind text not null,
  dev uuid not null,
  primary key (day, event, kind, dev)
);
alter table public.xc_photo_stats enable row level security;
alter table public.xc_photo_devices enable row level security;
revoke all on public.xc_photo_stats from anon, authenticated;
revoke all on public.xc_photo_devices from anon, authenticated;

create or replace function public.xc_photo_count(p_event text, p_kind text, p_dev uuid default null)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  d date := (now() at time zone 'Asia/Macau')::date;
begin
  if p_event is null or p_event !~ '^[a-z0-9]{1,12}$' or p_kind not in ('search', 'found', 'download', 'share') then return; end if;
  insert into public.xc_photo_stats as s (day, event, kind, n) values (d, p_event, p_kind, 1)
    on conflict (day, event, kind) do update set n = s.n + 1;
  if p_dev is not null then
    insert into public.xc_photo_devices (day, event, kind, dev) values (d, p_event, p_kind, p_dev) on conflict do nothing;
  end if;
end
$$;
revoke all on function public.xc_photo_count(text, text, uuid) from public;
grant execute on function public.xc_photo_count(text, text, uuid) to anon, authenticated;

-- 查看（管理員，SQL）：
--   select s.day, s.kind, s.n as 次數, (select count(*) from public.xc_photo_devices v where v.day = s.day and v.event = s.event and v.kind = s.kind) as 裝置數
--   from public.xc_photo_stats s where s.event = '48' order by s.day, s.kind;
--   全期裝置數：select kind, count(distinct dev) from public.xc_photo_devices where event = '48' group by kind;
