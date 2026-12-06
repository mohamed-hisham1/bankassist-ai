# BankAssist AI

An internal AI copilot that helps bank support staff triage customer tickets,
retrieve relevant policies, and draft policy-grounded replies for human approval.

> **Disclaimer:** The policies and tickets in this project are fictional/synthetic
> and do not represent any real bank. No real customer data is used. This is an
> educational prototype, not a production banking system.

## Status
🚧 In early development. Currently: FastAPI skeleton + typed schemas.

## Planned architecture
FastAPI → LangGraph workflow (classify → retrieve policies → draft → validate)
→ human approval → audit log. PostgreSQL + pgvector for storage and retrieval.

## Run locally
    conda activate bank
    pip install -r requirements.txt
    uvicorn app.main:app --reload