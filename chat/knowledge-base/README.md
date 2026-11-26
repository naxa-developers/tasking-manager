# TMBot knowledge base

These 32 Markdown documents are what the assistant searches for documentation
answers. They are written for end users (mappers, validators, project
managers, administrators), not for developers. The folder a file sits in is
its audience; `faq.md` covers everyone.

This README is not indexed: the chunker skips `README.md` and `06-provenance.md`.

## Frontmatter

| Key | Meaning |
|---|---|
| `id` | Stable document id, e.g. `KB-GEN-03` |
| `title` | Document title; also the top-level heading path |
| `status` | `published`, or `archived` to hide the document from retrieval |
| `priority` | `P0`–`P2` editorial priority |
| `authoritative` | `true` when other documents link here instead of repeating it |
| `topics` | Topic tags, copied into every chunk's metadata |
| `inventory_rows` | Rows of the original content inventory this document covers |
| `sources` | Where the facts came from: `backend:`/`frontend:` paths in this repo, LearnOSM `guide:` and OSM `wiki:` snapshots |

## Build

The pipeline has three steps. Each output is a build artifact and is not committed.

```bash
# 1. Markdown -> chunks.json (heading-aware, 600-token budget, one chunk per FAQ question)
python -m chat.kb.chunk --kb chat/knowledge-base --write chat/data/chunks.json

# 2. chunks.json -> pgvector. Needs the embedding service and a database with
#    the vector extension. Always pass --truncate: without it a rerun inserts
#    duplicate rows.
python -m chat.kb.scripts.index_kb --chunks chat/data/chunks.json --truncate

# 3. Restart the backend. Each worker loads chunks.json once (for BM25) and
#    reads vectors from the table, so both must come from the same build.
```

`chunk.py` counts tokens with tiktoken's `o200k_base` encoding. If the machine
cannot download it, litellm ships a copy:
`TIKTOKEN_CACHE_DIR=<site-packages>/litellm/litellm_core_utils/tokenizers`.

## Writing rules the chunker relies on

- `#` is the document title, `##` a section, `###` a subsection.
- In `faq.md`, every question is a `###` heading ending in `?`. Each question
  becomes its own chunk.
- A heading is repeated at the top of its chunk so the chunk reads correctly on
  its own. The exception: if the heading text already appears in the first 300
  characters of the section, it is not repeated.
- Sections pack together up to 600 tokens. A longer section is split by
  paragraph.

## Recovery note (2026-11-25)

The original Markdown sources were never committed. These files were rebuilt
from the last chunk build, `chat/data/chunks.old.json` (83 chunks, generated
2026-09-29 at commit `a32fc4f26`), by inverting `chat/kb/chunk.py`.

How the rebuild was checked:

- Re-chunking these files reproduces all 83 chunks of `chunks.old.json`
  exactly: text, ids, heading paths, frontmatter metadata and token counts.
- 26 of 32 document bodies are byte-identical to the originals; their
  `doc_hash` matches.
- In the other 6, the content is complete, but a heading level or an empty
  parent heading may differ from the original:
  - `administrator/03-user-management.md`
  - `administrator/04-system-configuration.md`
  - `general/13-error-codes-and-troubleshooting.md`
  - `general/14-mapswipe-campaigns-and-partners.md`
  - `mapper/05-comments-history-and-lock-management.md`
  - `validator/01-validation-workflow.md`

Not recoverable:

- the `roles`/`personas` frontmatter keys, which the chunker never copied into
  chunks;
- the original `README.md` and `06-provenance.md`;
- the LearnOSM and OSM wiki snapshots listed under `sources:`
  (`retrieval/sources/*.json`).

Also not recoverable: the larger 4,605-chunk corpus some later commits refer
to. It was built outside this repo, in "tm-kb", and only the 83 curated chunks
here survived. Every evaluation in `chat/eval/` used these 83.

To check the rebuild again:

```bash
python -m chat.kb.chunk --kb chat/knowledge-base --write /tmp/kb_check.json
python - <<'EOF'
import json
old = {c["id"]: c["embedding_hash"] for c in json.load(open("chat/data/chunks.old.json"))["chunks"]}
new = {c["id"]: c["embedding_hash"] for c in json.load(open("/tmp/kb_check.json"))["chunks"]}
print("identical:", old == new, f"({len(new)} chunks)")
EOF
```

## Changes after the recovery

- 2026-11-26: `faq.md` gained a "Roles, organizations and conduct" section
  (becoming a validator, project manager rights, adding an organization,
  reporting a user). These answers are new, written from the permission code
  listed in its `sources`; they were not part of the original build, so the
  build no longer matches `chunks.old.json` for `faq.md`.
