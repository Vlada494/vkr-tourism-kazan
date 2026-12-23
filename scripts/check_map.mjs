// Функциональная проверка JavaScript с минимальной моделью DOM/Canvas.
// Не заменяет визуальную проверку в браузере или на реальном планшете.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const html=fs.readFileSync(path.join(root,'docs/map.html'),'utf8');
const match=html.match(/<script>([\s\S]*)<\/script>/);
assert.ok(match,'Embedded script exists');
const context2d=new Proxy({}, {get:(target,key)=>target[key]??(()=>{}),set:(target,key,val)=>{target[key]=val;return true;}});
const elements=new Map();let exported=false;
function element(tag='div'){
  return {tag,style:{},children:[],value:'20261211',clientWidth:1200,clientHeight:800,_text:'',
    set textContent(value){this._text=value;this.children=[];},get textContent(){return this._text;},
    append(...children){this.children.push(...children);},getContext(){return context2d;},
    setPointerCapture(){},getBoundingClientRect(){return {left:0,top:0};},
    toDataURL(){return 'data:image/png;base64,test';},click(){exported=true;}};
}
const document={getElementById(id){if(!elements.has(id))elements.set(id,element());return elements.get(id);},createElement:element,createTextNode(text){return {textContent:text};}};
const window={};const sandbox={document,window,devicePixelRatio:1,console};
vm.runInNewContext(match[1],sandbox,{timeout:30000,filename:'map.html'});
const api=window.NIR3_TEST;
assert.equal(api.D.hexes.features.length,925);
assert.equal(Object.keys(api.D.objects).length,398);
assert.equal(Object.keys(api.D.resources).length,240);
for(const [version,count] of [['20261210',100],['20261211',56]]){
  document.getElementById('ver').value=version;
  document.getElementById('ver').onchange();
  assert.equal(api.D.hexes.features.filter(f=>f.properties['zones_'+version].includes('conflict')).length,count);
}
document.getElementById('q').value='Чёрное озеро';api.find();
const results=document.getElementById('matches').children;
if(results.length)results[0].onclick();
assert.ok(document.getElementById('card').children.length>0,'Search opens a card');
document.getElementById('q').value='KZN250_C1699_R24753';api.find();
assert.match(document.getElementById('cardTitle').textContent,/KZN250_C1699_R24753/);
document.getElementById('q').value='неизвестное-место-xyz';api.find();
assert.match(document.getElementById('card').textContent,/Не найдено/);
const before=[...api.viewport];document.getElementById('plus').onclick();
assert.ok(api.viewport[2]-api.viewport[0]<before[2]-before[0]);
document.getElementById('home').onclick();
const legend=document.getElementById('legend').children;
assert.equal(legend.length,5);
legend[0].children[0].checked=false;legend[0].children[0].onchange();
document.getElementById('save').onclick();assert.ok(exported,'Export action completes');
console.log(JSON.stringify({passed:true,cells:925,places:398,resources:240,checks:['initialization','versions100and56','place_search','id_search','missing_search','zoom','home','layer_toggle','export_action'],scope:'JavaScript runtime with DOM/Canvas stubs; no browser/pixel validation'}));
