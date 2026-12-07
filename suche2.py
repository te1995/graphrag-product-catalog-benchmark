"""Zwei weitere Suchvarianten fuer die reine Vektorsuche (ohne Graph), gleicher Bestand, gleiche Fragen.

Aufruf: python suche2.py nachsortierung   -> Wege V8r, V20r
        python suche2.py nemotron         -> Wege V8n, V20n
Ergaenzt laeufe/kontexte.json um die neuen Wege und druckt, wie oft der Kontext vollstaendig ist.

  V8r/V20r  BAAI/bge-m3 holt die 50 aehnlichsten Datensaetze, der Kreuzkodierer BAAI/bge-reranker-v2-m3
            sortiert sie nach, die besten 8 bzw. 20 bleiben
  V8n/V20n  Vektorsuche mit dem groesseren Einbettungsmodell nvidia/llama-embed-nemotron-8b (8 Bit)

Wie in suche.py steht ein in der Frage woertlich genannter Artikel immer an erster Stelle.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

BASE = Path(__file__).parent
MODUS = sys.argv[1]
artikel = json.loads((BASE / "daten/artikel.json").read_text())
fragen = json.loads((BASE / "daten/fragen.json").read_text())
nummern = [a["artikelnummer"] for a in artikel]
idx = {n: i for i, n in enumerate(nummern)}
texte = [a["text"] for a in artikel]
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-.]*[A-Za-z0-9]")


def mit_genannten(fi, order):
    genannt = [t for t in TOKEN.findall(fragen[fi]["frage"]) if t in idx]
    return genannt + [n for n in order if n not in genannt]


if MODUS == "nachsortierung":
    from sentence_transformers import CrossEncoder, SentenceTransformer

    emb = SentenceTransformer("BAAI/bge-m3", device="cuda")
    emb.half()
    E = emb.encode(texte, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    Q = emb.encode([f["frage"] for f in fragen], batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    S = Q @ E.T
    ce = CrossEncoder("BAAI/bge-reranker-v2-m3", device="cuda", max_length=512)
    ordnungen = []
    for fi, f in enumerate(fragen):
        top = [int(j) for j in np.argsort(-S[fi])[:50]]
        sc = ce.predict([(f["frage"], texte[j]) for j in top], batch_size=50, show_progress_bar=False)
        ordnungen.append([nummern[top[k]] for k in np.argsort(-np.asarray(sc))])
    namen = ("V8r", "V20r")
elif MODUS == "nemotron":
    import torch
    from sentence_transformers import SentenceTransformer
    from transformers import BitsAndBytesConfig

    emb = SentenceTransformer("nvidia/llama-embed-nemotron-8b", trust_remote_code=True,
                              model_kwargs={"attn_implementation": "eager",
                                            "quantization_config": BitsAndBytesConfig(load_in_8bit=True)},
                              tokenizer_kwargs={"padding_side": "left"})
    print("geladen, VRAM", round(torch.cuda.memory_allocated() / 2**30, 1), "GiB", flush=True)
    E = emb.encode(texte, batch_size=8, normalize_embeddings=True, show_progress_bar=False, prompt_name="document")
    Q = emb.encode([f["frage"] for f in fragen], batch_size=8, normalize_embeddings=True, show_progress_bar=False,
                   prompt_name="query")
    S = np.asarray(Q, dtype=np.float32) @ np.asarray(E, dtype=np.float32).T
    ordnungen = [[nummern[j] for j in np.argsort(-S[fi])] for fi in range(len(fragen))]
    namen = ("V8n", "V20n")
else:
    raise SystemExit("Modus: nachsortierung | nemotron")

pfad = BASE / "laeufe/kontexte.json"
kontexte = json.loads(pfad.read_text())
stat = {}
for fi, f in enumerate(fragen):
    order = mit_genannten(fi, ordnungen[fi])
    for name, k in zip(namen, (8, 20)):
        kontexte[f["id"]][name] = order[:k]
        s = stat.setdefault((f["typ"], name), [0, 0])
        s[0] += 1
        s[1] += int(set(f["noetig"]) <= set(order[:k]))
pfad.write_text(json.dumps(kontexte, ensure_ascii=False))
print("Kontext vollstaendig je Fragetyp:")
for t in ("T1", "T2", "T3", "T4", "T5"):
    print(t, " ".join(f"{n} {stat[(t, n)][1]:2d}/{stat[(t, n)][0]}" for n in namen))
print("T2-T5 gesamt:", " ".join(f"{n} {sum(stat[(t, n)][1] for t in ('T2', 'T3', 'T4', 'T5'))}/120" for n in namen))
r1 = sum(mit_genannten(fi, ordnungen[fi])[0] == f["artikel"] for fi, f in enumerate(fragen))
print("gefragter Artikel auf Rang 1:", r1, "/ 150")
