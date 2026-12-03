-- Tambah foto publik dan urutan jabatan DPC, tanpa menghapus data/nama yang ada.
begin;
alter table public.dpc_members add column if not exists photo_path text
 check (photo_path is null or photo_path ~ '^pengurus/[A-Za-z0-9._-]+$');
alter table public.dpc_members add column if not exists role_order integer
 generated always as (
  case
   when lower(btrim(jabatan)) in ('pembina','pembina dpc','dewan pembina','dewan pembina dpc') then 0
   when lower(btrim(jabatan)) in ('ketua','ketua dpc') then 1
   when lower(btrim(jabatan)) in ('sekretaris','sekretaris dpc') then 2
   when lower(btrim(jabatan)) in ('bendahara','bendahara dpc') then 3
   else 4
  end
 ) stored;
create index if not exists dpc_members_role_order_idx
 on public.dpc_members(district,role_order,sort_order,id);
notify pgrst, 'reload schema';
commit;
