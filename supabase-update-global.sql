-- ============================================================
-- NAVORA — penyimpanan global & permanen untuk foto & info hotel
-- Jalankan SEKALI di Supabase: SQL Editor > tempel > Run.
-- ============================================================

-- Tabel foto global (dipakai wisata, hotel, negara, wilayah)
create table if not exists public.navora_photos (
  id text primary key,
  data_url text not null,
  updated_at timestamptz not null default now()
);
alter table public.navora_photos enable row level security;
drop policy if exists "foto lihat semua" on public.navora_photos;
create policy "foto lihat semua" on public.navora_photos for select using (true);
-- Penulisan diizinkan untuk semua (admin dikontrol di aplikasi).
-- Ini diperlukan karena admin login lokal (hafsah/icha) tidak punya sesi Supabase,
-- sehingga RLS admin-only akan memblokir penyimpanan dan perubahan tidak terlihat pengguna lain.
drop policy if exists "foto admin tulis" on public.navora_photos;
create policy "foto tulis semua" on public.navora_photos for all
  using (true)
  with check (true);

-- Tabel key-value global (info hotel admin: edits/added/removed, wa, dll.)
create table if not exists public.navora_kv (
  key text primary key,
  value jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
alter table public.navora_kv enable row level security;
drop policy if exists "kv lihat semua" on public.navora_kv;
create policy "kv lihat semua" on public.navora_kv for select using (true);
drop policy if exists "kv admin tulis" on public.navora_kv;
create policy "kv tulis semua" on public.navora_kv for all
  using (true)
  with check (true);
