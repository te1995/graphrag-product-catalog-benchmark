# Versuch GraphRAG am Artikelstamm (24. und 25.11.2026)

Messgrundlage für den Artikel [GraphRAG oder RAG am Artikelstamm](https://dagentic.de/blog/graphrag-wissensgraph-artikelstamm-grosshandel/).
Englische Kurzfassung und Übersicht: [README.md](README.md).
Jede Versuchszahl im Artikel stammt aus `ergebnisse/auswertung_ausgabe.txt`, `ergebnisse/pruefung_ausgabe.txt`
und den Dateien `ergebnisse/<laufname>.json`.

## Woher die Zahlen der Ergebnistabelle kommen

Die Tabelle im Artikel zeigt die 120 verknüpften Fragen (Arten T2 bis T5, je 30). `python auswertung.py …`
druckt sie am Ende genau so aus. Jede Zelle ist ein Feld in `ergebnisse/<laufname>.json`:

| Im Artikel | Feld | Bedeutung |
|---|---|---|
| Spalte „Alles Nötige vorgelegt“ | `je_typ_weg["T2-T5\|<Weg>"]["kontext_vollstaendig"]` | Fragen, bei denen jeder Datensatz aus `noetig` (daten/fragen.json) vorgelegt wurde. Hängt nur an der Suche und ist in jedem Lauf gleich. |
| Spalte je Modell | `je_typ_weg["T2-T5\|<Weg>"]["richtig"]` | Antworten, deren Artikelliste genau der bekannten Antwort entspricht, kein Artikel zu viel und keiner zu wenig. |
| „hat gemeldet, dass ein Datensatz fehlt“ | `…["enthaltung"]`, `…["enthaltung_bei_unvollstaendig"]` | Antwort `{"antwort": null}`. Zählt nie als richtig und nie als falsch. |
| „falsch“ | `…["falsch"]`, `…["falsch_bei_unvollstaendig"]` | Liste weicht ab. Eine leere Liste `[]` heißt „kein Artikel passt“ und ist falsch, wenn es einen passenden gibt. |
| Einfache Fragen, 30 von 30 | `je_typ_weg["T1\|<Weg>"]["richtig"]` | Fragen nach dem Lieferanten. |

| Zeile im Artikel | Weg | Was das Modell vorgelegt bekommt |
|---|---|---|
| RAG mit Textsuche, 8 Datensätze | `V8` | die 8 ähnlichsten Datensätze |
| RAG mit Textsuche, 20 Datensätze | `V20` | die 20 ähnlichsten Datensätze |
| GraphRAG, ein Schritt | `G1` | 3 Treffer und deren Ersatz, Zubehör, Nachfolger; höchstens 8 |
| GraphRAG, zwei Schritte | `G2` | dazu die Verweise der nachgeladenen Artikel; höchstens 20 |
| GraphRAG, geordnet | `G2o` | dieselben Datensätze wie `G2`, unter jedem Artikel eingerückt |
| Funktionsaufruf (Tool Calling) | `A` | keine Datensätze; das Modell liefert eine Abfrage, `abfrage.py` führt sie aus |

| Spalte im Artikel | Lauf | Modell und Bedingungen |
|---|---|---|
| Cloud, groß | `a_opus55` | claude-opus-5-5 über die Batch-Schnittstelle, Denktiefe „low“ (Denken nicht abschaltbar) |
| Cloud, klein | `a_haiku55` | claude-haiku-5-5, sonst gleich |
| Lokal, 27 Mrd. | `a_27bd` | Qwen3.8-27B, GGUF UD-IQ3_S (Datei rund 12 GB), llama.cpp, Denkschritt an, Budget 1.500 Tokens |
| Lokal, 9 Mrd. | `a_9b` | Qwen3.5-9B in 4 Bit (bitsandbytes), ohne Denkschritt |
| Lokal, 4 Mrd. | `a_4b` | Qwen3.5-4B in 16 Bit, ohne Denkschritt |

Alle lokalen Läufe: Temperatur 0, eine Grafikkarte mit 16 GB. Auftragstexte, Fragen und vorgelegte Datensätze
sind in allen Läufen dieselben.

## Nachrechnung mit Vollständigkeitsprüfung (`pruefung.py`)

Kein eigener Modelllauf. Die gemessenen Antworten bleiben unverändert; ein Programm hält jede Antwort zurück,
bei der nicht alle Datensätze vorlagen, auf die der gefragte Artikel für diese Frage verweist („abgefangen“).
Fassung `frage` nutzt das Feld `noetig`, setzt also voraus, dass das Programm weiß, nach welchem Verweis gefragt
ist. Fassung `streng` verlangt alle Verweise des Artikels und kommt ohne dieses Wissen aus. Der Artikel zeigt
die Fassung `frage` und nennt die strenge im Text. Die Idee kam nach der Auswertung der Läufe dazu.

## Inhalt

- `stamm.py` – erzeugt den erdachten Artikelstamm (456 Artikel, 1.113 Verweise: Ersatz, Zubehör, Nachfolger) und
  150 Testfragen mit bekannter Antwort (fünf Arten zu je 30). Fester Startwert, also wiederholbar.
- `suche.py` – stellt je Frage die Datensätze für `V8`, `V20`, `G1`, `G2` zusammen. Einbettungsmodell BAAI/bge-m3.
- `suche2.py` – Nachsortierung der 50 besten Treffer mit BAAI/bge-reranker-v2-m3 (`V8r`, `V20r`). Ergebnis aller
  Suchwege: `laeufe/kontexte.json`.
- `antworten.py` – ein lokales Modell (transformers) beantwortet jede Frage mit jedem Satz Datensätze.
- `abfrage.py` – Weg `A`: Das Modell übersetzt die Frage in eine Abfrage mit drei Angaben, der Code folgt den
  Verweisen und prüft die Bedingungen. Eine vereinfachte Form von Tool Calling: ein Werkzeug, ein Aufruf, das
  Ergebnis geht nicht an das Modell zurück.
- `antworten_api.py` – dieselben Wege gegen einen lokalen llama.cpp-Server (Modelle im GGUF-Format).
- `antworten_claude.py` – dieselben Wege über die Claude-API (Message Batches). Braucht `ANTHROPIC_API_KEY`.
- `auswertung.py` – Urteile und Ergebnistabelle; die Erklärung der Zahlen steht im Kopf der Datei.
- `pruefung.py` – die Nachrechnung oben.
- `laeufe/` – Rohantworten (gzip). Neben den fünf Läufen der Tabelle:
  `a_27bo_ohne_denken_teil` = dasselbe 27B-Modell ohne Denkschritt, abgebrochen nach 415 Antworten (dient nur dem
  Vergleich mit und ohne Denkschritt auf denselben Fragen); `nachlese_T5-05_V20.json` = Wiederholung einer Frage nach
  Laufende, um den Denkteil mitzulesen (der Lauf selbst speichert nur dessen Länge).
  Nicht in diesem Repository: der Lauf mit einer von Dritten veränderten Fassung des 27B-Modells (im Artikel nicht
  verwendet), zehn Probeaufrufe und die Stapel-Kennungen der Claude-API.

## Nachrechnen

```
python stamm.py
gunzip -k laeufe/*.jsonl.gz
python auswertung.py a_opus55 a_haiku55 a_27bd a_9b a_4b
python pruefung.py a_opus55 a_haiku55 a_27bd a_9b a_4b
```

## Reihenfolge der Entscheidungen

Die vier Suchwege (`V8`, `V20`, `G1`, `G2`) und die beiden kleinen lokalen Modelle standen vor dem ersten
Antwortlauf fest. Der geordnete Weg (`G2o`) und die Abfrage im Code (`A`) kamen dazu, nachdem die erste Auswertung
zeigte, dass vollständige Datensätze nicht genügen. Danach kamen in dieser Reihenfolge dazu: das 27B-Modell in
einer veränderten Fassung, die Nachsortierung, das 27B-Original ohne Denkschritt (abgebrochen), die beiden
Claude-Modelle, das 27B-Original mit Denkschritt und zuletzt die Nachrechnung mit Vollständigkeitsprüfung.
Auftragstexte, Fragen und vorgelegte Datensätze wurden nach dem ersten Lauf nicht mehr geändert, auch nicht der
Auftrag für die Abfrage, obwohl dort ein wiederkehrender Fehler auftrat (Bedingung „gleicher Lieferant“ gesetzt,
ohne dass die Frage sie enthielt). Die Wertung blieb ebenfalls unverändert: Eine leere Liste gilt als Aussage
„kein Artikel passt“ und nicht als Meldung, dass ein Datensatz fehlt.

Bei Weg `A` steht im Lauf `a_27bd` das Feld `denken` auf `false`; der Server lief dabei dennoch mit Denkschritt.
Ein Versuch mit einem zweiten Einbettungsmodell in 8 Bit (`suche2.py nemotron`, Wege `V8n` und `V20n` in
`laeufe/kontexte.json`) lieferte kein verwertbares Ergebnis; er wird nicht ausgewertet und im Artikel nicht genannt.
