"""Public cultural sources; no authentication. Reject ambiguous dates and locations."""
import datetime as dt
import html
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlparse
from html.parser import HTMLParser

PROVINCE = "https://culturaburgos.es"
CIT_NEWS = "https://www.citlerma.com/wp-json/wp/v2/noticia"
TOWN = "https://lerma.burgos.es"
CHRISTMAS = "https://lospueblosmasbonitosdeespana.org/planifica/navidad/pueblo/lerma"
MONTHS = dict(zip("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), range(1,13)))
WEEKDAYS = "lunes martes miercoles jueves viernes sabado domingo".split()

def candidate(u, source, key, title, start, time, kind, url, **fields):
    names = {"prov":"Cultura Burgos · Diputación","citnews":"CIT Lerma · Noticias","navidad":"Los Pueblos Más Bonitos de España","municipal":"Ayuntamiento de Lerma · Programa oficial"}
    return dict(id=u.stable(source,str(key)), externalSource=source, sourceName=names[source], title=u.sentence(title), start=start.isoformat(), time=time, category=kind, url=url, **fields)

def province(u,today):
    out=[]
    for page in range(1,11):
        params=urlencode(dict(venue=6825,start_date=today.isoformat(),end_date=(today+dt.timedelta(days=366)).isoformat(),per_page=50,page=page))
        obj=json.loads(u.fetch(PROVINCE+"/wp-json/tribe/events/v1/events?"+params)[0])
        if not isinstance(obj.get("events"),list): raise ValueError("Formato provincial inesperado")
        for r in obj["events"]:
            venue=r.get("venue") or {}
            if not isinstance(venue,dict) or u.norm(venue.get("venue"))!="lerma" or venue.get("id")!=6825: continue
            title=html.unescape(r.get("title") or "").strip()
            if not title:continue
            cats=" ".join(x.get("name","") for x in r.get("categories",[]))
            desc=u.text_from_html(r.get("description"))
            kind=u.category(title,cats)
            if not kind:continue
            start=dt.datetime.fromisoformat(r["start_date"]); end=dt.datetime.fromisoformat(r["end_date"])
            if end.date()<today:continue
            e=candidate(u,"prov",r["id"],title,start.date(),"" if r.get("all_day") else start.strftime("%H:%M"),kind,r["url"],description=u.clean(desc)[:450],place="Lerma")
            if end.date()>start.date():e["end"]=end.date().isoformat()
            elif not r.get("all_day"):e["endTime"]=end.strftime("%H:%M")
            if r.get("cost"):e["price"]=u.clean(r["cost"])
            if isinstance(r.get("image"),dict):e["_image_url"]=r["image"].get("url")
            out.append(e)
        if page>=obj.get("total_pages",1):return out
    raise ValueError("Paginación provincial incompleta")

def explicit_dates(u,text):
    # A publication timestamp is NOT a date of an event. Only fully stated dates.
    matches=re.findall(r"\b(\d{1,2})\s+de\s+("+"|".join(MONTHS)+r")\s+(?:de\s+)?(20\d{2})\b",u.norm(text))
    dates=set()
    for day,month,year in matches:
        try:dates.add(dt.date(int(year),MONTHS[month],int(day)))
        except ValueError:pass
    return dates

def cit_news(u,today):
    rows=json.loads(u.fetch(CIT_NEWS+"?"+urlencode({"per_page":50,"_embed":"wp:featuredmedia"}))[0])
    if not isinstance(rows,list):raise ValueError("Formato de noticias inesperado")
    out=[]
    for r in rows:
        title=html.unescape(r.get("title",{}).get("rendered",""))
        desc=u.text_from_html(r.get("content",{}).get("rendered"))
        if re.search(r"\b(programa|feliz navidad|horario|visitas guiadas)\b",u.norm(title)):continue
        dates=explicit_dates(u,title+" "+desc)
        if len(dates)!=1:continue
        day=next(iter(dates))
        if not today<=day<=today+dt.timedelta(days=366):continue
        kind=u.category(title,desc)
        if not kind or u.OTHER_PLACE.search(u.norm(desc)):continue
        time,place,description=u.description_details(desc,title)
        # A local publication can announce events elsewhere; require a known Lerma venue.
        if not place or not re.search(r"\b(lerma|piedad|zabaco|ayuntamiento|plaza mayor|colegiata|museo)\b",u.norm(place)):continue
        e=candidate(u,"citnews",r["id"],title,day,time,kind,r["link"],description=description,place=place)
        media=r.get("_embedded",{}).get("wp:featuredmedia",[])
        if media:e["_image_url"]=media[0].get("source_url")
        out.append(e)
    return out

def christmas_rows(raw):
    text=raw.decode("utf-8")
    chunks=[]
    for m in re.finditer(r"self\.__next_f\.push\((\[.*?\])\)</script>",text,re.S):
        try:
            a=json.loads(m[1])
            if len(a)>1 and isinstance(a[1],str):chunks.append(a[1])
        except ValueError:continue
    for m in re.finditer(r'"eventos":\s*\[',"".join(chunks)):
        try:rows,_=json.JSONDecoder().raw_decode("".join(chunks)[m.end()-1:])
        except ValueError:continue
        if rows and isinstance(rows[0],dict) and "fechaInicio" in rows[0]:return rows
    raise ValueError("Programa navideño no estructurado")

def christmas(u,today):
    out=[]
    for r in christmas_rows(u.fetch(CHRISTMAS)[0]):
        title=r.get("titulo") or ""
        if not title or u.SPORT.search(u.norm(title)) or r.get("tipo")=="SAN_SILVESTRE":continue
        kind=u.category(title,str(r.get("tipo"))+" "+str(r.get("descripcion") or ""))
        if not kind:continue
        start=dt.datetime.fromisoformat(r["fechaInicio"].replace("Z","+00:00")).astimezone(u.ZONE)
        end=dt.datetime.fromisoformat((r.get("fechaFin") or r["fechaInicio"]).replace("Z","+00:00")).astimezone(u.ZONE)
        if end.date()<today or start.date()>today+dt.timedelta(days=366):continue
        e=candidate(u,"navidad",r["id"],title,start.date(),start.strftime("%H:%M"),kind,CHRISTMAS,description=u.clean(r.get("descripcion"))[:450])
        if end.date()>start.date():e["end"]=end.date().isoformat()
        elif end>start:e["endTime"]=end.strftime("%H:%M")
        if r.get("ubicacion"):e["place"]=u.clean(r["ubicacion"])
        xy=u.coordinates(r.get("inicioLat"),r.get("inicioLng"))
        if xy:e["coordinates"]=xy
        if r.get("gratuito"):e["price"]="Gratis"
        elif r.get("precio"):e["price"]=u.clean(r["precio"])
        if r.get("avisosImportantes"):e["note"]=u.clean(r["avisosImportantes"])[:350]
        if r.get("fotoUrl"):e["_image_url"]=r["fotoUrl"]
        if u.norm(r.get("estado"))=="cancelado":e["cancelled"]=True
        out.append(e)
    return out

class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href")
            if href:self.links.append(href)

def links(raw,base):
    p=Links();p.feed(raw.decode("utf-8",errors="replace"));return list(dict.fromkeys(urljoin(base,x) for x in p.links if urlparse(urljoin(base,x)).hostname=="lerma.burgos.es"))

def pdf_rows(u,pages,year,today):
    """Parse only clear chronological tables, with a matching dated detail page."""
    out=[]
    for page in pages:
        if "programa cronologico" not in u.norm(page):continue
        month=12 if "diciembre" in u.norm(page) or "enero" in u.norm(page) else None
        # The format is a Christmas programme (December–January).
        day=None
        for line in page.splitlines():
            n=u.norm(line)
            if n in MONTHS:month=MONTHS[n];day=None;continue
            m=re.match(r"^("+"|".join(WEEKDAYS)+r") (\d{1,2})\b",n)
            if m and month:
                try:
                    d=dt.date(year+(month==1),month,int(m[2]))
                    day=d if WEEKDAYS[d.weekday()]==m[1] else None
                except ValueError:day=None
                continue
            if not day or day<today:continue
            m=re.match(r"^\s*(\S.*?)\s{2,}(\d{1,2}[.:]\d{2})(?:\s*[,y]\s*\d{1,2}[.:]\d{2})*[, ]*\s{1,}(\D.*?)\s*$",line)
            if not m:continue
            title,clock,place=m.groups();time=clock.replace(".",":").zfill(5)
            if not u.category(title) or not u.TIME_RX.fullmatch(time):continue
            # Find a single individual page by its header date and clock. Require
            # title overlap unless there is only one item at this exact time.
            matches=[]
            for number,detail in enumerate(pages,1):
                if "programa cronologico" in u.norm(detail):continue
                header=" ".join(detail.splitlines()[:5]); h=u.norm(header)
                date_match=re.search(r"\b"+str(day.day)+r" de\b",h)
                month_name=next(k for k,v in MONTHS.items() if v==day.month)
                if not date_match or month_name not in h:continue
                if not any(f"{int(a):02d}:{b}"==time for a,b in u.TIME_RX.findall(header)):continue
                matches.append(number)
            if len(matches)==1:out.append((title,day,time,place,matches[0]))
    return out

def municipal(u,today,render=True, existing=()):
    news=links(u.fetch(TOWN+"/noticias")[0],TOWN)
    # Strictly supported layout: Christmas programmes, not unverified generic PDFs.
    articles=[x for x in news if re.search(r"/noticia/programa-navidad-20\d{2}$",x)]
    out=[]
    for article in articles[:2]:
        year=int(article[-4:])
        if year != today.year and not (today.month==1 and year==today.year-1):continue
        pdfs=[x for x in links(u.fetch(article)[0],TOWN) if urlparse(x).path.lower().endswith(".pdf")]
        if len(pdfs)!=1:continue
        blob,_,resolved=u.fetch(pdfs[0],15_000_000)
        if not blob.startswith(b"%PDF-") or urlparse(resolved).hostname!="lerma.burgos.es":continue
        with tempfile.TemporaryDirectory() as tmp:
            pdf=Path(tmp)/"source.pdf";pdf.write_bytes(blob)
            result=subprocess.run(["pdftotext","-layout",str(pdf),"-"],capture_output=True,check=True,timeout=25)
            pages=result.stdout.decode(errors="replace").split("\f")
            for title,day,time,place,number in pdf_rows(u,pages,year,today):
                e=candidate(u,"municipal",f"{day}|{time}|{u.norm(title)}",title,day,time,u.category(title),article,place=u.sentence(place),description="")
                if any(old.get("image") and u.similar(old,e) for old in existing):continue
                if render:
                    # Each image is a direct conversion, never a reconstructed poster.
                    filename="municipal-"+u.stable("pdf",str(day)+time+str(number)+__import__("hashlib").sha256(blob).hexdigest())+".webp"
                    dest=u.DIST/"img"/filename
                    if not dest.exists():
                        prefix=Path(tmp)/"page"
                        subprocess.run(["pdftoppm","-f",str(number),"-l",str(number),"-singlefile","-scale-to", "1400","-jpeg",str(pdf),str(prefix)],check=True,timeout=30,capture_output=True)
                        try:
                            subprocess.run(["cwebp","-quiet","-q","83",str(prefix)+".jpg","-o",str(dest)],check=True,timeout=20,capture_output=True)
                        except FileNotFoundError:
                            subprocess.run(["convert",str(prefix)+".jpg","-quality","83",str(dest)],check=True,timeout=20,capture_output=True)
                    e["image"]=filename
                else:continue # no PDF-only cards, even when images are disabled
                out.append(e)
    return out
