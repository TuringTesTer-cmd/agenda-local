"use strict";
const fs=require("fs"),vm=require("vm"),assert=require("assert");
const path=require("path");
const dist=path.join(__dirname,"..","dist");
const nodes={};
const node=tag=>({tag,children:[],textContent:"",hidden:false,attrs:{},listeners:{},
  append(...items){this.children.push(...items)},
  replaceChildren(...items){this.children=items},
  setAttribute(k,v){this.attrs[k]=v},getAttribute(k){return this.attrs[k]??null},removeAttribute(k){delete this.attrs[k]},addEventListener(k,f){this.listeners[k]=f},focus(){this.focused=true}});
const document={querySelector(sel){return nodes[sel]??=node(sel)},createElement:node,addEventListener(){}};
const events=[
  {id:"old",title:"Evento pasado",start:"2026-12-26",category:"Cultura",time:"12:00"},
  {id:"ongoing",title:"En curso",start:"2026-12-20",end:"2026-12-27",category:"Cultura",time:"12:00"},
  {id:"today",title:"Hoy",start:"2026-12-27",category:"Cultura",time:"12:00"},
  {id:"future",title:"Futuro",start:"2026-12-28",category:"Cultura",time:"12:00"}
];
let mapped,mapVisible;
const window={LermaMap:{update(list){mapped=list},setVisible(value){mapVisible=value}},matchMedia(){return {matches:false,addEventListener(){}}},addEventListener(){}};
class FixedDate extends Date {constructor(...args){super(...(args.length?args:["2026-12-27T17:00:00+01:00"]))}}
const ctx={document,window,navigator:{},Date:FixedDate,Intl,Map,console,
  fetch:async()=>({ok:true,json:async()=>({updated:"2026-12-27",source:{url:"https://example.com"},events})})};
const html=fs.readFileSync(path.join(dist,"index.html"),"utf8");
assert.ok(!html.includes('data-filter='),"No hay pestañas de fechas");
assert.ok(html.includes('name="robots" content="noindex'),"Se mantiene noindex");
const extras=html.match(/data-extras-enabled="(true|false)"/)[1];
assert.ok(html.includes('data-extras-enabled="false" hidden'),"Barra oculta inicialmente");
assert.ok(fs.readFileSync(path.join(dist,"style.css"),"utf8").includes(".agenda-actions[hidden]{display:none!important}"));
document.querySelector("#agenda-actions").setAttribute("data-extras-enabled",process.argv.includes("--extras")?"true":extras);
vm.runInNewContext(fs.readFileSync(path.join(dist,"app.js"),"utf8"),ctx);
const read=n=>n.textContent+" "+n.children.map(read).join(" ");
setImmediate(()=>{
  assert.equal(nodes["#count"].textContent,"3 eventos");
  assert.equal(nodes["#events-panel"].hidden,false);
  assert.equal(nodes["#map-panel"].hidden,true);
  assert.equal(mapVisible,false);
  const enabled=process.argv.includes("--extras");
  assert.equal(nodes["#agenda-actions"].hidden,!enabled);
  assert.equal(nodes["#map-tab"].disabled,!enabled);
  nodes["#map-tab"].listeners.click();
  if(enabled){
  assert.equal(nodes["#events-panel"].hidden,true);
  assert.equal(nodes["#map-panel"].hidden,false);
  assert.equal(nodes["#map-tab"].attrs["aria-selected"],"true");
  assert.equal(mapVisible,true);
  nodes["#map-tab"].listeners.keydown({key:"ArrowLeft",preventDefault(){}});
  assert.equal(nodes["#events-panel"].hidden,false);
  assert.equal(nodes["#map-panel"].hidden,true);
  assert.equal(mapVisible,false);
  assert.equal(nodes["#events-tab"].focused,true);
  }else{
    assert.equal(nodes["#events-panel"].hidden,false);
    assert.equal(nodes["#map-panel"].hidden,true);
    assert.equal(mapVisible,false);
  }
  assert.deepEqual(Array.from(mapped.map(x=>x.id)),["ongoing","today","future"]);
  assert.ok(!read(nodes["#events"]).includes("Evento pasado"));
  assert.ok(read(nodes["#events"]).includes("Futuro"));
  console.log("Agenda: fechas y navegación (extras "+(enabled?"activos":"ocultos")+"): OK");
});
