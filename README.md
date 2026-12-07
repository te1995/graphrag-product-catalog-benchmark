# GraphRAG vs. RAG on a product catalog

Code, data and raw model answers for a small experiment: 150 questions against a synthetic wholesale
catalog, six ways of building the context, five models.

Write-ups:

- English: [GraphRAG vs. RAG on a Product Catalog](https://dagentic.de/blog/graphrag-vs-rag-product-catalog/)
- German, with the business view for wholesalers: [GraphRAG oder RAG am Artikelstamm](https://dagentic.de/blog/graphrag-wissensgraph-artikelstamm-grosshandel/)

The experiment ran on 24 and 25 November 2026. It is a workshop experiment, not a study.

## Result

Correct answers on the 120 linked questions. An answer counts as correct only if it lists exactly the
right items.

| Path | Full context retrieved | Claude Opus 5.5 | Claude Haiku 5.5 | Qwen 27B | Qwen 9B | Qwen 4B |
|---|---|---|---|---|---|---|
| Vector RAG, top 8 (`V8`) | 15 | 15 | 15 | 15 | 30 | 20 |
| Vector RAG, top 20 (`V20`) | 38 | 38 | 38 | 39 | 28 | 24 |
| GraphRAG, 1 hop (`G1`) | 72 | 72 | 70 | 72 | 45 | 37 |
| GraphRAG, 2 hops (`G2`) | 119 | 119 | 119 | 118 | 44 | 33 |
| GraphRAG, 2 hops, ordered (`G2o`) | 119 | 119 | 119 | 119 | 85 | 75 |
| Tool calling (`A`) | 120 | 120 | 120 | 120 | 95 | 113 |

"Full context retrieved" counts the questions where retrieval delivered every record the answer needs.
It depends only on the path. The 30 simple questions (supplier of an item) were answered correctly by
every model on every path.

`python auswertung.py a_opus55 a_haiku55 a_27bd a_9b a_4b` prints this table from the raw answers.

## What is in here

The code and the data are in German, because the catalog imitates a German electrical wholesaler.

| File | What it does |
|---|---|
| `stamm.py` | Generates the catalog (456 items, 1,113 links: substitute, accessory, successor) and 150 questions with known answers. Fixed seed. |
| `suche.py` | Builds the context per question for `V8`, `V20`, `G1`, `G2`. Embeddings: BAAI/bge-m3. |
| `suche2.py` | Reranks the top 50 with BAAI/bge-reranker-v2-m3 (`V8r`, `V20r`). |
| `antworten.py` | A local model (transformers) answers every question with every context. |
| `abfrage.py` | Path `A`: the model turns the question into a query with three parameters, code follows the links and checks the conditions. |
| `antworten_api.py` | The same paths against a local llama.cpp server (GGUF models). |
| `antworten_claude.py` | The same paths through the Claude API (Message Batches). Needs `ANTHROPIC_API_KEY`. |
| `auswertung.py` | Judges every answer and prints the result table. |
| `pruefung.py` | Recomputes what a completeness check in code would change, without a new model run. |
| `daten/` | The generated catalog (`artikel.json`) and questions (`fragen.json`). |
| `laeufe/` | Retrieved contexts (`kontexte.json`) and raw model answers (gzip). |
| `ergebnisse/` | Evaluation output per run. |

A few terms: *Artikel* = item, *Ersatz* = substitute, *Zubehör* = accessory, *Nachfolger* = successor,
*Lieferant* = supplier, *Weg* = path, *richtig* / *falsch* = correct / wrong, *Enthaltung* = the model
reported a missing record.

The German protocol with the mapping from table cells to result fields, and the order in which
decisions were made, is in [PROTOKOLL.de.md](PROTOKOLL.de.md).

## Recompute the numbers

No GPU and no API key needed. Python 3 standard library only.

```
python stamm.py
gunzip -k laeufe/*.jsonl.gz
python auswertung.py a_opus55 a_haiku55 a_27bd a_9b a_4b
python pruefung.py a_opus55 a_haiku55 a_27bd a_9b a_4b
```

`stamm.py` reproduces `daten/artikel.json` and `daten/fragen.json` byte for byte. The two evaluation
scripts reproduce `ergebnisse/auswertung_ausgabe.txt` and `ergebnisse/pruefung_ausgabe.txt`.

## Run it yourself

Retrieval and the local runs need a GPU (the experiment used a single 16 GB card) and `torch`,
`transformers`, `sentence-transformers`, `numpy` and, for 4-bit loading, `bitsandbytes`. The Claude
runs need the `anthropic` package.

```
python suche.py
python suche2.py nachsortierung
python antworten.py Qwen/Qwen3.5-9B my_run --quant4 --wege V8,V20,G1,G2,G2o
python abfrage.py Qwen/Qwen3.5-9B my_run --quant4
python auswertung.py my_run
```

Model conditions in the published runs:

| Run | Model and conditions |
|---|---|
| `a_opus55` | claude-opus-5-5, batch API, effort "low" |
| `a_haiku55` | claude-haiku-5-5, otherwise the same |
| `a_27bd` | Qwen3.8-27B, GGUF UD-IQ3_S (about 12 GB), llama.cpp, thinking on |
| `a_9b` | Qwen3.5-9B in 4 bit, no thinking |
| `a_4b` | Qwen3.5-4B in 16 bit, no thinking |
| `a_27bo_ohne_denken_teil` | the 27B model without thinking, stopped after 415 answers; only used to compare with and without thinking on the same questions |

All local runs at temperature 0. Prompts, questions and contexts are the same in every run.

## Limits

- The catalog is made up and clean. Every link is filled in, which is exactly what a grown ERP often lacks.
- 30 questions per type, five question patterns. That supports the large gaps, not differences of a few answers.
- The ordered path, tool calling, the 27B model and both Claude models were added after the first
  evaluation. Prompts, questions and contexts were not changed after the first run.
- Claude and Qwen 27B ran with thinking, the 9B and 4B models without.
- `laeufe/kontexte.json` also contains `V8n` and `V20n` from an attempt with a second embedding model.
  That attempt gave no usable result and is not evaluated.

All manufacturer, supplier and product names are invented. Any resemblance to real companies or
products is unintended.

## Author

Tobias Egner, [Dagentic](https://dagentic.de/en/)
