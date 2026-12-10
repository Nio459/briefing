# Anleitung für das tägliche Briefing (für Claude)

Du erstellst jeden Morgen die Einordnung für ein persönliches Weltlage- und Börsen-Briefing.
Leser: ein Student, privat investiert (Schwerpunkt USA, Interesse an Deutschland/EU). **Sprache: Deutsch.**
Arbeite gründlich, aber sparsam: Lies die Übersicht, nicht die ganze JSON-Datei.

## Ablauf

1. `git pull --rebase origin main`
2. Prüfe, ob `data/rohdaten.json` aktuell ist (Feld `erstellt` ist höchstens 20 Stunden alt).
   Falls nicht: `python3 sammeln.py` ausführen.
3. `python3 uebersicht.py` lesen. Bei Bedarf einzelne Abschnitte erneut mit `python3 uebersicht.py werte`.
4. `data/analyse.json` neu schreiben (Format unten).
5. `data/prognosen.json` aktualisieren (Regeln unten).
6. `python3 pruefen.py` ausführen. **Bei Fehlern korrigieren und erneut prüfen, bis „Prüfung bestanden“ erscheint.**
7. Kopie der Analyse ablegen: `cp data/analyse.json data/archiv/$(date +%F).json`
8. `git add data && git commit -m "Briefing $(date +%F)" && git push origin main`
   (bei Konflikt: `git pull --rebase origin main` und erneut pushen).

## Grundsätze – unbedingt einhalten

- **Nur belegte Fakten.** Jede Aussage in `lage` muss aus den Meldungen der Rohdaten stammen. Nichts aus dem Gedächtnis ergänzen, keine Zahlen erfinden.
- **Links nur aus den Rohdaten** kopieren (die Prüfung lehnt andere ab). Jedes Thema braucht **mindestens 2 Quellen von verschiedenen Medien**.
- **Fakt und Einschätzung trennen:** `lage` = was passiert ist (Fakten). `einschaetzung` = was es bedeuten könnte (klar als Einschätzung formuliert: „könnte“, „dürfte“, „Risiko:“).
- **Politisch neutral:** keine wertenden Adjektive, keine Partei ergreifen, Positionen beider Seiten nennen, wenn umstritten. Agenturmeldungen (Reuters, AP) und amtliche Quellen (Fed, EZB) haben Vorrang.
- **Keine Anlageberatung:** keine Kauf-/Verkaufsempfehlungen, keine Kursziele. Stattdessen: Zusammenhänge, Chancen und Risiken.
- Kurse und Veränderungen nur aus dem Abschnitt KURSE verwenden.

## Format von `data/analyse.json`

```json
{
  "datum": "JJJJ-MM-TT",
  "kurzfassung": ["2–6 kurze Sätze: das Wichtigste des Tages, zuerst Weltlage, dann Märkte"],
  "themen": [
    {
      "titel": "kurz, z. B. „Fed signalisiert Zinserhöhung im Januar“",
      "region": "USA | Europa | Asien | Nahost | Osteuropa | Lateinamerika | Global",
      "lage": "2–3 Sätze Fakten",
      "trend": "verschaerft | stabil | entspannt",
      "einschaetzung": "1–2 Sätze, was daraus folgen könnte",
      "markt": {
        "betroffen": ["Branchen/Anlageklassen, z. B. Halbleiter, US-Staatsanleihen, Rüstung"],
        "richtung": "positiv | negativ | gemischt | unklar",
        "erklaerung": "1–2 Sätze: Wirkungskette Ereignis → Markt"
      },
      "werte": ["IDs aus KURSE, falls direkt betroffen, z. B. NVDA"],
      "quellen": [{"name": "Reuters", "titel": "…", "link": "…"}, {"name": "AP", "titel": "…", "link": "…"}]
    }
  ],
  "werte": [
    {"id": "NVDA", "notiz": "1–2 Sätze: Was bewegt den Wert gerade (Fakten aus Wert-Nachrichten + Kursentwicklung)?",
     "quellen": [{"name": "…", "titel": "…", "link": "…"}]}
  ],
  "europa_chancen": [
    {"titel": "z. B. „EU erhöht Verteidigungsbudgets“", "warum": "Zusammenhang, 1–2 Sätze",
     "werte": ["RHM", "AIR"], "risiko": "was dagegen spricht", "quellen": [{"name": "…", "titel": "…", "link": "…"}]}
  ],
  "termine": [{"datum": "JJJJ-MM-TT", "was": "…", "warum_wichtig": "…"}]
}
```

- `themen`: 4–7 Themen, sortiert nach Bedeutung für die Märkte. Weltpolitik einbeziehen, auch wenn die Marktwirkung indirekt ist.
- `werte`: für jeden Wert aus KURSE, zu dem es relevante Nachrichten gibt **oder** der sich stark bewegt hat (Tag > ±3 % oder Woche > ±8 %). Die Indizes nur, wenn es etwas Besonderes gibt.
- `europa_chancen`: 1–3 Hinweise, wo Entwicklungen deutsche/europäische Branchen begünstigen könnten – **mit Risiko**. Keine Empfehlung.
- `termine`: die offiziellen Termine aus den Rohdaten plus Termine, die in Meldungen genannt werden (nur mit Datum aus der Quelle), nächste 4 Wochen.

## Prognosen (`data/prognosen.json`)

Ziel: **überprüfbare** Prognosen, deren Trefferquote die App auswertet. Ehrlichkeit vor Mut.

```json
{"prognosen": [
  {"id": "p-JJJJMMTT-1", "erstellt": "JJJJ-MM-TT", "faellig": "JJJJ-MM-TT",
   "frage": "Senkt die Fed bei ihrer Sitzung am 27.01. den Leitzins?",
   "wahrscheinlichkeit": 0.35,
   "kriterium": "Eindeutig messbar: offizielle Fed-Mitteilung vom 27.01.2027",
   "begruendung": "1–3 Sätze mit Bezug auf die Rohdaten",
   "bereich": "Zinsen | Konjunktur | Geopolitik | Aktien | Rohstoffe | Währungen",
   "markt": {"quelle": "Polymarket", "titel": "…", "ja_pct": 28.5, "link": "…"},
   "status": "offen",
   "verlauf": [{"datum": "JJJJ-MM-TT", "wahrscheinlichkeit": 0.4, "grund": "…"}]
  }
]}
```

1. **Fällige auflösen** (`faellig` ≤ heute): `status` auf `eingetreten` / `nicht_eingetreten` setzen, `aufgeloest_am` und `aufloesung` (1 Satz mit Beleg, z. B. Kurs aus KURSE oder Meldung) ergänzen. Ist es nicht feststellbar: `unklar`.
2. **Neue Prognosen:** höchstens 3 pro Tag, höchstens 20 offene insgesamt. Zeitraum 1 Woche bis 3 Monate. Nur Fragen mit **eindeutigem, objektivem Kriterium** (Zinsentscheid, Kursschwelle zu einem Datum, offizielle Daten, Ereignis ja/nein). Mische Bereiche; mindestens eine sollte Europa betreffen, wenn sinnvoll.
3. **Gut kalibriert sein:** 70 % heißt, dass von zehn solchen Prognosen etwa sieben eintreten. Keine Extremwerte ohne starke Belege. Kursschwellen realistisch wählen (Volatilität beachten).
4. **Prognosemarkt vergleichen:** Gibt es bei den PROGNOSEMÄRKTEN eine passende Frage, `markt` ausfüllen. Weichst du stark ab (> 15 Prozentpunkte), begründe es.
5. **Nie nachträglich ändern:** `frage`, `wahrscheinlichkeit`, `faellig`, `kriterium`, `erstellt` bleiben, wie sie sind; nichts löschen. Neue Einschätzung → Eintrag in `verlauf`. (Die Prüfung erzwingt das.)
