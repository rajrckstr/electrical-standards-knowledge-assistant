# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

Early-stage knowledge assistant for electrical standards. There is no application code yet: `README.md` is only a title, and `src/` holds a single sample LLM script. There is no test suite, linter, build step or CI config, so don't assume any exist.

## Setup and commands

Python virtualenv at the repo root (`.venv/`, which the VS Code setting `python.defaultInterpreterPath` points to):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` at the repo root (git-ignored; there is no `.env.example`). `src/hello_llm.py` reads `OPENAI_API_KEY` and `MODEL_NAME` from it, and hardcodes `base_url="https://openai.vocareum.com/v1"` and the model `gpt-4o-mini`. The `MODEL_NAME` value is read but never used.

```bash
python src/hello_llm.py    # sends three sample questions to gpt-4o-mini and prints the replies (calls the OpenAI API)
```

`requirements.txt` lists `fastapi`, `streamlit`, `pydantic`, `tenacity`, `httpx` and `tiktoken`, but no code at the repo root uses them yet. Don't treat them as evidence of an existing API or UI.

## Corpus

`docs/corpus/` holds 19 single-page PDFs named `Table_B-52-<n>.pdf` (including `Table_B-52-1.1.pdf`; numbers 16 and 18 are absent). They are table pages, so text extraction has to deal with tabular layout. They are the source material the assistant is meant to answer from. `docs/adr/` is an empty folder for architecture decision records.
