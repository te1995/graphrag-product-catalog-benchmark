"""Dieselben Fragen und Kontexte ueber die Claude-API (Message Batches, halber Preis).

Aufruf: python antworten_claude.py probe  <modell>            eine einzelne Anfrage, zur Kontrolle
        python antworten_claude.py senden <modell> <laufname>  Stapel anlegen (1.200 Anfragen)
        python antworten_claude.py holen  <laufname>           Status pruefen; wenn fertig, Ergebnisse schreiben

Schreibt laeufe/<laufname>.jsonl im selben Format wie antworten.py / abfrage.py.
Auftragstexte und Abfrage-Logik kommen unveraendert aus antworten.py und abfrage.py.
Denken laesst sich bei den aktuellen Modellen nicht abschalten; die Denktiefe steht auf der niedrigsten Stufe.
"""
import json
import re
import sys
from pathlib import Path

import anthropic
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

BASE = Path(__file__).parent
MODUS = sys.argv[1]
_argv = sys.argv
sys.argv = [_argv[0], "claude", "claude"]  # die importierten Module lesen Modell und Laufname aus argv
from antworten import AUFTRAG, geordnet  # noqa: E402
from abfrage import AUFTRAG as AUFTRAG_ABFRAGE, ausfuehren  # noqa: E402

sys.argv = _argv
WEGE = ["V8", "V20", "V8r", "V20r", "G1", "G2", "G2o"]
MAX_TOKENS = 2000  # Raum fuer den Denkteil und die kurze JSON-Antwort

artikel = {a["artikelnummer"]: a for a in json.loads((BASE / "daten/artikel.json").read_text())}
fragen = json.loads((BASE / "daten/fragen.json").read_text())
kontexte = json.loads((BASE / "laeufe/kontexte.json").read_text())
client = anthropic.Anthropic()


def prompt(f, weg):
    if weg == "A":
        return AUFTRAG_ABFRAGE + f["frage"]
    if weg == "G2o":
        daten = geordnet(kontexte[f["id"]]["G2"], artikel)
    else:
        daten = "\n".join("- " + artikel[n]["text"] for n in kontexte[f["id"]][weg])
    return AUFTRAG + daten + "\n\nFrage: " + f["frage"]


def params(modell, text):
    return MessageCreateParamsNonStreaming(model=modell, max_tokens=MAX_TOKENS,
                                           output_config={"effort": "low"},
                                           messages=[{"role": "user", "content": text}])


def zeile(f, weg, modell, msg):
    text = "".join(b.text for b in msg.content if b.type == "text")
    rec = {"id": f["id"], "weg": weg, "modell": modell, "denken": True, "text": text,
           "eingabe_tokens": msg.usage.input_tokens, "ausgabe_tokens": msg.usage.output_tokens,
           "stop_reason": msg.stop_reason, "sekunden": 0}
    if weg == "A":
        m = re.search(r"\{.*\}", text, re.S)
        try:
            q = json.loads(m.group(0)) if m else {}
        except Exception:
            q = {}
        antwort, gelesen = ausfuehren(q, kontexte[f["id"]]["V8"][0], artikel)
        rec.update(text=json.dumps({"antwort": antwort}, ensure_ascii=False), abfrage=q, abfrage_roh=text,
                   gelesen=gelesen)
    return rec


if MODUS == "probe":
    modell = sys.argv[2]
    f = next(x for x in fragen if x["id"] == "T3-11")
    for weg in ("G2o", "A"):
        msg = client.messages.create(**params(modell, prompt(f, weg)))
        r = zeile(f, weg, modell, msg)
        print(weg, "| stop:", r["stop_reason"], "| Tokens ein/aus:", r["eingabe_tokens"], r["ausgabe_tokens"], "|",
              r["text"][:120].replace("\n", " "), "| wahr:", f["antwort"])
elif MODUS == "senden":
    modell, lauf = sys.argv[2], sys.argv[3]
    reqs = [Request(custom_id=f"{f['id']}__{weg}", params=params(modell, prompt(f, weg)))
            for f in fragen for weg in WEGE + ["A"]]
    batch = client.messages.batches.create(requests=reqs)
    (BASE / "laeufe" / f"{lauf}_batch.json").write_text(json.dumps({"batch_id": batch.id, "modell": modell,
                                                                    "anfragen": len(reqs)}))
    print("Stapel angelegt:", batch.id, "|", len(reqs), "Anfragen |", batch.processing_status)
elif MODUS == "holen":
    lauf = sys.argv[2]
    info = json.loads((BASE / "laeufe" / f"{lauf}_batch.json").read_text())
    batch = client.messages.batches.retrieve(info["batch_id"])
    c = batch.request_counts
    print("Status:", batch.processing_status, "| fertig", c.succeeded, "| in Arbeit", c.processing, "| Fehler", c.errored,
          "| abgelaufen", c.expired, "| abgebrochen", c.canceled)
    if batch.processing_status == "ended":
        fmap = {f["id"]: f for f in fragen}
        ein = aus = 0
        andere = []
        with (BASE / "laeufe" / f"{lauf}.jsonl").open("w") as fh:
            for res in client.messages.batches.results(info["batch_id"]):
                fid, weg = res.custom_id.split("__")
                if res.result.type != "succeeded":
                    andere.append((res.custom_id, res.result.type))
                    continue
                r = zeile(fmap[fid], weg, info["modell"], res.result.message)
                ein += r["eingabe_tokens"]
                aus += r["ausgabe_tokens"]
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("geschrieben | Tokens ein", ein, "aus", aus, "| nicht erfolgreich:", andere[:10], len(andere))
else:
    raise SystemExit("Modus: probe | senden | holen")
