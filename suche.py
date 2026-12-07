"""Stellt zu jeder Testfrage den Kontext zusammen, auf vier Wegen mit gleichem Suchkern.

Aufruf: python suche.py
Schreibt laeufe/kontexte.json.

Suchkern fuer alle Wege: Vektorsuche (BAAI/bge-m3) ueber die Datensatz-Texte; nennt die Frage eine
Artikelnummer, die es im Stamm gibt, steht dieser Datensatz an erster Stelle (exakter Treffer).

  V8   Vektorsuche, die 8 aehnlichsten Datensaetze
  V20  Vektorsuche, die 20 aehnlichsten Datensaetze
  G1   3 Startdatensaetze aus der Vektorsuche, dazu die im Datensatz genannten Nachbarn (1 Schritt:
       Ersatz, Zubehoer, Nachfolger, Vorgaenger), nach Aehnlichkeit zur Frage sortiert, hoechstens 8
  G2   wie G1, aber Nachbarn bis 2 Schritte, hoechstens 20
"""
import json
import re
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

BASE = Path(__file__).parent
artikel = json.loads((BASE / "daten/artikel.json").read_text())
fragen = json.loads((BASE / "daten/fragen.json").read_text())
nummern = [a["artikelnummer"] for a in artikel]
idx = {n: i for i, n in enumerate(nummern)}
nachbarn = {a["artikelnummer"]: a["ersatz"] + a["zubehoer"] + [x for x in (a["nachfolger"], a["vorgaenger"]) if x]
            for a in artikel}

model = SentenceTransformer("BAAI/bge-m3", device="cuda")
model.half()
E = model.encode([a["text"] for a in artikel], batch_size=32, normalize_embeddings=True, show_progress_bar=False)
Q = model.encode([f["frage"] for f in fragen], batch_size=32, normalize_embeddings=True, show_progress_bar=False)
S = Q @ E.T  # Kosinus-Aehnlichkeit Frage x Datensatz

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-.]*[A-Za-z0-9]")


def rangfolge(fi):
    """Vektor-Rangfolge; ein in der Frage woertlich genannter Artikel steht vorn."""
    order = [nummern[j] for j in np.argsort(-S[fi])]
    genannt = [t for t in TOKEN.findall(fragen[fi]["frage"]) if t in idx]
    return genannt + [n for n in order if n not in genannt]


def graph(fi, order, schritte, deckel, start=3):
    seeds = order[:start]
    gefunden, rand = {}, list(seeds)
    for hop in range(1, schritte + 1):
        neu = []
        for n in rand:
            for m in nachbarn[n]:
                if m not in seeds and m not in gefunden:
                    gefunden[m] = hop
                    neu.append(m)
        rand = neu
    rest = sorted(gefunden, key=lambda n: -S[fi][idx[n]])
    return (seeds + rest)[:deckel]


out, stat = {}, {}
for fi, f in enumerate(fragen):
    order = rangfolge(fi)
    k = {"V8": order[:8], "V20": order[:20], "G1": graph(fi, order, 1, 8), "G2": graph(fi, order, 2, 20)}
    out[f["id"]] = k
    for m, ctx in k.items():
        s = stat.setdefault((f["typ"], m), [0, 0, 0])
        s[0] += 1
        s[1] += int(set(f["noetig"]) <= set(ctx))
        s[2] += len(ctx)
(BASE / "laeufe").mkdir(exist_ok=True)
(BASE / "laeufe/kontexte.json").write_text(json.dumps(out, ensure_ascii=False))

print("Kontext vollstaendig (alle noetigen Datensaetze enthalten), je Fragetyp und Weg:")
for t in ("T1", "T2", "T3", "T4", "T5"):
    print(t, " ".join(f"{m} {stat[(t, m)][1]:2d}/{stat[(t, m)][0]} (ø {stat[(t, m)][2] / stat[(t, m)][0]:.1f} Ds.)"
                      for m in ("V8", "V20", "G1", "G2")))
# Startdatensatz: steht der gefragte Artikel auf Rang 1, wenn er nur beschrieben wird?
r1 = [(f["mit_nummer"], rangfolge(fi)[0] == f["artikel"], f["artikel"] in rangfolge(fi)[:3])
      for fi, f in enumerate(fragen)]
for mn in (True, False):
    rr = [r for r in r1 if r[0] == mn]
    print("mit Nummer" if mn else "nur beschrieben", "| gefragter Artikel auf Rang 1:", sum(r[1] for r in rr), "/", len(rr),
          "| unter den ersten 3:", sum(r[2] for r in rr))
