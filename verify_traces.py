"""Confirm every trace id in the given report.json files is readable from Sentry with the gen_ai span ops."""
import json, sys
from repair.sentry_read import read_trace

NEED = ("gen_ai.invoke_agent", "gen_ai.chat", "gen_ai.execute_tool")
ok = True
for path in sys.argv[1:]:
    rep = json.load(open(path))
    ids = {"before": rep["before"]["trace_id"], "after": rep["after"]["trace_id"], "repair": rep["repair"]["trace_id"]}
    ids.update({f"rerun{i + 1}": r["trace_id"] for i, r in enumerate(rep["repair"]["reruns"])})
    for label, tid in ids.items():
        _, rows = read_trace(tid)
        ops = [r["span.op"] for r in rows.values()]
        counts = {o: ops.count(o) for o in NEED}
        good = all(counts.values())
        ok &= good
        print(f"{rep['run_id']} {label:7} {tid} spans={len(rows)} {counts} {'OK' if good else 'MISSING'}")
sys.exit(0 if ok else 1)
