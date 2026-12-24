import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const html=fs.readFileSync(path.join(root,'docs/map.html'),'utf8');
const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
assert.equal(scripts.length,3);
for(const s of scripts)new vm.Script(s);
const sandbox={window:{}};vm.runInNewContext(scripts[1],sandbox,{timeout:30000});
const D=sandbox.window.RESIDENT_ZONES;
assert.equal(D.hexes.features.length,925);
assert.equal(D.hexes.features.filter(f=>f.properties.in_framework).length,352);
assert.equal(Object.keys(D.objects).length,398);
assert.equal(Object.keys(D.resources).length,240);
const sets={};
for(const [v,k]of [['20261210',100],['20261211',56]]){
 const counts={};sets[v]=new Set();
 for(const f of D.hexes.features){
  const p=f.properties,z=p['zones_'+v],parts=p['parts_'+v];
  assert.deepEqual([...parts.map(x=>x.zone)].sort(),[...z].sort());
  for(const q of parts){assert.ok(q.geometry.coordinates.length>0);counts[q.zone]=(counts[q.zone]||0)+1;}
  if(z.includes('conflict'))sets[v].add(p.hex_id);
 }
 assert.deepEqual(counts,{influence:325,potential:174,local:240,conflict:k,restriction:15});
}
assert.equal([...sets['20261211']].filter(id=>!sets['20261210'].has(id)).length,0);
assert.equal(D.basemaps.length,3);
for(const b of D.basemaps){assert.match(b.url,/^data:image\/png;base64,/);assert.ok(b.bounds[0][0]<b.bounds[1][0]);assert.ok(b.bounds[0][1]<b.bounds[1][1]);}
assert.doesNotMatch(html,/<script[^>]+src=/);
assert.doesNotMatch(html,/<link[^>]+rel="stylesheet"/);
assert.match(html,/id="onlineBase"/);
assert.match(scripts[2],/map\.hasLayer\(onlineBase\)/);
assert.match(scripts[2],/exportDownload/);
assert.match(scripts[2],/D\.resources/);
console.log(JSON.stringify({passed:true,cells:925,places:398,resources:240,strict_conflicts:56,wide_conflicts:100,cached_rasters:3,scope:'Payload counts, sector consistency, packaged assets, and JavaScript syntax; browser behaviour checked separately'}));
