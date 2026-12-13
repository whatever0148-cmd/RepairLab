"""Deterministic facts ("signals") about one traced agent run, computed before the repair agent reasons.

Pure functions over the Sentry span rows (as returned by sentry_read.read_trace) plus the source directory.
Generic: nothing here knows any tool, field, data value or defect of a particular agent.
A signal is a fact, never a verdict: it says what was observed, not what is wrong or how to fix it.
"""
import json
from pathlib import Path

DATA_SUFFIXES = (".json", ".csv", ".txt", ".jsonl")
TOKEN_RATIO = 2.0   # report when this run used at least this many times the input tokens of the largest healthy run
SIZE_RATIO = 4.0    # report a tool result at least this many times larger than its comparison
NEGATIVE_WORDS = ("not found", "no such", "does not exist", "unknown")


def _tool_spans(rows):
    return [r for r in rows.values() if r.get("span.op") == "gen_ai.execute_tool"]


def _chat_spans(rows):
    return [r for r in rows.values() if r.get("span.op") == "gen_ai.chat"]


def _loads(s):
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return s


def question(rows):
    """First user message of the run, read from any chat span's input messages."""
    for r in _chat_spans(rows):
        for m in _loads(r.get("gen_ai.input.messages")) or []:
            if isinstance(m, dict) and m.get("role") == "user":
                return m.get("content")
    return None


def tool_result_sizes(rows):
    out = {}
    for r in _tool_spans(rows):
        out.setdefault(r.get("gen_ai.tool.name"), []).append(len(r.get("gen_ai.tool.call.result") or ""))
    return out


def input_tokens(rows):
    return sum(int(r.get("gen_ai.usage.input_tokens") or 0) for r in _chat_spans(rows))


def repeated_calls(rows):
    seen = {}
    for r in _tool_spans(rows):
        args = _loads(r.get("gen_ai.tool.call.arguments"))
        key = (r.get("gen_ai.tool.name"), json.dumps(args, sort_keys=True))
        seen[key] = seen.get(key, 0) + 1
    return [f"tool {n} was executed {c} times with identical arguments {a}." for (n, a), c in seen.items() if c > 1]


def token_use(rows, history):
    healthy = [h["input_tokens"] for h in history if h.get("input_tokens")]
    if not healthy:
        return []
    n, top = input_tokens(rows), max(healthy)
    if n < TOKEN_RATIO * top:
        return []
    return [f"this run used {n} input tokens; {len(healthy)} stored healthy runs of the same question used "
            f"{sorted(healthy)}. That is {n / top:.1f} times the largest healthy run."]


def oversized_results(rows, history):
    out = []
    spans = _tool_spans(rows)
    for i, r in enumerate(spans):
        name, size = r.get("gen_ai.tool.name"), len(r.get("gen_ai.tool.call.result") or "")
        others = [len(x.get("gen_ai.tool.call.result") or "") for j, x in enumerate(spans) if j != i]
        if others and size >= SIZE_RATIO * max(others):
            out.append(f"the result of tool {name} is {size} chars; the other tool results in this run are {sorted(others)} chars.")
            continue
        past = [s for h in history for s in h.get("tool_result_sizes", {}).get(name, [])]
        if past and size >= SIZE_RATIO * max(past):
            out.append(f"the result of tool {name} is {size} chars; in stored healthy runs of the same question "
                       f"the same tool returned {sorted(past)} chars.")
    return out


def _data_files(source_dir):
    return [p for p in sorted(Path(source_dir).rglob("*")) if p.is_file() and p.suffix in DATA_SUFFIXES]


def _scalars(v):
    if isinstance(v, dict):
        return [s for x in v.values() for s in _scalars(x)]
    if isinstance(v, list):
        return [s for x in v for s in _scalars(x)]
    return [v]


def _is_negative(result):
    v = _loads(result)
    if v in (None, False, "", [], {}):
        return True
    if isinstance(v, dict) and all(x in (None, False, "", [], {}, 0) for x in v.values()):
        return True
    return isinstance(v, str) and any(w in v.lower() for w in NEGATIVE_WORDS)


def negative_for_existing(rows, source_dir):
    files = {p: p.read_text(errors="replace") for p in _data_files(source_dir)}
    out = []
    for r in _tool_spans(rows):
        if not _is_negative(r.get("gen_ai.tool.call.result")):
            continue
        args = _loads(r.get("gen_ai.tool.call.arguments"))
        for v in _scalars(args):
            if not isinstance(v, str) or len(v) < 3:
                continue
            hits = [str(p.relative_to(source_dir)) for p, text in files.items() if v in text]
            if hits:
                out.append(f"tool {r.get('gen_ai.tool.name')} returned {r.get('gen_ai.tool.call.result')} for argument "
                           f"value {v!r}, and that value appears verbatim in data file {', '.join(hits)}.")
    return out


def _records(v):
    """Every dict nested anywhere in a parsed data file."""
    if isinstance(v, dict):
        yield v
        for x in v.values():
            yield from _records(x)
    elif isinstance(v, list):
        for x in v:
            yield from _records(x)


def result_vs_data(rows, source_dir):
    """A top-level scalar field of a tool result that disagrees with the same field of the data record
    that holds one of the call's argument values."""
    records = []
    for p in _data_files(source_dir):
        if p.suffix == ".json":
            try:
                records += [(str(p.relative_to(source_dir)), d) for d in _records(json.loads(p.read_text()))]
            except ValueError:
                pass
    out = []
    for r in _tool_spans(rows):
        res, args = _loads(r.get("gen_ai.tool.call.result")), _loads(r.get("gen_ai.tool.call.arguments"))
        if not isinstance(res, dict):
            continue
        argv = {v for v in _scalars(args) if isinstance(v, str) and len(v) >= 3}
        for fname, rec in records:
            if not argv & {v for v in rec.values() if isinstance(v, str)}:
                continue
            for k, v in res.items():
                if k in rec and not isinstance(v, (dict, list)) and not isinstance(rec[k], (dict, list)) and rec[k] != v:
                    same = [k2 for k2, v2 in rec.items() if k2 != k and v2 == v]
                    extra = f" The record's field {same[0]!r} holds {v!r}." if same else ""
                    out.append(f"tool {r.get('gen_ai.tool.name')} returned {k}={v!r}, while the record in {fname} that holds "
                               f"the argument value has {k}={rec[k]!r}.{extra}")
    return out


SIGNALS = [("repeated_tool_call", lambda rows, src, hist: repeated_calls(rows)),
           ("token_use_vs_healthy", lambda rows, src, hist: token_use(rows, hist)),
           ("oversized_tool_result", lambda rows, src, hist: oversized_results(rows, hist)),
           ("negative_result_for_existing_value", lambda rows, src, hist: negative_for_existing(rows, src)),
           ("tool_result_vs_data_file", lambda rows, src, hist: result_vs_data(rows, src))]


def compute(rows, source_dir, history_by_question=None):
    """Return {signal name: [fact lines]} for the signals that fired."""
    hist = (history_by_question or {}).get(question(rows), [])
    fired = {}
    for name, fn in SIGNALS:
        lines = fn(rows, Path(source_dir), hist)
        if lines:
            fired[name] = lines
    return fired


def as_text(fired):
    if not fired:
        return "Signals: none fired. (Signals are computed facts about the trace, not verdicts.)"
    L = ["Signals (computed facts about the trace, not verdicts; check each against the source before deciding):"]
    for name, lines in fired.items():
        L += [f"- {name}: {line}" for line in lines]
    return "\n".join(L)
