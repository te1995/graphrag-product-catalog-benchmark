"""Wie antworten.py und abfrage.py, aber gegen einen lokalen Server mit OpenAI-kompatibler Schnittstelle
(llama.cpp), fuer Modelle, die als GGUF-Datei vorliegen.

Aufruf: python antworten_api.py <modellname> <laufname> [--url http://127.0.0.1:8091] [--limit N]
                                 [--wege V8,G2,G2o] [--ohne-abfrage] [--nur-verknuepft] [--denken]
--denken: der Server laeuft mit eingeschaltetem Denkmodus; die Antwort bekommt entsprechend mehr Raum.
Schreibt laeufe/<laufname>.jsonl (fortsetzbar). Sechs Wege: V8, V20, G1, G2, G2o, A.
Auftragstexte und Abfrage-Logik kommen unveraendert aus antworten.py und abfrage.py.
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
MODEL, LAUF = sys.argv[1], sys.argv[2]
URL = sys.argv[sys.argv.index("--url") + 1] if "--url" in sys.argv else "http://127.0.0.1:8091"
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None

_argv = sys.argv
sys.argv = [_argv[0], MODEL, LAUF]  # die importierten Module lesen Modell und Laufname aus argv
from antworten import AUFTRAG, geordnet  # noqa: E402
from abfrage import AUFTRAG as AUFTRAG_ABFRAGE, ausfuehren  # noqa: E402

sys.argv = _argv
WEGE = _argv[_argv.index("--wege") + 1].split(",") if "--wege" in _argv else ["V8", "V20", "V8r", "V20r", "G1", "G2", "G2o"]
DENKEN = "--denken" in _argv
MIT_ABFRAGE = "--ohne-abfrage" not in _argv
NUR_VERKNUEPFT = "--nur-verknuepft" in _argv
RAUM = 3000 if DENKEN else 0  # zusaetzliche Tokens fuer den Denkteil


def frage_stellen(prompt, max_tokens):
    body = json.dumps({"messages": [{"role": "user", "content": prompt}], "temperature": 0, "seed": 1,
                       "max_tokens": max_tokens, "cache_prompt": False}).encode()
    req = urllib.request.Request(URL + "/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.load(r)
    m = d["choices"][0]["message"]
    LETZTE.update(denk_zeichen=len(m.get("reasoning_content") or ""), ausgabe_tokens=d["usage"].get("completion_tokens"),
                  ende=d["choices"][0].get("finish_reason"))
    return m.get("content") or "", d["usage"]["prompt_tokens"]


LETZTE = {}


def main():
    artikel = {a["artikelnummer"]: a for a in json.loads((BASE / "daten/artikel.json").read_text())}
    fragen = json.loads((BASE / "daten/fragen.json").read_text())
    kontexte = json.loads((BASE / "laeufe/kontexte.json").read_text())
    if NUR_VERKNUEPFT:
        fragen = [f for f in fragen if f["typ"] != "T1"]
    if LIMIT:
        fragen = fragen[::max(1, len(fragen) // LIMIT)][:LIMIT]
    pfad = BASE / "laeufe" / f"{LAUF}.jsonl"
    fertig = set()
    if pfad.exists():
        fertig = {(r["id"], r["weg"]) for r in map(json.loads, pfad.read_text().splitlines())}
    with pfad.open("a") as fh:
        for f in fragen:
            for weg in WEGE:
                if (f["id"], weg) in fertig:
                    continue
                if weg == "G2o":
                    daten = geordnet(kontexte[f["id"]]["G2"], artikel)
                else:
                    daten = "\n".join("- " + artikel[n]["text"] for n in kontexte[f["id"]][weg])
                t0 = time.time()
                text, n_in = frage_stellen(AUFTRAG + daten + "\n\nFrage: " + f["frage"], 160 + RAUM)
                fh.write(json.dumps({"id": f["id"], "weg": weg, "modell": MODEL, "denken": DENKEN, "text": text,
                                     "eingabe_tokens": n_in, "sekunden": round(time.time() - t0, 2), **LETZTE},
                                    ensure_ascii=False) + "\n")
                fh.flush()
            if MIT_ABFRAGE and (f["id"], "A") not in fertig:
                t0 = time.time()
                roh, n_in = frage_stellen(AUFTRAG_ABFRAGE + f["frage"], 80 + RAUM)
                m = re.search(r"\{.*\}", roh, re.S)
                try:
                    q = json.loads(m.group(0)) if m else {}
                except Exception:
                    q = {}
                antwort, gelesen = ausfuehren(q, kontexte[f["id"]]["V8"][0], artikel)
                fh.write(json.dumps({"id": f["id"], "weg": "A", "modell": MODEL, "denken": False,
                                     "text": json.dumps({"antwort": antwort}, ensure_ascii=False), "abfrage": q,
                                     "abfrage_roh": roh, "gelesen": gelesen, "eingabe_tokens": n_in,
                                     "sekunden": round(time.time() - t0, 2)}, ensure_ascii=False) + "\n")
                fh.flush()
            print(f["id"], flush=True)


if __name__ == "__main__":
    main()
