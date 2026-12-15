-- ============================================================
-- NAVORA — tambahan: oleh-oleh, bahasa, dan audio bahasa
-- Jalankan SEKALI di Supabase: menu SQL Editor > tempel isi ini > Run.
-- ============================================================

-- 1. Izinkan bagian baru: 'gift' (oleh-oleh) dan 'language' (bahasa).
do $$
declare c record;
begin
  for c in
    select con.conname
    from pg_constraint con
    join pg_class rel on rel.oid = con.conrelid
    join pg_namespace nsp on nsp.oid = rel.relnamespace
    where nsp.nspname = 'public'
      and rel.relname = 'guide_entries'
      and con.contype = 'c'
      and pg_get_constraintdef(con.oid) ilike '%section%'
  loop
    execute format('alter table public.guide_entries drop constraint %I', c.conname);
  end loop;

  alter table public.guide_entries
    add constraint guide_entries_section_check
    check (section in ('food', 'tradition', 'gift', 'language'));
end $$;

-- 2. Simpan tautan audio bahasa yang diunggah admin.
alter table public.guide_entries add column if not exists audio_url text;
