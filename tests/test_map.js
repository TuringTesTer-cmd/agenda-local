"use strict";
const fs=require("fs"),vm=require("vm"),assert=require("assert");
const path=require("path");
const dist=path.join(__dirname,"..","dist");
const catalog=JSON.parse(fs.readFileSync(path.join(dist,"places.json")));

let markers=[],nodes={},fetches=0,mapCreations=0;
const node=tag=>({tag,children:[],textContent:"",hidden:false,open:true,
  append(...x){this.children.push(...x)},addEventListener(){},setAttribute(){},querySelectorAll(){return[]}});
const map={invalidateSize(){},setView(){},fitBounds(){},on(){},closePopup(){}};
const feature={addTo(){return this},clearLayers(){markers=[]},getBounds(){return[]},getLayers(){return markers}};
const L={map:()=>{mapCreations++;return map},control:{zoom:()=>({addTo(){}})},tileLayer:()=>({on(){},addTo(){}}),
  featureGroup:()=>feature,divIcon:x=>x,marker:(position,options)=>({position,options,
    bindPopup(p){this.popup=p;return this;},addTo(){markers.push(this);return this;},getElement(){return node("div")}})};
const document={createElement:node,querySelector(sel){return nodes[sel]??=node(sel)}};
const window={};
const ctx={L,document,window,fetch:async()=>{fetches++;return {ok:true,json:async()=>catalog}},Intl,Date,Map,console,setTimeout,clearTimeout};
vm.runInNewContext(fs.readFileSync(path.join(dist,"map.js"),"utf8"),ctx);
const read=n=>n.textContent+" "+n.children.map(read).join(" ");
const tick=()=>new Promise(r=>setTimeout(r,10));
(async()=>{
  const examples=[
    ["belen","Belén monumental","Ayuntamiento"],
    ["magia-cerca","Magia a quemarropa","Ayuntamiento"],
    ["magia-leo","Magia con Leo","Plaza del Mercado Viejo"],
    ["escuela-28","Escuela de magos","Casa Zabaco"],
    ["aroma","Crea tu aroma","Casa Zabaco"],
    ["precampanadas","Precampanadas","Calle Audiencia"],
    ["juegos","Juegos populares","Plaza de Santa Clara"],
    ["carteros","Servicio mágico postal","Plaza del Mercado Viejo"],
    ["reyes","Cabalgata","Plaza de Santa Clara"],
  ].map(([id,title,place])=>({id,title,place,start:"2027-01-03",time:"12:00"}));
  nodes["#map-panel"].hidden=true;
  window.LermaMap.update(examples);await tick();
  assert.equal(fetches,0,"Mapa y catálogo diferidos hasta abrir su pestaña");
  assert.equal(mapCreations,0);
  nodes["#map-panel"].hidden=false;
  window.LermaMap.setVisible(true);await tick();
  assert.equal(mapCreations,1);
  assert.equal(markers.length,5,"Agrupar fichas por lugar");
  assert.ok(markers.some(m=>read(m.popup).includes("Escuela de magos")&&read(m.popup).includes("Crea tu aroma")));
  assert.ok(markers.every(m=>!read(m.popup).includes("Cómo llegar")));
  window.LermaMap.update([{id:"new",start:"2027-01-03",time:"",title:"Concierto futuro",place:"Casa Zabaco"}]);await tick();
  assert.equal(markers.length,1);assert.ok(read(markers[0].popup).includes("Horario no publicado"));
  window.LermaMap.update([{id:"geo",start:"2027-01-03",title:"Concierto",coordinates:[42.02672,-3.75684]}]);await tick();
  assert.equal(markers.length,1);
  window.LermaMap.update([{id:"unknown",start:"2027-01-03",title:"Evento futuro"}]);await tick();
  assert.ok(nodes["#event-map"].hidden);
  nodes["#map-panel"].hidden=true;window.LermaMap.setVisible(false);
  window.LermaMap.update(examples);await tick();
  assert.equal(markers.length,1,"El mapa oculto no se repinta");
  console.log("Mapa: lugares agrupados, filtros, fechas, coordenadas y ausencia de rutas: OK");
})().catch(err=>{console.error(err);process.exit(1)});
