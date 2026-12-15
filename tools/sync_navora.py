#!/usr/bin/env python3
"""NAVORA — sinkronisasi data dari API gratis.

Sumber:
  1. OpenStreetMap Overpass API  -> hotel di kota-kota ASEAN (ODbL)
  2. Wikipedia (REST summary)    -> ringkasan budaya tiap negara
  3. Wikidata API                -> bahasa resmi, mata uang, gambar
  4. Wikimedia Commons API       -> foto budaya tiap negara

Hasil ditulis ke files/navora/sync-data.js (window.NAVORA_SYNC).
Dijalankan manual atau oleh workflow .github/workflows/navora-sync.yml.

Pemakaian:
  python3 files/sync_navora.py                 # semua
  python3 files/sync_navora.py --only culture  # hanya budaya
  python3 files/sync_navora.py --only hotels   # hanya hotel
"""
import json, pathlib, sys, time, urllib.parse, urllib.request, urllib.error

UA = "NAVORA-sync/1.0 (https://github.com/hafsahrafiqahdigiss-afk/Navora-Asean; contact: nav-ora)"
ROOT = pathlib.Path(__file__).resolve().parent
# Dua tata letak: folder kerja (files/navora) atau repo (index.html di akar, skrip di tools/).
if (ROOT / "navora").is_dir():
    OUT = ROOT / "navora" / "sync-data.js"
elif (ROOT / "index.html").exists():
    OUT = ROOT / "sync-data.js"
elif (ROOT.parent / "index.html").exists():
    OUT = ROOT.parent / "sync-data.js"
else:
    OUT = ROOT.parent / "navora" / "sync-data.js"

OVERRIDE_MIRRORS = [
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]

# label negara = kunci COUNTRIES di app.js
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
    # (negara, kota, lat, lng, radius meter)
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
                return json.loads(raw)
        except Exception as e:  # noqa
            last = e
            time.sleep(1.2 * (i + 1))
    print("  ! gagal", url.split("?")[0][:90], "->", repr(last)[:110], file=sys.stderr)
    return None


_LAST_OVERPASS = [0.0]


def overpass(query):
    data = urllib.parse.urlencode({"data": query}).encode()
    for mi, mirror in enumerate(OVERRIDE_MIRRORS):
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
                    # mirror utama membatasi laju; tunggu lalu coba lagi
                    time.sleep(4 + attempt * 2)
                    continue
                print("  ! mirror", mirror.split("//")[1].split("/")[0], "HTTP", e.code, file=sys.stderr)
            except Exception as e:  # noqa
                print("  ! mirror", mirror.split("//")[1].split("/")[0], repr(e)[:70], file=sys.stderr)
            break
    return None


def sq(s):
    return str(s or "").strip()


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
            p18 = claim_ids(ent, "P18")
            if p18:
                # P18 value is a string filename, claim_ids only returns dict ids -> re-read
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


def main():
    only = ""
    args = sys.argv[1:]
    if "--only" in args and args.index("--only") + 1 < len(args):
        only = args[args.index("--only") + 1]
    old = {}
    if OUT.exists():
        try:
            raw = OUT.read_text(encoding="utf-8")
            raw = raw[raw.index("{"): raw.rindex("}") + 1]
            old = json.loads(raw)
        except Exception:
            old = {}
    data = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sources": ["OpenStreetMap Overpass API", "AeroDataBox (RapidAPI)", "Wikipedia", "Wikimedia Commons",
                     "Wikidata", "Azure AI Translator F0", "Open-Meteo", "IANA Time Zone", "Sunrise-Sunset.org"],
        "hotels": old.get("hotels", []),
        "culture": old.get("culture", {}),
        "hotelsUpdated": old.get("hotelsUpdated", ""),
        "cultureUpdated": old.get("cultureUpdated", ""),
    }
    if only in ("", "hotels"):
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
            data["hotels"] = hotels
            data["hotelsUpdated"] = data["generatedAt"]
            print("hotel tersinkron:", len(hotels))
        else:
            print("! tidak ada hotel yang berhasil ditarik; data lama dipertahankan", file=sys.stderr)
    if only in ("", "culture"):
        culture = sync_culture()
        if culture:
            data["culture"] = culture
            data["cultureUpdated"] = data["generatedAt"]
            print("budaya tersinkron:", len(culture), "negara")
        else:
            print("! tidak ada budaya yang berhasil ditarik; data lama dipertahankan", file=sys.stderr)
    body = ("/* NAVORA — data sinkronisasi API.\n"
            " * Dibuat otomatis oleh files/sync_navora.py pada " + data["generatedAt"] + ".\n"
            " * Sumber: OpenStreetMap (ODbL) untuk hotel; Wikipedia (CC BY-SA),\n"
            " * Wikimedia Commons, dan Wikidata (CC0) untuk budaya.\n"
            " */\n"
            "window.NAVORA_SYNC = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")
    OUT.write_text(body, encoding="utf-8")
    print("tulis", OUT, len(body), "byte")


if __name__ == "__main__":
    main()
