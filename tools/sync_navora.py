#!/usr/bin/env python3
"""NAVORA — sinkronisasi data dari API gratis.

Sumber & hasil (window.NAVORA_SYNC di sync-data.js):
  - OpenStreetMap Overpass API  -> hotels     (ODbL)
  - Wikipedia/Wikidata/Commons  -> culture    (CC BY-SA / CC0)
  - World Bank API              -> worldbank  (CC BY 4.0)
  - UNESCO World Heritage       -> unesco     (situs resmi)
  - AeroDataBox via RapidAPI    -> flights    (butuh AERODATABOX_KEY)
  - Azure AI Translator F0 +
    MyMemory Translation API    -> translations (Azure butuh kunci; MyMemory tanpa kunci)
  - Open-Meteo + Sunrise-Sunset -> weather
  - IANA tzdata + Intl.DateTimeFormat + Nager.Date -> timezones + holidays

Pemakaian:
  python3 files/sync_navora.py                       # semua sumber
  python3 files/sync_navora.py --only worldbank,unesco,weather,time,translate
  python3 files/sync_navora.py --only hotels --capitals
  python3 files/sync_navora.py --only culture

Kunci (opsional) dibaca dari environment atau config.js:
  AERODATABOX_KEY, AZURE_TRANSLATOR_KEY, AZURE_TRANSLATOR_REGION, MYMEMORY_EMAIL
"""
import datetime
import html
import importlib.metadata
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

UA = "NAVORA-sync/1.0 (https://github.com/hafsahrafiqahdigiss-afk/Navora-Asean; contact: nav-ora)"
ROOT = pathlib.Path(__file__).resolve().parent
# Dua tata letak: folder kerja (files/navora) atau repo (index.html di akar, skrip di tools/).
if (ROOT / "navora").is_dir():
    OUT = ROOT / "navora" / "sync-data.js"
    CFG_CANDIDATES = [ROOT / "navora" / "config.js"]
elif (ROOT / "index.html").exists():
    OUT = ROOT / "sync-data.js"
    CFG_CANDIDATES = [ROOT / "config.js"]
elif (ROOT.parent / "index.html").exists():
    OUT = ROOT.parent / "sync-data.js"
    CFG_CANDIDATES = [ROOT.parent / "config.js"]
else:
    OUT = ROOT.parent / "navora" / "sync-data.js"
    CFG_CANDIDATES = [ROOT.parent / "navora" / "config.js"]
CFG_CANDIDATES += [ROOT / "navora" / "config.js", ROOT / "config.js"]

OVERPASS_MIRRORS = [
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

COUNTRIES = [
    ("thailand", "TH", "THA", "Asia/Bangkok"),
    ("indonesia", "ID", "IDN", "Asia/Makassar"),
    ("vietnam", "VN", "VNM", "Asia/Ho_Chi_Minh"),
    ("malaysia", "MY", "MYS", "Asia/Kuala_Lumpur"),
    ("singapura", "SG", "SGP", "Asia/Singapore"),
    ("filipina", "PH", "PHL", "Asia/Manila"),
    ("kamboja", "KH", "KHM", "Asia/Phnom_Penh"),
    ("laos", "LA", "LAO", "Asia/Vientiane"),
    ("myanmar", "MM", "MMR", "Asia/Yangon"),
    ("brunei", "BN", "BRN", "Asia/Brunei"),
    ("timorleste", "TL", "TLS", "Asia/Dili"),
]
ISO2_KEY = {c[1].lower(): c[0] for c in COUNTRIES}
ISO3_KEY = {c[2]: c[0] for c in COUNTRIES}
KEY_TZ = {c[0]: c[3] for c in COUNTRIES}

# Titik cuaca sama dengan WX_POINTS di app.js (ibu kota / kota utama).
WX_POINTS = {
    "thailand": (13.75, 100.5), "indonesia": (-8.65, 115.22), "malaysia": (3.14, 101.69),
    "singapura": (1.29, 103.85), "filipina": (14.6, 120.98), "vietnam": (10.78, 106.7),
    "kamboja": (13.36, 103.86), "laos": (19.89, 102.14), "myanmar": (16.8, 96.15),
    "brunei": (4.89, 114.94), "timorleste": (-8.56, 125.56),
}

# Bandara utama untuk snapshot AeroDataBox (hemat kuota RapidAPI).
FLIGHT_AIRPORTS = [
    ("BKK", "thailand", 7), ("CGK", "indonesia", 7), ("KUL", "malaysia", 8),
    ("SIN", "singapura", 8), ("MNL", "filipina", 8),
]

WB_INDICATORS = {
    "SP.POP.TOTL": "population",
    "NY.GDP.MKTP.CD": "gdp",
    "NY.GDP.PCAP.CD": "gdpPerCapita",
    "SP.DYN.LE00.IN": "lifeExpectancy",
    "IT.NET.USER.ZS": "internetUsers",
    "ST.INT.ARVL": "touristArrivals",
}

TR_FROM = "id"
TR_TARGETS = ["en", "th", "vi", "ms", "fil", "km", "lo", "my", "pt"]
TR_AZURE = {"id": "id", "en": "en", "th": "th", "vi": "vi", "ms": "ms", "fil": "fil",
            "km": "km", "lo": "lo", "my": "my", "pt": "pt"}
TR_PHRASES = [
    "Di mana toilet?",
    "Berapa harganya?",
    "Tolong, saya butuh bantuan",
    "Saya mau ke bandara",
    "Terima kasih banyak",
    "Halo, selamat datang!",
    "Saya tidak mengerti",
    "Sampai jumpa lagi",
    # Frasa tambahan yang tidak ada di kamus offline, agar cache sinkron dipakai.
    "Apakah wifi tersedia?",
    "Bisakah Anda memanggil taksi?",
    "Kapan sarapan dimulai?",
    "Restoran halal terdekat?",
]

# Sama dengan CULTURE di versi sebelumnya: label negara di app.js.
CULTURE = [
    ("thailand", "Q869", "Thailand", ["Budaya Thailand", "Culture of Thailand"], ["Culture of Thailand"]),
    ("indonesia", "Q252", "Indonesia", ["Budaya Indonesia", "Culture of Indonesia"], ["Culture of Indonesia"]),
    ("vietnam", "Q881", "Vietnam", ["Budaya Vietnam", "Culture of Vietnam"], ["Culture of Vietnam"]),
    ("malaysia", "Q833", "Malaysia", ["Budaya Malaysia", "Culture of Malaysia"], ["Culture of Malaysia"]),
    ("singapura", "Q334", "Singapore", ["Budaya Singapura", "Culture of Singapore"], ["Culture of Singapore"]),
    ("filipina", "Q928", "Philippines", ["Budaya Filipina", "Culture of the Philippines"], ["Culture of the Philippines"]),
    ("kamboja", "Q424", "Cambodia", ["Budaya Kamboja", "Culture of Cambodia"], ["Culture of Cambodia"]),
    ("laos", "Q819", "Laos", ["Budaya Laos", "Culture of Laos"], ["Culture of Laos"]),
    ("myanmar", "Q836", "Myanmar", ["Budaya Myanmar", "Culture of Myanmar"], ["Culture of Myanmar"]),
    ("brunei", "Q921", "Brunei", ["Budaya Brunei", "Culture of Brunei"], ["Culture of Brunei"]),
    ("timorleste", "Q574", "East Timor", ["Budaya Timor Leste", "Culture of East Timor"], ["Culture of East Timor", "Culture of Timor-Leste"]),
]

CITIES = [
    ("thailand", "Bangkok", 13.7563, 100.5018, 5000),
    ("thailand", "Chiang Mai", 18.7883, 98.9853, 4500),
    ("thailand", "Phuket", 7.8804, 98.3923, 6000),
    ("thailand", "Krabi", 8.0863, 98.9063, 4500),
    ("thailand", "Koh Samui", 9.5120, 100.0136, 5000),
    ("indonesia", "Jakarta", -6.2088, 106.8456, 5500),
    ("indonesia", "Denpasar, Bali", -8.6500, 115.2167, 6000),
    ("indonesia", "Yogyakarta", -7.7956, 110.3695, 4500),
    ("indonesia", "Bandung", -6.9175, 107.6191, 4500),
    ("indonesia", "Surabaya", -7.2575, 112.7521, 4500),
    ("indonesia", "Medan", 3.5952, 98.6722, 4500),
    ("indonesia", "Makassar", -5.1477, 119.4327, 4500),
    ("indonesia", "Lombok", -8.5833, 116.1167, 5500),
    ("malaysia", "Kuala Lumpur", 3.1478, 101.6953, 5000),
    ("malaysia", "George Town, Penang", 5.4141, 100.3288, 4500),
    ("malaysia", "Johor Bahru", 1.4927, 103.7414, 5000),
    ("malaysia", "Kota Kinabalu", 5.9804, 116.0735, 5000),
    ("malaysia", "Kuching", 1.5533, 110.3592, 5000),
    ("malaysia", "Langkawi", 6.3500, 99.8000, 6000),
    ("singapura", "Singapura", 1.2903, 103.8519, 6000),
    ("filipina", "Manila", 14.5995, 120.9842, 5000),
    ("filipina", "Cebu", 10.3157, 123.8854, 5000),
    ("filipina", "Davao", 7.1907, 125.4553, 4500),
    ("filipina", "Boracay", 11.9674, 121.9248, 4000),
    ("vietnam", "Hanoi", 21.0285, 105.8542, 5000),
    ("vietnam", "Kota Ho Chi Minh", 10.7769, 106.7009, 5000),
    ("vietnam", "Da Nang", 16.0544, 108.2022, 5000),
    ("vietnam", "Nha Trang", 12.2388, 109.1967, 4500),
    ("vietnam", "Phu Quoc", 10.2899, 103.9840, 5000),
    ("kamboja", "Phnom Penh", 11.5564, 104.9282, 4500),
    ("kamboja", "Siem Reap", 13.3671, 103.8448, 5000),
    ("kamboja", "Sihanoukville", 10.6253, 103.5234, 4500),
    ("laos", "Vientiane", 17.9757, 102.6331, 4500),
    ("laos", "Luang Prabang", 19.8856, 102.1349, 4500),
    ("laos", "Vang Vieng", 18.9235, 102.4442, 4000),
    ("myanmar", "Yangon", 16.8409, 96.1735, 4500),
    ("myanmar", "Mandalay", 21.9588, 96.0891, 4500),
    ("myanmar", "Bagan", 21.1717, 94.8585, 5000),
    ("brunei", "Bandar Seri Begawan", 4.9031, 114.9398, 5000),
    ("timorleste", "Dili", -8.5569, 125.5603, 6000),
]


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def cfg_val(name, default=""):
    v = os.environ.get(name, "").strip()
    if v:
        return v
    for path in CFG_CANDIDATES:
        try:
            txt = path.read_text(encoding="utf-8")
        except Exception:
            continue
        m = re.search(name + r"\s*:\s*['\"]([^'\"]*)['\"]", txt)
        if m and m.group(1).strip():
            return m.group(1).strip()
    return default


def get_bytes(url, timeout=35, headers=None, tries=2):
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            time.sleep(1.2 * (i + 1))
    print("  ! gagal", url.split("?")[0][:100], "->", repr(last)[:110], file=sys.stderr)
    return None


def get_json(url, timeout=35, headers=None, data=None, tries=2):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        h.update(headers)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8", "replace")
                if not raw.strip():
                    return None
                return json.loads(raw)
        except Exception as e:  # noqa
            last = e
            time.sleep(1.2 * (i + 1))
    print("  ! gagal", url.split("?")[0][:90], "->", repr(last)[:110], file=sys.stderr)
    return None


_LAST_OVERPASS = [0.0]


def overpass(query):
    data = urllib.parse.urlencode({"data": query}).encode()
    for mi, mirror in enumerate(OVERPASS_MIRRORS):
        attempts = 4 if mi == 0 else 2
        for attempt in range(attempts):
            wait = 4.0 - (time.time() - _LAST_OVERPASS[0])
            if wait > 0:
                time.sleep(wait)
            _LAST_OVERPASS[0] = time.time()
            try:
                req = urllib.request.Request(mirror, data=data, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=25) as r:
                    txt = r.read().decode("utf-8", "replace")
                if txt.lstrip().startswith("{"):
                    d = json.loads(txt)
                    if "elements" in d:
                        return d["elements"]
                print("  ! mirror", mirror.split("//")[1].split("/")[0], "jawaban bukan JSON", file=sys.stderr)
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(4 + attempt * 2)
                    continue
                print("  ! mirror", mirror.split("//")[1].split("/")[0], "HTTP", e.code, file=sys.stderr)
            except Exception as e:  # noqa
                print("  ! mirror", mirror.split("//")[1].split("/")[0], repr(e)[:70], file=sys.stderr)
            break
    return None


def sq(s):
    return str(s or "").strip()


def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# 1. Hotel: OpenStreetMap Overpass API
# ---------------------------------------------------------------------------
def tier_of(tags, name):
    stars = tags.get("stars") or tags.get("hotel:stars")
    try:
        if stars is not None and float(str(stars).split(";")[0]) >= 4:
            return "mewah"
        if stars is not None and float(str(stars).split(";")[0]) == 3:
            return "sedang"
    except Exception:
        pass
    low = name.lower()
    if any(w in low for w in ("hostel", "capsule", "guesthouse", "guest house", "homestay", "backpack")):
        return "hemat"
    if any(w in low for w in ("grand", "luxury", "resort", "palace", "marriott", "hilton", "hyatt", "sheraton", "intercontinental", "shangri", "westin", "ritz", "four seasons", "sofitel", "novotel", "pullman")):
        return "mewah"
    return "sedang"


def amen_of(tags):
    out = []
    if sq(tags.get("internet_access")) not in ("", "no"):
        out.append("WiFi")
    if tags.get("swimming_pool") in ("yes", "outdoor", "indoor") or "pool" in str(tags.get("leisure", "")):
        out.append("Kolam renang")
    if tags.get("spa") == "yes":
        out.append("Spa")
    if tags.get("restaurant") == "yes" or tags.get("amenity") == "restaurant":
        out.append("Restoran")
    if tags.get("bar") == "yes":
        out.append("Bar")
    if tags.get("wheelchair") == "yes":
        out.append("Akses kursi roda")
    if tags.get("parking") == "yes" or tags.get("amenity") == "parking":
        out.append("Parkir")
    if tags.get("air_conditioning") == "yes" or tags.get("room:air_conditioning") in ("yes", "central"):
        out.append("AC")
    return ", ".join(out) if out else "Data OpenStreetMap"


def address_of(tags):
    parts = [sq(tags.get("addr:housenumber")), sq(tags.get("addr:street")), sq(tags.get("addr:city"))]
    return " ".join(p for p in parts if p)


def sync_hotels(cities=None):
    cities = cities or CITIES
    hotels, seen = [], set()
    for idx, (country, city, lat, lng, radius) in enumerate(cities, 1):
        q = ('[out:json][timeout:25];node["tourism"="hotel"](around:%d,%.5f,%.5f);'
             'out center 30;' % (radius, lat, lng))
        els = overpass(q)
        got = 0
        if els:
            for e in els:
                tags = e.get("tags") or {}
                name = sq(tags.get("name") or tags.get("name:en"))
                if not name:
                    continue
                key = name.lower() + "|" + city.lower()
                if key in seen:
                    continue
                seen.add(key)
                lat2 = e.get("lat") or (e.get("center") or {}).get("lat")
                lng2 = e.get("lon") or (e.get("center") or {}).get("lon")
                addr = address_of(tags)
                desc = sq(tags.get("description:en")) or sq(tags.get("description")) or ("Hotel di " + city + " dari data OpenStreetMap.")
                if addr:
                    desc += " Alamat: " + addr + "."
                hotels.append({
                    "id": "osm-%s-%s" % (e.get("type", "n"), e.get("id")),
                    "name": name,
                    "city": city,
                    "country": country,
                    "tier": tier_of(tags, name),
                    "desc": desc[:300],
                    "amen": amen_of(tags),
                    "src": "osm",
                    "lat": lat2,
                    "lng": lng2,
                    "website": sq(tags.get("website") or tags.get("contact:website")),
                })
                got += 1
                if got >= 14:
                    break
        print("hotel %2d/%d %-28s %-22s +%d (total %d)" % (idx, len(cities), country, city, got, len(hotels)), flush=True)
        time.sleep(1.0)
    return hotels


# ---------------------------------------------------------------------------
# 2. Budaya: Wikipedia + Wikidata + Wikimedia Commons
# ---------------------------------------------------------------------------
def wikipedia_summary(lang, title):
    url = "https://%s.wikipedia.org/api/rest_v1/page/summary/%s" % (lang, urllib.parse.quote(title.replace(" ", "_")))
    d = get_json(url, timeout=20)
    if isinstance(d, dict) and d.get("extract") and d.get("type") != "https://mediawiki.org/wiki/HyperSwitch/errors/not_found":
        return d
    return None


def commons_image_url(filename, width=1000):
    if not filename:
        return ""
    if filename.lower().endswith((".svg", ".ogv", ".webm", ".pdf")):
        return ""
    url = ("https://commons.wikimedia.org/w/api.php?action=query&titles=File:%s"
           "&prop=imageinfo&iiprop=url&iiurlwidth=%d&format=json" % (urllib.parse.quote(filename), width))
    d = get_json(url)
    try:
        pages = d["query"]["pages"]
        p = next(iter(pages.values()))
        ii = p["imageinfo"][0]
        return ii.get("thumburl") or ii.get("url") or ""
    except Exception:
        return ""


def commons_category(cat, limit=4):
    url = ("https://commons.wikimedia.org/w/api.php?action=query&generator=categorymembers"
           "&gcmtitle=Category:%s&gcmtype=file&gcmlimit=%d&prop=imageinfo&iiprop=url|extmetadata"
           "&iiurlwidth=900&format=json" % (urllib.parse.quote(cat), limit * 2))
    d = get_json(url)
    out = []
    try:
        pages = d["query"]["pages"]
        for p in pages.values():
            title = p.get("title", "")
            if not title.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                continue
            ii = (p.get("imageinfo") or [{}])[0]
            u = ii.get("thumburl") or ii.get("url")
            if not u:
                continue
            meta = ii.get("extmetadata") or {}
            out.append({
                "url": u,
                "title": title.replace("File:", "")[:90],
                "artist": sq((meta.get("Artist") or {}).get("value", "")).replace("\n", " ")[:80],
            })
            if len(out) >= limit:
                break
    except Exception:
        pass
    return out


def wikidata_entity(qid):
    url = ("https://www.wikidata.org/w/api.php?action=wbgetentities&ids=%s"
           "&props=labels|claims&languages=id|en&format=json" % qid)
    d = get_json(url)
    try:
        return d["entities"][qid]
    except Exception:
        return None


def claim_ids(ent, prop):
    ids = []
    try:
        for c in ent["claims"].get(prop, []):
            dv = c.get("mainsnak", {}).get("datavalue", {})
            v = dv.get("value")
            if isinstance(v, dict) and v.get("id"):
                ids.append(v["id"])
    except Exception:
        pass
    return ids


def labels_for(ids):
    if not ids:
        return []
    url = ("https://www.wikidata.org/w/api.php?action=wbgetentities&ids=%s"
           "&props=labels&languages=id|en&format=json" % "|".join(ids[:12]))
    d = get_json(url)
    out = []
    try:
        for qid in ids[:12]:
            ent = d["entities"][qid]
            lab = (ent.get("labels") or {}).get("id") or (ent.get("labels") or {}).get("en")
            if lab and lab.get("value"):
                out.append(lab["value"])
    except Exception:
        pass
    return out


def sync_culture():
    culture = {}
    for key, qid, en_name, wp_titles, commons_cats in CULTURE:
        print("budaya", key, "...", flush=True)
        summary = None
        for lang, title in (("id", wp_titles[0]), ("en", wp_titles[1])):
            summary = wikipedia_summary(lang, title)
            if summary:
                break
        ent = wikidata_entity(qid)
        langs = labels_for(claim_ids(ent, "P37")) if ent else []
        currencies = labels_for(claim_ids(ent, "P38")) if ent else []
        image = ""
        gallery = []
        for cat in commons_cats:
            gallery = commons_category(cat, 4)
            if gallery:
                break
        if ent:
            try:
                dv = ent["claims"]["P18"][0]["mainsnak"]["datavalue"]["value"]
                if isinstance(dv, str):
                    image = commons_image_url(dv, 1000)
            except Exception:
                pass
        if not image and summary:
            image = (summary.get("originalimage") or {}).get("source") or (summary.get("thumbnail") or {}).get("source") or ""
        if not image and gallery:
            image = gallery[0]["url"]
        if image and image.startswith("http://"):
            image = "https://" + image[len("http://"):]
        for g in gallery:
            if g["url"].startswith("http://"):
                g["url"] = "https://" + g["url"][len("http://"):]
        if not summary and not gallery and not langs:
            print("  ! data budaya kosong untuk", key, file=sys.stderr)
            continue
        culture[key] = {
            "qid": qid,
            "title": (summary or {}).get("title") or wp_titles[1],
            "extract": (summary or {}).get("extract") or "",
            "image": image,
            "gallery": gallery,
            "langs": langs,
            "currencies": currencies,
            "wiki": ((summary or {}).get("content_urls") or {}).get("desktop", {}).get("page")
                    or "https://%s.wikipedia.org/wiki/%s" % ((summary or {}).get("lang") or ("id" if summary else "en"), urllib.parse.quote(wp_titles[0])),
            "source": "Wikipedia + Wikidata + Wikimedia Commons",
        }
    return culture


# ---------------------------------------------------------------------------
# 3. World Bank API: populasi, PDB, PDB per kapita, harapan hidup, internet, wisatawan
# ---------------------------------------------------------------------------
def sync_worldbank():
    codes = ";".join(c[2] for c in COUNTRIES)
    inds = ";".join(WB_INDICATORS.keys())
    url = ("https://api.worldbank.org/v2/country/%s/indicator/%s?format=json&per_page=1000&date=2020:2026&source=2"
           % (codes, inds))
    d = get_json(url, timeout=40)
    if not isinstance(d, list) or len(d) < 2 or not isinstance(d[1], list):
        print("  ! World Bank tidak mengembalikan data", file=sys.stderr)
        return None
    out = {}
    for row in d[1]:
        if not isinstance(row, dict):
            continue
        key = ISO3_KEY.get(sq((row.get("countryiso3code") or "")).upper())
        ind = (row.get("indicator") or {}).get("id")
        field = WB_INDICATORS.get(ind)
        val = row.get("value")
        if not key or not field or val is None:
            continue
        try:
            year = int(row.get("date"))
        except Exception:
            continue
        slot = out.setdefault(key, {})
        cur = slot.get(field)
        if not cur or year >= cur.get("year", 0):
            v = float(val)
            if field in ("population", "touristArrivals"):
                v = int(round(v))
            elif field == "gdp":
                v = int(round(v))
            else:
                v = round(v, 1)
            slot[field] = {"value": v, "year": year}
    print("worldbank:", ", ".join("%s=%d indikator" % (k, len(v)) for k, v in out.items()), flush=True)
    return out or None


# ---------------------------------------------------------------------------
# 4. UNESCO World Heritage: daftar resmi (XML)
# ---------------------------------------------------------------------------
def sync_unesco():
    raw = get_bytes("https://whc.unesco.org/en/list/xml/", timeout=60, tries=2)
    if not raw:
        return None
    try:
        root = ET.fromstring(raw)
    except Exception as e:
        print("  ! UNESCO XML tidak bisa dibaca:", repr(e), file=sys.stderr)
        return None
    asean_iso = set(ISO2_KEY.keys())
    out = {}
    for r in root.findall("row"):
        def g(tag):
            return sq(r.findtext(tag))
        isos = [x.strip().lower() for x in g("iso_code").split(",") if x.strip()]
        hit = [x for x in isos if x in asean_iso]
        if not hit:
            continue
        try:
            year = int(g("date_inscribed")[:4])
        except Exception:
            year = 0
        site = {
            "id": g("id_number") or g("unique_number"),
            "name": strip_html(g("site")),
            "year": year,
            "category": g("category") or "Cultural",
            "danger": g("danger") == "1",
            "url": g("http_url"),
            "image": g("image_url"),
            "desc": strip_html(g("short_description"))[:260],
            "shared": len(set(isos) & asean_iso) > 1,
        }
        for iso in hit:
            key = ISO2_KEY[iso]
            out.setdefault(key, []).append(site)
    for key in out:
        out[key].sort(key=lambda x: (x.get("year") or 9999, x.get("name") or ""))
    total = sum(len(v) for v in out.values())
    print("unesco:", total, "entri di", len(out), "negara", flush=True)
    return out or None


# ---------------------------------------------------------------------------
# 5. AeroDataBox (RapidAPI): snapshot keberangkatan bandara utama (butuh kunci)
# ---------------------------------------------------------------------------
def aero_status(raw):
    s = str(raw or "").lower()
    if "cancel" in s:
        return "cancelled"
    if "delay" in s:
        return "delayed"
    if "board" in s:
        return "boarding"
    if any(x in s for x in ("depart", "arriv", "expect")):
        return "departed"
    return "scheduled"


def sync_flights(old=None):
    rapid_key = cfg_val("AERODATABOX_KEY")
    if not rapid_key:
        print("! AeroDataBox: AERODATABOX_KEY belum diisi; snapshot pesawat dilewati (data lama dipertahankan)", file=sys.stderr)
        return None
    old = old if isinstance(old, dict) else {}
    out = dict(old)
    headers = {"X-RapidAPI-Key": rapid_key, "X-RapidAPI-Host": "aerodatabox.p.rapidapi.com"}
    updated = 0
    for code, country, tz in FLIGHT_AIRPORTS:
        url = ("https://aerodatabox.p.rapidapi.com/flights/airports/iata/" + code +
               "?offsetMinutes=0&durationMinutes=720&direction=Departure&withCancelled=true"
               "&withCodeshared=false&withCargo=false&withDiversion=false&withPrivate=false&withLeg=false")
        d = get_json(url, timeout=35, headers=headers)
        if not isinstance(d, dict) or not isinstance(d.get("departures"), list):
            continue
        tzinfo = ZoneInfo(KEY_TZ.get(country, "Asia/Bangkok"))
        today = datetime.datetime.now(tzinfo).strftime("%Y-%m-%d")
        rows = []
        for x in d.get("departures", []):
            dep = (x or {}).get("departure") or {}
            arr = (x or {}).get("arrival") or {}
            local = dep.get("scheduledTimeLocal") or dep.get("scheduledTimeUtc") or {}
            date, hm = str(local.get("date", ""))[:10], str(local.get("time", ""))[:5]
            if date != today or len(hm) < 5:
                continue
            try:
                hh, mm = int(hm[:2]), int(hm[3:5])
            except Exception:
                continue
            dest = arr.get("airport") or {}
            rows.append({
                "time": hh * 60 + mm,
                "code": re.sub(r"\s+", "-", str((x or {}).get("number") or "—")),
                "airline": str(((x or {}).get("airline") or {}).get("name") or ""),
                "destCode": str(dest.get("iata") or "—"),
                "destCity": str(dest.get("municipalityName") or dest.get("name") or "—"),
                "status": aero_status((x or {}).get("status")),
            })
        rows.sort(key=lambda r: r["time"])
        out[code] = {"date": today, "at": now_iso(), "country": country, "rows": rows[:80]}
        updated += 1
        print("penerbangan", code, len(rows), "baris", flush=True)
        time.sleep(1.0)
    if not updated:
        return None
    return out


# ---------------------------------------------------------------------------
# 6. Terjemahan: Azure AI Translator F0 + MyMemory (cache frasa umum)
# ---------------------------------------------------------------------------
def translate_azure_batch(texts, to):
    key = cfg_val("AZURE_TRANSLATOR_KEY")
    region = cfg_val("AZURE_TRANSLATOR_REGION", "southeastasia")
    if not key:
        return None
    url = ("https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&from=%s&to=%s"
           % (TR_AZURE.get(TR_FROM, TR_FROM), TR_AZURE.get(to, to)))
    body = json.dumps([{"Text": t} for t in texts]).encode("utf-8")
    d = get_json(url, timeout=35, data=body, headers={
        "Content-Type": "application/json",
        "Ocp-Apim-Subscription-Key": key,
        "Ocp-Apim-Subscription-Region": region,
    }, tries=1)
    try:
        return [x["translations"][0]["text"] for x in d]
    except Exception:
        return None


def translate_mymemory(text, to):
    params = {"q": text, "langpair": TR_FROM + "|" + to}
    email = cfg_val("MYMEMORY_EMAIL")
    if email:
        params["de"] = email
    d = get_json("https://api.mymemory.translated.net/get?" + urllib.parse.urlencode(params), timeout=25, tries=1)
    try:
        if int(d.get("responseStatus")) != 200:
            return None
        out = sq((d.get("responseData") or {}).get("translatedText"))
        if not out or "MYMEMORY WARNING" in out.upper():
            return None
        return out
    except Exception:
        return None


def norm_tr(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def sync_translate(old_cache=None):
    cache = dict(old_cache or {})
    azure_ok = bool(cfg_val("AZURE_TRANSLATOR_KEY"))
    got_azure = got_mm = 0
    for to in TR_TARGETS:
        if azure_ok:
            outs = translate_azure_batch(TR_PHRASES, to)
            if outs and len(outs) == len(TR_PHRASES):
                for src, txt in zip(TR_PHRASES, outs):
                    if sq(txt):
                        cache[TR_FROM + "|" + to + "|" + norm_tr(src)] = {"text": sq(txt), "source": "Azure AI Translator", "at": now_iso()}
                        got_azure += 1
                print("terjemahan azure", to, len(outs), flush=True)
                time.sleep(0.3)
                continue
            print("  ! Azure", to, "gagal; pakai MyMemory", file=sys.stderr)
        n = 0
        for src in TR_PHRASES:
            key = TR_FROM + "|" + to + "|" + norm_tr(src)
            if cache.get(key, {}).get("source") == "MyMemory" and cache[key].get("text"):
                n += 1
                continue
            txt = translate_mymemory(src, to)
            if txt:
                cache[key] = {"text": txt, "source": "MyMemory", "at": now_iso()}
                got_mm += 1
                n += 1
            time.sleep(0.25)
        print("terjemahan mymemory", to, n, flush=True)
    if not got_azure and not got_mm and not cache:
        return None
    print("terjemahan: azure=%d mymemory=%d total cache=%d" % (got_azure, got_mm, len(cache)), flush=True)
    return {"cache": cache, "from": TR_FROM, "targets": TR_TARGETS,
            "azureActive": azure_ok, "updatedAt": now_iso()}


# ---------------------------------------------------------------------------
# 7. Cuaca: Open-Meteo + Sunrise-Sunset.org
# ---------------------------------------------------------------------------
def meteo_iso_to_utc(local_iso, offset_hours):
    try:
        dt = datetime.datetime.strptime(local_iso[:19], "%Y-%m-%dT%H:%M:%S")
        dt = dt - datetime.timedelta(hours=float(offset_hours))
        return dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    except Exception:
        return ""


def sync_weather():
    keys = list(WX_POINTS.keys())
    lat = ",".join("%.5f" % WX_POINTS[k][0] for k in keys)
    lon = ",".join("%.5f" % WX_POINTS[k][1] for k in keys)
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon +
           "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,precipitation_probability" +
           "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset" +
           "&timezone=auto&forecast_days=1")
    d = get_json(url, timeout=40)
    if isinstance(d, dict):
        d = [d]
    if not isinstance(d, list) or len(d) < len(keys) or not isinstance(d[0], dict):
        print("  ! Open-Meteo tidak mengembalikan data", file=sys.stderr)
        return None
    out = {}
    stamp = now_iso()
    for i, key in enumerate(keys):
        item = d[i] or {}
        cur = item.get("current") or {}
        daily = item.get("daily") or {}
        if cur.get("temperature_2m") is None:
            continue
        off = item.get("utc_offset_seconds")
        off_h = off / 3600 if off is not None else 7
        sunrise = sunset = ""
        # Sunrise-Sunset.org (UTC ISO) untuk akurasi terbit/terbenam.
        lat0, lng0 = WX_POINTS[key]
        sd = get_json("https://api.sunrise-sunset.org/json?lat=%.5f&lng=%.5f&formatted=0" % (lat0, lng0), timeout=25, tries=1)
        try:
            res = sd.get("results") or {}
            sunrise = sq(res.get("sunrise"))
            sunset = sq(res.get("sunset"))
        except Exception:
            pass
        if not sunrise:
            sunrise = meteo_iso_to_utc(((daily.get("sunrise") or [""])[0]), off_h)
        if not sunset:
            sunset = meteo_iso_to_utc(((daily.get("sunset") or [""])[0]), off_h)
        out[key] = {
            "temp": cur.get("temperature_2m"),
            "feels": cur.get("apparent_temperature"),
            "hum": cur.get("relative_humidity_2m"),
            "wind": cur.get("wind_speed_10m"),
            "code": cur.get("weather_code"),
            "rain": cur.get("precipitation_probability"),
            "rainToday": (daily.get("precipitation_probability_max") or [None])[0],
            "tmax": (daily.get("temperature_2m_max") or [None])[0],
            "tmin": (daily.get("temperature_2m_min") or [None])[0],
            "sunrise": sunrise,
            "sunset": sunset,
            "offset": off_h,
            "timezone": sq(item.get("timezone")) or KEY_TZ.get(key, ""),
            "at": stamp,
            "source": "Open-Meteo + Sunrise-Sunset.org",
        }
        time.sleep(0.15)
    print("cuaca:", len(out), "negara", flush=True)
    return out or None


# ---------------------------------------------------------------------------
# 8. Waktu: IANA tzdata + Nager.Date (hari libur)
# ---------------------------------------------------------------------------
def tzdata_version():
    try:
        return importlib.metadata.version("tzdata")
    except Exception:
        pass
    for p in ("/usr/share/zoneinfo/tzdata.zi",):
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                first = f.readline().strip()
            if first.startswith("# version"):
                return first.replace("# version", "").strip()
        except Exception:
            pass
    return "sistem"


def sync_timezones():
    out = {}
    stamp = now_iso()
    for key, iso2, iso3, iana in COUNTRIES:
        try:
            zi = ZoneInfo(iana)
            now = datetime.datetime.now(zi)
            off = now.utcoffset()
            hours = off.total_seconds() / 3600 if off is not None else None
            dst = bool(now.dst() and now.dst().total_seconds())
            out[key] = {
                "iana": iana, "iso2": iso2,
                "offsetHours": round(hours, 2) if hours is not None else None,
                "abbr": now.tzname() or "", "dst": dst, "at": stamp,
            }
        except Exception as e:
            print("  ! zona", key, iana, repr(e), file=sys.stderr)
    return out or None


def sync_holidays(year=None):
    target = int(year or (time.gmtime().tm_year + 1))
    out = {}
    for key, iso2, iso3, iana in COUNTRIES:
        d = get_json("https://date.nager.at/api/v4/Holidays/%s/%d" % (iso2, target), timeout=25, tries=1)
        if not isinstance(d, list) or not d:
            # Nager.Date hanya mendukung sebagian negara; coba tahun berjalan bila tahun depan kosong.
            cur = time.gmtime().tm_year
            if target != cur:
                d = get_json("https://date.nager.at/api/v4/Holidays/%s/%d" % (iso2, cur), timeout=25, tries=1)
            used_year = cur if isinstance(d, list) and d else target
        else:
            used_year = target
        if not isinstance(d, list) or not d:
            continue
        items = []
        for h in d:
            if not isinstance(h, dict) or not h.get("date"):
                continue
            items.append({
                "date": str(h.get("date"))[:10],
                "name": sq(h.get("name")),
                "localName": sq(h.get("localName") or h.get("name")),
                "global": bool(h.get("global", h.get("nationalHoliday", True))),
                "types": h.get("types") or h.get("holidayTypes") or [],
            })
        items.sort(key=lambda x: x["date"])
        out[key] = {"code": iso2, "year": used_year, "items": items[:40], "count": len(items)}
        print("libur", key, used_year, len(items), flush=True)
        time.sleep(0.3)
    return out or None


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
ALL_SECTIONS = ["hotels", "culture", "worldbank", "unesco", "flights", "translate", "weather", "time"]


def main():
    args = sys.argv[1:]
    only = []
    if "--only" in args and args.index("--only") + 1 < len(args):
        only = [x.strip().lower() for x in args[args.index("--only") + 1].split(",") if x.strip()]
    alias = {"tz": "time", "timezones": "time", "holidays": "time", "translations": "translate", "flight": "flights", "wb": "worldbank", "world-bank": "worldbank"}
    only = [alias.get(x, x) for x in only]
    if not only or "all" in only:
        selected = ALL_SECTIONS
    else:
        selected = [s for s in ALL_SECTIONS if s in only]
        unknown = [s for s in only if s not in ALL_SECTIONS]
        if unknown:
            print("! bagian tidak dikenal:", ", ".join(unknown), file=sys.stderr)

    old = {}
    if OUT.exists():
        try:
            raw = OUT.read_text(encoding="utf-8")
            raw = raw[raw.index("{"): raw.rindex("}") + 1]
            old = json.loads(raw)
        except Exception:
            old = {}

    stamp = now_iso()
    sources = [
        "World Bank API", "UNESCO World Heritage Centre", "OpenStreetMap Overpass API",
        "AeroDataBox (RapidAPI)", "Azure AI Translator F0", "MyMemory Translation API",
        "Open-Meteo", "Sunrise-Sunset.org", "IANA tzdata", "Intl.DateTimeFormat", "Nager.Date",
        "Wikipedia", "Wikidata", "Wikimedia Commons",
    ]
    data = {
        "generatedAt": stamp,
        "sources": sources,
        "hotels": old.get("hotels", []),
        "culture": old.get("culture", {}),
        "worldbank": old.get("worldbank", {}),
        "unesco": old.get("unesco", {}),
        "translations": old.get("translations", {"cache": {}}),
        "flights": old.get("flights", {}),
        "weather": old.get("weather", {}),
        "timezones": old.get("timezones", {}),
        "holidays": old.get("holidays", {}),
        "updated": old.get("updated", {}),
    }
    # Kompatibilitas dengan versi lama sync-data.js.
    for legacy, section in (("hotelsUpdated", "hotels"), ("cultureUpdated", "culture")):
        if old.get(legacy) and section not in data["updated"]:
            data["updated"][section] = old[legacy]

    if "hotels" in selected:
        cities = CITIES
        if "--capitals" in args:
            picked, seen_c = [], set()
            for c in CITIES:
                if c[0] not in seen_c:
                    seen_c.add(c[0])
                    picked.append(c)
            cities = picked
        if "--limit" in args and args.index("--limit") + 1 < len(args):
            cities = cities[:int(args[args.index("--limit") + 1])]
        hotels = sync_hotels(cities)
        if hotels:
            fresh_count = len(hotels)
            if "--capitals" in args or "--limit" in args:
                # Sinkron cepat sebagian kota: gabungkan dengan hotel lama, jangan hapus kota lain.
                merged = {h.get("id"): h for h in old.get("hotels", []) if isinstance(h, dict) and h.get("id")}
                for h in hotels:
                    merged[h["id"]] = h
                hotels = list(merged.values())
            data["hotels"] = hotels
            data["updated"]["hotels"] = stamp
            print("hotel tersinkron:", len(hotels), "total (ditarik ulang:", fresh_count, "dari", len(cities), "kota)")
        else:
            print("! tidak ada hotel yang berhasil ditarik; data lama dipertahankan", file=sys.stderr)
    if "culture" in selected:
        culture = sync_culture()
        if culture:
            data["culture"] = culture
            data["updated"]["culture"] = stamp
            print("budaya tersinkron:", len(culture), "negara")
        else:
            print("! tidak ada budaya yang berhasil ditarik; data lama dipertahankan", file=sys.stderr)
    if "worldbank" in selected:
        wb = sync_worldbank()
        if wb:
            data["worldbank"] = wb
            data["updated"]["worldbank"] = stamp
        else:
            print("! World Bank gagal; data lama dipertahankan", file=sys.stderr)
    if "unesco" in selected:
        un = sync_unesco()
        if un:
            data["unesco"] = un
            data["updated"]["unesco"] = stamp
        else:
            print("! UNESCO gagal; data lama dipertahankan", file=sys.stderr)
    if "flights" in selected:
        fl = sync_flights(old.get("flights"))
        if fl is not None:
            data["flights"] = fl
            if any(v.get("at", "").startswith(stamp[:10]) for v in fl.values() if isinstance(v, dict)):
                data["updated"]["flights"] = stamp
        else:
            print("! AeroDataBox dilewati/gagal; data lama dipertahankan", file=sys.stderr)
    if "translate" in selected:
        tr = sync_translate(((old.get("translations") or {}).get("cache") or {}))
        if tr:
            data["translations"] = tr
            data["updated"]["translate"] = stamp
        else:
            print("! terjemahan gagal; data lama dipertahankan", file=sys.stderr)
    if "weather" in selected:
        wx = sync_weather()
        if wx:
            data["weather"] = wx
            data["updated"]["weather"] = stamp
        else:
            print("! cuaca gagal; data lama dipertahankan", file=sys.stderr)
    if "time" in selected:
        tz = sync_timezones()
        if tz:
            data["timezones"] = tz
            data["updated"]["timezones"] = stamp
            print("zona waktu:", len(tz), "negara")
        hol = sync_holidays()
        if hol:
            data["holidays"] = hol
            data["updated"]["holidays"] = stamp
            print("hari libur:", len(hol), "negara")
        data["tzdataVersion"] = tzdata_version()

    # Kunci lama tetap ditulis agar konsumen versi sebelumnya tidak rusak.
    data["hotelsUpdated"] = data["updated"].get("hotels", old.get("hotelsUpdated", ""))
    data["cultureUpdated"] = data["updated"].get("culture", old.get("cultureUpdated", ""))

    body = ("/* NAVORA — data sinkronisasi API.\n"
            " * Dibuat otomatis oleh tools/sync_navora.py pada " + data["generatedAt"] + ".\n"
            " * Sumber: World Bank (CC BY 4.0), UNESCO World Heritage Centre, OpenStreetMap (ODbL),\n"
            " * AeroDataBox (RapidAPI), Azure AI Translator F0, MyMemory, Open-Meteo, Sunrise-Sunset.org,\n"
            " * IANA tzdata, Intl.DateTimeFormat, Nager.Date, Wikipedia (CC BY-SA), Wikimedia Commons, Wikidata (CC0).\n"
            " */\n"
            "window.NAVORA_SYNC = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")
    OUT.write_text(body, encoding="utf-8")
    print("tulis", OUT, len(body), "byte")


if __name__ == "__main__":
    main()
