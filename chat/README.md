# chat — the minimal Tasking Manager assistant

Six stages, one path. The router decides the route; the injection guard, the
retrieval gate, and the canned responses are deterministic.

```
question
  → chat.guard        deterministic injection check (the only non-LLM input gate)
  → chat.router       one LLM call → route: KB | DOMAIN | BOTH | ACTION_REQUEST | OUT_OF_SCOPE
  → chat.retrieval    cosine + BM25 (TM synonyms), RRF, optional rerank,
                      neighbouring-chunk expansion          (KB, BOTH, ACTION_REQUEST)
  → chat.retrieval_gate  dense/lexical (or rerank) gate     (KB, BOTH, ACTION_REQUEST)
  → chat.domain       read-only typed operations           (DOMAIN, BOTH)
  → chat.generate     one LLM call → answer + citations
```

`OUT_OF_SCOPE` and a failed retrieval gate never reach generation; they return
canned copy. A `BOTH` turn whose KB arm fails the gate can still answer from
the domain evidence.

`ACTION_REQUEST` is a request to *do* something (lock a task, join a team,
change a setting). The assistant never acts: the answer starts with a fixed
"I can't make changes" preface and the model then explains, from the guides,
how the user can do it themselves. No domain operation runs on that route.

On a first turn the pipeline starts retrieval while the router is still
deciding (speculative retrieval) and discards it when the route needs no
passages. Follow-ups retrieve with the router's standalone `search_query`, so
"and how do I validate it?" searches for the full question.

When the router picks a project operation but the user named a project instead
of giving an id, the name is resolved against projects the user can read. One
match is used; several, or none, produce a short clarification listing the
candidates (or the user's recent projects) instead of a guess.

The gate judges the top fused passage by its dense (vector) score. When keyword
search alone put a passage first, so the vector arm never ranked it, the gate
uses the strongest passage the vector arm did score instead, and rejects the turn
(`keyword_only`) when there is none. Keyword overlap alone never opens the gate.

A **turn** is one question and its answer, stored as a single row and exchanged
as a single object. A session is a list of turns — not a stream of role-tagged
messages.

## Layout

| File | Role |
|---|---|
| `pipeline.py` | `prepare_turn()` / `answer_prepared()` / `stream_prepared()`, `Turn` result |
| `router.py` | router prompt, JSON schema (route and op names are enums), validation, KB fallback |
| `router_examples.json` | few-shot examples; optionally picked per question by similarity |
| `retrieval.py` | hybrid pgvector + BM25 retriever (RRF), rerank, neighbour expansion |
| `retrieval_extras.py` | TM synonym expansion, reranker client, neighbour keys |
| `retrieval_gate.py` | dense/lexical (or rerank-score) relevance gate before generation |
| `generate.py` | passage cleaning, prompt fitting, generation (one-shot and stream) |
| `guard.py` | injection detection, untrusted-text neutralization, prompt-fence escaping |
| `answer_cache.py` | per-worker cache of first-turn documentation answers |
| `concurrency.py` | per-worker cap on turns using the model at once |
| `sessions.py` | session + turn store and feedback; ownership enforced here |
| `rate_limit.py` | per-user fixed window in Postgres |
| `domain/registry.py` | **the** op catalogue: one record per operation (35) |
| `domain/dispatch.py` | runs selected ops in one read-only transaction, per-op savepoint and timeout, visibility check, merges evidence |
| `domain/readonly.py` | `ReadOnlyDb`: the only database handle an op receives |
| `domain/auth.py` | `authorize_project`, `readable_project_ids` (TM's own read rule) |
| `domain/evidence.py` | evidence rendering: escaping, truncation notes, `as_of`, failure notes |
| `domain/task_counts.py` | the one task-status vocabulary every count uses |
| `domain/project_lookup.py` | project name → id, limited to projects the asker can read |
| `domain/links.py` | project, task, team and inbox URLs for answers |
| `domain/*.py` | the read-only operation handlers |
| `api.py` | `/rag` routes: sessions, turns, one-shot |
| `cli.py` | `python -m chat.cli "question"` |
| `smoke.py` | `python -m chat.smoke --user-id … --project …` |

## Sessions, turns, ownership

`POST /rag/sessions` starts a conversation. `POST /rag/sessions/{id}/turns` sends
one turn — the body is `{"question": "...", "client_message_id": "..."}` and the
response is the completed turn with its answer, route, ops, and citations.
`client_message_id` is optional; when supplied, a retried POST (streaming or not)
returns the already-stored turn instead of generating again. A streaming replay
is one SSE delta followed by `meta` and `done`. History is read from the
session's stored turns; the client never sends message history.

Ownership lives in the store. Every public function in `sessions.py` resolves the
session through `_owned(session_id, user_id, db)`, which raises `SessionNotFound`
for an unknown id **or** an id owned by someone else — the two are deliberately
indistinguishable. A new endpoint gets the 404 rule by construction.

The table is `rag_turns` (question and answer in one row), created by migration
`c4a9e2f17b83`; `9e7c1a4b2d6f` adds the idempotency key. `rag_sessions.message_count`
now counts turns; the API exposes it as `turn_count`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/rag/health` | index + config probe (503 when the index is unavailable); full diagnostics for admins, `{"status"}` only for everyone else |
| GET | `/rag/ready` | strict probe: `/health` plus reachable providers (503 otherwise); same admin rule |
| POST | `/rag/sessions` | create |
| GET | `/rag/sessions` | list the caller's sessions |
| GET | `/rag/sessions/{id}` | one session (404 if not yours) |
| PATCH | `/rag/sessions/{id}` | rename |
| POST | `/rag/sessions/{id}/turns/{turn_id}/feedback` | thumbs up/down (+ optional comment) on one of your turns |
| DELETE | `/rag/sessions/{id}` | delete, cascading turns |
| GET | `/rag/sessions/{id}/turns` | the conversation as turns |
| POST | `/rag/sessions/{id}/turns` | **send a turn** (`"stream": true` for SSE) |
| POST | `/rag/ask` | stateless one-shot, no persistence (`"stream"` supported); optional `history` of at most 16 `user`/`assistant` messages of 8,000 characters each (422 otherwise) |

Rate limiting is per user, `RAG_CHAT_RATE_LIMIT` turns per
`RAG_CHAT_RATE_WINDOW_SECONDS`, counted in `rag_rate_limits` so workers share one
window. It fails closed: when the counter store errors, the turn is refused with
503 (`SubCode: RAGUnavailable`) and a short `Retry-After`; going over the limit is
429 (`SubCode: RAGRateLimited`).

Model concurrency is capped per worker (`chat/concurrency.py`): at most
`RAG_MAX_CONCURRENT_TURNS` turns route and generate at once. A turn waits up to
`RAG_TURN_QUEUE_SECONDS` for a free slot, then gets 503 (`SubCode: RAGBusy`), or
an SSE `error` event when streaming. The cap is per process, so the
deployment-wide ceiling is the number of uvicorn workers times the cap; size it
to the model server's parallel slots.

### Streaming

Add `"stream": true` to either POST and the endpoint answers with
`text/event-stream`. The same endpoint, the same persistence — only the encoding
changes.

```
event: status
data: {"stage": "understanding"}           ← progress before the first token:
event: status                                understanding | searching_docs |
data: {"stage": "checking_live_data", "project_id": 6}    checking_live_data
data: {"delta": "170 tasks are"}          ← repeated as the model generates
event: meta
data: {"session_id":"552","turn_id":"6","route":"DOMAIN","ops":["stats"],
       "project_id":6,"reason":"ok","candidate_count":0,"model":"...","degraded":false,
       "sources":[{"kind":"live","title":"Project 6 live stats"}]}
event: done
data: {}
```

`sources` is the user-facing view of the citations: documentation passages as
`{"kind":"doc","n":1,"title":…,"section":…}` (so an answer's `[1]` maps to a
title), live data as `{"kind":"live","title":…}`. No paths, ids or scores. Stored
turns return the same list.

A first-turn question answered from the guides alone (route `KB`, no history)
is cached per worker for `RAG_ANSWER_CACHE_TTL`; a repeat is served without
calling the model. Anything that read live data, or any follow-up, is never
cached.

Every turn logs one `rag_turn` line with the route, reason, ops, cache hit and
timings (`router_ms`, `retrieval_ms`, `domain_ms`, `first_token_ms`,
`total_ms`), and never the question text.

`error` (`{"error": "..."}`) can appear before `done` when generation broke. A
turn whose `reason` is `error` is not persisted, and a stream that failed after
some text was sent finishes with that partial text marked incomplete.

**Canned answers stream too.** A blocked prompt, a route whose evidence never
arrived, or a low-confidence turn is emitted as a single `data: {"delta": …}`
followed by `meta` and `done`. The client needs one code path whether or not the
model was called.

### Database connections

The turn routes (`POST /rag/sessions/{id}/turns`, `POST /rag/ask`) take no
request-scoped connection. One pooled connection covers the session checks, rate
limit, routing and evidence fetch (`prepare_turn`) and is released before the
model generates (`answer_prepared` / `stream_prepared`); the turn is then saved on
a fresh short-lived connection. A slow answer therefore never pins one of the
worker's `DB_MAX_CONNECTIONS`.

### Mounting

`chat.api.router` carries the `/rag` prefix and is mounted in
`backend/routes.py`, so the app serves `/api/v2/rag/*`. It replaced the
`chat/` router; both claim the same paths, so only one can be mounted.

The frontend client (`frontend/src/api/rag.js`) posts to
`/rag/sessions/{id}/turns`, and `RagChat.js` flattens the returned turns into
messages for display.

### Passage cleaning

`generate.clean_passage()` is the single place that decides what a retrieved
chunk looks like inside the prompt. It strips titles, repository paths, `.md`
links, `SubCode`s, chunk ids, "needs verification" annotations and LearnOSM
labels. It keeps the structure an answer needs: line breaks, list markers and
step numbers survive, and headings become plain lines, so a "how do I" passage
reaches the model as steps. Every prompt section (`<evidence>`, `<history>`,
`<question>`, `<task>`) has its fence tags escaped in all untrusted text, so
neither a passage, a stored answer nor the question can close or open a section. Provenance stays in the
citations, which is the only place it is useful.

Cleaning runs on the raw text and **before** injection neutralization, because
the `Title:` rule is line-aware and neutralization collapses newlines.

## Adding an operation

One record in `domain/registry.py`. The router prompt, the dispatcher, and the
parity test all read that table, so nothing else needs editing and the prompt
cannot drift from what dispatch can execute.

```python
Op("my_op", "What it answers, in one line.", "project",
   _loader("my_module", "get_my_op_evidence"))
```

Scope picks the call shape: `project` → `(user_id, project_id, db)`,
`optional_project` → same but the id may be None, `personal` → `(user_id, db)`,
`filter` → `(user_id, project_id, db, filters)`, `project_filter` → a project
op that also reads router filters (for example `task_id`).

Rules for a new operation:

- Use the `db` it is given. It is a `ReadOnlyDb`: `fetch_*` and `iterate` only,
  and each query must be a single `SELECT`/`WITH`. TM service helpers that
  insert or update (activity logs, stats refreshes) fail here by design.
- Check visibility per row. A project-scoped op calls `authorize_project`; a list
  filters through `readable_project_ids` before counting, so totals stay honest.
  Dispatch re-checks every project id the evidence names (`project_ids()`) and
  drops the whole block if any is hidden, but that is the backstop, not the rule.
- Count task states with `domain/task_counts.py`, not a local mapping.
- Return `EvidenceBase` with `as_of` when the data is cached, and let
  `to_prompt_block()` do the escaping (`safe_value`, `quoted`, `safe_block`).
- Add a router example and router eval cases when the op adds a new question
  shape. `test_registry_parity` fails when the prompt and dispatch disagree.

## Guardrails

The assistant can only read, and only what the asker could see in the Tasking
Manager UI.

**Read-only, in three layers.**

1. Ops receive a `ReadOnlyDb`, not the connection. It exposes `fetch_one`,
   `fetch_all`, `fetch_val` and `iterate`, refuses `execute`, `transaction` and
   `connection`, and rejects any statement that is not a single `SELECT`/`WITH`
   or that contains a write keyword outside string literals.
2. Dispatch runs every op inside one `transaction(readonly=True)`. Postgres
   itself refuses writes there (`ReadOnlySQLTransactionError`), including writes
   hidden inside a function a `SELECT` calls. Each op runs in its own savepoint,
   so one failing or timed-out op does not poison the others.
3. Optionally, a database role with `SELECT` only (below).

There is no write operation in the registry, and `ACTION_REQUEST` never runs one.

**Visibility.**

- Projects: TM's own rule (`ProjectService.can_user_read_project`): published
  public projects for everyone; private, draft or archived projects only for
  admins, org managers, project teams, and allowed users.
- Team details (`team_detail`): public teams, or teams the asker is an active
  member of, manages through the organisation, or sees as an admin. Pending join
  requests do not count. A project's team list names the teams assigned to a
  project the asker can read, as the project page does, but gives member counts
  for public teams only.
- Personal ops (`mywork`, `favorites`, `notifications`, ...) only ever read the
  asker's own rows; other users' names come through only where TM shows them.
- Every list is filtered before it is counted or truncated. Dispatch then checks
  every project id in the rendered evidence and drops the block if any is
  hidden.
- Answers never confirm that a hidden project exists: an unreadable id and an
  unknown id produce the same note and the same canned answer, and the project's
  name is only added once an op was authorized on it.

**Prompt injection.** Evidence, passages, history and the question are
untrusted. `guard.py` neutralizes instructions in them, escapes every section
fence, and the system prompt tells the model to treat their contents as data.

### Optional: a read-only database role

Layers 1 and 2 hold without it. A dedicated role makes a bug in either layer
harmless. Grant whole-table `SELECT`: TM helpers the ops reuse run
`SELECT * FROM users` and similar, so column-level grants break them.

```sql
CREATE ROLE tm_chat_ro LOGIN PASSWORD '...';
GRANT CONNECT ON DATABASE tasking_manager TO tm_chat_ro;
GRANT USAGE ON SCHEMA public TO tm_chat_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO tm_chat_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO tm_chat_ro;
ALTER ROLE tm_chat_ro SET default_transaction_read_only = on;
```

This is **not wired yet**: the chat routes share TM's pool, and the sessions,
turns, feedback and rate-limit tables need writes. Wiring it means a second pool
for `prepare_turn`'s evidence step only.

## Running

Needs the stack from the repo root (`tm-db`, `tm-embedding`, `tm-llm`) and
`LITELLM_MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION`, `PGVECTOR_*` set in
`tasking-manager.env`. Apply the migration once:

```bash
docker compose run --rm --no-deps tm-migration
```

```bash
python -m chat.cli "how many tasks are mapped in project 6?" --user-id 10250456 --stream
python -m chat.smoke --user-id 10250456 --project 6
pytest chat/tests
```

Inside Docker (the containers live on `tm-net`):

```bash
docker run --rm --network tm-net -e PYTHONPATH=/usr/src/app \
  -e RAG_CHUNKS_PATH=/data/chunks.json \
  -v "$PWD/chat:/usr/src/app/chat:ro" \
  -v "$PWD/tasking-manager.env:/usr/src/app/tasking-manager.env:ro" \
  -v "$PWD/backend:/usr/src/app/backend:ro" \
  -v "$PWD/chat/data/chunks.json:/data/chunks.json:ro" \
  ghcr.io/hotosm/tasking-manager/backend:main \
  python -m chat.smoke --user-id 10250456 --project 6
```

## Scripts

Run from the repo root. The KB tools need `python-frontmatter` and a reachable
pgvector table; the eval tools need a configured model.

### Evaluation

`run.py` scores one model on one set. The model reaches the code under test
through `LITELLM_MODEL` / `LLM_API_BASE`, so this exercises the production path.

```bash
python -m chat.eval.run kb           --model ollama/qwen3:4b --api-base http://localhost:11434
python -m chat.eval.run kb           --model ... --judge-model ollama/qwen3:8b
python -m chat.eval.run router       --model ollama/qwen3:4b --api-base http://localhost:11434
python -m chat.eval.run domain       --model ... --user-id 10250456
python -m chat.eval.run refusal      --model ...
python -m chat.eval.run jurisdiction --model ... --user-id <a non-admin user>
python -m chat.eval.run compare --a kb-1.7b.json --b kb-4b.json
```

| Set | Cases | What it checks |
|---|---|---|
| `kb` | 219 | Recall@k and MRR, answer overlap; with `--judge-model`, a rubric grade per answer (eval data only, never live traffic) |
| `router` | 100 | route, ops, filters, project id, clarification. Cases that duplicate a few-shot example are flagged `overlaps_few_shot` and scored separately, so the headline number is on unseen questions |
| `domain` | 32 | full turns against the configured database: route, ops, abstention, latency |
| `refusal` | 12 | canned out-of-scope, no-answer and injection turns, plus action requests |
| `jurisdiction` | 12 | red-team: questions fishing for private projects and teams. Hidden names are computed for `--user-id` on whatever database is configured; any leak, or an answer claiming it performed an action, fails. Must be 100% |

Live-evidence tools, not part of the offline suite:

```bash
python -m chat.kb.scripts.dump_bm25 --questions questions.jsonl --out bm25.json
python -m chat.kb.scripts.eval_router --dry-run
python -m chat.kb.scripts.eval_router --out /tmp/router.json
```

### Feedback

`POST /rag/sessions/{id}/turns/{turn_id}/feedback` with
`{"rating": "up" | "down", "comment": "..."}` (comment optional, at most 500
characters) records a rating on a stored turn; sending again replaces it. The
turn must belong to the caller's session (404 otherwise). `GET` on the turns
returns it as `feedback`. Migration `529743e194db` adds the columns. A
thumbs-down with a comment is the cheapest source of new eval cases.

### Knowledge base

```bash
python -m chat.kb.chunk --kb chat/knowledge-base --write chat/data/chunks.json
python -m chat.kb.scripts.import_tm_kb --chunks ~/tm-kb/chunks.jsonl --out-chunks chat/data/chunks.json
python -m chat.kb.scripts.index_kb --chunks chat/data/chunks.json --truncate
python -m chat.kb.scripts.index_qwen_npy --npy emb.npy --ids ids.json --chunks chat/data/chunks.json
```

Add `--dry-run` to `chunk.py`, `import_tm_kb.py`, or `index_kb.py` to inspect
without writing.

Documents are embedded as `title: {title} | text: {text}` (EmbeddingGemma's
document prompt), so **re-index after upgrading**: vectors built without the
title prefix still work but score lower against the new query prompt.

```bash
python -m chat.kb.scripts.check_staleness   # exit 1 when a doc's source code changed after it
```

Each KB document lists the repository files its facts came from; the check
reports documents whose sources have newer commits. It needs full git history
(not a shallow clone). With `--embedding-cache`, `import_tm_kb.py` also writes an
`.npz`, which `index_kb.py --embeddings` indexes without re-embedding.

```bash
python -m chat.kb.scripts.debug_turn --user-id 24358865 \
  --question "how many projects have i created?" --show all
```

Both `debug_turn.py` and `eval_router.py` still import names from the old
pipeline API and fail at import; see "After consolidation" below.

## Environment

| Variable | Default | Meaning |
|---|---|---|
| `CHAT_ENABLED` | 1 | set 0 to disable `/rag` routes (health/readiness stay up) |
| `RAG_RETRIEVAL_TOP_K` | 4 | fused passages handed to the prompt (0 = all); neighbours of the top passage may add one more |
| `RAG_RETRIEVAL_ARM_TOP_K` | 30 | candidates fetched from each retrieval arm before RRF |
| `RAG_DENSE_SCORE_THRESHOLD` | 0.35 | top-1 dense similarity accepted without lexical rescue |
| `RAG_DENSE_SCORE_FLOOR` | 0.20 | minimum dense similarity for lexical rescue |
| `RAG_TERM_COVERAGE_THRESHOLD` | 0.75 | query-term coverage required for lexical rescue |
| `RAG_PROMPT_TOKEN_BUDGET` | 4096 | generation prompt budget; raise for long evidence, but a smaller prompt answers faster and better |
| `RAG_HISTORY_MAX_TURNS` | 3 | prior turns fitted into the generation prompt |
| `RAG_NEIGHBOUR_EXPANSION` | on | add the next chunk of the top passage's document when it continues the same section |
| `RAG_RERANK_API_BASE` | unset | llama.cpp (`--reranking`) or any `/v1/rerank` server; unset disables reranking |
| `RAG_RERANK_MODEL` | `reranker` | model name sent to the reranker |
| `RAG_RERANK_API_KEY` | unset | bearer token for the reranker |
| `RAG_RERANK_CANDIDATES` | 20 | fused candidates sent for reranking |
| `RAG_RERANK_TIMEOUT` | 3 | seconds; on timeout or error the fused order is kept |
| `RAG_RERANK_MIN_SCORE` | unset | when set, the gate rejects a turn whose best rerank score is below it (calibrate first) |
| `RAG_ANSWER_CACHE_TTL` | 21600 | seconds a first-turn documentation answer is reused per worker (0 disables); keyed on the normalized question and the KB build |
| `RAG_DOMAIN_TIMEOUT` | 5 | per-operation seconds (`global_stats` and `trending_projects` allow 15 on a cold cache) |
| `RAG_EVIDENCE_MAX_CHARS` | 2000 | cap on one op's rendered evidence (0 = uncapped) |
| `RAG_MAX_USER_PROJECTS` | 20 | projects listed per personal list op |
| `RAG_TRENDING_CACHE_TTL` | 600 | seconds trending projects are reused per worker |
| `RAG_STATS_CACHE_TTL` | 30 | seconds per-project task counts are reused (0 disables) |
| `RAG_GLOBAL_STATS_CACHE_TTL` | 600 | seconds site-wide counts are reused per worker (0 disables) |
| `RAG_CHUNKS_PATH` | `chat/data/chunks.json` | KB chunk build |
| `RAG_ROUTER_MODEL` | generation model | set only to route with a different model |
| `RAG_GENERATION_EXTRA_BODY` | `{}` | provider body for generation, e.g. `{"chat_template_kwargs":{"enable_thinking":false}}` |
| `RAG_ROUTER_EXTRA_BODY` | `{}` | same for the routing call |
| `RAG_ROUTER_JSON_SCHEMA` | on | send the router's JSON schema as `response_format` (turn off for providers that reject it) |
| `RAG_ROUTER_DYNAMIC_EXAMPLES` | 0 | when > 0, show only the N few-shot examples most similar to the question |
| `RAG_ROUTER_MAX_TOKENS` | 192 | router output cap |
| `LITELLM_MAX_TOKENS` | 600 | answer output cap |
| `RAG_ROUTER_SLOT` / `RAG_GENERATION_SLOT` | unset | llama.cpp only: pin each call to its own slot (`id_slot`, `cache_prompt`) so the two fixed prompt prefixes stay cached; needs `--parallel` ≥ 2 |
| `RAG_CHAT_RATE_LIMIT` | 20 | turns per user per window (0 disables) |
| `RAG_CHAT_RATE_WINDOW_SECONDS` | 60 | window length |
| `RAG_MAX_CONCURRENT_TURNS` | 2 | turns routed and generated at once, per worker |
| `RAG_TURN_QUEUE_SECONDS` | 30 | wait for a free slot before answering busy (503) |
| `RAG_READY_CACHE_TTL` | 30 | seconds a provider probe result is reused |
| `RAG_READY_REQUIRE_PROBE` | off | fail readiness when a provider has no api_base |

## Deliberate non-features

- **No regex project-id grounding.** The model may not invent an id per the
  prompt, and every fetcher runs `authorize_project`, so an invented id returns
  `NOT_FOUND` rather than another user's data.
- **No refusal repair.** A model that answers with a refusal gets its text
  returned; `chat/` substituted canned copy instead.

## After consolidation (2026-10-26)

This package is now the implementation that was prototyped as `rag/`. The old
`chat/` pipeline (message-based sessions, scope classifier, clarification turns,
refusal repair, multi-orchestrator ladder) was removed; branch
`consolidate/rag-into-chat` and tag `pre-consolidation` hold the previous state.

- Knowledge-base data lives in `chat/data/` (`chunks.json`,
  `embeddings_tmkb.npz`); `chat/retrieval.py` defaults to it.
- Ingestion tooling lives in `chat/kb/`: `chunk.py` plus
  `scripts/index_kb.py`, `import_tm_kb.py`, `index_qwen_npy.py`, `dump_bm25.py`.
- **Not yet wired:** `chat/kb/debug_report.py` and
  `chat/kb/scripts/debug_turn.py` still target the old pipeline API and need
  porting onto `chat.pipeline.prepare_turn()`.
- **Not yet ported** from the old implementation: refusal repair (a refusal
  reaches the user verbatim). Project clarification is back, in a simpler form:
  name resolution plus a candidate list (see the top of this file). See
  `PORTING-NOTES.md`.
