import argparse
import json
import time
from pathlib import Path

from app.schemas.ticket import TicketCreate
from app.services.classifier import ClassificationError, TicketClassifier
from app.services.priority import decide_priority

parser = argparse.ArgumentParser(description="Score the classifier on a tickets file.")
parser.add_argument("--file", default="data/sample_tickets/dev_tickets.json", help="tickets file (default: dev tickets)")
args = parser.parse_args()
rows = json.loads(Path(args.file).read_text(encoding="utf-8"))
clf = TicketClassifier()
cats_covered = 0
flags_covered = 0
info_covered = 0
prio_covered = 0
prio_labelled = 0
for r in rows:
    ticket = TicketCreate(**{k: r[k] for k in ("customer_id", "subject", "message", "channel")})
    try:
        out = clf.classify(ticket)
    except ClassificationError as e:
        print(r["id"], "ERROR", e)
        continue
    pred = {c.value for c in out.categories}
    flags = {f.value for f in out.risk_flags}
    cats_ok = set(r["expected_categories"]) == pred
    flags_ok = set(r["expected_flags"]) == flags
    info_ok = out.is_informational_only == r["expected_informational"]
    cats_covered += cats_ok
    flags_covered += flags_ok
    info_covered += info_ok
    cats_status = "CATS_OK  " if cats_ok else "CATS_MISS"
    flags_status = "FLAGS_OK  " if flags_ok else "FLAGS_MISS"
    info_status = "INFO_OK  " if info_ok else "INFO_MISS"
    final = decide_priority(out).priority.value  # what the system really uses
    expected_priority = r.get("expected_priority")
    prio_status = ""
    if expected_priority:
        prio_labelled += 1
        prio_covered += final == expected_priority
        prio_status = "PRIO_OK  " if final == expected_priority else "PRIO_MISS"
    print(f'{r["id"]} {cats_status} {flags_status} {info_status} {prio_status} info={out.is_informational_only} '
          f'cats={sorted(pred)} priority={final} '
          f'flags={sorted(flags)} expected_flags={r["expected_flags"]}')
    time.sleep(5)  # stay under free-tier rate limits
print(f"categories: {cats_covered}/{len(rows)}, flags: {flags_covered}/{len(rows)}, info: {info_covered}/{len(rows)}, priority: {prio_covered}/{prio_labelled}")