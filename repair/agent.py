"""Repair agent: reads a run's trace back out of Sentry, reads the source, patches a working copy, reruns."""
import json, os, time, urllib.error, urllib.request
from pathlib import Path
import sentry_sdk
from repair.sentry_read import compact_view, wait_readable
from repair import signals

BACKEND = os.environ.get("REPAIR_BACKEND", "ollama")  # ollama (default, local) or gemini
MODEL = (os.environ.get("REPAIRLAB_MODEL", "qwen3:4b") if BACKEND == "ollama"
         else os.environ.get("REPAIR_GEMINI_MODEL", "gemini-3.8-flash"))
OLLAMA = "http://localhost:11434/api/chat"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

SYSTEM = """You are a debugging agent. An AI customer support agent ran a task and the run was traced to Sentry.
This run may or may not have a problem. Many runs are healthy. Investigate using the trace and the source code.
Do not edit any code unless the trace and the source give you clear evidence of a defect.
The first message may include a Signals section: facts computed from the trace, not verdicts. A signal can fire on a
healthy run. Check each signal against the trace and the source before you decide.
Work in this order:
1. Call fetch_trace with the trace id to see what the agent and its tools did.
2. Call list_files, then read_file on the source files.
3. If you find a defect in the source, fix it with edit_file (old_text must be copied exactly from the file).
4. After any edit, call rerun_task to run the same task again on your patched copy. It returns a new trace id and pass or fail.
5. When done, reply with a short diagnosis: what was wrong (or why the run is healthy), the evidence in the trace,
and what you changed. The last line of your final reply must be exactly one of:
VERDICT: DEFECT   (you found a defect in the source code, whether or not you fixed it)
VERDICT: HEALTHY  (you found no defect in the source code)"""


def _fn(name, desc, props):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
        "required": list(props)}}}


TOOL_SPECS = [
    _fn("fetch_trace", "Read a trace from Sentry: span tree with tool arguments, tool results, statuses, model outputs and token counts.", {"trace_id": "The trace id"}),
    _fn("list_files", "List the files of the agent's source code.", {}),
    _fn("read_file", "Read one source file.", {"path": "File path as given by list_files"}),
    _fn("edit_file", "Replace old_text with new_text in a file. old_text must appear exactly once.", {
        "path": "File path", "old_text": "Exact text to replace", "new_text": "Replacement text"}),
    _fn("rerun_task", "Rerun the same customer task on the patched code. Returns the new trace id, pass or fail, the run's input token total and its tool call count.", {}),
]


SENT_LENGTHS = []  # length of each gen_ai.input.messages value sent, to compare with what Sentry returns


API_STATS = {"requests": 0, "http_429": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


class GeminiStop(SystemExit):
    """Daily limit, billing request or repeated failure: stop the scoreboard cleanly (exit code 3)."""
    def __init__(self, msg):
        print(f"GEMINI STOP: {msg}", flush=True)
        super().__init__(3)


def _gemini_messages(messages):
    """Internal messages -> OpenAI format. Assistant turns go back exactly as Gemini sent them (keeps thought signatures)."""
    out = []
    for m in messages:
        if "_raw" in m:
            out.append(m["_raw"])
        elif m["role"] == "tool":
            out.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


def _gemini_post(body):
    req = urllib.request.Request(GEMINI, json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": f"Bearer {os.environ['GEMINI_API_KEY']}"})
    for attempt in range(8):
        API_STATS["requests"] += 1
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:2000]
            if "billing" in text.lower():
                raise GeminiStop(f"HTTP {e.code}, the API asks for billing: {text[:300]}")
            if e.code == 429:
                API_STATS["http_429"] += 1
                if "perday" in text.lower().replace(" ", "").replace("_", ""):
                    raise GeminiStop(f"daily limit hit: {text[:300]}")
            if e.code not in (429, 500, 502, 503, 504):
                raise GeminiStop(f"HTTP {e.code}: {text[:300]}")
            wait = min(15 * 2 ** attempt, 300)
            print(f"gemini HTTP {e.code}, waiting {wait}s (attempt {attempt + 1})", flush=True)
            time.sleep(wait)
    raise GeminiStop("still failing after 8 attempts")


def _chat_gemini(messages):
    resp = _gemini_post({"model": MODEL, "messages": _gemini_messages(messages), "tools": TOOL_SPECS})
    raw = resp["choices"][0]["message"]
    calls = [{"id": tc["id"], "function": {"name": tc["function"]["name"],
                                           "arguments": json.loads(tc["function"].get("arguments") or "{}")}}
             for tc in raw.get("tool_calls") or []]
    u = resp.get("usage") or {}
    for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
        API_STATS[k] += u.get(k) or 0
    return {"message": {"role": "assistant", "content": raw.get("content") or "", "tool_calls": calls, "_raw": raw},
            "prompt_eval_count": u.get("prompt_tokens", 0), "eval_count": u.get("completion_tokens", 0)}


def chat(messages):
    if BACKEND == "gemini":
        with sentry_sdk.start_span(name=f"chat {MODEL}", attributes={
                "sentry.op": "gen_ai.chat", "gen_ai.operation.name": "chat", "gen_ai.request.model": MODEL,
                "gen_ai.provider.name": "gemini", "gen_ai.input.messages": json.dumps(messages)}) as span:
            SENT_LENGTHS.append(len(json.dumps(messages)))
            resp = _chat_gemini(messages)
            span.set_attributes({"gen_ai.usage.input_tokens": resp["prompt_eval_count"],
                                 "gen_ai.usage.output_tokens": resp["eval_count"],
                                 "gen_ai.output.messages": json.dumps([resp["message"]["_raw"]])})
        return resp
    body = {"model": MODEL, "messages": messages, "tools": TOOL_SPECS, "stream": False, "think": True,
            "options": {"num_ctx": 16384, "num_predict": 6144}}
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with sentry_sdk.start_span(name=f"chat {MODEL}", attributes={
            "sentry.op": "gen_ai.chat", "gen_ai.operation.name": "chat", "gen_ai.request.model": MODEL,
            "gen_ai.provider.name": "ollama", "gen_ai.input.messages": json.dumps(messages)}) as span:
        SENT_LENGTHS.append(len(json.dumps(messages)))
        with urllib.request.urlopen(req, timeout=900) as r:
            resp = json.load(r)
        span.set_attributes({"gen_ai.usage.input_tokens": resp.get("prompt_eval_count", 0),
                             "gen_ai.usage.output_tokens": resp.get("eval_count", 0),
                             "gen_ai.output.messages": json.dumps([resp["message"]])})
    return resp


def repair(trace_id, workdir, rerun_fn, max_turns=20, max_attempts=3, history=None):
    """rerun_fn() -> dict shown to the model (trace id, pass or fail, input tokens, tool calls; no expected values).
    history: {question: [healthy run summaries]} for the token and tool result size signals."""
    SENT_LENGTHS.clear()
    api0 = dict(API_STATS)
    sentry_sdk.new_trace()  # each repair run gets its own trace, also when several run in one process
    workdir = Path(workdir).resolve()
    state = {"attempts": 0, "reruns": [], "edits": 0}

    def safe(path):
        p = (workdir / path).resolve()
        if workdir not in p.parents or not p.is_file():
            raise ValueError(f"no such file: {path}")
        return p

    def fetch_trace(trace_id):
        wait_readable(trace_id, ("gen_ai.invoke_agent", "gen_ai.chat"))
        return compact_view(trace_id)

    def list_files():
        return "\n".join(str(p.relative_to(workdir)) for p in sorted(workdir.rglob("*")) if p.is_file())

    def read_file(path, limit=8000):
        s = safe(path).read_text()
        return s if len(s) <= limit else s[:limit] + f"\n...[file cut here, {len(s) - limit} more chars]"

    def edit_file(path, old_text, new_text):
        p = safe(path)
        s = p.read_text()
        n = s.count(old_text)
        if n != 1 or not old_text:
            return f"error: old_text found {n} times, it must appear exactly once. Copy it exactly from read_file."
        p.write_text(s.replace(old_text, new_text))
        state["edits"] += 1
        return "ok, file edited"

    def rerun_task():
        if state["attempts"] >= max_attempts:
            return "error: rerun limit reached"
        state["attempts"] += 1
        r = rerun_fn()
        state["reruns"].append(r)
        return json.dumps(r)

    tools = {"fetch_trace": fetch_trace, "list_files": list_files, "read_file": read_file,
             "edit_file": edit_file, "rerun_task": rerun_task}
    _, rows = wait_readable(trace_id, ("gen_ai.invoke_agent", "gen_ai.chat"))
    fired = signals.compute(rows, workdir, history)
    t0, tok_in, tok_out, diagnosis, turns = time.time(), 0, 0, "", 0
    with sentry_sdk.start_span(name="invoke_agent repair_agent", attributes={
            "sentry.op": "gen_ai.invoke_agent", "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": "repair_agent", "gen_ai.request.model": MODEL}) as root:
        own_trace = root.trace_id
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"Investigate the run with trace id {trace_id}.\n\n{signals.as_text(fired)}"}]
        while turns < max_turns:
            turns += 1
            resp = chat(messages)
            tok_in += resp.get("prompt_eval_count", 0)
            tok_out += resp.get("eval_count", 0)
            msg = resp["message"]
            messages.append(msg)
            calls = msg.get("tool_calls") or []
            if msg.get("content"):
                diagnosis = msg["content"]
            if not calls:
                break
            for c in calls:
                name, args = c["function"]["name"], c["function"].get("arguments") or {}
                with sentry_sdk.start_span(name=f"execute_tool {name}", attributes={
                        "sentry.op": "gen_ai.execute_tool", "gen_ai.operation.name": "execute_tool",
                        "gen_ai.tool.name": name, "gen_ai.tool.call.arguments": json.dumps(args)}) as span:
                    try:
                        result = str(tools[name](**args))
                    except Exception as e:
                        result = f"error: {type(e).__name__}: {e}"
                        span.status = "error"
                    span.set_attribute("gen_ai.tool.call.result", result)
                tool_msg = {"role": "tool", "tool_name": name, "content": result}
                if BACKEND == "gemini":
                    tool_msg["tool_call_id"] = c["id"]
                messages.append(tool_msg)
            if state["attempts"] >= max_attempts and state["reruns"][-1]["result"] != "pass":
                break
        hit_cap = turns >= max_turns and bool(msg.get("tool_calls"))
    sentry_sdk.flush()
    return {"backend": BACKEND, "model": MODEL, "api": {k: API_STATS[k] - api0[k] for k in API_STATS},
            "trace_id": own_trace, "signals": fired, "first_message": messages[1]["content"], "diagnosis": diagnosis, "turns": turns, "hit_turn_cap": hit_cap,
            "patch_attempts": state["attempts"], "edits": state["edits"], "reruns": state["reruns"],
            "input_tokens": tok_in, "output_tokens": tok_out, "seconds": round(time.time() - t0, 2),
            "sent_input_message_lengths": list(SENT_LENGTHS), "tool_calls": [m["tool_calls"] for m in messages if m.get("tool_calls")]}
