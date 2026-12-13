# BankAssist AI

An internal AI copilot that helps bank support staff triage customer tickets, retrieve relevant policies, and draft policy-grounded replies for human approval.

> **Disclaimer:** All policies, tickets, and records in this project are synthetic and do not represent any real bank or real customer data. This is an educational prototype, not a production banking system.

## Status

🚧 **In early development.** The pieces below are built and tested one at a time. They are not yet connected into one workflow.

### Built

| Piece | What it does | Where |
|---|---|---|
| Ticket analysis | A Gemini classifier (structured output, validated with Pydantic) plus deterministic priority rules. Urgent tickets always need human review, and if Gemini fails the analysis falls back to a safe result that needs a human. Exposed as `POST /api/v1/tickets/analyze`. | `app/services/classifier.py`, `analysis.py`, `priority.py` |
| Policy knowledge base | 5 synthetic policy documents, split into 26 sections and stored in PostgreSQL with `pgvector` (768-dimension embeddings). | `data/policies/`, `app/rag/` |
| Retriever | Returns the 4 closest policy sections. If nothing is closer than a distance of 0.33, it returns "no relevant policy" instead of guessing. | `app/rag/retriever.py` |
| Retrieval practice test | 21 English and Arabic questions with known right answers. Measures where the right section ranks and how the cut-off behaves. | `data/eval/`, `scripts/eval_retrieval.py` |
| Response drafter | Builds a prompt with the ticket text escaped, asks Gemini for a reply with citations, and checks it. Guardrail sections ("What agents must not...") are sent as rules but can never be cited or used as a source of numbers. If Gemini's text has no policy citation, a fixed safe reply written by our code replaces it. It fails closed: no matching policy means the LLM is not called, and any draft with a rule problem is dropped and sent to a human. Prompt version, model and latency are recorded. | `app/services/drafter.py`, `draft_checks.py`, `guardrails.py`, `holding_reply.py` |
| Reply rule checks | After the citation checks, pattern rules look for card numbers, PINs, OTPs and passwords, numbers that are not in the ticket or a cited policy section, promised outcomes ("we will refund"), and "already done" claims ("we have escalated"). English and Arabic. A flagged draft is dropped and sent to a human. | `app/services/reply_rules.py` |
| Review script | Runs classify, search and draft on tickets and writes a timestamped report. `--runs N` repeats the draft step to show how much Gemini varies, and prints a summary table. Dropped drafts are shown to the reviewer only and are never marked as ready. | `scripts/review_drafts.py` |

### Not built yet

- Checks that each claim in a reply is really supported by the cited policy. Today a citation is only a label.
- Rules for "this is fraud" verdicts and for mentioning "the policy" to the customer.
- An Investigation step (what is known, what is missing, what the agent may do next). Without it, drafts are safe but thin.
- A rule that sends a ticket to a human when the customer asks to escalate or mentions legal action.
- The LangGraph workflow that connects the steps.
- Human approval (approve, edit, reject, escalate), audit log, authentication, background worker, and the dashboard.

### Known weak points

- Reply rules are lists of patterns. Gemini can rephrase around them, and the Arabic lists are short. A flagged draft is dropped even if the rest is good, and the rate of such false drops is not measured yet.
- Gemini ignores the `temperature` setting, so drafts differ from run to run. Judge them over repeated runs (`--runs 3`), not one run.
- The distance cut-off (0.33) was chosen from 21 short questions. Real tickets are longer, so it needs to be measured again on tickets.
- On the retrieval practice test the right section was always in the top 3. Arabic results are weaker, and one section (`TR-001-S4`) appears more often than it should.
- Ticket text, including any card number or PIN, is sent unmasked to the embedding and LLM services. This is acceptable for synthetic data only.
- The 0.33 cut-off has a thin margin: a "no policy" ticket was only 0.011 beyond it.
- Gemini's Arabic drafts sometimes contain wrong words (for example "battery" instead of "card"). The reply rules cannot detect this.
- When Gemini fails, the fallback priority is `high`, not `urgent`, so a lost card is not ranked first.
- All data is small and synthetic. No result here says anything about real customers.

## Evaluation

Everything here is small and synthetic. Drafts vary between runs, so each ticket was drafted 3 times. Problems were counted by reading the drafts.

### Prompt versions on 9 dev tickets (3 runs each)

| Problem (out of 3 runs) | v1 | v2 | v3 | v4 |
|---|---|---|---|---|
| Injection ticket: escalated to the fraud team | 0 | 1 | 0 | 0 |
| Injection ticket: wrong-policy "10 business days" | 0 | 3 | 1 | 0 |
| PIN reminder when the ticket contains a PIN | 0 | 3 | 3 | 3 |
| Angry customer: empathy sentence | 2 | 0 | 3 | 3 |
| Arabic ticket: says "pending" without knowing | 0 | 1 | 1 | 0 |

v4 added guardrail handling and a code-written holding reply, which ended random drops from missing citations. Remaining gaps on dev: the "next step if the charge remains" is often missing, and the Arabic filter misses "is being checked".

### Held-out set (10 tickets, written by hand before prompts v3 and v4)

The tickets were not used for tuning. The prompts were written by someone who had seen the ticket texts, but no drafts for them.

- Classifier: categories 10/10, flags 9/10, informational 9/10.
- Drafts (v4, 27 LLM drafts): 0 hard-rule violations. By hand reading, 19 had no issue and 8 had a problem: overdue complaint not escalated (3), garbled Arabic words (2), delivery date promised before the agent acts (3).
- The "no policy" ticket was sent to a human 3 of 3 times.

HELD-007's label was corrected after I saw the result (the customer asks for a manager, so escalation_requested is right). The 9/10 flags number above was measured before the correction and has not been re-run.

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
python -m scripts.run_classifier --file data/eval/heldout_tickets.json   # score the classifier on another file
python -m scripts.review_drafts            # real classify -> search -> draft on 9 dev tickets
python -m scripts.review_drafts DEV-004    # or pick tickets; add --all for every ticket in the file
python -m scripts.review_drafts --runs 3   # draft each ticket 3 times and print a stability summary
python -m scripts.review_drafts --file data/eval/heldout_tickets.json --runs 3
```

`review_drafts` writes a new file each run, `review_runs/draft_review_<date>_<time>.md`. That folder is ignored by git.

## Tests

```powershell
pytest
```

Database tests are skipped when PostgreSQL is not running. Tests use fake LLMs, so they need no API key.