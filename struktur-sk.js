/* Source: SK 023/SK/DPP-GMPI/V/2026, lampiran 05 Juni 2026.
 * Additive draft only: never deletes existing rows or changes photos.
 * Intentional dual roles for GW Thody and Bambang Rudyanto are retained.
 */
(function (root) {
  'use strict';
  const entries = [];
  const add = (section, jabatan, names, department = null) => names.forEach(person_name => entries.push({ section, jabatan, department, person_name }));
  add('penasihat', 'Dewan Penasihat', ['GW THODY, SH,. MH.', 'Drs. Ec. BAMBANG RUDYANTO, SH., MH., ACIarb., CTL., Kurator & Pengurus', 'GRACE EVI EKAWATI, S.E,. S.H,. M.Hum', 'Ir. HERU PURWANTO']);
  add('pembina', 'Dewan Pembina', ['Ir. IWAN PURWANTO', 'YUTO HANDARUSIDI S.Psi, M,H,MBA', 'KURNIA AFIFATURROHMAH, S,.P.si']);
  add('ketua', 'Ketua DPD', ['HASMIN MARJAN']);
  add('sekretaris', 'Sekretaris', ['SENTOT ANIS IRWNTO']);
  add('bendahara', 'Bendahara', ["NU'JIZAH. M.Pd.I"]);
  add('ketua_harian', 'Ketua Harian I', ['RONY ARDIANSYAH']);
  add('ketua_harian', 'Ketua Harian II', ['FAIZAL RIZZA ACHYANSYAH MALAWAT']);
  add('humas', 'Humas', ['ACHMAT FATONI']);
  const departments = [
    ['Ekonomi', ['HERDY ARLIANTO']], ['Tenaga Kerja', ['RIZKY']],
    ['Penelitian Dan Pengembangan (LITBANG)', ['']], ['Pendidikan', ['']],
    ['Organ Keanggotaan & Kaderisasi', ['BERNARDINUS SELAMA', 'NOVI ISNAWATI']],
    ['Hukum Dan Hak Asasi Manusia (HAM)', ['GW THODY, S.H,. MH.', 'Drs. Ec. BAMBANG RUDYANTO, SH., MH., ACIarb., CTL., Kurator & Pengurus', 'ABD GOFUR., S.H., M.H.']],
    ['Politik', ['PUJIHARTO']], ['Agama', ["MAS'UDIN. S.Pd."]], ['Sosial', ['']],
    ['Informasi Dan Komunikasi', ['AGUS SUBAKTI,. S.T,. S.H,. CDLA.', 'ARJU HERMAN']],
    ['Pertahanan Dan Keamanan Anggota', ['JOSEP BENNY TUAT ANSSY', 'HENDRO', 'SAMUEL RETTA']],
    ['Pertanian Dan Perkebunan', ['']], ['Kelautan Dan Perikanan', ['']],
    ['Pemuda Dan Olahraga', ['']], ['Seni Budaya Anggota', ['']],
    ['Lingkungan Hidup Dan Agraria', ['']], ['Pariwisata', ['NUR BANI YUSUF']],
    ['Pemberdayaan Perempuan', ['']], ['Rehabilitasi Dan Pecandu Narkoba', ['']]
  ];
  departments.forEach(([department, names]) => add('departemen', 'Wakil Ketua Departemen', names, department));
  const norm = value => (value || '').normalize('NFKC').toLocaleLowerCase('id-ID').replace(/[^a-z0-9]/g, '');
  // Match known names without relying on varied punctuation or academic titles.
  const identities = ['gwthody', 'bambangrudyanto', 'graceeviekawati', 'herupurwanto', 'iwanpurwanto', 'yutohandarusidi', 'kurniaafifaturrohmah', 'hasminmarjan', 'sentotanis', 'nujizah', 'ronyardiansyah', 'faizalrizzaachyansyahmalawat', 'achmatfatoni', 'herdyarlianto', 'rizky', 'bernardinusselama', 'noviisnawati', 'abdgofur', 'pujiharto', 'masudin', 'agussubakti', 'arjuherman', 'josepbennytuatanssy', 'hendro', 'samuelretta', 'nurbaniyusuf'];
  function identity(name) {
    const n = norm(name);
    // Short single names must match exactly (avoid matching Hendro to Hendroyono).
    return identities.find(key => key.length > 6 ? n.includes(key) : n === key) || n;
  }
  function dept(value) {
    return norm((value || '').replace(/^(divisi|departemen)\s+/i, '').replace(/\([^)]*\)/g, '').replace(/&/g, 'dan'));
  }
  const sameGroup = (a, b) => a.section === b.section && (a.section !== 'departemen' || dept(a.department) === dept(b.department));
  function merge(current) {
    const rows = current.map(row => ({ ...row }));
    const report = { added: 0, filled: 0, skipped: 0, review: [] };
    for (const entry of entries) {
      const group = rows.filter(row => sameGroup(row, entry));
      if (!entry.person_name && group.length) { report.skipped++; continue; }
      if (entry.person_name && group.some(row => identity(row.person_name) === identity(entry.person_name))) {
        report.skipped++; continue;
      }
      // Ambiguous department aliases are not silently duplicated or renamed.
      if (entry.section === 'departemen' && entry.person_name && rows.some(row => row.section === 'departemen' && identity(row.person_name) === identity(entry.person_name) && !sameGroup(row, entry))) {
        report.review.push(entry.person_name + ' — periksa bidang ' + entry.department); continue;
      }
      if (['ketua', 'sekretaris', 'bendahara'].includes(entry.section) && group.some(row => row.person_name)) {
        report.review.push(entry.person_name + ' — posisi ' + entry.jabatan + ' sudah terisi'); continue;
      }
      const blank = group.find(row => !String(row.person_name || '').trim() && !row.photo_path &&
        (entry.section !== 'ketua_harian' || norm(row.jabatan) === norm(entry.jabatan)));
      if (blank && entry.person_name) {
        blank.person_name = entry.person_name;
        report.filled++;
      } else {
        const sort_order = Math.max(0, ...rows.map(row => Number(row.sort_order) || 0)) + 1;
        rows.push({ ...entry, photo_path: null, sort_order }); report.added++;
      }
    }
    return { rows, report };
  }
  const api = { merge, entries, identity };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.GMPIStrukturSK = api;
})(typeof window !== 'undefined' ? window : null);
