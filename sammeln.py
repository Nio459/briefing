#!/usr/bin/env python3
"""
Sammelt jeden Morgen die Rohdaten für das Briefing → data/rohdaten.json
Nur Standardbibliothek, damit es überall ohne Installation läuft (GitHub Actions, Claude-Cloud).

  python3 sammeln.py            # alles sammeln
  python3 sammeln.py --schnell  # ohne Nachrichten je Wert (zum Testen)
"""
import datetime as dt
import email.utils
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HIER = os.path.dirname(os.path.abspath(__file__))
ZIEL = os.path.join(HIER, "data", "rohdaten.json")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
JETZT = dt.datetime.now(dt.timezone.utc)
FENSTER_H = 36          # Nachrichten der letzten 36 Stunden

# ---------------------------------------------------------------- Kurse (CNBC)
# id, Anzeigename, Gruppe, CNBC-Symbol
WERTE = [
    ("SPX", "S&P 500", "index", ".SPX"), ("NDX", "Nasdaq 100", "index", ".NDX"), ("DJI", "Dow Jones", "index", ".DJI"),
    ("DAX", "DAX", "index", ".GDAXI"), ("SX5E", "Euro Stoxx 50", "index", ".STOXX50E"),
    ("VWCE", "FTSE All-World (ETF)", "index", "VWCE-DE"), ("URTH", "MSCI World (ETF)", "index", "URTH"), ("VIX", "VIX Angstindex", "index", ".VIX"),
    ("US10Y", "US-Anleihe 10 J.", "zins", "US10Y"), ("US2Y", "US-Anleihe 2 J.", "zins", "US2Y"), ("DE10Y", "Bundesanleihe 10 J.", "zins", "DE10Y"),
    ("EURUSD", "Euro / Dollar", "fx", "EUR="), ("GOLD", "Gold", "rohstoff", "@GC.1"), ("BRENT", "Öl (Brent)", "rohstoff", "@LCO.1"), ("BTC", "Bitcoin", "rohstoff", "BTC.CM="),
    ("AAPL", "Apple", "us", "AAPL"), ("MSFT", "Microsoft", "us", "MSFT"), ("NVDA", "Nvidia", "us", "NVDA"), ("AMZN", "Amazon", "us", "AMZN"),
    ("GOOGL", "Alphabet", "us", "GOOGL"), ("META", "Meta", "us", "META"), ("TSLA", "Tesla", "us", "TSLA"), ("AVGO", "Broadcom", "us", "AVGO"),
    ("AMD", "AMD", "us", "AMD"), ("MU", "Micron", "us", "MU"), ("TSM", "TSMC", "us", "TSM"), ("IONQ", "IonQ", "us", "IONQ"), ("RGTI", "Rigetti", "us", "RGTI"),
    ("TILE", "Interface", "us", "TILE"), ("JPM", "JPMorgan", "us", "JPM"), ("LLY", "Eli Lilly", "us", "LLY"), ("NVO", "Novo Nordisk", "us", "NVO"),
    ("SAP", "SAP", "eu", "SAP-DE"), ("SIE", "Siemens", "eu", "SIE-DE"), ("DTE", "Deutsche Telekom", "eu", "DTE-DE"), ("ALV", "Allianz", "eu", "ALV-DE"),
    ("RHM", "Rheinmetall", "eu", "RHM-DE"), ("IFX", "Infineon", "eu", "IFX-DE"), ("ENR", "Siemens Energy", "eu", "ENR-DE"), ("VOW3", "Volkswagen", "eu", "VOW3-DE"),
    ("MBG", "Mercedes-Benz", "eu", "MBG-DE"), ("AIR", "Airbus", "eu", "AIR-FR"), ("MC", "LVMH", "eu", "MC-FR"), ("ASML", "ASML", "eu", "ASML-NL"), ("SU", "Schneider Electric", "eu", "SU-FR"),
]
# Suchbegriff für Nachrichten je Einzelwert
# Suchbegriff je Einzelwert + Muster, das in der Überschrift vorkommen muss (sonst zu viele Fehltreffer)
SUCHNAME = {
    "AAPL": ("Apple", r"\bapple\b"), "MSFT": ("Microsoft", r"microsoft"), "NVDA": ("Nvidia", r"nvidia"),
    "AMZN": ("Amazon", r"amazon|\baws\b"), "GOOGL": ("Alphabet Google", r"alphabet|google"), "META": ("Meta Platforms", r"\bmeta\b|facebook|instagram"),
    "TSLA": ("Tesla", r"tesla"), "AVGO": ("Broadcom", r"broadcom"), "AMD": ("AMD chips", r"\bamd\b|advanced micro"),
    "MU": ("Micron", r"micron"), "TSM": ("TSMC", r"tsmc|taiwan semiconductor"), "IONQ": ("IonQ", r"ionq"), "RGTI": ("Rigetti", r"rigetti"),
    "TILE": ("Interface Inc", r"interface inc|interface,? inc|\btile\b|carpet tile"), "JPM": ("JPMorgan", r"jpmorgan|jp morgan|dimon"),
    "LLY": ("Eli Lilly", r"lilly"), "NVO": ("Novo Nordisk", r"novo nordisk|wegovy|ozempic"),
    "SAP": ("SAP Software", r"\bsap\b"), "SIE": ("Siemens", r"siemens(?! energy)"), "DTE": ("Deutsche Telekom", r"telekom|t-mobile"),
    "ALV": ("Allianz", r"allianz"), "RHM": ("Rheinmetall", r"rheinmetall"), "IFX": ("Infineon", r"infineon"),
    "ENR": ("Siemens Energy", r"siemens energy"), "VOW3": ("Volkswagen", r"volkswagen|\bvw\b"), "MBG": ("Mercedes-Benz", r"mercedes"),
    "AIR": ("Airbus", r"airbus"), "MC": ("LVMH", r"lvmh|louis vuitton|arnault"), "ASML": ("ASML", r"\basml\b"),
    "SU": ("Schneider Electric", r"schneider electric"),
}
EU_WERTE = {"SAP", "SIE", "DTE", "ALV", "RHM", "IFX", "ENR", "VOW3", "MBG", "AIR", "MC", "ASML", "SU"}

# ---------------------------------------------------------------- Nachrichtenquellen
# Verlässliche Quellen (siehe QUELLEN.md). Reuters/AP bieten keine RSS mehr → über Google-News-Suche, auf die Seite beschränkt.
def gnews(q, sprache="en"):
    if sprache == "de":
        return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "de", "gl": "DE", "ceid": "DE:de"})
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"})

FEEDS = [
    # name, url, kategorie, sprache
    ("Reuters", gnews("site:reuters.com/world when:1d"), "welt", "en"),
    ("AP", gnews("site:apnews.com/article world when:1d"), "welt", "en"),
    ("Tagesschau", "https://www.tagesschau.de/infoservices/alle-meldungen-100~rss2.xml", "welt", "de"),
    ("DW", "https://rss.dw.com/xml/rss-en-world", "welt", "en"),
    ("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml", "welt", "en"),
    ("Reuters", gnews("(site:reuters.com/markets OR site:reuters.com/business) when:1d"), "markt", "en"),
    ("AP", gnews("site:apnews.com/article (stocks OR economy OR fed OR tariffs) when:1d"), "markt", "en"),
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258", "markt", "en"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "markt", "en"),
    ("BBC", "https://feeds.bbci.co.uk/news/business/rss.xml", "markt", "en"),
    ("DW", "https://rss.dw.com/xml/rss-en-bus", "markt", "en"),
    ("Handelsblatt", "https://feeds.cms.handelsblatt.com/finanzen", "markt", "de"),
    ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml", "zentralbank", "en"),
    ("EZB", "https://www.ecb.europa.eu/rss/press.html", "zentralbank", "en"),
]
# Quellen, die Google News im Titel/als <source> zurückgibt → Kurzname
QUELLNAMEN = {"reuters": "Reuters", "associated press": "AP", "ap news": "AP", "cnbc": "CNBC", "marketwatch": "MarketWatch",
              "handelsblatt": "Handelsblatt", "bbc": "BBC", "dw": "DW", "deutsche welle": "DW", "tagesschau": "Tagesschau",
              "financial times": "FT", "wall street journal": "WSJ", "the wall street journal": "WSJ", "bloomberg": "Bloomberg",
              "börsen-zeitung": "Börsen-Zeitung", "dw.com": "DW", "faz.net": "FAZ", "tagesschau.de": "Tagesschau", "handelsblatt.com": "Handelsblatt", "faz": "FAZ", "frankfurter allgemeine": "FAZ", "barron's": "Barron's"}
VERLAESSLICH = set(QUELLNAMEN.values()) | {"Federal Reserve", "EZB"}
MEINUNG = re.compile(r"/(opinion|opinions|kommentar|meinung|commentary|breakingviews)/|\b(opinion|kommentar|meinung|column)\b\s*[:|]", re.I)

# Themen per Stichwort – nur Vorsortierung; die Einordnung macht Claude
THEMEN = [
    ("Zinsen & Zentralbanken", r"\b(fed|federal reserve|fomc|powell|ecb|ezb|lagarde|rate (cut|hike)|interest rate|zins\w*|leitzins|bank of japan|boj)\b"),
    ("Inflation & Konjunktur", r"\b(inflation|cpi|pce|gdp|bip|recession|rezession|jobs report|payrolls|unemployment|arbeitslos\w*|pmi|ifo|konjunktur|wirtschaftswachstum)\b"),
    ("Handel & Zölle", r"\b(tariff\w*|zoll|zölle|trade (war|deal|talks)|handelsstreit|export controls?|exportkontroll\w*|sanction\w*|sanktion\w*)\b"),
    ("USA – China", r"\b(china|chinese|beijing|peking|xi jinping|taiwan)\b"),
    ("KI & Halbleiter", r"\b(nvidia|chip\w*|semiconductor\w*|halbleiter|tsmc|micron|ai\b|ki\b|artificial intelligence|künstliche intelligenz|openai|data cent\w*|rechenzentr\w*|quantum)\b"),
    ("Nahost & Öl", r"\b(iran|israel|gaza|saudi|opec|oil|öl\w*|brent|crude|hormuz|houthi\w*|libanon|lebanon)\b"),
    ("Russland – Ukraine", r"\b(russia\w*|russland|putin|ukrain\w*|kremlin|kreml|selenskyj|zelensky\w*|nato)\b"),
    ("Europa & Deutschland", r"\b(eu\b|european union|europäische union|brussels|brüssel|germany|deutschland|bundesregierung|merz|macron|france|frankreich|eurozone)\b"),
    ("US-Politik", r"\b(trump|white house|weißes haus|congress|kongress|senate|senat|shutdown|supreme court|republican\w*|democrat\w*)\b"),
]


def holen(url, timeout=25, versuche=2, kopf=None):
    for i in range(versuche):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", **(kopf or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                daten = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    import gzip
                    daten = gzip.decompress(daten)
                return daten
        except Exception as e:
            fehler = e
            time.sleep(1.5 * (i + 1))
    raise fehler


def zahl(s):
    if s is None:
        return None
    s = str(s).replace(",", "").replace("%", "").replace("+", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def kurse():
    sym = "|".join(w[3] for w in WERTE)
    url = ("https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=" + urllib.parse.quote(sym)
           + "&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json")
    q = json.loads(holen(url))["FormattedQuoteResult"]["FormattedQuote"]
    nach_sym = {x.get("symbol"): x for x in q}

    def verlauf(s):
        try:
            b = json.loads(holen("https://ts-api.cnbc.com/harmony/app/charts/1M.json?symbol=" + urllib.parse.quote(s)))["barData"]["priceBars"]
            return [[x["tradeTime"][:8], round(float(x["close"]), 4)] for x in b if x.get("close")]
        except Exception:
            return []

    with ThreadPoolExecutor(8) as ex:
        verl = dict(zip([w[3] for w in WERTE], ex.map(verlauf, [w[3] for w in WERTE])))

    aus = []
    for wid, name, gruppe, s in WERTE:
        x = nach_sym.get(s, {})
        kurs = zahl(x.get("last"))
        v = verl.get(s, [])
        if kurs is None and v:
            kurs = v[-1][1]
        e = dict(id=wid, name=name, gruppe=gruppe, kurs=kurs, waehrung=x.get("currencyCode") or ("%" if gruppe == "zins" else ""),
                 aend_pct=zahl(x.get("change_pct")), aend=zahl(x.get("change")), zeit=x.get("last_time"),
                 hoch52=zahl(x.get("yrhiprice")), tief52=zahl(x.get("yrloprice")), kgv=zahl(x.get("pe")),
                 marktkap=x.get("mktcapView"), voller_name=x.get("name"))
        if v and kurs:
            closes = [c for _, c in v]
            if e["aend"] is None and closes[-1]:          # fehlende Tagesveränderung aus dem Verlauf ergänzen
                e["aend"] = round(kurs - closes[-1], 4)
                e["aend_pct"] = round((kurs / closes[-1] - 1) * 100, 2)
            def seit(tage):
                return round((kurs / closes[-1 - tage] - 1) * 100, 2) if len(closes) > tage and closes[-1 - tage] else None
            jahr = str(JETZT.year)
            ytd_basis = next((c for d, c in reversed(v) if d[:4] < jahr), None)
            if gruppe == "zins":      # Renditen: Veränderung in Basispunkten statt Prozent
                def seit(tage):
                    return round((kurs - closes[-1 - tage]) * 100, 1) if len(closes) > tage else None
                ytd = round((kurs - ytd_basis) * 100, 1) if ytd_basis else None
                e["aend_bp"] = round(e["aend"] * 100, 1) if e["aend"] is not None else None
            else:
                ytd = round((kurs / ytd_basis - 1) * 100, 2) if ytd_basis else None
            e.update(w1=seit(5), m1=seit(21), m3=seit(63), ytd=ytd, einheit="bp" if gruppe == "zins" else "%",
                     verlauf=[c for _, c in v[-66:]])          # ca. 3 Monate für das Diagramm
        aus.append(e)
    return aus


def text(el, *namen):
    for n in namen:
        x = el.find(n)
        if x is not None and (x.text or "").strip():
            return x.text.strip()
    return ""


def datum(s):
    if not s:
        return None
    try:
        d = email.utils.parsedate_to_datetime(s)
    except Exception:
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)


def sauber(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def feed(name, url, kategorie, sprache, max_n=30, fenster_h=FENSTER_H):
    try:
        roh = holen(url)
        wurzel = ET.fromstring(roh)
    except Exception as e:
        return [], f"{name}: {type(e).__name__}"
    items = wurzel.findall(".//item") or wurzel.findall(".//{http://www.w3.org/2005/Atom}entry") or wurzel.findall(".//{http://purl.org/rss/1.0/}item")
    aus = []
    for it in items:
        tag = lambda n: text(it, n, "{http://www.w3.org/2005/Atom}" + n, "{http://purl.org/rss/1.0/}" + n, "{http://purl.org/dc/elements/1.1/}" + n)
        titel = sauber(tag("title"))
        link = tag("link")
        if not link:
            l = it.find("{http://www.w3.org/2005/Atom}link")
            link = l.get("href") if l is not None else ""
        zeit = datum(tag("pubDate") or tag("published") or tag("updated") or tag("date"))
        quelle = name
        src = it.find("source")
        if src is not None and (src.text or "").strip():          # Google News: echte Quelle
            quelle = QUELLNAMEN.get(src.text.strip().lower(), src.text.strip())
            titel = re.sub(r"\s+-\s+[^-]+$", "", titel)
        if not titel or not link:
            continue
        if zeit and (JETZT - zeit).total_seconds() > fenster_h * 3600:
            continue
        if MEINUNG.search(link) or MEINUNG.search(titel):
            continue
        aus.append(dict(quelle=quelle, titel=titel, link=link, zeit=zeit.isoformat() if zeit else None,
                        kategorie=kategorie, sprache=sprache, auszug=sauber(tag("description"))[:280],
                        verlaesslich=quelle in VERLAESSLICH))
        if len(aus) >= max_n:
            break
    return aus, None


def nachrichten():
    fehler = []
    with ThreadPoolExecutor(8) as ex:
        ergebnisse = list(ex.map(lambda f: feed(*f), FEEDS))
    alle, gesehen = [], set()
    for liste, f in ergebnisse:
        if f:
            fehler.append(f)
        for n in liste:
            key = re.sub(r"\W+", "", n["titel"].lower())[:80]
            if key in gesehen:
                continue
            gesehen.add(key)
            alle.append(n)
    alle.sort(key=lambda n: n["zeit"] or "", reverse=True)
    for i, n in enumerate(alle):
        n["id"] = f"n{i}"
    return alle, fehler


def themen(alle):
    aus = []
    for name, muster in THEMEN:
        rx = re.compile(muster, re.I)
        treffer = [n for n in alle if rx.search(n["titel"] + " " + n.get("auszug", ""))]
        quellen = sorted({n["quelle"] for n in treffer})
        aus.append(dict(name=name, anzahl=len(treffer), quellen=quellen, bestaetigt=len(quellen) >= 2,
                        artikel=[n["id"] for n in treffer[:12]]))
    return sorted(aus, key=lambda t: -t["anzahl"])


SEITEN = "(site:reuters.com OR site:apnews.com OR site:cnbc.com OR site:marketwatch.com OR site:handelsblatt.com OR site:bbc.com OR site:dw.com)"
SEITEN_DE = "(site:handelsblatt.com OR site:tagesschau.de OR site:dw.com OR site:boersen-zeitung.de OR site:faz.net)"
UNBRAUCHBAR = re.compile(r"stock (price|quote)|all content on this topic|latest news$|breakingviews|commentary|^\W*[A-Z.]+ - \|", re.I)

def wert_nachrichten():
    jobs = []
    for wid, (name, _) in SUCHNAME.items():
        jobs.append((wid, gnews(f'"{name.split()[0] if wid != "TILE" else name}" {SEITEN} when:3d'), "en"))
        if wid in EU_WERTE:
            jobs.append((wid, gnews(f'"{name.split()[0]}" {SEITEN_DE} when:3d', "de"), "de"))
    def eins(job):
        wid, url, sprache = job
        liste, _ = feed("Google News", url, "wert", sprache, max_n=12, fenster_h=72)
        rx = re.compile(SUCHNAME[wid][1], re.I)
        return wid, [dict(quelle=n["quelle"], titel=n["titel"], link=n["link"], zeit=n["zeit"]) for n in liste
                     if rx.search(n["titel"]) and not UNBRAUCHBAR.search(n["titel"]) and n["quelle"] in VERLAESSLICH]
    aus = {}
    with ThreadPoolExecutor(4) as ex:
        for wid, liste in ex.map(eins, jobs):
            alt = aus.setdefault(wid, [])
            titel = {re.sub(r"\W+", "", x["titel"].lower()) for x in alt}
            alt.extend(x for x in liste if re.sub(r"\W+", "", x["titel"].lower()) not in titel)
    for wid in aus:
        aus[wid] = sorted(aus[wid], key=lambda n: n["zeit"] or "", reverse=True)[:6]
    return aus


def prognosemaerkte():
    """Polymarket: echte Wetten mit Geld → vom Markt eingeschätzte Wahrscheinlichkeiten."""
    tags = ["economy", "fed", "geopolitics", "tariffs", "finance", "business", "tech", "world"]
    raus = re.compile(r"sport|esport|nba|nfl|soccer|tweet|culture|movie|award|game|crypto prices|hide from new", re.I)
    gesehen, aus = set(), []
    for t in tags:
        try:
            ev = json.loads(holen(f"https://gamma-api.polymarket.com/events?active=true&closed=false&order=volume24hr&ascending=false&limit=25&tag_slug={t}",
                                  kopf={"Accept-Encoding": "gzip"}))
        except Exception:
            continue
        for e in ev:
            labels = [x.get("label", "") for x in e.get("tags", [])]
            if e["id"] in gesehen or any(raus.search(l) for l in labels):
                continue
            ende = datum(e.get("endDate"))
            if ende and ende < JETZT:
                continue
            gesehen.add(e["id"])
            maerkte = []
            for m in e.get("markets", []):
                if m.get("closed") or not m.get("active", True):
                    continue
                try:
                    preise = [float(p) for p in json.loads(m.get("outcomePrices") or "[]")]
                except Exception:
                    continue
                if not preise:
                    continue
                maerkte.append(dict(frage=m.get("groupItemTitle") or m.get("question"), ja=round(preise[0] * 100, 1),
                                    aend_24h=round((m.get("oneDayPriceChange") or 0) * 100, 1), volumen_24h=round(m.get("volume24hr") or 0)))
            maerkte = [m for m in maerkte if 0.5 <= m["ja"] <= 99.5] or maerkte[:1]
            maerkte.sort(key=lambda m: -m["ja"])
            aus.append(dict(titel=e.get("title"), link="https://polymarket.com/event/" + e.get("slug", ""), ende=ende.isoformat() if ende else None,
                            volumen_24h=round(e.get("volume24hr") or 0), tags=labels[:5], maerkte=maerkte[:6]))
    aus.sort(key=lambda e: -e["volumen_24h"])
    return aus[:40]


MONATE = {m: i + 1 for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"])}

def termine():
    """Offizielle Sitzungstermine der US-Notenbank (Fed)."""
    aus = []
    try:
        h = holen("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").decode("utf-8", "ignore")
    except Exception:
        return aus
    jahre = [(m.start(), int(m.group(1))) for m in re.finditer(r"(\d{4}) FOMC Meetings", h)]
    for i, (pos, jahr) in enumerate(jahre):
        ende = min([p for p, _ in jahre if p > pos] or [len(h)])
        blk = h[pos:ende]
        monate = re.findall(r'fomc-meeting__month[^>]*>\s*(?:<strong>)?\s*([A-Za-z/]+)', blk)
        tage = re.findall(r'fomc-meeting__date[^>]*>\s*([^<]+)<', blk)
        for mo, tg in zip(monate, tage):
            mo = mo.split("/")[-1]
            m = re.match(r"\s*(\d+)(?:-(\d+))?(\*)?", tg)
            if mo not in MONATE or not m:
                continue
            tag = int(m.group(2) or m.group(1))
            try:
                d = dt.date(jahr, MONATE[mo], tag)
            except ValueError:
                continue
            if 0 <= (d - JETZT.date()).days <= 120:
                aus.append(dict(datum=d.isoformat(), was="Zinsentscheid der US-Notenbank (FOMC)" + (" mit Projektionen" if m.group(3) else ""),
                                quelle="federalreserve.gov"))
    return sorted(aus, key=lambda t: t["datum"])


def main():
    t0 = time.time()
    schnell = "--schnell" in sys.argv
    out = dict(erstellt=JETZT.isoformat(timespec="seconds"), fehler=[])
    for name, fn in [("kurse", kurse), ("prognosemaerkte", prognosemaerkte), ("termine", termine)]:
        try:
            out[name] = fn()
        except Exception as e:
            out[name] = []
            out["fehler"].append(f"{name}: {type(e).__name__}: {e}")
    alle, f = nachrichten()
    out["nachrichten"], out["fehler"] = alle, out["fehler"] + f
    out["themen"] = themen(alle)
    out["wert_nachrichten"] = {} if schnell else wert_nachrichten()
    os.makedirs(os.path.dirname(ZIEL), exist_ok=True)
    with open(ZIEL, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    ok_kurse = sum(1 for k in out["kurse"] if k.get("kurs") is not None)
    print(f"Kurse {ok_kurse}/{len(WERTE)} · Nachrichten {len(alle)} · Prognosemärkte {len(out['prognosemaerkte'])} · "
          f"Termine {len(out['termine'])} · Wert-News {sum(len(v) for v in out['wert_nachrichten'].values())} · "
          f"Fehler {len(out['fehler'])} · {time.time() - t0:.0f} s")
    for f in out["fehler"]:
        print("  !", f)
    if ok_kurse < len(WERTE) // 2 and len(alle) < 20:
        sys.exit(1)       # deutlich zu wenig → Lauf als fehlgeschlagen melden


if __name__ == "__main__":
    main()
