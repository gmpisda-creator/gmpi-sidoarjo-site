/* Print-only snapshot of the current structure form; no database writes. */
(function (root) {
  'use strict';
  const sections = [
    ['penasihat', 'Dewan Penasihat', 'Dewan Penasihat'], ['pembina', 'Dewan Pembina', 'Dewan Pembina'],
    ['ketua', 'Ketua DPD', 'Ketua DPD'], ['sekretaris', 'Sekretariat', 'Sekretaris'],
    ['wakil_sekretaris', 'Wakil Sekretaris', 'Wakil Sekretaris'], ['bendahara', 'Bendahara', 'Bendahara'],
    ['wakil_bendahara', 'Wakil Bendahara', 'Wakil Bendahara'], ['ketua_harian', 'Ketua Harian', 'Ketua Harian'],
    ['humas', 'Humas', 'Humas'], ['satgas', 'SATGAS', 'Komandan Satgas']
  ];
  function groups(rows) {
    const sorted = rows.map(r => ({ ...r })).sort((a, b) => (a.sort_order || 0) - (b.sort_order || 0));
    const result = sections.map(([key, title, role]) => ({ title,
      rows: sorted.some(r => r.section === key) ? sorted.filter(r => r.section === key) :
        [{ jabatan: role, person_name: '', placeholder: true }] }));
    const depts = new Map();
    sorted.filter(r => r.section === 'departemen').forEach(r => {
      const name = (r.department || '').trim().replace(/\s+/g, ' ');
      const key = name.normalize('NFKC').toLocaleLowerCase('id-ID');
      if (!depts.has(key)) depts.set(key, { title: 'Departemen — ' + (name || 'Nama bidang belum diisi'), rows: [] });
      depts.get(key).rows.push(r);
    });
    if (!depts.size) result.push({ title: 'Departemen', rows: [{ jabatan: 'Pengurus departemen', person_name: '', placeholder: true }] });
    else result.push(...[...depts.values()].sort((a, b) => a.title.localeCompare(b.title, 'id')));
    const known = new Set([...sections.map(x => x[0]), 'departemen']);
    const other = sorted.filter(r => !known.has(r.section));
    if (other.length) result.push({ title: 'Posisi lainnya — perlu peninjauan', rows: other });
    return result;
  }
  function openReport(rows, photoUrl) {
    const win = root.open('', '_blank');
    if (!win) return false;
    win.opener = null;
    const doc = win.document;
    doc.documentElement.lang = 'id';
    doc.title = 'Laporan Struktur GMPI DPD Sidoarjo';
    const el = (tag, cls, text) => {
      const node = doc.createElement(tag);
      if (cls) node.className = cls;
      if (text != null) node.textContent = text;
      return node;
    };
    const style = el('style', '', `
      *{box-sizing:border-box}body{margin:0;background:#eeeae1;color:#161616;font:12px/1.5 Arial,sans-serif}
      main{max-width:1100px;margin:24px auto;background:white;padding:30px}h1{font-size:24px;margin:0}h2{font-size:17px;color:#891f25;margin:0 0 14px}p{margin:6px 0}
      .toolbar{position:sticky;top:0;background:#191919;color:white;padding:14px;text-align:center;z-index:1}button{padding:10px 24px;cursor:pointer;margin-right:15px}
      header{display:flex;align-items:center;gap:20px;border-bottom:3px solid #a48130;padding-bottom:16px;margin-bottom:20px}header img{width:70px;height:85px;object-fit:contain}
      .meta{color:#555;font-size:11px}.overview{break-after:page}.chart{margin:25px auto;text-align:center}.level{display:flex;gap:14px;justify-content:center;margin:0 auto}.box{border:2px solid #a48130;background:#fffdf5;padding:15px;flex:1;max-width:420px}.chief{border-color:#a21f2a;font-weight:bold}.line{width:2px;background:#a48130;height:22px;margin:auto}.note{font-size:11px;color:#555;margin:12px 0}.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.card{border:1px solid #c9c3b3;padding:12px;display:flex;align-items:center;gap:12px;break-inside:avoid;min-height:110px}.photo{width:66px;height:80px;flex:none;display:grid;place-items:center;background:#f0eee8;color:#777;font-size:10px;text-align:center}.photo img{width:100%;height:100%;object-fit:cover}.name{font-size:13px;font-weight:bold;overflow-wrap:anywhere}.role{font-size:11px;color:#765414;font-weight:bold}.empty{font-style:italic;color:#666}.group{margin:24px 0}.group h2{break-after:avoid;border-bottom:1px solid #c9c3b3;padding-bottom:6px}.cardtext{min-width:0}footer{border-top:1px solid #aaa;margin-top:24px;padding-top:12px;font-size:11px}
      @page{size:A4 landscape;margin:12mm}@media print{body{background:white}main{max-width:none;margin:0;padding:0}.toolbar{display:none}.card{box-shadow:none}.group{margin-top:18px}header{break-inside:avoid}img{print-color-adjust:exact}.overview{min-height:165mm}}
      @media screen and (max-width:700px){.cards{grid-template-columns:1fr}.level{flex-wrap:wrap}main{padding:16px}}
    `);
    doc.head.append(style);
    const toolbar = el('div', 'toolbar');
    const print = el('button', '', 'Cetak / Simpan PDF'); print.type = 'button'; print.disabled = true;
    const status = el('span', '', 'Menyiapkan foto…');
    print.addEventListener('click', () => win.print());
    toolbar.append(print, status);
    const main = el('main');
    const header = el('header');
    const logo = el('img'); logo.src = new URL('assets/logo-gmpi-sidoarjo.webp', root.location.href).href; logo.alt = 'GMPI';
    const title = el('div'); title.append(el('h1', '', 'STRUKTUR ORGANISASI'), el('p', '', 'GMPI DPD SIDOARJO — Laporan kepada Ketua'),
      el('p', 'meta', 'Disiapkan: ' + new Date().toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' }) + ' WIB'),
      el('p', 'meta', 'Sumber: salinan formulir Admin saat tombol cetak dibuka; dapat mencakup perubahan yang belum disimpan.'));
    header.append(logo, title);
    const overview = el('section', 'overview'); overview.append(header, el('h2', '', 'Skema ringkas susunan organisasi'));
    const chart = el('div', 'chart');
    function level(labels, chief) {
      const row = el('div', 'level'); labels.forEach(label => row.append(el('div', chief ? 'box chief' : 'box', label))); chart.append(row);
    }
    const link = () => chart.append(el('div', 'line'));
    level(['Dewan Penasihat', 'Dewan Pembina']);
    chart.append(el('p', 'note', 'Hubungan penasihatan dan pembinaan'));
    const chair = rows.filter(r => r.section === 'ketua').map(r => r.person_name || 'Belum diisi').join(' / ');
    level(['KETUA DPD — ' + (chair || 'Belum diisi')], true); link();
    level(['Sekretariat & Wakil Sekretaris', 'Ketua Harian', 'Humas', 'Bendahara & Wakil Bendahara', 'SATGAS']); link();
    level(['DEPARTEMEN / BIDANG']);
    overview.append(chart, el('p', 'note', 'SATGAS berada di bawah Ketua DPD, berkoordinasi dengan Divisi Pertahanan dan Keamanan Anggota. Skema ini merupakan ringkasan kelompok, bukan SK pengangkatan atau rincian jalur komando.'),
      el('p', 'note', 'Halaman berikut memuat seluruh posisi dari formulir, termasuk posisi kosong. Kelompok inti yang belum memiliki baris ditampilkan sebagai slot laporan “Belum diisi”; tidak menambahkan data ke website.'));
    main.append(overview, el('h2', '', 'Rincian pengurus dan posisi kosong'));
    groups(rows).forEach(group => {
      const section = el('section', 'group'); section.append(el('h2', '', group.title));
      const cards = el('div', 'cards');
      group.rows.forEach(row => {
        const card = el('article', 'card');
        const photo = el('div', 'photo', row.person_name ? 'Tanpa foto' : 'Posisi kosong');
        if (row.photo_path) {
          const img = el('img'); img.alt = row.person_name || 'Foto pengurus';
          img.src = photoUrl(row.photo_path);
          img.addEventListener('error', () => { photo.textContent = 'Foto tidak tersedia'; });
          photo.replaceChildren(img);
        }
        const text = el('div', 'cardtext'); text.append(el('div', 'role', row.jabatan || 'Jabatan belum diisi'), el('div', row.person_name ? 'name' : 'name empty', row.person_name || 'Belum diisi'));
        if (row.placeholder) text.append(el('small', 'meta', 'Slot laporan — belum ada baris tersimpan'));
        card.append(photo, text); cards.append(card);
      });
      section.append(cards); main.append(section);
    });
    main.append(el('footer', '', 'Laporan untuk peninjauan Ketua DPD. Kolom kosong sengaja ditampilkan. Dokumen ini tidak menerbitkan KTA, mengangkat pengurus, atau mengubah database.'));
    doc.body.replaceChildren(toolbar, main);
    const images = [...doc.images];
    Promise.all(images.map(img => img.complete ? Promise.resolve() : new Promise(resolve => {
      img.addEventListener('load', resolve, { once: true }); img.addEventListener('error', resolve, { once: true });
      setTimeout(resolve, 10000);
    }))).then(() => { print.disabled = false; status.textContent = 'A4 landscape • Periksa foto, lalu cetak atau pilih Simpan sebagai PDF. Nonaktifkan header/footer browser.'; });
    return true;
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = { groups };
  if (root) root.GMPIStrukturPrint = { open: openReport };
})(typeof window !== 'undefined' ? window : null);
