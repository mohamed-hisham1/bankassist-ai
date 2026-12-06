# BankAssist AI

An internal AI copilot that helps bank support staff triage customer tickets, retrieve relevant policies, and draft policy-grounded replies for human approval.

> **Disclaimer:** All policies, tickets, and records in this project are synthetic and do not represent any real bank or real customer data. This is an educational prototype, not a production banking system.

## Status

🚧 **In early development** — FastAPI skeleton, typed schemas, policy loader/pack, and initial database setup.

## Planned Architecture

- **API & Orchestration:** FastAPI → LangGraph workflow (`classify` → `retrieve policies` → `draft` → `validate`) → human approval → audit log.
- **Storage & Retrieval:** PostgreSQL with `pgvector` for storing policy chunks alongside embeddings and citation metadata.

## Run Locally

1. Activate your environment and install dependencies:

   ```bash
   conda activate bank
   pip install -r requirements.txt
   ```

2. Start the FastAPI server:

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