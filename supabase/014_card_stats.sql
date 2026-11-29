-- 卡片使用統計（匿名）：沿用 013 的 xc_photo_stats／xc_photo_devices 及 xc_photo_count()，加入卡片類別
-- 須在 013_photo_stats.sql 之後執行；可重複執行
--   cert_search／cert_found：完賽紀念卡頁查詢、查到成績
--   cert_*：完賽紀念卡（含「榮耀」頒獎台款）；pcard_*：專屬成績卡（相片＋成績）；honor_*：運動員頁榮譽卡
--   *_open 打開卡片、*_download 按下載、*_share 分享成功

alter table public.xc_photo_stats drop constraint if exists xc_photo_stats_kind_check;
alter table public.xc_photo_stats add constraint xc_photo_stats_kind_check check (kind in (
  'search', 'found', 'download', 'share',
  'cert_search', 'cert_found', 'cert_open', 'cert_download', 'cert_share',
  'pcard_open', 'pcard_download', 'pcard_share',
  'honor_open', 'honor_download', 'honor_share'));

create or replace function public.xc_photo_count(p_event text, p_kind text, p_dev uuid default null)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  d date := (now() at time zone 'Asia/Macau')::date;
begin
  if p_event is null or p_event !~ '^[a-z0-9]{1,12}$' or p_kind not in (
    'search', 'found', 'download', 'share',
    'cert_search', 'cert_found', 'cert_open', 'cert_download', 'cert_share',
    'pcard_open', 'pcard_download', 'pcard_share',
    'honor_open', 'honor_download', 'honor_share') then return; end if;
  insert into public.xc_photo_stats as s (day, event, kind, n) values (d, p_event, p_kind, 1)
    on conflict (day, event, kind) do update set n = s.n + 1;
  if p_dev is not null then
    insert into public.xc_photo_devices (day, event, kind, dev) values (d, p_event, p_kind, p_dev) on conflict do nothing;
  end if;
end
$$;
revoke all on function public.xc_photo_count(text, text, uuid) from public;
grant execute on function public.xc_photo_count(text, text, uuid) to anon, authenticated;
