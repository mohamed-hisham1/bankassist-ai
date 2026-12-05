from fastapi import FastAPI
from app.api.routes import tickets
app = FastAPI(title="BankAssist AI",version="0.1.0")
app.include_router(tickets.router)

@app.get("/health")
def health() -> dict[str,str]:
    return {"status" : "ok"}