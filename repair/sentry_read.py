"""Read a trace back out of Sentry over the REST API (tree endpoint + spans events endpoint)."""
import json, os, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ATTRS = ["gen_ai.operation.name", "gen_ai.agent.name", "gen_ai.request.model", "gen_ai.tool.name",
         "gen_ai.tool.call.arguments", "gen_ai.tool.call.result", "gen_ai.usage.input_tokens",
         "gen_ai.usage.output_tokens", "gen_ai.input.messages", "gen_ai.output.messages"]


def load_env():
    for line in (ROOT / ".env.local").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


def _get(path, params):
    load_env()
    url = f"{os.environ['SENTRY_API']}/organizations/{os.environ['SENTRY_ORG']}/{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {os.environ['SENTRY_AUTH_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def read_trace(trace_id):
    """Return (tree, rows_by_span_id). Tree gives the shape, rows give attribute values (null = unset)."""
    tree = _get(f"trace/{trace_id}/", [("statsPeriod", "1d")] + [("additional_attributes", a) for a in ATTRS])
    fields = ["id", "span.op", "span.status", "span.description"] + ATTRS
    rows = _get("events/", [("dataset", "spans"), ("query", f"trace:{trace_id}"), ("statsPeriod", "1d"),
                            ("per_page", "100")] + [("field", f) for f in fields])["data"]
    return tree, {r["id"]: r for r in rows}


def wait_readable(trace_id, expect_ops=("gen_ai.invoke_agent",), timeout=300):
    """Poll every 2 s until the trace has spans with every op in expect_ops."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            tree, rows = read_trace(trace_id)
            ops = {r.get("span.op") for r in rows.values()}
            if all(o in ops for o in expect_ops):
                return tree, rows
        except Exception:
            pass
        time.sleep(2)
    raise TimeoutError(f"trace {trace_id} not readable after {timeout}s")


def _short(v, n=400):
    v = "" if v is None else str(v)
    return v if len(v) <= n else v[:n] + f"...[{len(v) - n} more chars]"


def compact_view(trace_id):
    """Text view of the span tree: op, name, status, tool args/results, model output, token counts."""
    tree, rows = read_trace(trace_id)
    out = [f"trace {trace_id}"]
    shown_question = []

    def walk(node, depth):
        r = rows.get(node["event_id"], {})
        if (r.get("span.op") or node.get("op")) == "http.client":
            return
        line = f"{'  ' * depth}- [{r.get('span.op') or node.get('op')}] {node.get('description')} status={r.get('span.status')} {node.get('duration', 0):.1f}ms"
        if r.get("gen_ai.usage.input_tokens") is not None:
            line += f" tokens in={r['gen_ai.usage.input_tokens']} out={r['gen_ai.usage.output_tokens']}"
        out.append(line)
        pad = "  " * (depth + 1)
        if r.get("span.op") == "gen_ai.chat" and not shown_question:
            shown_question.append(1)
            msgs = json.loads(r.get("gen_ai.input.messages") or "[]")
            users = [m.get("content") for m in msgs if m.get("role") == "user"]
            if users:
                out.append(f"{pad}user asked: {_short(users[0])}")
        if r.get("span.op") == "gen_ai.chat":
            for m in json.loads(r.get("gen_ai.output.messages") or "[]"):
                for c in m.get("tool_calls") or []:
                    out.append(f"{pad}model called tool: {c['function']['name']}({json.dumps(c['function'].get('arguments'))})")
                if m.get("content"):
                    out.append(f"{pad}model replied: {_short(m['content'])}")
        if r.get("span.op") == "gen_ai.execute_tool":
            out.append(f"{pad}arguments: {_short(r.get('gen_ai.tool.call.arguments'))}")
            out.append(f"{pad}result: {_short(r.get('gen_ai.tool.call.result'))}")
        for c in sorted(node.get("children", []), key=lambda c: c["start_timestamp"]):
            walk(c, depth + 1)

    for n in tree:
        walk(n, 0)
    return "\n".join(out)
