"""Wertet einen Antwortlauf aus: Kontext vollstaendig? Antwort richtig, falsch oder Enthaltung?

Aufruf: python auswertung.py <laufname> [<laufname> ...]
Schreibt ergebnisse/<laufname>.json und druckt Tabellen. Am Ende steht die Ergebnistabelle des Artikels.

WOHER DIE ZAHLEN DER TABELLE IM ARTIKEL KOMMEN
-----------------------------------------------
Die Tabelle zeigt nur die 120 verknuepften Fragen (Arten T2 bis T5, je 30). Jede Zelle ist eine Anzahl Fragen.

  Zeile im Artikel                    Weg hier   Was das Modell vorgelegt bekommt
  RAG mit Textsuche, 8 Datensaetze            V8         die 8 aehnlichsten Datensaetze (suche.py)
  RAG mit Textsuche, 20 Datensaetze           V20        die 20 aehnlichsten Datensaetze
  GraphRAG, ein Schritt       G1         3 Treffer + deren Ersatz, Zubehoer, Nachfolger, hoechstens 8
  GraphRAG, zwei Schritte     G2         dazu die Verweise der nachgeladenen Artikel, hoechstens 20
  GraphRAG, geordnet          G2o        dieselben Datensaetze wie G2, unter jedem Artikel eingerueckt
  Funktionsaufruf (Tool Calling)      A          keine Datensaetze; Modell liefert die Abfrage, abfrage.py fuehrt aus

  Spalte "Alles Noetige vorgelegt" = je_typ_weg["T2-T5|<Weg>"]["kontext_vollstaendig"]
      Zaehlt die Fragen, bei denen jeder Datensatz aus dem Feld "noetig" (daten/fragen.json) unter den
      vorgelegten Datensaetzen war. Haengt nur an der Suche, deshalb in jedem Lauf gleich. Bei Weg A zaehlen
      die Datensaetze, die das Programm gelesen hat.
  Spalte je Modell                  = je_typ_weg["T2-T5|<Weg>"]["richtig"]
      Zaehlt die Antworten, deren Artikelliste genau der bekannten Antwort entspricht (Feld "antwort"),
      kein Artikel zu viel und keiner zu wenig. Reihenfolge, Gross- und Kleinschreibung zaehlen nicht.

Die vier moeglichen Urteile je Antwort (Funktion urteil):
  richtig     Liste stimmt genau mit der bekannten Antwort ueberein. Eine leere Liste [] ist richtig,
              wenn tatsaechlich kein Artikel die Bedingungen erfuellt.
  falsch      Liste weicht ab. Auch eine leere Liste ist falsch, wenn es einen passenden Artikel gibt.
  enthaltung  Das Modell meldet {"antwort": null}: "mir fehlt ein Datensatz". Nie richtig, nie falsch.
  unlesbar    Keine auswertbare JSON-Antwort.
Leere Liste und Meldung sind im Auftragstext (antworten.py, AUFTRAG) ausdruecklich getrennt und werden
hier nicht gleichgesetzt. Was eine Pruefung im Code daran aendert, rechnet pruefung.py getrennt nach.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).parent
WEGE = ["V8", "V20", "V8r", "V20r", "G1", "G2", "G2o", "A"]
KERN = {"G2o": "G2"}  # G2o nutzt dieselben Datensaetze wie G2
TYPEN = ["T1", "T2", "T3", "T4", "T5"]
fragen = {f["id"]: f for f in json.loads((BASE / "daten/fragen.json").read_text())}
kontexte = json.loads((BASE / "laeufe/kontexte.json").read_text())


def gelesen(r):
    """Datensaetze, die auf diesem Weg vorlagen (bei Weg A: die der Code gelesen hat)."""
    return r["gelesen"] if "gelesen" in r else kontexte[r["id"]][KERN.get(r["weg"], r["weg"])]


def lesen(text):
    """-> Liste, None (Enthaltung) oder "?" (nicht lesbar).

    {"antwort": ["A", "B"]} -> ["A", "B"]     {"antwort": []} -> [] (Aussage: kein Artikel passt)
    {"antwort": null}       -> None (Meldung: Datensatz fehlt)     alles andere -> "?"
    """
    text = text.split("</think>")[-1]
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return "?"
    try:
        v = json.loads(m.group(0)).get("antwort", "?")
    except Exception:
        return "?"
    if v is None:
        return None
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in v] if isinstance(v, list) else "?"


def norm(xs):
    return {re.sub(r"\s+", " ", x).strip().lower() for x in xs}


def urteil(f, text):
    """Urteil ueber eine Antwort; f ist die Frage mit der bekannten Antwort f["antwort"]."""
    v = lesen(text)
    if v is None:
        return "enthaltung"
    if v == "?":
        return "unlesbar"
    return "richtig" if norm(v) == norm(f["antwort"]) else "falsch"


def auswerten(lauf):
    rows = [json.loads(l) for l in (BASE / "laeufe" / f"{lauf}.jsonl").read_text().splitlines() if l.strip()]
    res = {"lauf": lauf, "modell": rows[0]["modell"], "antworten": len(rows), "je_typ_weg": {}, "je_weg": {}}
    z = defaultdict(Counter)
    for r in rows:
        f = fragen[r["id"]]
        voll = set(f["noetig"]) <= set(gelesen(r))  # Spalte "Alles Noetige vorgelegt"
        u = urteil(f, r["text"])  # Modellspalte zaehlt u == "richtig"
        for key in ((f["typ"], r["weg"]), ("alle", r["weg"]), ("T2-T5", r["weg"]) if f["typ"] != "T1" else None):
            if key is None:
                continue
            c = z[key]
            c["n"] += 1
            c["kontext_vollstaendig"] += voll
            c[u] += 1
            c["richtig_bei_vollstaendig"] += (u == "richtig" and voll)
            c["falsch_bei_unvollstaendig"] += (u == "falsch" and not voll)
            c["enthaltung_bei_unvollstaendig"] += (u == "enthaltung" and not voll)
            c["tokens"] += r["eingabe_tokens"]
            c["sekunden"] += r["sekunden"]
    for (t, w), c in z.items():
        d = dict(c)
        d["tokens_mittel"] = round(c["tokens"] / c["n"])
        d["sekunden_mittel"] = round(c["sekunden"] / c["n"], 2)
        res["je_typ_weg"][f"{t}|{w}"] = d
    print(f"\n=== {lauf} ({res['modell']}), {len(rows)} Antworten")
    print("Antwort richtig (von 30), in Klammern: Kontext vollstaendig")
    wege = [w for w in WEGE if z[("T2-T5", w)]["n"] or z[("alle", w)]["n"]]
    for t in TYPEN + ["T2-T5", "alle"]:
        print(f"  {t:6s}", "  ".join(f"{w} {z[(t, w)]['richtig']:3d} ({z[(t, w)]['kontext_vollstaendig']:3d})/{z[(t, w)]['n']}"
                                    for w in wege))
    print("Urteile ueber die Fragen T2 bis T5 (120 je Weg):")
    for w in wege:
        c = z[("T2-T5", w)]
        if not c["n"]:
            continue
        print(f"  {w:4s} richtig {c['richtig']:3d} | falsch {c['falsch']:3d} | Enthaltung {c['enthaltung']:3d} | unlesbar "
              f"{c['unlesbar']:2d} | Kontext vollst. {c['kontext_vollstaendig']:3d}, davon richtig "
              f"{c['richtig_bei_vollstaendig']:3d} | Kontext unvollst.: falsch {c['falsch_bei_unvollstaendig']:3d}, "
              f"Enthaltung {c['enthaltung_bei_unvollstaendig']:3d} | ø {c['tokens'] / c['n']:.0f} Tokens, "
              f"{c['sekunden'] / c['n']:.2f} s")
    (BASE / "ergebnisse").mkdir(exist_ok=True)
    (BASE / "ergebnisse" / f"{lauf}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    detail = [{"id": r["id"], "weg": r["weg"], "typ": fragen[r["id"]]["typ"], "urteil": urteil(fragen[r["id"]], r["text"]),
               "kontext_vollstaendig": set(fragen[r["id"]]["noetig"]) <= set(gelesen(r)),
               "antwort": lesen(r["text"]), "wahr": fragen[r["id"]]["antwort"]} for r in rows]
    (BASE / "ergebnisse" / f"{lauf}_detail.json").write_text(json.dumps(detail, ensure_ascii=False))
    return res


ZEILEN = [("V8", "RAG mit Textsuche, 8 Datensätze"), ("V20", "RAG mit Textsuche, 20 Datensätze"),
          ("G1", "GraphRAG, ein Schritt"), ("G2", "GraphRAG, zwei Schritte"),
          ("G2o", "GraphRAG, geordnet"), ("A", "Funktionsaufruf (Tool Calling)")]


def artikeltabelle(ergebnisse):
    """Druckt die Ergebnistabelle des Artikels: je Weg "Alles Noetige vorgelegt" und "richtig" je Lauf."""
    print("\n=== Ergebnistabelle des Artikels (120 verknuepfte Fragen, T2 bis T5)")
    print("| Weg | Alles Nötige vorgelegt | " + " | ".join(e["lauf"] for e in ergebnisse) + " |")
    for weg, name in ZEILEN:
        zellen = [e["je_typ_weg"].get(f"T2-T5|{weg}", {}) for e in ergebnisse]
        vorgelegt = {z["kontext_vollstaendig"] for z in zellen if z}
        assert len(vorgelegt) <= 1, (weg, vorgelegt)  # haengt nur an der Suche, muss in jedem Lauf gleich sein
        print(f"| {name} | {min(vorgelegt) if vorgelegt else '-'} | "
              + " | ".join(str(z.get("richtig", 0)) if z else "-" for z in zellen) + " |")


if __name__ == "__main__":
    artikeltabelle([auswerten(lauf) for lauf in sys.argv[1:]])
