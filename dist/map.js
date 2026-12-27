"use strict";

(() => {
  const panel = document.querySelector("#map-panel");
  const canvas = document.querySelector("#event-map");
  const status = document.querySelector("#map-status");
  let map, marks, tileLayer, placesPromise, events = null, generation = 0, tilesFailed = false;
  const normalize = value => String(value || "").normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const valid = value => Array.isArray(value) && value.length === 2 &&
    value.every(Number.isFinite) && value[0] > 41.98 && value[0] < 42.07 &&
    value[1] > -3.82 && value[1] < -3.70;
  const formatDate = date => new Intl.DateTimeFormat("es-ES", {
    day: "numeric", month: "long", timeZone: "Europe/Madrid"
  }).format(new Date(date + "T12:00:00+01:00"));
  const text = (tag, content, cls) => {
    const node = document.createElement(tag);
    node.textContent = content;
    if (cls) node.className = cls;
    return node;
  };
  const lookup = (event, catalog) => {
    const key = catalog.events[event.id];
    if (key && valid(catalog.places[key]?.coordinates)) return {key, ...catalog.places[key]};
    const place = normalize(event.place).replace(/^(?:salida desde|salida de|en) /, "");
    if (place) {
      for (const [id, venue] of Object.entries(catalog.places)) {
        if (valid(venue.coordinates) && venue.aliases.includes(place)) return {key:id, ...venue};
      }
    }
    if (valid(event.coordinates)) {
      return {key:event.coordinates.map(x => x.toFixed(5)).join(","), name:event.place || "Lugar del evento", coordinates:event.coordinates};
    }
    return null;
  };
  function popup(venue) {
    const root = document.createElement("div");
    root.className = "map-popup";
    root.append(text("h3", venue.name));
    const list = document.createElement("ul");
    for (const event of venue.events) {
      const row = document.createElement("li");
      const date = event.end ? "Del " + formatDate(event.start) + " al " + formatDate(event.end) : formatDate(event.start);
      const time = event.schedule || [event.time, event.endTime].filter(Boolean).join("–");
      row.append(text("strong",event.title), text("span", date + (time ? " · " + time + " h" : " · Horario no publicado")));
      list.append(row);
    }
    root.append(list);
    return root;
  }
  function fitMarkers() {
    if (panel.hidden || !map || !marks || !marks.getLayers().length || canvas.hidden) return;
    map.fitBounds(marks.getBounds(),{padding:[26,26],maxZoom:18,animate:false});
  }
  function init() {
    if (map) return;
    if (typeof L === "undefined") throw Error("Leaflet no disponible");
    map = L.map(canvas, {scrollWheelZoom:false, zoomControl:false, maxZoom:19, zoomSnap:.25, zoomDelta:.75});
    L.control.zoom({zoomInTitle:"Acercar",zoomOutTitle:"Alejar"}).addTo(map);
    tileLayer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom:19, attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    });
    let failTimer;
    tileLayer.on("tileerror", () => {
      clearTimeout(failTimer);
      failTimer = setTimeout(() => { tilesFailed = true; setStatus(); }, 400);
    });
    tileLayer.on("load", () => {
      if (!tilesFailed) return;
      if ([...canvas.querySelectorAll(".leaflet-tile-loaded")].some(img => img.naturalWidth > 0)) { tilesFailed = false; setStatus(); }
    });
    marks = L.featureGroup().addTo(map);
    map.on("popupclose", fitMarkers);
    map.on("popupopen", () => {
      const close=canvas.querySelector(".leaflet-popup-close-button");
      if(close){close.setAttribute("aria-label","Cerrar");close.setAttribute("title","Cerrar");}
    });
    tileLayer.addTo(map);
  }
  let missing = 0;
  function setStatus() {
    status.textContent = (tilesFailed ? "No se ha podido cargar el fondo del mapa. " : "") +
      (missing ? missing + (missing === 1 ? " evento sin ubicación confirmada." : " eventos sin ubicación confirmada.") : "");
    status.hidden = !status.textContent;
  }
  function catalog() {
    if (!placesPromise) placesPromise = fetch("places.json",{cache:"no-cache"}).then(r => {
      if (!r.ok) throw Error("Lugares no disponibles");
      return r.json();
    }).catch(error => { placesPromise=null; throw error; });
    return placesPromise;
  }
  async function draw() {
    const current = ++generation;
    if (panel.hidden || events === null) return;
    try {
      const data = await catalog();
      if (current !== generation || panel.hidden) return;
      const venues = new Map();
      missing = 0;
      for (const event of events) {
        if (event.cancelled) continue;
        const venue = lookup(event,data);
        if (!venue) { missing++; continue; }
        if (!venues.has(venue.key)) venues.set(venue.key,{...venue,events:[]});
        venues.get(venue.key).events.push(event);
      }
      if (!venues.size) {
        canvas.hidden=true;
        status.hidden=false;
        status.textContent=events.length ? "No hay ubicaciones confirmadas para estos eventos." : "No hay eventos para mostrar en el mapa.";
        return;
      }
      canvas.hidden=false;
      init();
      map.invalidateSize();
      marks.clearLayers();
      for (const venue of venues.values()) {
        const count=venue.events.length;
        const marker=L.marker(venue.coordinates, {
          icon:L.divIcon({
            className:"map-marker",
            html:'<span class="map-pin">'+(count>1 ? count : "•")+'</span>',
            iconSize:[36,36],iconAnchor:[18,18],popupAnchor:[0,-18]
          }),
          title:venue.name + " · " + count + (count===1 ? " evento" : " eventos"),
          keyboard:true
        });
        marker.bindPopup(popup(venue), {maxWidth:290,minWidth:190,maxHeight:canvas.clientHeight<280?150:230});
        marker.addTo(marks);
        marker.getElement()?.setAttribute("aria-label",marker.options.title);
      }
      if (venues.size===1) map.setView([...venues.values()][0].coordinates,18);
      else fitMarkers();
      setStatus();
    } catch (error) {
      if(current !== generation) return;
      canvas.hidden=true;
      status.hidden=false;
      status.textContent="El mapa no está disponible en este momento. Puedes volver a la pestaña Eventos.";
      console.warn("Mapa de Lerma:",error);
    }
  }
  window.LermaMap = {
    update(list) { events=list; if(!panel.hidden) draw(); },
    setVisible(visible) {
      if(visible) {
        if(events === null){status.textContent="Cargando mapa…";status.hidden=false;return;}
        draw();
      } else {
        generation++;
        if(map) map.closePopup();
      }
    }
  };
})();
