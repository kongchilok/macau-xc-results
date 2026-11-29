-- 「號碼布＋姓名」查詢加次數限制：同一 IP 十分鐘內查錯 30 次即暫停
-- 須在 007_live_cert.sql、008_photos.sql 及 015_live_k_secret.sql 之後執行；可重複執行
-- 原因：號碼布只有數百個，知道姓名的人可逐個試出號碼布
-- 設計：
--   * 只計「號碼布與姓名對不上」；對得上但未有相片／組別未開放，不計次，正常查詢不受影響
--   * 暫停期間該 IP 的查詢一律回 HTTP 429；暫停期間的請求不另計次，最長 10 分鐘後解除
--   * 不存 IP：只存以密鑰（xc_live_salt）計算的雜湊及時間，公眾及一般登入者不可讀寫；超過 1 日的紀錄在下次有人查錯時刪除
--   * 同一 IP 的查詢排隊處理（advisory lock），同時大量發出請求亦不能繞過
-- ⚠ 重新執行 007 或 008 會把查詢函數覆蓋回沒有限制的版本，之後必須再執行本檔

create table if not exists public.xc_lookup_fails (
  ip text not null,
  at timestamptz not null default clock_timestamp()
);
create index if not exists xc_lookup_fails_ip on public.xc_lookup_fails (ip, at);
create index if not exists xc_lookup_fails_at on public.xc_lookup_fails (at);
alter table public.xc_lookup_fails enable row level security;
revoke all on public.xc_lookup_fails from public, anon, authenticated;

-- 內部函數：檢查次數限制及號碼布＋姓名是否對得上（只供下面兩個查詢函數使用）
create or replace function public.xc_lookup_ok(p_event text, p_bib int, p_name text)
returns boolean
language plpgsql
volatile
security definer
set search_path = ''
as $$
declare
  v_headers json := nullif(current_setting('request.headers', true), '')::json;
  v_ip text;
  v_key text;
  v_ok boolean;
begin
  v_ip := coalesce(nullif(v_headers ->> 'cf-connecting-ip', ''), nullif(trim(split_part(v_headers ->> 'x-forwarded-for', ',', 1)), ''));
  if v_ip is not null then
    select encode(extensions.hmac('ip:' || v_ip, s.salt, 'sha256'), 'hex') into v_key from public.xc_live_salt s;
    perform pg_advisory_xact_lock(hashtextextended(v_key, 0));
    if (select count(*) from public.xc_lookup_fails f where f.ip = v_key and f.at > clock_timestamp() - interval '10 minutes') >= 30 then
      raise sqlstate 'PT429' using message = 'too many failed lookups';
    end if;
  end if;
  v_ok := exists (
    select 1 from public.xc_live_roster r
    where r.event = p_event and r.bib = p_bib
      and coalesce(r.name, '') <> ''
      and length(coalesce(p_name, '')) between 2 and 60
      and regexp_replace(lower(r.name), '[[:space:][:punct:]・，、]', '', 'g') = regexp_replace(lower(p_name), '[[:space:][:punct:]・，、]', '', 'g'));
  if not v_ok and v_key is not null then
    delete from public.xc_lookup_fails where at < clock_timestamp() - interval '1 day';
    insert into public.xc_lookup_fails (ip) values (v_key);
  end if;
  return v_ok;
end
$$;
revoke all on function public.xc_lookup_ok(text, int, text) from public, anon, authenticated;

-- 完賽紀念卡查詢（內容同 007，加次數限制）
create or replace function public.xc_live_cert_lookup(p_event text, p_bib int, p_name text)
returns json
language plpgsql
volatile
security definer
set search_path = ''
as $$
begin
  if not public.xc_lookup_ok(p_event, p_bib, p_name) then
    return null;
  end if;
  return (
    select json_build_object('cat', r.cat, 'heat', r.heat, 'abbr', r.abbr, 'pid', r.pid, 'name', r.name,
                             'place', c.place, 'time_ms', c.time_ms, 'finishers', (select count(*) from public.xc_live_cert x where x.event = c.event and x.cat = c.cat),
                             'released_at', c.released_at)
    from public.xc_live_roster r
    join public.xc_live_cert c on c.event = r.event and c.bib = r.bib and c.cat = r.cat
    where r.event = p_event and r.bib = p_bib
    limit 1);
end
$$;
revoke all on function public.xc_live_cert_lookup(text, int, text) from public;
grant execute on function public.xc_live_cert_lookup(text, int, text) to anon, authenticated;

-- 比賽相片查詢（內容同 008，加次數限制）
create or replace function public.xc_photo_lookup(p_event text, p_bib int, p_name text)
returns json
language plpgsql
volatile
security definer
set search_path = ''
as $$
begin
  if not public.xc_lookup_ok(p_event, p_bib, p_name) then
    return '[]'::json;
  end if;
  return (
    select coalesce(json_agg(json_build_object('id', p.id, 't', p.thumb_path, 'f', p.full_path, 'w', p.w, 'h', p.h, 'at', p.taken_ms)
                             order by p.taken_ms nulls last, p.created_at), '[]'::json)
    from public.xc_photos p
    where p.event = p_event and p.bibs @> array[p_bib] and p.status = 'approved'
      and now() < timestamptz '2027-09-01 00:00:00+08');
end
$$;
revoke all on function public.xc_photo_lookup(text, int, text) from public;
grant execute on function public.xc_photo_lookup(text, int, text) to anon, authenticated;
