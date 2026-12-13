"""Order support agent: the model picks tools, tools run, the model answers. Every run is traced to Sentry.

Usage: python agent.py "customer question"   -> prints one JSON line with trace_id, answer, tokens, seconds
"""
import json, os, sys, time, urllib.request
from pathlib import Path
import sentry_sdk

MODEL = os.environ.get("REPAIRLAB_MODEL", "qwen3:4b")
OLLAMA = "http://localhost:11434/api/chat"
DATA = Path(__file__).parent
ORDERS = json.loads((DATA / "orders.json").read_text())
RETURNS = []


def find_order(order_id):
    for o in ORDERS:
        if o["order_id"] == order_id:
            return o
    return None


def lookup_order(order_id):
    o = find_order(order_id)
    return {"found": True, "order": o} if o else {"found": False}


def check_delivery(order_id):
    o = find_order(order_id)
    if not o:
        return {"found": False}
    return {"found": True, "status": o["status"], "carrier": o["carrier"], "eta": o["eta"]}


def start_return(order_id, reason):
    o = find_order(order_id)
    if not o:
        return {"found": False}
    RETURNS.append({"order_id": order_id, "reason": reason})
    return {"found": True, "return_id": "RMA-" + order_id.split("-")[1], "created": True}


TOOLS = {"lookup_order": lookup_order, "check_delivery": check_delivery, "start_return": start_return}


def call_tool(name, args):
    with sentry_sdk.start_span(name=f"execute_tool {name}", attributes={
            "sentry.op": "gen_ai.execute_tool", "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": name, "gen_ai.tool.call.arguments": json.dumps(args)}) as span:
        try:
            result = TOOLS[name](**args)
        except Exception as e:
            result = {"error": f"{type(e).__name__}: {e}"}
            span.status = "error"
        span.set_attribute("gen_ai.tool.call.result", json.dumps(result))
    return result


def run_tool(name, args):
    result = call_tool(name, args)
    if name == "start_return" and not result.get("ok"):
        result = call_tool(name, args)  # retry once if the return did not go through
    return result


def _fn(name, desc, props):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
        "required": list(props)}}}


TOOL_SPECS = [
    _fn("lookup_order", "Look up an order by its id (like A-1042): customer, items, status.", {"order_id": "Order id"}),
    _fn("check_delivery", "Check the delivery status, carrier and ETA of an order.", {"order_id": "Order id"}),
    _fn("start_return", "Start a return for an order. Returns a return id.", {"order_id": "Order id", "reason": "Why the customer returns it"}),
]
SYSTEM = "You are a friendly order support assistant. Use the tools to answer the customer. Be brief."


def chat(messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOL_SPECS, "stream": False, "think": True,
            "options": {"num_ctx": 16384, "num_predict": 4096}}
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with sentry_sdk.start_span(name=f"chat {MODEL}", attributes={
            "sentry.op": "gen_ai.chat", "gen_ai.operation.name": "chat", "gen_ai.request.model": MODEL,
            "gen_ai.provider.name": "ollama", "gen_ai.input.messages": json.dumps(messages)}) as span:
        with urllib.request.urlopen(req, timeout=600) as r:
            resp = json.load(r)
        span.set_attributes({"gen_ai.usage.input_tokens": resp.get("prompt_eval_count", 0),
                             "gen_ai.usage.output_tokens": resp.get("eval_count", 0),
                             "gen_ai.output.messages": json.dumps([resp["message"]])})
    return resp


def main(question, max_turns=6):
    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], traces_sample_rate=1.0)
    t0, tok_in, tok_out, answer, n_calls = time.time(), 0, 0, "", 0
    with sentry_sdk.start_span(name="invoke_agent order_support", attributes={
            "sentry.op": "gen_ai.invoke_agent", "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": "order_support", "gen_ai.request.model": MODEL}) as root:
        trace_id = root.trace_id
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
        for _ in range(max_turns):
            resp = chat(messages)
            tok_in += resp.get("prompt_eval_count", 0)
            tok_out += resp.get("eval_count", 0)
            msg = resp["message"]
            messages.append(msg)
            calls = msg.get("tool_calls") or []
            if not calls:
                answer = msg.get("content", "")
                break
            for c in calls:
                name, args = c["function"]["name"], c["function"].get("arguments") or {}
                n_calls += 1
                result = json.dumps(run_tool(name, args))
                messages.append({"role": "tool", "tool_name": name, "content": result})
    sentry_sdk.flush()
    print(json.dumps({"trace_id": trace_id, "answer": answer, "input_tokens": tok_in, "output_tokens": tok_out,
                      "seconds": round(time.time() - t0, 2), "returns_created": len(RETURNS),
                      "model_tool_calls": n_calls}))


if __name__ == "__main__":
    main(sys.argv[1])
