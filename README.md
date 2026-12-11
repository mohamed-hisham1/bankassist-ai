# BankAssist AI

An internal AI copilot that helps bank support staff triage customer tickets, retrieve relevant policies, and draft policy-grounded replies for human approval.

> **Disclaimer:** All policies, tickets, and records in this project are synthetic and do not represent any real bank or real customer data. This is an educational prototype, not a production banking system.

## Status

🚧 **In early development.** The pieces below are built and tested one at a time. They are not yet connected into one workflow.

### Built

| Piece | What it does | Where |
|---|---|---|
| Ticket analysis | A Gemini classifier (structured output, validated with Pydantic) plus deterministic priority rules. Exposed as `POST /api/v1/tickets/analyze`. | `app/services/classifier.py`, `analysis.py`, `priority.py` |
| Policy knowledge base | 5 synthetic policy documents, split into 26 sections and stored in PostgreSQL with `pgvector` (768-dimension embeddings). | `data/policies/`, `app/rag/` |
| Retriever | Returns the 4 closest policy sections. If nothing is closer than a distance of 0.33, it returns "no relevant policy" instead of guessing. | `app/rag/retriever.py` |
| Retrieval practice test | 21 English and Arabic questions with known right answers. Measures where the right section ranks and how the cut-off behaves. | `data/eval/`, `scripts/eval_retrieval.py` |
| Response drafter | Builds a prompt with the ticket text escaped, asks Gemini for a reply with citations, and checks it. It fails closed: no matching policy means the LLM is not called, and a draft with a missing or unknown citation is dropped and sent to a human. It records model, prompt version and latency. | `app/services/drafter.py`, `draft_checks.py` |
| Review script | Runs classify, search and draft on dev tickets and writes a readable report, so a person can read real drafts. Dropped drafts are shown to the reviewer only and are never marked as ready. | `scripts/review_drafts.py` |

### Not built yet

- Rule-based draft checks for invented numbers, promised refunds or outcomes, and sensitive data (card numbers, PINs, OTPs, passwords). Today the drafter only checks citations.
- The LangGraph workflow that connects the steps.
- Human approval (approve, edit, reject, escalate), audit log, authentication, background worker, and the dashboard.

### Known weak points

- The drafter's unit tests use a fake LLM. Real Gemini drafts are read by hand with `scripts/review_drafts.py`, and that review has not yet been turned into automatic checks.
- The distance cut-off (0.33) was chosen from 21 short questions. Real tickets are longer, so it needs to be measured again on tickets.
- On the retrieval practice test the right section was always in the top 3. Arabic results are weaker, and one section (`TR-001-S4`) appears more often than it should.
- Ticket text, including any card number or PIN, is sent unmasked to the embedding and LLM services. This is acceptable for synthetic data only.
- The classifier does not yet handle Gemini being unavailable.
- All data is small and synthetic. No result here says anything about real customers.

## Design Rules

- **Policies are the only source of rules.** Historical cases, when added, are supporting context only.
- **Ticket text is untrusted.** It is escaped in prompts and never treated as instructions.
- **A person approves everything.** No draft is ready to send without human approval.
- **Only measured things are called good.** See [`docs/success_criteria.md`](docs/success_criteria.md).

## Planned Architecture

- **API & Orchestration:** FastAPI → LangGraph workflow (`classify` → `retrieve policies` → `draft` → `validate`) → human approval → audit log.
- **Storage & Retrieval:** PostgreSQL with `pgvector` for storing policy chunks alongside embeddings and citation metadata.

## Run Locally

1. Activate your environment and install dependencies:

   ```bash
   conda activate bank
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and fill in `LLM_API_KEY` and `LLM_MODEL`.

3. Start the FastAPI server:

   ```bash
   uvicorn app.main:app --reload
   ```

## Database & Docker

1. Start PostgreSQL (`pgvector`) and verify the container status:

   ```powershell
   docker compose up -d
   docker compose ps
   ```

2. Enable the `vector` extension and check its version:

   ```powershell
   docker exec -it bankassist-db psql -U bankassist -d bankassist -c "CREATE EXTENSION IF NOT EXISTS vector; SELECT extversion FROM pg_extension WHERE extname='vector';"
   ```

3. Initialize database tables and inspect the `policy_chunks` schema:

   ```powershell
   python -m scripts.init_db
   docker exec -it bankassist-db psql -U bankassist -d bankassist -c "\d policy_chunks"
   ```

## Scripts

These need the database running and a valid `LLM_API_KEY`.

```powershell
python -m scripts.ingest_policies          # load policies, embed them, store them
python -m scripts.search_policies "I was charged twice for one purchase"
python -m scripts.eval_retrieval           # the 21-question retrieval practice test
python -m scripts.run_classifier           # classify the dev tickets
python -m scripts.review_drafts            # real classify -> search -> draft on 9 dev tickets
python -m scripts.review_drafts DEV-004    # or pick tickets; add --all for every dev ticket
```

`review_drafts` writes `review_runs/draft_review.md`. That folder is ignored by git.

## Tests

```powershell
pytest
```

Database tests are skipped when PostgreSQL is not running. Tests use fake LLMs, so they need no API key.