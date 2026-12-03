const assert = require('node:assert/strict');
const {groups} = require('../../struktur-print.js');
const rows=[{id:'1',section:'ketua',person_name:'Ketua',jabatan:'Ketua DPD',photo_path:'pengurus/a.jpg'},
 {id:'2',section:'departemen',department:'Ekonomi',person_name:'',jabatan:'Pengurus'},
 {id:'3',section:'departemen',department:'Hukum',person_name:'Nama',jabatan:'Pengurus'},
 {id:'4',section:'departemen',department:' hukum ',person_name:'Nama lain',jabatan:'Pengurus'},
 {id:'5',section:'satgas',person_name:'',jabatan:'Anggota Satgas'},
 {id:'6',section:'unknown',person_name:'Preserve me'}];
const before=JSON.stringify(rows); const result=groups(rows);
assert.equal(JSON.stringify(rows),before);
assert.equal(result.find(g=>g.title==='Departemen — Ekonomi').rows[0].person_name,'');
assert.equal(result.find(g=>g.title==='Departemen — Hukum').rows.length,2);
assert.equal(result.find(g=>g.title==='SATGAS').rows[0].id,'5');
assert.equal(result.find(g=>g.title==='Wakil Sekretaris').rows[0].placeholder,true);
assert.equal(result.flatMap(g=>g.rows).filter(r=>r.id).length,rows.length);
assert.equal(result.find(g=>g.title==='Ketua DPD').rows[0].photo_path,'pengurus/a.jpg');
assert.ok(groups([]).every(g=>g.rows.length));
console.log('PASS: all source rows/photos retained, empty positions and groups printed, no source mutations');
