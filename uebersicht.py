#!/usr/bin/env python3
"""Kompakte Textübersicht der Rohdaten – damit Claude nicht 250 KB JSON lesen muss.
  python3 uebersicht.py            # alles
  python3 uebersicht.py werte      # nur Kurse + Nachrichten je Wert
"""
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(HIER, "data", "rohdaten.json"), encoding="utf-8"))
nach_id = {n["id"]: n for n in d["nachrichten"]}
teil = sys.argv[1] if len(sys.argv) > 1 else "alles"


def f(x, n=2):
    return "–" if x is None else f"{x:+.{n}f}"


print(f"ROHDATEN vom {d['erstellt']} (UTC) · Fehler beim Sammeln: {d.get('fehler') or 'keine'}\n")

if teil in ("alles", "werte"):
    print("== KURSE (Tag | 1 Woche | 1 Monat | seit Jahresbeginn; Zinsen in Basispunkten) ==")
    for k in d["kurse"]:
        tag = k.get("aend_bp") if k["gruppe"] == "zins" else k.get("aend_pct")
        print(f"{k['id']:7} {k['name'][:24]:24} {k['gruppe']:8} {k['kurs']} {k.get('waehrung') or ''} | {f(tag)} | {f(k.get('w1'))} | {f(k.get('m1'))} | {f(k.get('ytd'))}")
    print()

if teil == "alles":
    print("== THEMEN (Stichwort-Vorsortierung, Anzahl Meldungen / Quellen) ==")
    for t in d["themen"]:
        if not t["anzahl"]:
            continue
        print(f"\n## {t['name']} – {t['anzahl']} Meldungen, Quellen: {', '.join(t['quellen'])}")
        for aid in t["artikel"]:
            n = nach_id[aid]
            print(f"  [{aid}] {n['quelle']}: {n['titel']}")
    print("\n== ALLE MELDUNGEN (id · Quelle · Kategorie · Titel · Link) ==")
    for n in d["nachrichten"]:
        print(f"[{n['id']}] {n['quelle']} · {n['kategorie']} · {n['titel']}\n      {n['link']}")
        if n.get("auszug"):
            print(f"      {n['auszug'][:200]}")

if teil in ("alles", "werte"):
    print("\n== NACHRICHTEN JE WERT (letzte 3 Tage) ==")
    for wid, liste in d.get("wert_nachrichten", {}).items():
        if liste:
            print(f"\n# {wid}")
            for n in liste:
                print(f"  {n['quelle']}: {n['titel']}\n      {n['link']}")

if teil == "alles":
    print("\n== PROGNOSEMÄRKTE (Polymarket, Ja-Wahrscheinlichkeit in %) ==")
    for e in d["prognosemaerkte"]:
        m = "; ".join(f"{x['frage']}: {x['ja']} % ({x['aend_24h']:+})" for x in e["maerkte"][:4])
        print(f"- {e['titel']} (Ende {str(e.get('ende'))[:10]}) → {m}\n      {e['link']}")
    print("\n== OFFIZIELLE TERMINE ==")
    for t in d["termine"]:
        print(f"- {t['datum']}: {t['was']} ({t['quelle']})")
