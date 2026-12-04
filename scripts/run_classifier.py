import json
import time
from pathlib import Path

from app.schemas.ticket import TicketCreate
from app.services.classifier import ClassificationError, TicketClassifier

rows = json.loads(Path("data/sample_tickets/dev_tickets.json").read_text(encoding="utf-8"))
clf = TicketClassifier()
covered = 0
for r in rows:
    ticket = TicketCreate(**{k: r[k] for k in ("customer_id", "subject", "message", "channel")})
    try:
        out = clf.classify(ticket)
    except ClassificationError as e:
        print(r["id"], "ERROR", e)
        continue
    pred = {c.value for c in out.categories}
    flags = {f.value for f in out.risk_flags}
    ok = set(r["expected_categories"]) <= pred
    covered += ok
    print(f'{r["id"]} {"OK  " if ok else "MISS"} cats={sorted(pred)} prio={out.suggested_priority.value} '
          f'flags={sorted(flags)} expected_flags={r["expected_flags"]}')
    time.sleep(5)  # stay under free-tier rate limits
print(f"{covered}/{len(rows)} tickets had all expected categories")