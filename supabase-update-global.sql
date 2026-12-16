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
drop policy if exists "foto admin tulis" on public.navora_photos;
create policy "foto admin tulis" on public.navora_photos for all
  using (exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_admin = true))
  with check (exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_admin = true));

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
create policy "kv admin tulis" on public.navora_kv for all
  using (exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_admin = true))
  with check (exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_admin = true));
