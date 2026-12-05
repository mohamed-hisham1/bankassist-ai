from functools import lru_cache

from fastapi import APIRouter,Depends

from app.schemas.ticket import TicketAnalysis, TicketCreate
from app.services.analysis import TicketAnalyzer
from app.services.classifier import TicketClassifier

router = APIRouter(prefix="/api/v1/tickets",tags=["tickets"])

@lru_cache
def get_analyzer() -> TicketAnalyzer:
    return TicketAnalyzer(TicketClassifier())

@router.post("/analyze",response_model=TicketAnalysis)
def analyze_ticket(
    ticket:TicketCreate,
    analyzer : TicketAnalyzer=Depends(get_analyzer),
) -> TicketAnalysis:
    return analyzer.analyze(ticket)