const assert = require('node:assert/strict');
const { merge, identity } = require('../../struktur-sk.js');
const existing = [
  {id:'one',section:'penasihat',jabatan:'Dewan Penasihat',person_name:'GW THODY, S.H., M.H.',photo_path:'pengurus/thody.jpg',sort_order:1},
  {id:'two',section:'ketua',jabatan:'Ketua DPD GMPI',person_name:'HASMIN MARJAN',photo_path:'pengurus/ketua.jpg',sort_order:2},
  {id:'three',section:'sekretaris',jabatan:'Sekretaris',person_name:'SENTOT ANIS IRWANTO',photo_path:'pengurus/sekretaris.jpg',sort_order:3},
  {id:'blank',section:'bendahara',jabatan:'Bendahara',person_name:null,photo_path:null,sort_order:4}
];
const snapshot = JSON.stringify(existing);
const first = merge(existing);
assert.equal(JSON.stringify(existing), snapshot);
existing.slice(0,3).forEach(row => assert.deepEqual(first.rows.find(x=>x.id===row.id),row));
assert.equal(first.rows.find(x=>x.id==='blank').person_name,"NU'JIZAH. M.Pd.I");
assert.equal(first.rows.filter(x=>identity(x.person_name)==='gwthody').length,2);
assert.equal(first.rows.filter(x=>identity(x.person_name)==='bambangrudyanto').length,2);
assert.equal(first.rows.filter(x=>identity(x.person_name)==='sentotanis').length,1);
const repeat=merge(first.rows);
assert.deepEqual(repeat.rows,first.rows);
assert.equal(repeat.report.added,0);
assert.equal(repeat.report.filled,0);
const conflict=merge([{section:'ketua',jabatan:'Ketua',person_name:'Nama Lain',photo_path:'pengurus/old.jpg'}]);
assert.equal(conflict.rows.filter(x=>x.section==='ketua').length,1);
assert.ok(conflict.report.review.length);
const alias=merge([{section:'departemen',department:'Hukum & Advokasi',jabatan:'Pengurus',person_name:'GW THODY',photo_path:'pengurus/old.jpg'}]);
assert.equal(alias.rows.filter(x=>x.section==='departemen'&&identity(x.person_name)==='gwthody').length,1);
assert.ok(alias.report.review.some(x=>x.includes('THODY')));
assert.ok(first.rows.every(x=> (x.person_name||'').length<=120 && (x.department||'').length<=80));
console.log('PASS: preserve existing data/photos, fill empty slot, intentional dual roles, repeat safe, conflicts held for review, field limits');
