-- Jalankan sebagai SQL di proyek GMPI aktif. Tidak menghapus/mengubah orang atau foto.
-- Tambah pilihan SATGAS; tidak otomatis mengangkat atau mengisi pengurus.
begin;
alter table public.org_structure drop constraint if exists org_structure_section_check;
alter table public.org_structure add constraint org_structure_section_check
  check (section in (
    'penasihat','pembina','ketua',
    'sekretaris','wakil_sekretaris','bendahara','wakil_bendahara',
    'ketua_harian','humas','departemen','satgas'
  ));
notify pgrst, 'reload schema';
commit;
