"""Weg A: Das Modell liest keine Datensaetze. Es uebersetzt die Frage in eine Abfrage, der Code fuehrt sie aus.

Aufruf: python abfrage.py <modell> <laufname> [--quant4] [--limit N]
Haengt an laeufe/<laufname>.jsonl Zeilen mit weg="A" an (fortsetzbar).

Den gefragten Artikel bestimmt derselbe Suchkern wie bei den anderen Wegen (Rang 1 aus suche.py).
Das Modell liefert nur: welche Beziehung, welche Bedingungen. Beziehungen folgen und filtern macht der Code.
"""
import json
import re
import sys
import time
from pathlib import Path

import torch

from antworten import load

BASE = Path(__file__).parent
MODEL, LAUF = sys.argv[1], sys.argv[2]
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
LAGER = "ab Lager lieferbar"

AUFTRAG = """Übersetze die Frage aus dem Innendienst eines Großhändlers in eine Abfrage. Beantworte die Frage nicht.

Antworte nur mit JSON in dieser Form:
{"beziehung": "...", "nur_lieferbar": true oder false, "gleicher_lieferant": true oder false}

beziehung ist genau einer dieser Werte:
- "lieferant": gefragt ist, von welchem Lieferanten der Artikel kommt
- "ersatz": gefragt sind Ersatzartikel des genannten Artikels
- "zubehoer": gefragt ist Zubehör des genannten Artikels
- "ersatz_des_nachfolgers": gefragt sind Ersatzartikel des Nachfolgers des genannten Artikels

nur_lieferbar ist true, wenn nur ab Lager lieferbare Artikel gesucht sind.
gleicher_lieferant ist true, wenn die gesuchten Artikel vom selben Lieferanten kommen sollen wie der genannte Artikel.

Frage: """


@torch.inference_mode()
def frage_stellen(model, proc, prompt):
    msgs = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
    inputs = proc.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True, return_dict=True,
                                      return_tensors="pt", enable_thinking=False).to(model.device)
    out = model.generate(**inputs, max_new_tokens=80, do_sample=False)
    n_in = inputs["input_ids"].shape[1]
    return proc.tokenizer.decode(out[0, n_in:], skip_special_tokens=True), n_in


def ausfuehren(q, start, artikel):
    """-> (Antwortliste, gelesene Datensaetze)"""
    a = artikel[start]
    gelesen = [start]
    bez = q.get("beziehung")
    if bez == "lieferant":
        return [a["lieferant"]], gelesen
    if bez == "ersatz_des_nachfolgers":
        if not a["nachfolger"]:
            return [], gelesen
        basis = artikel[a["nachfolger"]]
        gelesen.append(basis["artikelnummer"])
        kandidaten = basis["ersatz"]
    elif bez == "ersatz":
        basis, kandidaten = a, a["ersatz"]
    elif bez == "zubehoer":
        basis, kandidaten = a, a["zubehoer"]
    else:
        return None, gelesen
    gelesen += kandidaten
    out = [artikel[n] for n in kandidaten]
    if q.get("nur_lieferbar"):
        out = [x for x in out if x["status"] == LAGER]
    if q.get("gleicher_lieferant"):
        out = [x for x in out if x["lieferant"] == a["lieferant"]]
    return sorted(x["artikelnummer"] for x in out), gelesen


def main():
    artikel = {a["artikelnummer"]: a for a in json.loads((BASE / "daten/artikel.json").read_text())}
    fragen = json.loads((BASE / "daten/fragen.json").read_text())
    kontexte = json.loads((BASE / "laeufe/kontexte.json").read_text())
    if LIMIT:
        fragen = fragen[::max(1, len(fragen) // LIMIT)][:LIMIT]
    pfad = BASE / "laeufe" / f"{LAUF}.jsonl"
    fertig = set()
    if pfad.exists():
        fertig = {(r["id"], r["weg"]) for r in map(json.loads, pfad.read_text().splitlines())}
    model, proc = load()
    with pfad.open("a") as fh:
        for f in fragen:
            if (f["id"], "A") in fertig:
                continue
            t0 = time.time()
            roh, n_in = frage_stellen(model, proc, AUFTRAG + f["frage"])
            m = re.search(r"\{.*\}", roh, re.S)
            try:
                q = json.loads(m.group(0)) if m else {}
            except Exception:
                q = {}
            start = kontexte[f["id"]]["V8"][0]  # Rang 1 des gemeinsamen Suchkerns
            antwort, gelesen = ausfuehren(q, start, artikel)
            fh.write(json.dumps({"id": f["id"], "weg": "A", "modell": MODEL, "denken": False,
                                 "text": json.dumps({"antwort": antwort}, ensure_ascii=False), "abfrage": q,
                                 "abfrage_roh": roh, "gelesen": gelesen, "eingabe_tokens": n_in,
                                 "sekunden": round(time.time() - t0, 2)}, ensure_ascii=False) + "\n")
            fh.flush()
    print("fertig", LAUF, flush=True)


if __name__ == "__main__":
    main()
