-- ============================================================
-- NAVORA — tabel tempat wisata tambahan dari admin (global & permanen)
-- Jalankan SEKALI di Supabase: SQL Editor > tempel isi ini > Run.
-- Jika error, jalankan per blok (satu statement per Run).
-- ============================================================

-- 1. Buat tabel
create table if not exists public.wisata_places (
  id uuid primary key default gen_random_uuid(),
  country_key text not null,
  name text not null,
  city text default '',
  "desc" text default '',
  fact text default '',
  photo_url text,
  created_at timestamptz not null default now()
);

-- 2. Aktifkan RLS
alter table public.wisata_places enable row level security;

-- 3. Semua orang boleh melihat
drop policy if exists "wisata lihat semua" on public.wisata_places;
create policy "wisata lihat semua"
  on public.wisata_places
  for select
  using (true);

-- 4. Semua boleh menambah (admin dikontrol di aplikasi)
drop policy if exists "wisata admin tambah" on public.wisata_places;
create policy "wisata tulis semua - tambah"
  on public.wisata_places
  for insert
  with check (true);

-- 5. Semua boleh mengubah
drop policy if exists "wisata admin ubah" on public.wisata_places;
create policy "wisata tulis semua - ubah"
  on public.wisata_places
  for update
  using (true)
  with check (true);

-- 6. Semua boleh menghapus
drop policy if exists "wisata admin hapus" on public.wisata_places;
create policy "wisata tulis semua - hapus"
  on public.wisata_places
  for delete
  using (true);
