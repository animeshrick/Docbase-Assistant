# Framework plan: LangChain, LangGraph, LangSmith, LlamaIndex

Status: plan only. No code is written until the owner says "CODE" (see `docs/working-rules.md`).

## Short answer
Yes, all four can be used in Docbase Assistant. Adopt each one only where it replaces work you would otherwise have to build and maintain yourself. The week plan is built from scratch for learning, so the default is to write the core RAG logic by hand and add a framework only at the step where it helps.

## What each one is, and what it costs

| Tool | What it does | Licence | Cost for this project |
|---|---|---|---|
| LangChain | Helper library: model, embedding and vector store wrappers, text splitters, prompt templates | MIT (open source) | Free |
| LangGraph | Builds multi-step flows as graphs (for example: retrieve, check, answer, ask again) | MIT library, free | Free. The hosted server is a paid, separate product, which we won't use |
| LangSmith | Records every LLM call, shows traces, and runs evaluations | Proprietary hosted service | Free Developer plan: 1 seat, 5,000 base traces per month. Do not add a card, so the limit stays a hard cap |
| LlamaIndex | Document loading, node parsing, retrieval, and LlamaParse (already in use) | Open source | The framework is free. LlamaParse has a free monthly credit limit, which we already hit |

Facts checked on 2 Dec 2026 from the vendor pricing pages: the LangSmith Developer plan allows 5,000 traces per month and 1 seat, and it is capped until a card is added. LangGraph is MIT-licensed. Re-check the pricing pages before you rely on the numbers.

## Where each fits in the week plan

| Week | Current plan | Framework option | Recommendation |
|---|---|---|---|
| 1: ingest and chunk | Hand-written chunker, LlamaParse for parsing | LlamaIndex node parser could replace the chunker | Keep the hand-written chunker. Learning the chunking rules is the point of week 1 |
| 2: embeddings and search | Voyage AI embeddings, ChromaDB, own search function | LangChain has Voyage and Chroma wrappers | Keep your own search function. Use the Voyage and Chroma client libraries directly |
| 3: answers with citations | Groq, own prompt, FastAPI `/ask` | LangChain has a Groq wrapper; LangGraph could run the answer flow | Keep the own prompt and endpoint. Add LangSmith tracing here (see below) |
| 4: Streamlit UI | Streamlit app | None needed | No framework |
| 5: evaluation | `run_eval.py`, BM25 hybrid search | LangSmith evaluations | Use LangSmith for the run history only if the free traces cover it. Keep `run_eval.py` as the scorer |
| 6: logs and deployment | SQLite logs, Docker, Hugging Face | LangSmith for traces; LangGraph server is not needed | Keep SQLite logs as the main record. Use LangSmith only as a second view |

## Recommended adoption order

1. **Week 3: add LangSmith tracing, no other framework yet.**
   - Turn tracing on for the `/ask` path only.
   - Check the free trace count after a day of testing. It should be well under 5,000.
   - Benefit: you can see the exact prompt, the chunks sent, and the answer for every question. This is useful for debugging.

2. **Week 5: use LangSmith for evaluation runs if it saves time.** Keep `run_eval.py` as the source of your scores, so the CV numbers don't depend on one vendor.

3. **Week 6 or later, optional: LangGraph.** Only if the answer flow grows past one step (for example, rewriting the question, then retrieving, then checking the answer). Otherwise it adds complexity for no gain.

4. **LlamaIndex: do not adopt in the core pipeline.** LlamaParse is already used directly through its client, which is enough.

## Rules to follow
- Keep the free-tools rule. Do not add a card to LangSmith, and do not use paid LangGraph hosting.
- Pin library versions in `requirements.txt`. These frameworks change APIs often, and an unpinned upgrade can break the project overnight.
- Keep your own code between the framework and the data. If you ever drop LangSmith, only the tracing line should need to change.
- Never send real HR documents to a tracing service without checking that the policy allows it. The LangSmith trace records the full prompt and the text of the chunks, which means the policy text leaves your machine.

## Risks
- **Learning:** if the framework does the work, you learn less. For a CV project, be able to explain each step without the framework.
- **Trace limit:** 5,000 traces per month is shared across everything that sends traces. A test loop that runs many times can use it up.
- **API churn:** LangChain has changed its APIs several times. Read the docs for the exact version you pin.
- **Lock-in:** the more of the pipeline is written in LangGraph or LlamaIndex classes, the harder it is to change later.

## Decision needed from you
- Do you want LangSmith tracing from week 3, or keep the project fully without any hosted service until deployment?
