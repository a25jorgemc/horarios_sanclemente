// Render the production views against real API fixtures, independently of a browser.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {ctx} from '../static/ui.js'
import {catalogPage,moduleList,pageNumbers,resetList,catalogMode,setCatalogMode} from '../static/catalog.js'
import {plansPage,studentPage} from '../static/planner.js'
const [admin,student]=process.argv.slice(2).map(p=>JSON.parse(readFileSync(p,'utf8')))
for(const width of [390,768,1024,1440,1920]){
  const mobile=width<992
  globalThis.matchMedia=()=>({matches:mobile})
  ctx.state=admin
  for(const key of ['students','teachers','cycles','modules','plans']){
    ctx.page=key
    const html=key==='plans'?plansPage():catalogPage()
    assert(!html.includes('undefined'))
    assert(html.includes('<h1>'))
    if(key==='students')assert.equal(html.includes('<table class="table">'),!mobile)
    if(key==='plans')assert.equal(html.includes('<strong class="day">Lunes</strong>'),!mobile)
  }
  ctx.state=student
  for(const key of ['mine','week']){
    ctx.page=key
    const html=studentPage()
    assert(!html.includes('undefined'))
    assert(html.includes('Lucía Fernández'))
    if(key==='week')assert(html.includes('href="/api/pdf"')&&html.includes('Recreo'))
    if(key==='mine')assert.equal((html.match(/>Ver mi horario<\/button>/g)||[]).length,1)
  }
}
console.log('35 composiciones de vistas verificadas con datos HTTP reales.')

ctx.state=admin
const home=year=>admin.data.cohorts.find(g=>g.cycle===1&&g.year===year).id
const first=moduleList(home(1)),second=moduleList(home(2))
assert(first.includes('MP0485') && !first.includes('MP0612'))
assert(second.includes('MP0612') && !second.includes('MP0485'))
assert(!first.includes('name="repeating"') && second.includes('name="repeating"'))
const repeat=moduleList(home(2),[],true)
assert(repeat.includes('MP0485') && !repeat.includes('MP0488'))
assert(!repeat.includes('<select') && !repeat.includes('<details'))
const edit=moduleList(home(2),[{module:1,cohort:home(2)}],true)
assert(/name="enroll-1"[^>]+checked/.test(edit))

assert.deepEqual(pageNumbers(5,1),[1,null,5])
assert.deepEqual(pageNumbers(12,6),[1,null,6,null,12])
assert.deepEqual(pageNumbers(12,12),[1,null,12])
assert.deepEqual(pageNumbers(2,1),[1,2])
assert.deepEqual(pageNumbers(1,1),[1])

// v21 catalogue structure and responsive timing controls.
ctx.state=admin;globalThis.matchMedia=()=>({matches:false});
for(const [kind,facets] of Object.entries({students:['category','modality','cycle','module'],teachers:['modality','cycle','module'],cycles:['category','modality'],modules:['cycle','year']})){
 ctx.page=kind;const html=catalogPage();assert(html.indexOf('class="catalog-filter"')<html.indexOf('id="query"'));
 assert.equal((html.match(/class="facet-category"/g)||[]).length,facets.length);
 for(const f of facets)assert(html.includes('data-facet-menu="'+f+'"'));
 assert(!html.includes('class="filter-options"'));
 if(['students','teachers'].includes(kind))assert(!html.includes('class="metrics"'));
 if(kind==='teachers'){assert(html.includes('data-col="dni"')&&html.includes('data-col="second_surname"'));assert(!html.includes('data-col="email"'));assert(html.indexOf('class="student-create-row')<html.indexOf('<section class="panel">'));}
}
ctx.page='plans';const plan=plansPage();assert(plan.includes('Recreos (')&&plan.includes('data-action="settings"')&&plan.includes('/static/rooms.svg'));

// v22: independent remembered display mode, including after resetting the list on navigation.
const storage=new Map();globalThis.localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)};
for(const k of ['students','teachers','cycles','modules'])assert.equal(catalogMode(k),'table');
globalThis.matchMedia=()=>({matches:true});
for(const k of ['students','teachers','cycles','modules'])assert.equal(catalogMode(k),'cards');
globalThis.matchMedia=()=>({matches:false});
ctx.page='modules';setCatalogMode('modules','cards');assert(catalogPage().includes('class="cards"'));
ctx.page='students';resetList();assert(catalogPage().includes('<table class="table">'));assert(catalogPage().indexOf('data-col="dni"')<catalogPage().indexOf('data-col="name"'));
ctx.page='modules';resetList();assert(catalogPage().includes('class="cards"'));assert.equal(storage.get('horarios.catalog.view.'+admin.user.id+'.modules'),'cards');
setCatalogMode('modules','table');assert(catalogPage().includes('<table class="table">'));
ctx.page='plans';assert(!plansPage().includes('name="pm"'));

// v27: the CTA follows the saved selection, including an empty enrolment.
ctx.page='mine';ctx.state=student;
const selectedModules=student.data.modules;
for(const modules of [[],selectedModules.map(m=>({...m,selected:false})),selectedModules.map((m,i)=>({...m,selected:i===0}))]){
 ctx.state={...student,data:{...student.data,modules}};
 const html=studentPage();const cta=html.match(/<button[^>]*data-action="week"[^>]*>/)[0];
 assert.equal(/\bdisabled\b/.test(cta),!modules.some(m=>m.selected));
 assert(html.includes('student-selection-actions')&&html.includes('student-reset-colors'));
}
