#!/usr/bin/env python3
"""
Prüft data/analyse.json und data/prognosen.json, bevor sie veröffentlicht werden.
Schutz gegen erfundene Quellen und nachträglich geschönte Prognosen.
  python3 pruefen.py        → Exit 0 = alles in Ordnung
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HIER, "data")
fehler = []


def lade(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return json.load(fh)


def datum_ok(s):
    try:
        dt.date.fromisoformat(str(s)[:10])
        return True
    except ValueError:
        return False


roh = lade("rohdaten.json")
erlaubte_links = {n["link"] for n in roh["nachrichten"]}
for liste in roh.get("wert_nachrichten", {}).values():
    erlaubte_links |= {n["link"] for n in liste}
erlaubte_links |= {e["link"] for e in roh.get("prognosemaerkte", [])}
quelle_von = {n["link"]: n["quelle"] for n in roh["nachrichten"]}
for liste in roh.get("wert_nachrichten", {}).values():
    quelle_von.update({n["link"]: n["quelle"] for n in liste})
werte = {k["id"] for k in roh["kurse"]}


def pruefe_quellen(wo, quellen, mindestens):
    if not isinstance(quellen, list) or len(quellen) < mindestens:
        fehler.append(f"{wo}: mindestens {mindestens} Quellen nötig")
        return
    namen = set()
    for q in quellen:
        link = q.get("link") if isinstance(q, dict) else None
        if link not in erlaubte_links:
            fehler.append(f"{wo}: Link nicht in den Rohdaten (erfunden?): {link}")
            continue
        namen.add(quelle_von.get(link, q.get("name")))
    if mindestens >= 2 and len(namen) < 2:
        fehler.append(f"{wo}: Quellen müssen von mindestens 2 verschiedenen Medien stammen (gefunden: {sorted(namen)})")


# ---------------- analyse.json
try:
    a = lade("analyse.json")
except Exception as e:
    a = None
    fehler.append(f"analyse.json nicht lesbar: {e}")

if a is not None:
    if not datum_ok(a.get("datum")):
        fehler.append("analyse.datum fehlt oder ist kein Datum (JJJJ-MM-TT)")
    kf = a.get("kurzfassung")
    if not isinstance(kf, list) or not 2 <= len(kf) <= 6 or not all(isinstance(x, str) and x.strip() for x in kf):
        fehler.append("kurzfassung: 2 bis 6 Sätze als Liste")
    th = a.get("themen")
    if not isinstance(th, list) or not 3 <= len(th) <= 8:
        fehler.append("themen: 3 bis 8 Themen")
        th = []
    for i, t in enumerate(th):
        wo = f"themen[{i}] {t.get('titel', '?')!r}"
        for feld in ("titel", "region", "lage", "einschaetzung"):
            if not str(t.get(feld, "")).strip():
                fehler.append(f"{wo}: Feld {feld} fehlt")
        if t.get("trend") not in ("verschaerft", "stabil", "entspannt"):
            fehler.append(f"{wo}: trend muss verschaerft|stabil|entspannt sein")
        m = t.get("markt") or {}
        if not isinstance(m.get("betroffen"), list) or not m.get("betroffen"):
            fehler.append(f"{wo}: markt.betroffen (Liste) fehlt")
        if m.get("richtung") not in ("positiv", "negativ", "gemischt", "unklar"):
            fehler.append(f"{wo}: markt.richtung muss positiv|negativ|gemischt|unklar sein")
        if not str(m.get("erklaerung", "")).strip():
            fehler.append(f"{wo}: markt.erklaerung fehlt")
        for w in t.get("werte", []):
            if w not in werte:
                fehler.append(f"{wo}: unbekannter Wert {w}")
        pruefe_quellen(wo, t.get("quellen"), 2)
    for i, w in enumerate(a.get("werte", [])):
        if w.get("id") not in werte:
            fehler.append(f"werte[{i}]: unbekannte id {w.get('id')}")
        if not str(w.get("notiz", "")).strip():
            fehler.append(f"werte[{i}]: notiz fehlt")
        pruefe_quellen(f"werte[{i}] {w.get('id')}", w.get("quellen"), 1)
    for i, c in enumerate(a.get("europa_chancen", [])):
        for feld in ("titel", "warum", "risiko"):
            if not str(c.get(feld, "")).strip():
                fehler.append(f"europa_chancen[{i}]: Feld {feld} fehlt")
        for w in c.get("werte", []):
            if w not in werte:
                fehler.append(f"europa_chancen[{i}]: unbekannter Wert {w}")
        pruefe_quellen(f"europa_chancen[{i}]", c.get("quellen"), 1)
    for i, t in enumerate(a.get("termine", [])):
        if not datum_ok(t.get("datum")) or not str(t.get("was", "")).strip():
            fehler.append(f"termine[{i}]: datum (JJJJ-MM-TT) und was nötig")
    text = json.dumps(a, ensure_ascii=False).lower()
    for verboten in ("jetzt kaufen", "unbedingt kaufen", "sofort verkaufen", "kaufempfehlung", "verkaufsempfehlung", "garantiert"):
        if verboten in text:
            fehler.append(f"Formulierung nicht erlaubt (keine Anlageberatung): {verboten!r}")

# ---------------- prognosen.json
try:
    p = lade("prognosen.json")
except Exception as e:
    p = None
    fehler.append(f"prognosen.json nicht lesbar: {e}")

if p is not None:
    liste = p.get("prognosen", [])
    ids = [x.get("id") for x in liste]
    if len(ids) != len(set(ids)):
        fehler.append("prognosen: doppelte id")
    offen = 0
    for x in liste:
        wo = f"prognose {x.get('id')}"
        w = x.get("wahrscheinlichkeit")
        if not isinstance(w, (int, float)) or not 0.01 <= w <= 0.99:
            fehler.append(f"{wo}: wahrscheinlichkeit zwischen 0.01 und 0.99")
        for feld in ("frage", "kriterium", "begruendung"):
            if not str(x.get(feld, "")).strip():
                fehler.append(f"{wo}: Feld {feld} fehlt")
        if not datum_ok(x.get("erstellt")) or not datum_ok(x.get("faellig")):
            fehler.append(f"{wo}: erstellt/faellig als Datum nötig")
        elif str(x["faellig"])[:10] <= str(x["erstellt"])[:10]:
            fehler.append(f"{wo}: faellig muss nach erstellt liegen")
        st = x.get("status")
        if st not in ("offen", "eingetreten", "nicht_eingetreten", "unklar"):
            fehler.append(f"{wo}: status offen|eingetreten|nicht_eingetreten|unklar")
        if st == "offen":
            offen += 1
        elif not datum_ok(x.get("aufgeloest_am")) or not str(x.get("aufloesung", "")).strip():
            fehler.append(f"{wo}: aufgelöste Prognose braucht aufgeloest_am und aufloesung")
    if offen > 20:
        fehler.append(f"prognosen: höchstens 20 offene (sind {offen})")
    # Ehrlichkeit: Bestehende Prognosen dürfen nachträglich nicht verändert oder gelöscht werden
    try:
        alt = json.loads(subprocess.run(["git", "show", "HEAD:data/prognosen.json"], cwd=HIER, capture_output=True, text=True, check=True).stdout)
        neu_nach_id = {x.get("id"): x for x in liste}
        for x in alt.get("prognosen", []):
            n = neu_nach_id.get(x["id"])
            if n is None:
                fehler.append(f"prognose {x['id']} wurde gelöscht – das ist nicht erlaubt")
                continue
            for feld in ("frage", "wahrscheinlichkeit", "faellig", "kriterium", "erstellt"):
                if n.get(feld) != x.get(feld):
                    fehler.append(f"prognose {x['id']}: Feld {feld} nachträglich geändert – nicht erlaubt (neue Einschätzung → in 'verlauf' eintragen)")
            if x.get("status") != "offen" and n.get("status") != x.get("status"):
                fehler.append(f"prognose {x['id']}: Auflösung nachträglich geändert – nicht erlaubt")
        # Höchstens 3 Prognosen pro Tag (gezählt mit den schon vorhandenen vom selben Tag)
        alte_ids = {x["id"] for x in alt.get("prognosen", [])}
        neue = [x for x in liste if x.get("id") not in alte_ids]
        for tag in {str(x.get("erstellt"))[:10] for x in neue}:
            gesamt = sum(1 for x in liste if str(x.get("erstellt"))[:10] == tag)
            if gesamt > 3:
                fehler.append(f"prognosen: am {tag} wären es {gesamt} Prognosen – höchstens 3 pro Tag")
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
        pass   # erste Version oder kein Git

if fehler:
    print("❌ Prüfung fehlgeschlagen:")
    for f in fehler:
        print("  -", f)
    sys.exit(1)
print("✅ Prüfung bestanden")
