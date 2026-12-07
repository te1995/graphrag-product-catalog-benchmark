"""Laesst ein lokales Sprachmodell jede Testfrage mit jedem der vier Kontexte beantworten.

Aufruf: python antworten.py <modell> <laufname> [--quant4] [--limit N] [--wege V8,G2,G2o] [--denken]
Schreibt laeufe/<laufname>.jsonl (fortsetzbar).

Weg "G2o": dieselben Datensaetze wie G2, aber entlang der Beziehungen geordnet (je Startartikel seine
Ersatzartikel, sein Zubehoer und sein Nachfolger samt dessen Ersatzartikeln als eingerueckte Bloecke).
--denken: das Modell darf vor der Antwort einen Denkabschnitt schreiben (enable_thinking).
"""
import json
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForImageTextToText, AutoProcessor

BASE = Path(__file__).parent
MODEL, LAUF = sys.argv[1], sys.argv[2]
QUANT4 = "--quant4" in sys.argv
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
WEGE = sys.argv[sys.argv.index("--wege") + 1].split(",") if "--wege" in sys.argv else ["V8", "V20", "G1", "G2"]
DENKEN = "--denken" in sys.argv

AUFTRAG = """Du beantwortest eine Frage aus dem Innendienst eines Großhändlers. Nutze ausschließlich die Artikeldatensätze unten, kein eigenes Wissen.

Antworte nur mit JSON in dieser Form: {"antwort": [...]}
- Wird nach Artikeln gefragt, enthält die Liste die Artikelnummern, die alle Bedingungen der Frage erfüllen.
- Wird nach dem Lieferanten gefragt, enthält die Liste den Namen des Lieferanten.
- Erfüllt kein Artikel die Bedingungen, antworte {"antwort": []}.
- Fehlt ein Datensatz, den du zur Beantwortung brauchst, antworte {"antwort": null}. Rate nicht.

Als lieferbar gilt nur ein Artikel mit dem Status "ab Lager lieferbar".

Artikeldatensätze:
"""


def load():
    kw = dict(device_map="cuda")
    if QUANT4:
        from transformers import BitsAndBytesConfig
        kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                       bnb_4bit_compute_dtype=torch.bfloat16)
    else:
        kw["dtype"] = torch.bfloat16
    return AutoModelForImageTextToText.from_pretrained(MODEL, **kw).eval(), AutoProcessor.from_pretrained(MODEL)


@torch.inference_mode()
def frage_stellen(model, proc, prompt):
    msgs = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
    inputs = proc.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True, return_dict=True,
                                      return_tensors="pt", enable_thinking=DENKEN).to(model.device)
    out = model.generate(**inputs, max_new_tokens=2000 if DENKEN else 160, do_sample=False)
    n_in = inputs["input_ids"].shape[1]
    return proc.tokenizer.decode(out[0, n_in:], skip_special_tokens=True), n_in


def geordnet(ctx, artikel):
    """Datensaetze entlang der Beziehungen anordnen; die ersten drei Eintraege sind die Startartikel."""
    drin, gezeigt, z = set(ctx), set(), []

    def blatt(n, tiefe):
        gezeigt.add(n)
        z.append("  " * tiefe + "- " + artikel[n]["text"])

    def gruppe(n, tiefe):
        a = artikel[n]
        for label, key in (("Ersatzartikel", "ersatz"), ("Zubehör", "zubehoer")):
            ns = [m for m in a[key] if m in drin]
            if ns:
                z.append("  " * tiefe + f"{label} von {n}:")
                for m in ns:
                    blatt(m, tiefe + 1)

    for seed in ctx[:3]:
        blatt(seed, 0)
        gruppe(seed, 1)
        nf = artikel[seed]["nachfolger"]
        if nf in drin:
            z.append(f"  Nachfolger von {seed}:")
            blatt(nf, 2)
            gruppe(nf, 3)
    rest = [n for n in ctx if n not in gezeigt]
    if rest:
        z.append("Weitere Datensätze:")
        z += ["- " + artikel[n]["text"] for n in rest]
    return "\n".join(z)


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
    print("geladen, VRAM", round(torch.cuda.memory_allocated() / 2**30, 1), "GiB", flush=True)
    with pfad.open("a") as fh:
        for f in fragen:
            for weg in WEGE:
                if (f["id"], weg) in fertig:
                    continue
                if weg == "G2o":
                    daten = geordnet(kontexte[f["id"]]["G2"], artikel)
                else:
                    daten = "\n".join("- " + artikel[n]["text"] for n in kontexte[f["id"]][weg])
                prompt = AUFTRAG + daten + "\n\nFrage: " + f["frage"]
                t0 = time.time()
                text, n_in = frage_stellen(model, proc, prompt)
                fh.write(json.dumps({"id": f["id"], "weg": weg, "modell": MODEL, "denken": DENKEN, "text": text,
                                     "eingabe_tokens": n_in, "sekunden": round(time.time() - t0, 2)},
                                    ensure_ascii=False) + "\n")
                fh.flush()
            print(f["id"], flush=True)


if __name__ == "__main__":
    main()
