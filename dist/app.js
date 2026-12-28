"use strict";
const $=s=>document.querySelector(s);
const formatDate=(s,options)=>new Intl.DateTimeFormat("es-ES",{timeZone:"Europe/Madrid",...options}).format(new Date(s+"T12:00:00+01:00"));
const getToday=()=>{const parts=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Madrid",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());return ["year","month","day"].map(type=>parts.find(p=>p.type===type).value).join("-")};
const capitalize=s=>s.charAt(0).toUpperCase()+s.slice(1);
let today=getToday();
$("#today").textContent=capitalize(formatDate(today,{weekday:"long",day:"numeric",month:"long",year:"numeric"}));
let data;
const agendaTabs=[$("#events-tab"),$("#map-tab")];
const agendaActions=$("#agenda-actions");
const extrasEnabled=agendaActions.getAttribute("data-extras-enabled")==="true";
agendaActions.hidden=!extrasEnabled;
agendaTabs[1].disabled=!extrasEnabled;
if(!extrasEnabled){
  $("#events-panel").removeAttribute("role");
  $("#events-panel").setAttribute("aria-labelledby","list-title");
}
function selectAgendaTab(index,focus=false){
  if(!extrasEnabled)index=0;
  const showMap=index===1;
  $("#events-panel").hidden=showMap;
  $("#map-panel").hidden=!showMap;
  agendaTabs.forEach((tab,i)=>{
    const selected=i===index;
    tab.setAttribute("aria-selected",String(selected));
    tab.tabIndex=selected?0:-1;
  });
  window.LermaMap?.setVisible(showMap);
  if(focus&&extrasEnabled)agendaTabs[index].focus();
}
agendaTabs.forEach((tab,i)=>{
  tab.addEventListener("click",()=>selectAgendaTab(i));
  tab.addEventListener("keydown",event=>{
    let next;
    if(event.key==="ArrowLeft"||event.key==="ArrowRight")next=1-i;
    else if(event.key==="Home")next=0;
    else if(event.key==="End")next=1;
    else return;
    event.preventDefault();
    selectAgendaTab(next,true);
  });
});
selectAgendaTab(0);
const categorySymbols={"Música":"♫","Música y danza":"♫","Música y tradiciones":"♫","Teatro":"★","Espectáculo":"✦","Exposición":"◇","Taller":"✎","Tradiciones":"✶"};
function el(name,cls,text){const element=document.createElement(name);if(cls)element.className=cls;if(text!==undefined)element.textContent=text;return element}
function showImage(event){$("#image-title").textContent=event.title;$("#dialog-image").src="img/"+event.image;$("#dialog-image").alt="Imagen publicada: "+event.title;$("#image-dialog").showModal()}
$("#close-dialog").onclick=()=>$("#image-dialog").close();
$("#image-dialog").addEventListener("click",e=>{if(e.target===$("#image-dialog"))$("#image-dialog").close()});
function info(text,symbol){const row=el("div");const icon=el("span","info-icon",symbol);icon.setAttribute("aria-hidden","true");row.append(icon,el("span","",text));return row}
function card(e){
  const node=el("article","event");const media=e.image?el("button","media"):el("div","media-fallback");
  if(e.image){media.type="button";media.setAttribute("aria-label","Ampliar imagen de "+e.title);const img=el("img");img.src="img/"+e.image;img.alt="Imagen publicada de "+e.title;img.loading="lazy";media.append(img,el("span","media-badge","Ampliar imagen"));media.onclick=()=>showImage(e)}
  else{const wrap=el("div");wrap.append(el("span","fallback-symbol",categorySymbols[e.category]||"◇"),el("span","fallback-category",e.category));media.append(wrap);media.setAttribute("aria-hidden","true")}
  const body=el("div","event-body");const meta=el("div","meta");
  if(e.cancelled)meta.append(el("span","cancelled","Cancelado"));
  else if(e.end&&e.start<=today&&e.end>=today)meta.append(el("span","status","En curso"));
  else if(e.start===today)meta.append(el("span","status","Hoy"));
  meta.append(el("span","category",e.category));if(e.price)meta.append(el("span","price",e.price));body.append(meta,el("h3","",e.title));
  const information=el("div","event-information");
  if(e.end){information.append(info("Del "+formatDate(e.start,{day:"numeric",month:"long"})+" al "+formatDate(e.end,{day:"numeric",month:"long"}),"▦"))}
  let clock=e.schedule||[e.time,e.endTime].filter(Boolean).join("–");
  if(clock)information.append(info((e.end?"Horario: ":"")+clock+" h","◷"));else information.append(info("Horario no publicado","◷"));
  if(e.place)information.append(info(e.place,"⌖"));
  body.append(information);if(e.description)body.append(el("p","event-description",e.description));
  if(e.note)body.append(el("p","event-note",e.note));
  const link=el("a","source-link",e.sourceName?"Fuente: "+e.sourceName:"Fuente del evento");link.href=e.url||data.source.url;link.target="_blank";link.rel="noopener noreferrer";link.setAttribute("aria-label","Consultar publicación original de "+e.title);body.append(link);
  node.append(media,body);return node
}
function render(){
  const events=data.events.filter(e=>(e.end||e.start)>=today).sort((a,b)=>a.start.localeCompare(b.start)||(a.time||"99:99").localeCompare(b.time||"99:99"));
  window.LermaMap?.update(events);
  $("#count").textContent=events.length+" "+(events.length===1?"evento":"eventos");
  const target=$("#events");target.replaceChildren();
  if(!events.length){const empty=el("div","empty");empty.append(el("h3","","No hay próximos eventos"),el("p","","Consulta la agenda más adelante."));target.append(empty);return}
  const groups=new Map();
  for(const event of events){const key=event.end&&event.start<=today&&event.end>=today?"ongoing":event.start;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(event)}
  for(const [key,items] of groups){const group=el("section","day-group");let text=key==="ongoing"?"En curso · puedes visitarlo hoy":capitalize(formatDate(key,{weekday:"long",day:"numeric",month:"long"}));if(key===today)text="Hoy · "+text;const header=el("h3","day-header");header.append(el("span","",text));const cards=el("div","day-cards");for(const item of items)cards.append(card(item));group.append(header,cards);target.append(group)}
}
function refresh(){today=getToday();$("#today").textContent=capitalize(formatDate(today,{weekday:"long",day:"numeric",month:"long",year:"numeric"}));return fetch("events.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).then(value=>{data=value;$("#updated").textContent=formatDate(data.checked||data.updated,{day:"numeric",month:"long",year:"numeric"});render()}).catch(()=>{if(!data)$("#events").textContent="No se ha podido cargar la agenda. Comprueba tu conexión e inténtalo de nuevo.";else render()})}
refresh();
document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible")refresh()});
if("serviceWorker" in navigator){window.addEventListener("load",()=>navigator.serviceWorker.register("sw.js").catch(()=>{}))}

// PWA installation: available on Android while browsing outside the installed app.
(() => {
  const button = $("#install-app"), dialog = $("#install-dialog");
  const displayMode = window.matchMedia("(display-mode: standalone)");
  const android = navigator.userAgentData?.platform === "Android" || /Android/i.test(navigator.userAgent);
  let pendingPrompt = null, installed = false;
  const sync = () => { button.hidden = !android || displayMode.matches || navigator.standalone === true || installed; };
  window.addEventListener("beforeinstallprompt", event => {
    if (!android) return;
    event.preventDefault();
    pendingPrompt = event;
    sync();
  });
  window.addEventListener("appinstalled", () => { pendingPrompt = null; installed = true; sync(); if (dialog.open) dialog.close(); });
  displayMode.addEventListener?.("change", sync);
  button.addEventListener("click", async () => {
    if (pendingPrompt) {
      const prompt = pendingPrompt;
      pendingPrompt = null;
      try {
        await prompt.prompt();
        const choice = await prompt.userChoice;
        if (choice?.outcome === "accepted") installed = true;
        sync();
      } catch {
        if (!dialog.open) dialog.showModal();
      }
    } else {
      dialog.showModal();
    }
  });
  $("#close-install").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", e => { if (e.target === dialog) dialog.close(); });
  sync();
})();
