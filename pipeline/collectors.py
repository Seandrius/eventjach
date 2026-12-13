"""Conectores HTTP en vivo (solo stdlib Python) para fuentes de eventos de Argentina."""

from __future__ import annotations

import html
import json
import re
import ssl
import urllib.request
from datetime import date, timedelta
from typing import Any

from schema import strip_accents

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
}

MONTHS_ES = {
    "enero": 1, "ene": 1,
    "febrero": 2, "feb": 2,
    "marzo": 3, "mar": 3,
    "abril": 4, "abr": 4,
    "mayo": 5, "may": 5,
    "junio": 6, "jun": 6,
    "julio": 7, "jul": 7,
    "agosto": 8, "ago": 8,
    "septiembre": 9, "setiembre": 9, "sep": 9, "set": 9,
    "octubre": 10, "oct": 10,
    "noviembre": 11, "nov": 11,
    "diciembre": 12, "dic": 12,
}

_SSL_CTX = ssl.create_default_context()


def fetch_html(url: str, timeout: int = 16) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
        raw = resp.read()
        return raw.decode("utf-8", errors="ignore")


def clean_text(raw: str) -> str:
    # Doble pasada para limpiar entidades doblemente escapadas (&lt;i&gt; -> <i> -> "")
    txt = html.unescape(raw or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def infer_year(month: int, day: int, today: date) -> date | None:
    """Infiere el año más probable (hoy o próximo año) cuando la fuente omite el año."""
    for yr in (today.year, today.year + 1):
        try:
            d = date(yr, month, day)
        except ValueError:
            continue
        if d >= today - timedelta(days=20):
            return d
    return None


def parse_spanish_date(text: str, today: date) -> date | None:
    s = strip_accents(text).lower()
    # DD de MES de YYYY
    m = re.search(r"(\d{1,2})\s+de\s+([a-z]+)(?:\s+de\s+(\d{4}))?", s)
    if m:
        day = int(m.group(1))
        mon = MONTHS_ES.get(m.group(2))
        if mon:
            if m.group(3):
                try:
                    return date(int(m.group(3)), mon, day)
                except ValueError:
                    return None
            return infer_year(mon, day, today)
    # DD MES [YYYY]
    m2 = re.search(r"(\d{1,2})\s+([a-z]{3,10})(?:\s+(\d{4}))?", s)
    if m2:
        day = int(m2.group(1))
        mon = MONTHS_ES.get(m2.group(2))
        if mon:
            if m2.group(3):
                try:
                    return date(int(m2.group(3)), mon, day)
                except ValueError:
                    return None
            return infer_year(mon, day, today)
    # DD/MM/YYYY o DD.MM[.YYYY]
    m3 = re.search(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?", s)
    if m3:
        day, mon = int(m3.group(1)), int(m3.group(2))
        if 1 <= mon <= 12 and 1 <= day <= 31:
            if m3.group(3):
                yr = int(m3.group(3))
                yr = yr + 2000 if yr < 100 else yr
                try:
                    return date(yr, mon, day)
                except ValueError:
                    return None
            return infer_year(mon, day, today)
    return None


# =====================================================================
# 1. TrailRunning.ar (Carreras de Trail en Argentina · JSON-LD)
# =====================================================================
def collect_trailrunning_ar(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://www.trailrunning.ar/calendario")
    events: list[dict[str, Any]] = []
    lds = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        page,
        re.S | re.I,
    )
    for ld in lds:
        try:
            obj = json.loads(ld.strip())
        except Exception:
            continue
        items = obj.get("itemListElement", []) if isinstance(obj, dict) else []
        for entry in items:
            it = entry.get("item", {}) if isinstance(entry, dict) else {}
            if it.get("@type") != "SportsEvent":
                continue
            loc = it.get("location") or {}
            addr = loc.get("address") or {}
            if addr.get("addressCountry") not in ("AR", "Argentina"):
                continue
            locality = addr.get("addressLocality") or ""
            region = addr.get("addressRegion") or ""
            venue = ", ".join(p for p in [locality, region] if p) or loc.get("name", "Argentina")
            events.append({
                "title": clean_text(it.get("name", "")),
                "category": "deportivo",
                "subcategory": "trail",
                "tags": ["Trail", region or "Argentina"],
                "start_date": it.get("startDate", ""),
                "end_date": it.get("endDate", it.get("startDate", "")),
                "venue": venue,
                "city": locality,
                "province": region,
                "price_label": "Inscripción paga",
                "ticket_status": "abierta",
                "description": f"Carrera de trail running en {venue}. Confirmar distancias, desnivel y cupos en el calendario oficial.",
                "url": it.get("url", "https://www.trailrunning.ar/calendario"),
                "source": "trailrunning_ar",
                "source_label": "TrailRunning.ar",
            })
    return events


# =====================================================================
# 2. Club de Corredores (Running de calle y Trail en Argentina)
# =====================================================================
def collect_club_de_corredores(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://www.clubdecorredores.com/")
    events: list[dict[str, Any]] = []
    pattern = re.compile(
        r'<a[^>]+href="([^"]+)"[^>]*>\s*<div class="carrera">(.*?)</div>\s*</a>',
        re.S | re.I,
    )
    for url, block in pattern.findall(page):
        lugar_m = re.search(r'<div class="lugar">(.*?)</div>', block, re.S)
        nombre_m = re.search(r'<div class="nombre">(.*?)</div>', block, re.S)
        dist_m = re.search(r'<div class="distancia">(.*?)</div>', block, re.S)
        if not nombre_m:
            continue
        title = clean_text(nombre_m.group(1))
        lugar_raw = clean_text(lugar_m.group(1)) if lugar_m else ""
        dist = clean_text(dist_m.group(1)) if dist_m else ""
        # Separar lugar y fecha ("Palermo, Buenos Aires - 20 Diciembre")
        parts = re.split(r"\s*[-–]\s*", lugar_raw, maxsplit=1)
        venue = parts[0].strip() if parts else "Buenos Aires"
        date_str = parts[1].strip() if len(parts) > 1 else lugar_raw
        d = parse_spanish_date(date_str, today)
        if not d:
            continue
        full_url = url if url.startswith("http") else f"https://www.clubdecorredores.com{url}"
        low = strip_accents(f"{title} {venue} {dist}").lower()
        is_trail = any(k in low for k in ("trail", "adventure", "raid", "cruce", "andes", "tandil", "montana", "patagonia"))
        is_open = "circulitoEstado1" in block
        events.append({
            "title": title,
            "category": "deportivo",
            "subcategory": "trail" if is_trail else "running",
            "tags": [t for t in ["Trail" if is_trail else "Calle", dist] if t],
            "start_date": d.isoformat(),
            "end_date": d.isoformat(),
            "venue": venue,
            "price_label": f"Inscripción paga ({dist})" if dist else "Inscripción paga",
            "ticket_status": "abierta" if is_open else "proxima",
            "description": f"Competencia organizada por Club de Corredores en {venue}. Distancias: {dist or 'a confirmar'}.",
            "url": full_url,
            "source": "clubdecorredores",
            "source_label": "Club de Corredores",
        })
    return events


# =====================================================================
# 3. IndieHoy (Recitales Main, Salas Medianas, Under y Festivales)
# =====================================================================
INTERIOR_NON_BA_RE = re.compile(
    r"\b(rosario|cordoba|córdoba|mendoza|salta|tucuman|tucumán|mar del plata|santa fe|"
    r"parana|paraná|neuquen|neuquén|bariloche|bahia blanca|bahía blanca|san juan|"
    r"corrientes capital|resistencia|posadas|santiago del estero|jujuy|la plata|quilmes|"
    r"ramos mejia|moron|morón|ituzaingo|lomas de zamora|temperley|avellaneda|lanus|lanús|"
    r"montevideo|santiago de chile)\b",
    re.I,
)
MAIN_VENUES_RE = re.compile(
    r"\b(movistar arena|river|velez|vélez|huracan|huracán|obras|luna park|ferro|tecnopolis|tecnópolis|"
    r"hipodromo|hipódromo|campo argentino|autodromo|autódromo|gran rex|opera|ópera|coliseo|colon|colón|estadio)\b",
    re.I,
)
MID_VENUES_RE = re.compile(
    r"\b(niceto|vorterix|art media|teatro flores|konex|groove|la trastienda|metropolitan|auditorio belgrano|deseo)\b",
    re.I,
)
FESTIVAL_RE = re.compile(
    r"\b(festival|lollapalooza|cosquin rock|cosquín rock|quilmes rock|ultra buenos aires|primavera|rock en baradero|buena vibra|harlem)\b",
    re.I,
)


def collect_indiehoy(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://indiehoy.com/eventos/")
    events: list[dict[str, Any]] = []
    blocks = re.findall(r'<li class="list-style-event"[^>]*>(.*?)</li>', page, re.S)
    for b in blocks:
        url_m = re.search(r'<a[^>]+class="url"[^>]+href="([^"]+)"', b, re.S) or re.search(r'<a[^>]+href="(https://indiehoy\.com/agenda/[^"]+)"', b, re.S)
        title_m = re.search(r'<span[^>]+class="summary[^"]*"[^>]*>(.*?)</span>', b, re.S)
        loc_m = re.search(r'<span[^>]+class="location"[^>]*>(.*?)</span>', b, re.S)
        dt_start_m = re.search(r'class="dtstart"[^>]*>(\d{2}/\d{2}/\d{4})<', b)
        dt_end_m = re.search(r'class="dtend"[^>]*>(\d{2}/\d{2}/\d{4})<', b)
        if not url_m or not title_m or not dt_start_m:
            continue
        url = url_m.group(1).strip()
        title = clean_text(title_m.group(1))
        venue = clean_text(loc_m.group(1)) if loc_m else "Buenos Aires"
        d1 = parse_spanish_date(dt_start_m.group(1), today)
        d2 = parse_spanish_date(dt_end_m.group(1), today) if dt_end_m else d1
        if not d1:
            continue

        is_festival = bool(FESTIVAL_RE.search(title))
        # Si es fuera de CABA/Zona Norte y NO es un festival masivo, se omite según preferencia geográfica
        if INTERIOR_NON_BA_RE.search(f"{venue} {title}") and not is_festival:
            continue
        if "montevideo" in f"{venue} {title}".lower() or "chile" in f"{venue} {title}".lower():
            continue

        if is_festival:
            cat, sub = "eventos", "festival"
            tags = ["Festival", "Música"]
        elif MAIN_VENUES_RE.search(f"{venue} {title}"):
            cat, sub = "recital", "main"
            tags = ["Main", venue]
        elif MID_VENUES_RE.search(f"{venue} {title}"):
            cat, sub = "recital", "salas"
            tags = ["Sala mediana", venue]
        else:
            cat, sub = "recital", "under"
            tags = ["Under / Club", venue]

        events.append({
            "title": title,
            "category": cat,
            "subcategory": sub,
            "tags": tags,
            "start_date": d1.isoformat(),
            "end_date": (d2 or d1).isoformat(),
            "venue": venue,
            "price_label": "Entradas en venta (consultar ticketera)",
            "ticket_status": "abierta",
            "description": f"Fecha publicada en la agenda de IndieHoy en {venue}.",
            "url": url,
            "source": "indiehoy",
            "source_label": "IndieHoy",
        })
    return events


# =====================================================================
# 4. Bebop Club (Jazz, Soul y Canción de Autor · JSON-LD oficial)
# =====================================================================
def collect_bebop_club(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://bebopclub.com.ar/")
    events: list[dict[str, Any]] = []
    lds = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        page,
        re.S | re.I,
    )
    seen_dates_titles: set[str] = set()
    for ld in lds:
        try:
            obj = json.loads(ld.strip())
        except Exception:
            continue
        ev_list = obj.get("event", []) if isinstance(obj, dict) else []
        for it in ev_list:
            if not isinstance(it, dict) or it.get("@type") != "MusicEvent":
                continue
            title = clean_text(it.get("name", ""))
            sd = str(it.get("startDate", ""))[:10]
            if not title or not sd:
                continue
            key = f"{title[:25].lower()}:{sd}"
            if key in seen_dates_titles:
                continue
            seen_dates_titles.add(key)
            events.append({
                "title": title,
                "category": "recital",
                "subcategory": "jazz_autor",
                "tags": ["Jazz / Soul", "Palermo"],
                "start_date": sd,
                "end_date": sd,
                "venue": "Bebop Club (Uriarte 1658, Palermo)",
                "neighborhood": "Palermo",
                "zone": "CABA",
                "price_label": "Entradas en ticketera Bebop",
                "ticket_status": "abierta",
                "description": "Show en vivo en Bebop Club, club referente de jazz, soul y música de autor en Palermo.",
                "url": it.get("url", "https://bebopclub.com.ar/"),
                "source": "bebopclub",
                "source_label": "Bebop Club",
            })
            if len(events) >= 18:
                return events
    return events


# =====================================================================
# 5. Museo Nacional de Bellas Artes (MNBA · Exposiciones vigentes)
# =====================================================================
def collect_mnba(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://www.bellasartes.gob.ar/exhibiciones/")
    events: list[dict[str, Any]] = []
    cards = re.findall(r'<div class="card card-img-bg">(.*?)</div>\s*</a>\s*</div>', page, re.S)
    for c in cards:
        if "en-exhibicion" not in c:
            continue
        href_m = re.search(r'href="([^"]+)"', c)
        title_m = re.search(r'<h2[^>]*>(.*?)</h2>', c, re.S)
        desc_m = re.search(r'<p class="card-pre-title[^"]*">(.*?)</p>', c, re.S)
        time_m = re.search(r'<time>(.*?)</time>', c, re.S)
        if not title_m:
            continue
        title = clean_text(title_m.group(1))
        desc = clean_text(desc_m.group(1)) if desc_m else "Exhibición en el Museo Nacional de Bellas Artes."
        time_txt = clean_text(time_m.group(1)) if time_m else ""
        # Parsear "Del 11 de diciembre de 2026 al 9 de febrero de 2027"
        d1, d2 = today, today + timedelta(days=45)
        m_range = re.search(r"del\s+(.+?)\s+al\s+(.+)$", strip_accents(time_txt).lower())
        if m_range:
            p1 = parse_spanish_date(m_range.group(1), today)
            p2 = parse_spanish_date(m_range.group(2), today)
            if p1:
                d1 = p1
            if p2:
                d2 = p2
        href = href_m.group(1) if href_m else "/exhibiciones/"
        full_url = href if href.startswith("http") else f"https://www.bellasartes.gob.ar{href}"
        events.append({
            "title": title,
            "category": "eventos",
            "subcategory": "exposicion",
            "tags": ["Museo", "Artes visuales", "Gratis"],
            "start_date": d1.isoformat(),
            "end_date": d2.isoformat(),
            "date_label": time_txt or None,
            "is_long_running": True,
            "venue": "Museo Nacional de Bellas Artes (Av. del Libertador 1473, Recoleta)",
            "neighborhood": "Recoleta",
            "zone": "CABA",
            "price_label": "Entrada libre y gratuita (residentes)",
            "is_free": True,
            "ticket_status": "libre",
            "description": desc,
            "url": full_url,
            "source": "mnba",
            "source_label": "MNBA",
        })
    return events


# =====================================================================
# 6. Centro Cultural Recoleta (Exposiciones, Cine, Música, Teatro)
# =====================================================================
def collect_cc_recoleta(today: date) -> list[dict[str, Any]]:
    page = fetch_html("http://centroculturalrecoleta.org/agenda")
    events: list[dict[str, Any]] = []
    blocks = re.findall(r"<li class='box event[^']*'\s*>(.*?)</li>", page, re.S)
    for b in blocks:
        tag_m = re.search(r'<a class="link1"[^>]*>(.*?)</a>', b, re.S)
        title_m = re.search(r"<h3>.*?title='([^']+)'", b, re.S) or re.search(r"<h3>(.*?)</h3>", b, re.S)
        date_m = re.search(r"<div class='date'[^>]*>(.*?)</div>", b, re.S)
        href_m = re.search(r'see-more-button[^>]*href="([^"]+)"', b, re.S)
        if not title_m:
            continue
        title = clean_text(title_m.group(1))
        tag = clean_text(tag_m.group(1)) if tag_m else "#Cultura"
        date_txt = clean_text(date_m.group(1)) if date_m else ""
        href = href_m.group(1) if href_m else "/agenda"
        full_url = href if href.startswith("http") else f"http://centroculturalrecoleta.org{href}"

        # Determinar fechas
        d_parsed = parse_spanish_date(date_txt, today)
        is_desde = "desde" in date_txt.lower() or "hasta" in date_txt.lower()
        d1 = d_parsed or today
        d2 = (today + timedelta(days=45)) if is_desde else d1
        if d2 < today:
            continue

        tl = strip_accents(tag).lower()
        if "cine" in tl:
            cat, sub = "cine", "independiente"
        elif "teatro" in tl or "escen" in tl or "danza" in tl:
            cat, sub = "teatro", "off"
        elif "music" in tl:
            cat, sub = "recital", "under"
        else:
            cat, sub = "eventos", "exposicion"

        events.append({
            "title": title,
            "category": cat,
            "subcategory": sub,
            "tags": [tag.lstrip("#"), "Recoleta", "Gratis"],
            "start_date": d1.isoformat(),
            "end_date": d2.isoformat(),
            "date_label": date_txt or None,
            "is_long_running": is_desde,
            "venue": "Centro Cultural Recoleta (Junín 1930, Recoleta)",
            "neighborhood": "Recoleta",
            "zone": "CABA",
            "price_label": "Entrada libre y gratuita (residentes)",
            "is_free": True,
            "ticket_status": "libre",
            "description": f"Programación oficial del Centro Cultural Recoleta ({tag}).",
            "url": full_url,
            "source": "ccrecoleta",
            "source_label": "CC Recoleta",
        })
    return events


# =====================================================================
# 7. Agenda de Cine (Ciclos y Festivales en CABA y Zona Norte)
# =====================================================================
BA_CINE_VENUES = [
    ("malba", "MALBA Cine (Palermo)", "Palermo", "CABA", False),
    ("centro-cultural-recoleta", "Centro Cultural Recoleta", "Recoleta", "CABA", True),
    ("lugones", "Sala Leopoldo Lugones (Teatro San Martín)", "Centro", "CABA", False),
    ("gaumont", "Cine Gaumont (Congreso)", "Congreso", "CABA", False),
    ("cine-cosmos", "Cine Cosmos UBA (Balvanera)", "Balvanera", "CABA", False),
    ("museo-del-cine", "Museo del Cine Pablo Ducrós Hicken", "La Boca", "CABA", True),
    ("biblioteca-nacional", "Biblioteca Nacional (Recoleta)", "Recoleta", "CABA", True),
    ("cine-york", "Cine Teatro York (Olivos, Vicente López)", "Olivos", "AMBA / Zona Norte", True),
    ("cacodelphia", "Cine Arte Cacodelphia (Centro)", "Centro", "CABA", False),
    ("25-de-mayo", "CC 25 de Mayo (Villa Urquiza)", "Villa Urquiza", "CABA", False),
    ("palacio-libertad", "Palacio Libertad (Centro)", "Centro", "CABA", True),
    ("bafici", "Múltiples sedes, CABA", "CABA", "CABA", False),
    ("lorca", "Cine Lorca (Centro)", "Centro", "CABA", False),
    ("proa", "Fundación Proa (La Boca)", "La Boca", "CABA", False),
    ("alianza-francesa", "Alianza Francesa (Centro)", "Centro", "CABA", True),
    ("goethe", "Goethe-Institut (Centro)", "Centro", "CABA", True),
]


def collect_agenda_de_cine(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://agendadecine.com/ciclos-y-festivales")
    events: list[dict[str, Any]] = []
    matches = re.findall(
        r'href="(/ciclos-y-festivales/[^"]+)"[^>]*>.*?alt="([^"]+)"',
        page,
        re.S,
    )
    seen: set[str] = set()
    for slug, title_raw in matches:
        if slug in seen:
            continue
        seen.add(slug)
        title = clean_text(title_raw)
        low = strip_accents(f"{slug} {title}").lower()
        # Solo salas de CABA / Zona Norte
        matched_venue = None
        for key, vname, nb, zn, is_free in BA_CINE_VENUES:
            if key in low:
                matched_venue = (vname, nb, zn, is_free)
                break
        if not matched_venue:
            continue
        # Inferir mes del título ("Diciembre en ...", "Enero en ...")
        d1, d2 = today, today + timedelta(days=18)
        for m_name, m_num in MONTHS_ES.items():
            if len(m_name) >= 4 and m_name in low:
                start_m = infer_year(m_num, 1, today)
                if start_m:
                    d1 = max(start_m, today) if start_m.month == today.month else start_m
                    # fin de mes aproximado
                    next_m = date(d1.year + (1 if d1.month == 12 else 0), 1 if d1.month == 12 else d1.month + 1, 1)
                    d2 = next_m - timedelta(days=1)
                break
        if d2 < today:
            continue
        vname, nb, zn, is_free = matched_venue
        is_fest = "festival" in low
        events.append({
            "title": title,
            "category": "cine",
            "subcategory": "festivales_cine" if is_fest else "ciclos",
            "tags": ["Festival" if is_fest else "Ciclo de cine", nb],
            "start_date": d1.isoformat(),
            "end_date": d2.isoformat(),
            "is_long_running": (d2 - d1).days >= 12,
            "venue": vname,
            "neighborhood": nb,
            "zone": zn,
            "price_label": "Entrada gratuita / cupo por sala" if is_free else "Entradas en boletería / web",
            "is_free": is_free,
            "ticket_status": "libre" if is_free else "abierta",
            "description": f"Programación de cine independiente y ciclos especiales en {vname}. Consultá la grilla de títulos y horarios en Agenda de Cine.",
            "url": f"https://agendadecine.com{slug}",
            "source": "agendadecine",
            "source_label": "Agenda de Cine",
        })
        if len(events) >= 16:
            break
    return events


# =====================================================================
# 8. Teatro Picadero (Cartelera Comercial e Independiente)
# =====================================================================
def collect_teatro_picadero(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://www.teatropicadero.com.ar/cartelera/")
    events: list[dict[str, Any]] = []
    cards = re.findall(
        r'<article class="sp-home-card">\s*<a href="([^"]+)"[^>]*>.*?<h3>(.*?)</h3>',
        page,
        re.S,
    )
    seen: set[str] = set()
    for url, raw_title in cards:
        title = clean_text(raw_title)
        if not title or title.lower() in seen:
            continue
        seen.add(title.lower())
        events.append({
            "title": f"{title} (Teatro Picadero)",
            "category": "teatro",
            "subcategory": "comercial",
            "tags": ["Teatro Picadero", "Plateanet"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=30)).isoformat(),
            "date_label": "En cartel · Funciones semanales",
            "is_long_running": True,
            "venue": "Teatro Picadero (Pje. Santos Discépolo 1857, Balvanera)",
            "neighborhood": "Balvanera",
            "zone": "CABA",
            "price_label": "Entradas vía Plateanet",
            "ticket_status": "abierta",
            "description": "Obra en cartelera actual del Teatro Picadero. Consultá días, horarios y localidades en la ficha oficial.",
            "url": url,
            "source": "teatropicadero",
            "source_label": "Teatro Picadero",
        })
        if len(events) >= 10:
            break
    return events


# =====================================================================
# 9. Palacio Libertad (ex CCK · JSON-LD oficial de agenda)
# =====================================================================
def collect_palacio_libertad(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://palaciolibertad.gob.ar/agenda/", timeout=20)
    events: list[dict[str, Any]] = []
    lds = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        page,
        re.S | re.I,
    )
    seen: set[str] = set()
    for ld in lds:
        try:
            obj = json.loads(ld.strip())
        except Exception:
            continue
        objs = obj if isinstance(obj, list) else [obj]
        for it in objs:
            if not isinstance(it, dict) or "Event" not in str(it.get("@type", "")):
                continue
            title = clean_text(it.get("name", ""))
            if not title or len(title) < 4:
                continue
            sd = str(it.get("startDate", ""))[:10]
            ed = str(it.get("endDate", sd))[:10]
            if not sd or not re.match(r"\d{4}-\d{2}-\d{2}", sd):
                continue
            key = f"{title[:35].lower()}:{sd}"
            if key in seen:
                continue
            seen.add(key)

            low = strip_accents(title).lower()
            if any(k in low for k in ("cine", "proyeccion", "pelicula", "documental", "cortos")):
                cat, sub = "cine", "independiente"
            elif any(k in low for k in ("concierto", "orquesta", "musica", "tango", "jazz", "folklore", "recital", "dj ", "coro", "sinfonica")):
                cat, sub = "recital", "salas"
            elif any(k in low for k in ("teatro", "danza", "escenica", "obra", "performance")):
                cat, sub = "teatro", "publico"
            elif any(k in low for k in ("feria", "cocina")):
                cat, sub = "eventos", "feria"
            elif any(k in low for k in ("muestra", "exhibicion", "exposicion", "salon", "instalacion")):
                cat, sub = "eventos", "exposicion"
            else:
                cat, sub = "eventos", "especial"

            loc_name = ""
            if isinstance(it.get("location"), dict):
                loc_name = clean_text(it["location"].get("name", ""))
            desc = clean_text(it.get("description", "")) or (
                f"Actividad oficial en Palacio Libertad (ex CCK){' · ' + loc_name if loc_name else ''}. Entrada libre y gratuita."
            )
            events.append({
                "title": title,
                "category": cat,
                "subcategory": sub,
                "tags": ["Palacio Libertad", "Gratis"],
                "start_date": sd,
                "end_date": ed if re.match(r"\d{4}-\d{2}-\d{2}", ed) else sd,
                "venue": "Palacio Libertad (Sarmiento 151, San Nicolás)",
                "neighborhood": "San Nicolás",
                "zone": "CABA",
                "price_label": "Entrada gratuita (con o sin reserva)",
                "is_free": True,
                "ticket_status": "libre",
                "description": desc[:260],
                "url": it.get("url") or "https://palaciolibertad.gob.ar/agenda/",
                "source": "palaciolibertad",
                "source_label": "Palacio Libertad (CCK)",
            })
            if len(events) >= 35:
                return events
    return events


# =====================================================================
# 10. Ciudad Cultural Konex (Cartelera oficial directa)
# =====================================================================
def collect_konex(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://www.cckonex.org/shows/")
    events: list[dict[str, Any]] = []
    # Cada tarjeta arranca con <div class="show show_formato_...">
    parts = re.split(r'<div class="show\s+show_formato_', page)[1:]
    seen: set[str] = set()
    for part in parts:
        chunk = part[:2200]
        href_m = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*class="btn_ir"', chunk) or re.search(
            r'<a[^>]+href="(https?://(?:entradas\.cckonex\.org|venti\.live|www\.cckonex\.org)[^"]+)"', chunk
        )
        cat_m = re.search(r'<div class="categoria">\s*(.*?)\s*</div>', chunk, re.S)
        info_m = re.search(r'<div class="informacion">(.*?)</div>', chunk, re.S)
        name_m = re.search(r'<div class="nombre">\s*(.*?)\s*</div>', chunk, re.S)
        if not href_m or not info_m:
            continue
        url = href_m.group(1).strip()
        info_html = info_m.group(1)
        strong_m = re.search(r'<strong>(.*?)</strong>', info_html, re.S)
        date_txt = clean_text(strong_m.group(1)) if strong_m else ""
        full_info = clean_text(info_html)
        title = clean_text(name_m.group(1)) if name_m else ""
        if not title:
            slug = url.rstrip("/").split("/")[-1]
            title = slug.replace("-", " ").replace("_", " ").title()
        if not title or title.lower() in seen:
            continue
        seen.add(title.lower())

        d = parse_spanish_date(date_txt, today) or today
        is_recurring = "lunes" in date_txt.lower() or "todos los" in date_txt.lower() or "la_bomba" in url.lower()
        d2 = (d + timedelta(days=60)) if is_recurring else d

        raw_cat = strip_accents(clean_text(cat_m.group(1)) if cat_m else "").lower()
        if "teatro" in raw_cat or "escen" in raw_cat or "humor" in raw_cat:
            cat, sub = "teatro", "off"
        elif "cine" in raw_cat:
            cat, sub = "cine", "aire_libre"
        elif "festival" in raw_cat or "feria" in raw_cat:
            cat, sub = "eventos", "festival"
        else:
            cat, sub = "recital", "salas"

        events.append({
            "title": title,
            "category": cat,
            "subcategory": sub,
            "tags": ["Konex", clean_text(cat_m.group(1)) if cat_m else "Patio"],
            "start_date": d.isoformat(),
            "end_date": d2.isoformat(),
            "date_label": full_info or date_txt or None,
            "is_long_running": is_recurring,
            "venue": "Ciudad Cultural Konex (Sarmiento 3131, Abasto)",
            "neighborhood": "Abasto",
            "zone": "CABA",
            "price_label": "Entradas en entradas.cckonex.org",
            "ticket_status": "abierta",
            "description": f"Programación oficial de Ciudad Cultural Konex ({clean_text(cat_m.group(1)) if cat_m else 'Show'}).",
            "url": url,
            "source": "konex",
            "source_label": "Ciudad Cultural Konex",
        })
    return events


# =====================================================================
# 11 & 12. Fanz Ticketing JSON-LD (Microteatro + El Camarín de las Musas)
# =====================================================================
def _parse_fanz_events(
    page_url: str,
    venue_label: str,
    neighborhood: str,
    source_id: str,
    source_label: str,
    subcategory: str,
    tag_extra: str,
    today: date,
    max_items: int = 18,
) -> list[dict[str, Any]]:
    page = fetch_html(page_url)
    # Fanz embebe objetos {"@type":"Event","name":...,"startDate":...}
    raw_objs = re.findall(
        r'\{"@type":"Event","name":"([^"]+)","startDate":"(\d{4}-\d{2}-\d{2})[^"]*"',
        page,
    )
    # Agrupar funciones por obra (start min / end max) para no duplicar 10 horarios del mismo título
    grouped: dict[str, dict[str, Any]] = {}
    for raw_name, sd in raw_objs:
        try:
            title = json.loads(f'"{raw_name}"').strip()
        except Exception:
            title = raw_name.strip()
        if not title or len(title) < 2:
            continue
        k = title.lower()
        if k not in grouped:
            grouped[k] = {"title": title, "d1": sd, "d2": sd, "shows": 1}
        else:
            if sd < grouped[k]["d1"]:
                grouped[k]["d1"] = sd
            if sd > grouped[k]["d2"]:
                grouped[k]["d2"] = sd
            grouped[k]["shows"] += 1

    events: list[dict[str, Any]] = []
    for item in list(grouped.values())[:max_items]:
        title = item["title"].title() if item["title"].isupper() else item["title"]
        d1, d2 = item["d1"], item["d2"]
        shows = item["shows"]
        events.append({
            "title": title,
            "category": "teatro",
            "subcategory": subcategory,
            "tags": [tag_extra, neighborhood],
            "start_date": d1,
            "end_date": d2,
            "venue": venue_label,
            "neighborhood": neighborhood,
            "zone": "CABA",
            "price_label": "Entradas online oficiales",
            "ticket_status": "abierta",
            "description": f"Obra en cartel en {source_label} ({shows} {'función' if shows == 1 else 'funciones'} cargadas en ticketera oficial).",
            "url": page_url,
            "source": source_id,
            "source_label": source_label,
        })
    return events


def collect_microteatro(today: date) -> list[dict[str, Any]]:
    return _parse_fanz_events(
        page_url="https://entradas.microteatro.com.ar/",
        venue_label="Microteatro Buenos Aires (Serrano 1139, Villa Crespo)",
        neighborhood="Villa Crespo",
        source_id="microteatro",
        source_label="Microteatro BA",
        subcategory="off",
        tag_extra="Microteatro (15 min)",
        today=today,
        max_items=15,
    )


def collect_camarin_musas(today: date) -> list[dict[str, Any]]:
    return _parse_fanz_events(
        page_url="https://elcamarindelasmusas.com/",
        venue_label="El Camarín de las Musas (Mario Bravo 960, Almagro)",
        neighborhood="Almagro",
        source_id="camarin",
        source_label="El Camarín de las Musas",
        subcategory="off",
        tag_extra="Teatro Off",
        today=today,
        max_items=15,
    )


# =====================================================================
# 13. Chacarerean Teatre (Palermo)
# =====================================================================
def collect_chacarerean(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://chacarereanteatre.com.ar/")
    events: list[dict[str, Any]] = []
    blocks = re.findall(
        r'href="(https://chacarereanteatre\.com\.ar/news/[^"]+)"[^>]*>.*?<h2[^>]*elementor-cta__title[^>]*>(.*?)</h2>',
        page,
        re.S,
    )
    seen: set[str] = set()
    for url, raw_t in blocks:
        title = clean_text(raw_t)
        if not title or title.lower() in seen:
            continue
        seen.add(title.lower())
        low = strip_accents(title).lower()
        sub = "performance" if any(k in low for k in ("podcast", "stand", "humor", "unipersonal")) else "off"
        events.append({
            "title": title,
            "category": "teatro",
            "subcategory": sub,
            "tags": ["Chacarerean", "Palermo"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=30)).isoformat(),
            "date_label": "En cartel · Consultar funciones",
            "is_long_running": True,
            "venue": "Chacarerean Teatre (Nicaragua 5565, Palermo)",
            "neighborhood": "Palermo",
            "zone": "CABA",
            "price_label": "Entradas vía Plateanet / web",
            "ticket_status": "abierta",
            "description": "Espectáculo en cartelera del Chacarerean Teatre en Palermo.",
            "url": url,
            "source": "chacarerean",
            "source_label": "Chacarerean Teatre",
        })
        if len(events) >= 12:
            break
    return events


# =====================================================================
# 14. La Usina del Arte (La Boca · Actividades gratuitas)
# =====================================================================
def collect_usina_del_arte(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://usinadelarte.ar/")
    events: list[dict[str, Any]] = []
    matches = re.findall(
        r'href="(https://usinadelarte\.ar/actividad/[^"]+)"[^>]*>(.*?)</a>',
        page,
        re.S,
    )
    seen: set[str] = set()
    for url, raw_t in matches:
        if url.endswith("-eng/"):
            continue
        title = clean_text(raw_t)
        if not title or len(title) < 4 or title.lower() in seen:
            continue
        seen.add(title.lower())
        low = strip_accents(title).lower()
        if any(k in low for k in ("orquesta", "sinfonica", "recital", "musica", "guitarra", "tango", "barroca", "coro", "dj")):
            cat, sub = "recital", "salas"
        elif any(k in low for k in ("charla", "taller", "ludo")):
            cat, sub = "eventos", "especial"
        else:
            cat, sub = "eventos", "exposicion"
        events.append({
            "title": title,
            "category": cat,
            "subcategory": sub,
            "tags": ["Usina del Arte", "La Boca", "Gratis"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=21)).isoformat(),
            "date_label": "Programación vigente · Consultar día/hora",
            "is_long_running": True,
            "venue": "Usina del Arte (Agustín R. Caffarena 1, La Boca)",
            "neighborhood": "La Boca",
            "zone": "CABA",
            "price_label": "Entrada gratuita (con reserva previa)",
            "is_free": True,
            "ticket_status": "libre",
            "description": "Actividad de la programación oficial de la Usina del Arte en La Boca.",
            "url": url,
            "source": "usinadelarte",
            "source_label": "Usina del Arte",
        })
        if len(events) >= 10:
            break
    return events


# =====================================================================
# 15. Buenos Aires Secreta (Guías y planes destacados CABA)
# =====================================================================
def collect_baires_secreta(today: date) -> list[dict[str, Any]]:
    page = fetch_html("https://bairessecreta.com/")
    events: list[dict[str, Any]] = []
    matches = re.findall(
        r'<h[23][^>]*>\s*<a[^>]+href="(https://bairessecreta\.com/[^"]+)"[^>]*>(.*?)</a>',
        page,
        re.S,
    )
    seen: set[str] = set()
    for url, raw_t in matches:
        title = clean_text(raw_t)
        if not title or len(title) < 12 or url in seen:
            continue
        low = strip_accents(title).lower()
        # Filtrar guías editoriales relevantes (evitar notas viejas de octubre/meses pasados)
        if any(old_m in low for old_m in ("octubre", "septiembre", "agosto", "julio")):
            continue
        if not any(k in low for k in ("plan", "fin de semana", "concierto", "teatro", "festival", "feria", "gratis", "navidad", "verano", "muestra", "cine")):
            continue
        seen.add(url)
        events.append({
            "title": title,
            "category": "eventos",
            "subcategory": "especial",
            "tags": ["Guía Baires Secreta", "CABA"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=10)).isoformat(),
            "date_label": "Selección editorial vigente",
            "is_long_running": False,
            "venue": "Varias sedes, CABA",
            "neighborhood": "CABA",
            "zone": "CABA",
            "price_label": "Según actividad (incluye planes gratis)",
            "is_free": "gratis" in low,
            "ticket_status": "libre" if "gratis" in low else "abierta",
            "description": "Selección editorial de Buenos Aires Secreta con planes, espectáculos y actividades en la ciudad.",
            "url": url,
            "source": "bairessecreta",
            "source_label": "Buenos Aires Secreta",
        })
        if len(events) >= 6:
            break
    return events


ALL_COLLECTORS = [
    ("trailrunning_ar", "TrailRunning.ar", collect_trailrunning_ar),
    ("clubdecorredores", "Club de Corredores", collect_club_de_corredores),
    ("indiehoy", "IndieHoy Agenda", collect_indiehoy),
    ("bebopclub", "Bebop Club", collect_bebop_club),
    ("konex", "Ciudad Cultural Konex", collect_konex),
    ("palaciolibertad", "Palacio Libertad (CCK)", collect_palacio_libertad),
    ("usinadelarte", "Usina del Arte", collect_usina_del_arte),
    ("mnba", "Museo Nacional de Bellas Artes", collect_mnba),
    ("ccrecoleta", "Centro Cultural Recoleta", collect_cc_recoleta),
    ("agendadecine", "Agenda de Cine", collect_agenda_de_cine),
    ("teatropicadero", "Teatro Picadero", collect_teatro_picadero),
    ("microteatro", "Microteatro BA", collect_microteatro),
    ("camarin", "El Camarín de las Musas", collect_camarin_musas),
    ("chacarerean", "Chacarerean Teatre", collect_chacarerean),
    ("bairessecreta", "Buenos Aires Secreta", collect_baires_secreta),
]
