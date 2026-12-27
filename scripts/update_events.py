#!/usr/bin/env python3
"""Refresh the cultural agenda from public, authorised data sources."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, html, json, os, re, sys, unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from difflib import SequenceMatcher

ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/"dist"
ZONE=ZoneInfo("Europe/Madrid")
CIT_FEED="https://calendar.google.com/calendar/ical/citlerma%40gmail.com/public/basic.ics"
CIT_SOURCE="https://www.citlerma.com/agenda-cultural/"
JCYL_API="https://analisis.datosabiertos.jcyl.es/api/explore/v2.1/catalog/datasets/eventos-de-la-agenda-cultural-categorizados-y-geolocalizados/records"
JCYL_SOURCE="https://analisis.datosabiertos.jcyl.es/explore/dataset/eventos-de-la-agenda-cultural-categorizados-y-geolocalizados/"
HEADERS={"User-Agent":"LermaCultural/1.0 (agenda local de fuentes públicas)"}
MAX_BYTES=12_000_000

def fetch(url, limit=MAX_BYTES):
    if urlparse(url).scheme!="https":
        raise ValueError("Solo se admiten direcciones HTTPS")
    with urlopen(Request(url,headers=HEADERS),timeout=30) as r:
        content=r.read(limit+1)
        if len(content)>limit: raise ValueError("Respuesta demasiado grande")
        return content,r.headers.get("Content-Type",""),r.geturl()

def norm(s):
    s=unicodedata.normalize("NFKD",str(s or "").lower())
    return re.sub(r"[^a-z0-9]+"," ","".join(c for c in s if not unicodedata.combining(c))).strip()

def clean(s): return " ".join(str(s or "").split())

class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in {"p","br","div","li"}: self.parts.append("\n")
        if tag in {"a","script","style"}: self.skip+=1
    def handle_endtag(self,tag):
        if tag in {"a","script","style"} and self.skip: self.skip-=1
        if tag in {"p","div","li"}: self.parts.append("\n")
    def handle_data(self,data):
        if not self.skip: self.parts.append(data)
def text_from_html(s):
    p=PlainHTML();p.feed(str(s or ""));p.close()
    return "\n".join(clean(x) for x in "".join(p.parts).splitlines() if clean(x))

def unescape_ics(value):
    return re.sub(r"\\([nN,;\\])",lambda m:"\n" if m.group(1).lower()=="n" else m.group(1),value)

def ics_items(raw):
    text=raw.decode("utf-8-sig").replace("\r\n","\n")
    if not text.lstrip().startswith("BEGIN:VCALENDAR"): raise ValueError("El origen no devolvió un calendario ICS")
    text=re.sub(r"\n[ \t]","",text)
    for block in re.findall(r"^BEGIN:VEVENT\n(.*?)\nEND:VEVENT$",text,re.M|re.S):
        props={}
        for line in block.splitlines():
            if ":" not in line: continue
            field,value=line.split(":",1);parts=field.split(";");key=parts[0].upper()
            props.setdefault(key,[]).append((parts[1:],unescape_ics(value)))
        if props: yield props

def prop(p,key):
    return p.get(key,[([],"")])[0]

def parse_ics_dt(params,value):
    if not value:return None,False
    try:
        if len(value)==8: return dt.datetime.combine(dt.date.fromisoformat(f"{value[:4]}-{value[4:6]}-{value[6:8]}"),dt.time(),ZONE),True
        tzid=next((x.split("=",1)[1] for x in params if x.startswith("TZID=")),None)
        timestamp=dt.datetime.strptime(value.rstrip("Z"),"%Y%m%dT%H%M%S")
        zone=dt.timezone.utc if value.endswith("Z") else ZoneInfo(tzid) if tzid else ZONE
        return timestamp.replace(tzinfo=zone).astimezone(ZONE),False
    except (ValueError,KeyError):return None,False

SPORT=re.compile(r"\b(san silvestre|mushing|canicross|carrera|cross|futbol|baloncesto|torneo|campeonato|competicion|deportivo|ciclismo|ciclista|maraton|paddle|padel|tuta|calva|atletismo)\b")
OTHER_PLACE=re.compile(r"\b(covarrubias|santo domingo de silos|quintanilla del agua|torrecilla del monte|santa ines|tordueles|villalmanzo|pineda trasmonte|hortiguela|santibanez del val|aranda de duero|burgos capital)\b")
CULTURE=[
 ("Música",r"\b(concierto|musica|musical|villancico|villancicos|rondalla|recital|coral|banda|duo|duos|festival|vermut musical|duo)\b"),
 ("Teatro",r"\b(teatro|teatral|teatralizada|teatralizado|dramaturgia|comedia|monologo|titeres)\b"),
 ("Cine",r"\b(cine|pelicula|documental|proyeccion|film|cortometraje)\b"),
 ("Espectáculo",r"\b(magia|mago|magos|espectaculo|ilusionismo|circo|humor|danza|danzas|baile)\b"),
 ("Exposición",r"\b(exposicion|muestra|exhibicion|belen|museo|arte|fotografia)\b"),
 ("Taller",r"\b(taller|talleres|curso|artesania|crea|manualidades)\b"),
 ("Cultura",r"\b(charla|conferencia|presentacion|libro|libros|lectura|cuentacuentos|literatura|poesia|patrimonio|historia|jornada cultural|ruta teatralizada)\b"),
 ("Tradiciones",r"\b(cabalgata|reyes|navidad|navidena|natividad|marzas|fiesta|fiestas|feria|procesion|semana santa|misa|san anton|san blas|campanadas|precampanadas|servicio magico postal|juegos tradicionales|juegos populares|pap[aá] noel|festividad|romeria|vendimia|mercadillo)\b")
]
def category(title,extra=""):
    t=norm(title); both=norm(title+" "+extra)
    if SPORT.search(t):return None
    if OTHER_PLACE.search(t):return None
    if re.search(r"\b(feria de maquinaria|automocion|pleno municipal|elecciones|junta general|reunion)\b",t):return None
    # Prefer the explicit type in the title.
    for pattern_name,pattern in CULTURE:
        if re.search(pattern,t):return pattern_name
    for pattern_name,pattern in CULTURE:
        if re.search(pattern,both):return pattern_name
    return None

def coordinates(lat,lon):
    """Keep only published coordinates in or immediately around Lerma."""
    try: lat,lon=float(lat),float(lon)
    except (ValueError,TypeError):return None
    if 41.98<lat<42.07 and -3.82<lon<-3.70:return [round(lat,7),round(lon,7)]
    return None

def stable(prefix,key):return prefix+"-"+hashlib.sha256(key.encode()).hexdigest()[:18]
def sentence(s):
    s=clean(s)
    if not s.isupper():return s
    s=s[:1].upper()+s[1:].lower()
    for a,b in (("san antón","San Antón"),("san blas","San Blas"),("misa de reyes","Misa de Reyes"),("las marzas","Las Marzas"),("ayuntamiento","Ayuntamiento"),("casa zabaco","Casa Zabaco"),("ee la piedad","Espacio Escénico La Piedad"),("iglesia de san juan","Iglesia de San Juan")):
        s=re.sub(a,lambda m:b,s,flags=re.I)
    return s

TIME_RX=re.compile(r"(?<!\d)([01]?\d|2[0-3])[.:]([0-5]\d)\s*(?:h(?:oras?)?\b)?",re.I)
def description_details(desc,title):
    lines=desc.splitlines(); clock=""; place=""; useful=[]
    for line in lines:
        if norm(line)==norm(title): continue
        if re.search(r"(?:\.jpe?g|\.png|\.webp|\.pdf)$",line,re.I) or line.startswith("https://"):continue
        match=TIME_RX.search(line)
        if match and not clock:
            clock=f"{int(match.group(1)):02d}:{match.group(2)}"
            rest=clean(line[match.end():].lstrip(" ,;:-"))
            if rest and len(rest)<100 and re.search(r"\b(casa|plaza|pza|calle|iglesia|ayuntamiento|museo|piedad|fronton|claustro|residencia|polideportivo|centro|colegiata|c/)\b",norm(rest)):
                place=sentence(rest)
                if line[:match.start()].strip():
                    useful.append(clean(line[:match.start()]))
                continue
        if not place and len(line)<100 and re.search(r"^(?:pza\.?|plaza|c/|calle|casa zabaco|ayuntamiento|museo|iglesia|espacio escenico|ee la piedad|claustro|centro de interpretacion)",norm(line)):
            # Use explicit location lines only.
            place=sentence(line);continue
        if clean(line):useful.append(clean(line))
    return clock,place,clean(" ".join(useful))[:450]

def cit_candidates(raw,today):
    out=[]
    for p in ics_items(raw):
        uid=prop(p,"UID")[1]; title=sentence(prop(p,"SUMMARY")[1])
        start,all_day=parse_ics_dt(*prop(p,"DTSTART"));end,end_all=parse_ics_dt(*prop(p,"DTEND"))
        if not uid or not title or not start:continue
        # The published calendar includes years of history; import future/ongoing acts only.
        last=(end.date()-dt.timedelta(days=1)) if end and end_all else (end.date() if end else start.date())
        if last<today or start.date()>today+dt.timedelta(days=366):continue
        loc=clean(prop(p,"LOCATION")[1]); desc=text_from_html(prop(p,"DESCRIPTION")[1])
        if OTHER_PLACE.search(norm(loc)): continue
        kind=category(title,desc)
        if not kind:continue
        if norm(title)=="cine":
            name=next((line for line in desc.splitlines() if re.match(r"cine\s*:",line,re.I)),None)
            if name:title=sentence(name)
        clock,place,description=description_details(desc,title)
        if not all_day:clock=start.strftime("%H:%M")
        e={"id":stable("cit",uid+"|"+start.date().isoformat()),"start":start.date().isoformat(),"time":clock,
           "title":title,"category":kind,"description":description,
           "url":CIT_SOURCE,"sourceName":"CIT Lerma · Agenda cultural","externalSource":"cit"}
        if last>start.date(): e["end"]=last.isoformat()
        if not all_day and end and end.date()==start.date():e["endTime"]=end.strftime("%H:%M")
        if loc or place:e["place"]=loc or place
        geo=prop(p,"GEO")[1].split(";")
        if len(geo)==2:
            xy=coordinates(*geo)
            if xy:e["coordinates"]=xy
        if prop(p,"STATUS")[1]=="CANCELLED":e["cancelled"]=True
        for params,value in p.get("ATTACH",[]):
            if any(x.lower().startswith("fmttype=image/") for x in params) and value.startswith("https://"):
                e["_image_url"]=value; break
        out.append(e)
    return out

DAY=re.compile(r"\d{4}-\d{2}-\d{2}")
def jcyl_candidates(rows,today):
    out=[]
    for row in rows:
        if norm(row.get("nombre_localidad"))!="lerma" or norm(row.get("nombre_provincia"))!="burgos":continue
        d=str(row.get("fecha_inicio") or "")[:10]
        if not DAY.fullmatch(d) or not row.get("titulo"):continue
        end=str(row.get("fecha_fin") or "")[:10]
        if max(d,end)<today.isoformat():continue
        title=sentence(row["titulo"]); desc=text_from_html(row.get("descripcion"))
        kind=category(title,str(row.get("categoria") or "")+" "+str(row.get("tematica") or ""))
        if not kind:
            if SPORT.search(norm(title)):continue
            cat=clean(row.get("categoria"))
            kind={"Conciertos":"Música","Cine":"Cine","Espectáculos":"Espectáculo","Exposiciones":"Exposición","Ferias y Fiestas":"Tradiciones","Libros y Lectura":"Cultura","Conferencias y Cursos":"Cultura"}.get(cat)
            if not kind:continue
        e={"id":stable("jcyl",str(row.get("id_evento"))+"|"+d+"|"+str(row.get("hora_inicio") or "")),"start":d,"time":clean(row.get("hora_inicio")),"title":title,"category":kind,
           "description":clean(desc)[:450],"url":row.get("enlace_contenido") or JCYL_SOURCE,"sourceName":"Junta de Castilla y León · CC BY 4.0","externalSource":"jcyl"}
        if DAY.fullmatch(end) and end>d:e["end"]=end
        if row.get("hora_fin"):e["endTime"]=clean(row["hora_fin"])
        if row.get("lugar_celebracion"):e["place"]=clean(row["lugar_celebracion"])
        position=row.get("posicion") or {}
        xy=coordinates(row.get("latitud"),row.get("longitud")) or coordinates(position.get("lat"),position.get("lon"))
        if xy:e["coordinates"]=xy
        if row.get("precio"):e["price"]=clean(row["precio"])
        if row.get("imagen_evento_ampliada") or row.get("imagen_evento"):
            e["_image_url"]=html.unescape(row.get("imagen_evento_ampliada") or row.get("imagen_evento"))
        out.append(e)
    return out

def load_jcyl():
    records=[];offset=0
    while True:
        params=urlencode({"limit":100,"offset":offset,"where":'nombre_localidad="Lerma" AND nombre_provincia="Burgos"'})
        raw,_,_=fetch(JCYL_API+"?"+params); obj=json.loads(raw)
        if not isinstance(obj.get("results"),list) or not isinstance(obj.get("total_count"),int):raise ValueError("Esquema de respuesta JCyL inesperado")
        page=obj["results"];records.extend(page)
        if len(records)>=obj["total_count"]:return records
        if not page or offset>=2000:raise ValueError("Paginación JCyL incompleta")
        offset+=len(page)

def image_bytes(url):
    p=urlparse(url)
    if p.scheme!="https":return None
    if p.netloc=="drive.google.com":
        ident=parse_qs(p.query).get("id",[""])[0]
        if not ident:
            m=re.search(r"/file/d/([\w-]+)",p.path);ident=m.group(1) if m else ""
        if ident and re.fullmatch(r"[\w-]{10,100}",ident):url="https://drive.google.com/uc?"+urlencode({"export":"download","id":ident})
    elif not ((p.hostname or "").endswith(".jcyl.es") or p.hostname in {"www.citlerma.com","citlerma.com","culturaburgos.es","media.lospueblosmasbonitosdeespana.org"}):
        return None
    blob,_,resolved=fetch(url,5_000_000)
    if blob.startswith(b"\xff\xd8\xff"):ext="jpg"
    elif blob.startswith(b"\x89PNG\r\n\x1a\n"):ext="png"
    elif blob.startswith(b"RIFF") and blob[8:12]==b"WEBP":ext="webp"
    elif blob[:6] in (b"GIF87a",b"GIF89a"):ext="gif"
    else:return None
    return blob,ext

STOP={"de","del","la","el","los","las","con","en","un","una","por","y","a","navidad","taller","infantil","lerma"}
def similar(a,b):
    if a["start"]!=b["start"]:return False
    if a.get("id")==b.get("id"):return True
    s,t=norm(a["title"]),norm(b["title"])
    if s==t:return True
    aa=set(s.split())-STOP;bb=set(t.split())-STOP
    if aa and bb and (aa<=bb or bb<=aa) and len(aa&bb)>=1 and not (aa|bb <= {"magia","cine","concierto","fiesta","teatro","taller"}):return True
    if SequenceMatcher(None,s,t).ratio()>=.78:return True
    # Equivalent descriptions of the same traditional event.
    if s.startswith("juegos ") and t.startswith("juegos ") and a.get("time")==b.get("time"):return True
    return False

def merge(data,candidates,download_images=True):
    events=data["events"]; additions=changes=0
    for candidate in candidates:
        e=dict(candidate);img_url=e.pop("_image_url",None)
        same=next((old for old in events if old.get("id")==e["id"]),None)
        if same is None:same=next((old for old in events if similar(old,e)),None)
        if same is not None:
            # Keep curated information; for automatically imported events accept source changes.
            if same.get("id")==e["id"] and same.get("externalSource"):
                old=dict(same)
                for k,v in e.items():
                    if v not in (None,""):same[k]=v
                if img_url and not same.get("image") and download_images:
                    enrich_image(same,img_url)
                if same!=old:changes+=1
            else:
                old=dict(same)
                if not same.get("image") and download_images:
                    if e.get("image"):
                        same["image"]=e["image"];same["imageSourceUrl"]=e["url"]
                    elif img_url:enrich_image(same,img_url)
                for k in ("place","description","price","coordinates"):
                    if not same.get(k) and e.get(k):same[k]=e[k]
                if e.get("cancelled"):same["cancelled"]=True
                if same!=old:changes+=1
            continue
        if e.get("cancelled"):continue
        if img_url and download_images:enrich_image(e,img_url)
        events.append(e);additions+=1
        print(" +",e["start"],e.get("time",""),e["title"])
    events.sort(key=lambda x:(x["start"],x.get("time") or "99:99",x["title"]))
    return additions,changes

def enrich_image(e,url):
    try:
        result=image_bytes(url)
        if not result:return
        blob,extension=result; file=e["id"]+"."+extension
        path=DIST/"img"/file;path.parent.mkdir(exist_ok=True)
        path.write_bytes(blob);e["image"]=file;e["imageSourceUrl"]=e.get("url")
    except Exception as exc:print(" ! Imagen no disponible:",e["title"],str(exc)[:160],file=sys.stderr)

def prune_expired(data,today):
    """Conservar solo eventos vigentes o futuros, según la fecha de Madrid."""
    old=data["events"]
    data["events"]=[e for e in old if dt.date.fromisoformat(e.get("end") or e["start"])>=today]
    return len(old)-len(data["events"])

def validate(data):
    ids=set()
    for e in data["events"]:
        if not e.get("id") or e["id"] in ids:raise ValueError("ID vacío o repetido")
        ids.add(e["id"])
        dt.date.fromisoformat(e["start"])
        if e.get("end"):dt.date.fromisoformat(e["end"])
        if not e.get("title") or not e.get("category") or "time" not in e:raise ValueError("Ficha incompleta")
        if e.get("coordinates") is not None:
            xy=e["coordinates"]
            if not isinstance(xy,list) or len(xy)!=2 or not coordinates(*xy):raise ValueError("Coordenadas fuera de Lerma")
        if e.get("image") and not (DIST/"img"/e["image"]).is_file():raise ValueError("Imagen no encontrada: "+e["image"])
        u=e.get("url") or data["source"]["url"]
        if urlparse(u).scheme!="https":raise ValueError("Fuente no HTTPS")

def run():
    ap=argparse.ArgumentParser();ap.add_argument("--dry-run",action="store_true");ap.add_argument("--no-images",action="store_true");ap.add_argument("--cit-file",type=Path);ap.add_argument("--jcyl-file",type=Path);ap.add_argument("--date",type=dt.date.fromisoformat)
    args=ap.parse_args();today=args.date or dt.datetime.now(ZONE).date()
    file=DIST/"events.json";data=json.loads(file.read_text())
    from importlib import import_module
    extra=import_module("scripts.extra_sources" if __package__ else "extra_sources")
    current=sys.modules[__name__]
    candidates=[];success=0
    sources=(
      ("CIT Lerma",lambda:cit_candidates(args.cit_file.read_bytes() if args.cit_file else fetch(CIT_FEED)[0],today)),
      ("Junta de Castilla y León",lambda:jcyl_candidates(json.loads(args.jcyl_file.read_text())["results"] if args.jcyl_file else load_jcyl(),today))
      ,
      ("Cultura Burgos",lambda:extra.province(current,today)),
      ("CIT Noticias",lambda:extra.cit_news(current,today)),
      ("Pueblos Bonitos",lambda:extra.christmas(current,today)),
      ("Ayuntamiento",lambda:extra.municipal(current,today,render=not(args.no_images or args.dry_run),existing=data["events"]))
    )
    for name,get in sources:
        try:
            items=get();candidates.extend(items);success+=1;print(f"{name}: {len(items)} actos culturales elegibles.")
        except Exception as exc:print(f"{name}: ERROR {exc}",file=sys.stderr)
    if not success:raise SystemExit("Ninguna fuente respondió; se conserva la agenda previa.")
    added,changed=merge(data,candidates,download_images=not(args.no_images or args.dry_run))
    removed=prune_expired(data,today)
    validate(data)
    if added or changed or removed:
        data["updated"]=today.isoformat()
    checked_changed=success==len(sources) and data.get("checked")!=today.isoformat()
    if checked_changed:data["checked"]=today.isoformat()
    if added or changed or removed or checked_changed:
        if not args.dry_run:
            tmp=file.with_suffix(".tmp");tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8");os.replace(tmp,file)
    print(f"Resultado: {added} nuevos, {changed} modificados, {removed} finalizados retirados, {len(data['events'])} vigentes. "+("Simulación" if args.dry_run else "Fin"))
if __name__=="__main__":run()
