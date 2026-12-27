"use strict";
const fs=require("fs"),vm=require("vm"),assert=require("assert");
const path=require("path");
const dist=path.join(__dirname,"..","dist");
const catalog=JSON.parse(fs.readFileSync(path.join(dist,"places.json")));
const data=JSON.parse(fs.readFileSync(path.join(dist,"events.json")));
let markers=[],nodes={};
const node=tag=>({tag,children:[],textContent:"",hidden:false,open:true,
  append(...x){this.children.push(...x)},addEventListener(){},setAttribute(){},querySelectorAll(){return[]}});
const map={invalidateSize(){},setView(){},fitBounds(){},on(){}};
const feature={addTo(){return this},clearLayers(){markers=[]},getBounds(){return[]},getLayers(){return markers}};
const L={map:()=>map,control:{zoom:()=>({addTo(){}})},tileLayer:()=>({on(){},addTo(){}}),
  featureGroup:()=>feature,divIcon:x=>x,marker:(position,options)=>({position,options,
    bindPopup(p){this.popup=p;return this;},addTo(){markers.push(this);return this;},getElement(){return node("div")}})};
const document={createElement:node,querySelector(sel){return nodes[sel]??=node(sel)}};
const window={};
const ctx={L,document,window,fetch:async()=>({ok:true,json:async()=>catalog}),Intl,Date,Map,console,setTimeout,clearTimeout};
vm.runInNewContext(fs.readFileSync(path.join(dist,"map.js"),"utf8"),ctx);
const read=n=>n.textContent+" "+n.children.map(read).join(" ");
const tick=()=>new Promise(r=>setTimeout(r,10));
(async()=>{
  const examples=data.events.filter(e=>["belen","magia-cerca","magia-leo","escuela-28","aroma","precampanadas","juegos","carteros","reyes"].includes(e.id));
  window.LermaMap.update(examples);await tick();
  assert.equal(markers.length,5,"Agrupar fichas por lugar");
  assert.ok(markers.some(m=>read(m.popup).includes("Escuela de magos")&&read(m.popup).includes("Crea tu aroma")));
  assert.ok(markers.every(m=>!read(m.popup).includes("Cómo llegar")));
  window.LermaMap.update([{id:"new",start:"2027-01-03",time:"",title:"Concierto futuro",place:"Casa Zabaco"}]);await tick();
  assert.equal(markers.length,1);assert.ok(read(markers[0].popup).includes("Horario no publicado"));
  window.LermaMap.update([{id:"geo",start:"2027-01-03",title:"Concierto",coordinates:[42.02672,-3.75684]}]);await tick();
  assert.equal(markers.length,1);
  window.LermaMap.update([{id:"unknown",start:"2027-01-03",title:"Evento futuro"}]);await tick();
  assert.ok(nodes["#event-map"].hidden);
  console.log("Mapa: lugares agrupados, filtros, fechas, coordenadas y ausencia de rutas: OK");
})().catch(err=>{console.error(err);process.exit(1)});
