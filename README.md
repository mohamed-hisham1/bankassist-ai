# BankAssist AI

An internal AI copilot that helps bank support staff triage customer tickets,
retrieve relevant policies, and draft policy-grounded replies for human approval.

> **Disclaimer:** NileBank, its policies, and all tickets are fictional/synthetic.
> No real customer data is used. This is an educational prototype, not a
> production banking system.

## Status
🚧 In early development. Currently: FastAPI skeleton + typed schemas.

## Planned architecture
FastAPI → LangGraph workflow (classify → retrieve policies → draft → validate)
→ human approval → audit log. PostgreSQL + pgvector for storage and retrieval.

## Run locally
    conda activate bank
    pip install -r requirements.txt
    uvicorn app.main:app --reload