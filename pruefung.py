"""Nachrechnung: Was aendert eine Vollstaendigkeitspruefung im Code an den gemessenen Antworten?

Kein eigener Modelllauf. Die Antworten stammen unveraendert aus laeufe/<laufname>.jsonl.
Vor der Ausgabe prueft ein Programm, ob alle Datensaetze vorlagen, auf die der gefragte Artikel verweist.
Fehlt einer, wird die Antwort des Modells nicht ausgegeben ("abgefangen"), gleich was das Modell geschrieben hat.

Zwei Fassungen der Pruefung:
  frage    - nur die Verweise, die diese Frage braucht (Feld "noetig" aus daten/fragen.json; setzt voraus,
             dass das Programm weiss, nach welcher Beziehung gefragt ist)
  streng   - alle Verweise des gefragten Artikels: Ersatz, Zubehoer, Nachfolger und Ersatz des Nachfolgers
             (braucht kein Wissen ueber die Frage, lehnt dafuer mehr ab)
Der gefragte Artikel ist wie bei Weg A der erste Treffer der Textsuche (kontexte[id]["V8"][0]).

Aufruf: python pruefung.py <laufname> [<laufname> ...]
Schreibt ergebnisse/pruefung.json und druckt je Lauf und Weg (nur Fragen T2 bis T5, 120 je Weg):
  gemessen: richtig / falsch / Enthaltung      mit Pruefung: richtig / falsch / abgefangen / Enthaltung
"""
import json
import sys
from collections import Counter
from pathlib import Path

_argv = sys.argv
sys.argv = [_argv[0]]
from auswertung import BASE, KERN, fragen, kontexte, urteil  # noqa: E402

sys.argv = _argv
artikel = {a["artikelnummer"]: a for a in json.loads((BASE / "daten/artikel.json").read_text())}
WEGE = ["V8", "V20", "G1", "G2", "G2o"]  # Weg A liest die Datensaetze ohnehin per Programm


def noetig_streng(start):
    a = artikel[start]
    n = {start, *a["ersatz"], *a["zubehoer"]}
    if a["nachfolger"]:
        n |= {a["nachfolger"], *artikel[a["nachfolger"]]["ersatz"]}
    return n


def nachrechnen(lauf):
    rows = [json.loads(l) for l in (BASE / "laeufe" / f"{lauf}.jsonl").read_text().splitlines() if l.strip()]
    res = {}
    for weg in WEGE:
        z = Counter()
        for r in rows:
            f = fragen[r["id"]]
            if r["weg"] != weg or f["typ"] == "T1":
                continue
            vorgelegt = set(kontexte[r["id"]][KERN.get(weg, weg)])
            u = urteil(f, r["text"])
            z["n"] += 1
            z["gemessen_" + u] += 1
            for name, noetig in (("frage", set(f["noetig"])), ("streng", noetig_streng(kontexte[r["id"]]["V8"][0]))):
                z[f"{name}_" + (u if noetig <= vorgelegt else "abgefangen")] += 1
        if z["n"]:
            res[weg] = dict(z)
    return res


if __name__ == "__main__":
    alle = {}
    for lauf in sys.argv[1:]:
        alle[lauf] = nachrechnen(lauf)
        print(f"\n=== {lauf}")
        for weg, z in alle[lauf].items():
            g = lambda k: z.get(k, 0)  # noqa: E731
            print(f"  {weg:4s} n {z['n']:3d} | gemessen: richtig {g('gemessen_richtig'):3d}, falsch {g('gemessen_falsch'):3d}, "
                  f"Enth. {g('gemessen_enthaltung'):3d}, unlesbar {g('gemessen_unlesbar'):2d}"
                  f" | Pruefung je Frage: richtig {g('frage_richtig'):3d}, falsch {g('frage_falsch'):3d}, abgefangen "
                  f"{g('frage_abgefangen'):3d}, Enth. {g('frage_enthaltung'):2d}, unlesbar {g('frage_unlesbar'):2d}"
                  f" | streng: richtig {g('streng_richtig'):3d}, falsch {g('streng_falsch'):3d}, abgefangen "
                  f"{g('streng_abgefangen'):3d}, Enth. {g('streng_enthaltung'):2d}")
    (BASE / "ergebnisse" / "pruefung.json").write_text(json.dumps(alle, ensure_ascii=False, indent=1))
