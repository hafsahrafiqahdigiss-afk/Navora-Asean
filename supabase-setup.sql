-- ============================================================
-- NAVORA — pengaturan database (jalankan sekali di Supabase)
-- Tempel seluruh isi file ini di menu SQL Editor, lalu klik Run.
-- ============================================================

-- ---------- 1. Profil admin ----------
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text,
  is_admin boolean not null default false,
  created_at timestamptz not null default now()
);
alter table public.profiles enable row level security;

drop policy if exists "profil sendiri" on public.profiles;
create policy "profil sendiri" on public.profiles
  for select using (auth.uid() = id);

-- Akun pertama yang mendaftar otomatis jadi super admin.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, email, is_admin)
  values (new.id, new.email, not exists (select 1 from public.profiles where is_admin));
  return new;
end $$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------- 2. Isi ensiklopedia dari admin ----------
create table if not exists public.guide_entries (
  id uuid primary key default gen_random_uuid(),
  country_key text not null,
  section text not null check (section in ('food', 'tradition', 'gift', 'language')),
  title text not null,
  body text default '',
  photo_url text,
  audio_url text,
  created_at timestamptz not null default now()
);
-- Untuk database yang dibuat sebelum bagian oleh-oleh & bahasa ada:
-- jalankan juga file supabase-update-bahasa.sql.
alter table public.guide_entries enable row level security;

drop policy if exists "guide lihat semua" on public.guide_entries;
create policy "guide lihat semua" on public.guide_entries
  for select using (true);

drop policy if exists "guide admin tambah" on public.guide_entries;
create policy "guide admin tambah" on public.guide_entries
  for insert with check (exists (
    select 1 from public.profiles p where p.id = auth.uid() and p.is_admin
  ));

drop policy if exists "guide admin ubah" on public.guide_entries;
create policy "guide admin ubah" on public.guide_entries
  for update using (exists (
    select 1 from public.profiles p where p.id = auth.uid() and p.is_admin
  ));

drop policy if exists "guide admin hapus" on public.guide_entries;
create policy "guide admin hapus" on public.guide_entries
  for delete using (exists (
    select 1 from public.profiles p where p.id = auth.uid() and p.is_admin
  ));

-- ---------- 3. Jurnal pengguna ----------
create table if not exists public.posts (
  id uuid primary key default gen_random_uuid(),
  name text not null default 'Tamu',
  kind text not null check (kind in ('photo', 'video')),
  media_url text not null,
  caption text default '',
  owner_token text not null,
  created_at timestamptz not null default now()
);
alter table public.posts enable row level security;

drop policy if exists "post lihat semua" on public.posts;
create policy "post lihat semua" on public.posts for select using (true);

drop policy if exists "post unggah semua" on public.posts;
create policy "post unggah semua" on public.posts for insert with check (true);

-- Admin boleh menghapus postingan siapa pun.
drop policy if exists "post hapus admin" on public.posts;
create policy "post hapus admin" on public.posts
  for delete using (exists (
    select 1 from public.profiles p where p.id = auth.uid() and p.is_admin
  ));

-- Hapus hanya oleh pembuatnya (token perangkat) atau oleh admin.
create or replace function public.delete_post(p_id uuid, p_token text)
returns boolean language plpgsql security definer set search_path = public as $$
begin
  delete from public.posts
  where id = p_id
    and (owner_token = p_token
      or exists (select 1 from public.profiles p where p.id = auth.uid() and p.is_admin));
  return found;
end $$;
grant execute on function public.delete_post(uuid, text) to anon, authenticated;

-- ---------- 4. Suka ----------
create table if not exists public.likes (
  post_id uuid references public.posts(id) on delete cascade,
  client_token text not null,
  primary key (post_id, client_token)
);
alter table public.likes enable row level security;

drop policy if exists "like lihat semua" on public.likes;
create policy "like lihat semua" on public.likes for select using (true);

create or replace function public.toggle_like(p_post_id uuid, p_token text)
returns boolean language plpgsql security definer set search_path = public as $$
begin
  if exists (select 1 from public.likes where post_id = p_post_id and client_token = p_token) then
    delete from public.likes where post_id = p_post_id and client_token = p_token;
    return false;
  else
    insert into public.likes (post_id, client_token) values (p_post_id, p_token);
    return true;
  end if;
end $$;
grant execute on function public.toggle_like(uuid, text) to anon, authenticated;

-- ---------- 5. Komentar ----------
create table if not exists public.comments (
  id uuid primary key default gen_random_uuid(),
  post_id uuid references public.posts(id) on delete cascade,
  name text not null default 'Tamu',
  body text not null,
  created_at timestamptz not null default now()
);
alter table public.comments enable row level security;

drop policy if exists "komentar lihat semua" on public.comments;
create policy "komentar lihat semua" on public.comments for select using (true);

drop policy if exists "komentar tulis semua" on public.comments;
create policy "komentar tulis semua" on public.comments for insert with check (true);

-- ---------- 6. Tempat foto dan video ----------
insert into storage.buckets (id, name, public)
values ('journal', 'journal', true)
on conflict (id) do nothing;

insert into storage.buckets (id, name, public)
values ('guide', 'guide', true)
on conflict (id) do nothing;

drop policy if exists "media lihat semua" on storage.objects;
create policy "media lihat semua" on storage.objects
  for select using (bucket_id in ('journal', 'guide'));

drop policy if exists "jurnal unggah semua" on storage.objects;
create policy "jurnal unggah semua" on storage.objects
  for insert with check (bucket_id = 'journal');

drop policy if exists "guide unggah admin" on storage.objects;
create policy "guide unggah admin" on storage.objects
  for insert with check (
    bucket_id = 'guide' and exists (
      select 1 from public.profiles p where p.id = auth.uid() and p.is_admin
    )
  );

drop policy if exists "jurnal hapus admin" on storage.objects;
create policy "jurnal hapus admin" on storage.objects
  for delete using (
    bucket_id = 'journal' and exists (
      select 1 from public.profiles p where p.id = auth.uid() and p.is_admin
    )
  );

drop policy if exists "guide hapus admin" on storage.objects;
create policy "guide hapus admin" on storage.objects
  for delete using (
    bucket_id = 'guide' and exists (
      select 1 from public.profiles p where p.id = auth.uid() and p.is_admin
    )
  );
