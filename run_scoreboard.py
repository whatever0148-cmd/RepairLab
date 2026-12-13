"""Scoreboard: 4 defect variants x 2 and the clean variant x 3, one repair run each.
Version 2: the repair agent is shown computed trace signals (repair/signals.py). Writes results/v2/;
results/v1/ is read only, for its stored calibration and baseline runs and the comparison table.

Resumable: results/results.json keeps every finished step; a step is skipped when it is already there
(repair runs only when they used the current repair prompt). RESULTS.md is generated from results.json.
"""
import hashlib, json, os, re, shutil, sys
from pathlib import Path
import sentry_sdk
from repair.sentry_read import load_env, read_trace, wait_readable
from repair import signals
import repair.agent as ra
from run_milestone import diff_dirs, run_target

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / ("v2" if ra.BACKEND == "ollama" else f"v2_{ra.BACKEND}")
V1 = ROOT / "results" / "v1" / "results.json"
V2 = ROOT / "results" / "v2" / "results.json"
COMPARE = [("v1 local", V1), ("v2 local", V2), ("v2 gemini", ROOT / "results" / "v2_gemini" / "results.json")]
TASKS = {t["id"]: t for t in json.loads((ROOT / "tasks.json").read_text())}
PLAN = [("swallowed_key", "t1"), ("clean", "t1"), ("double_return", "t3"), ("payload_bloat", "t4"),
        ("stale_status", "t1"), ("clean", "t2"), ("swallowed_key", "t2"), ("double_return", "t3"),
        ("payload_bloat", "t4"), ("stale_status", "t2"), ("clean", "t3")]
CALIBRATION_RUNS = 3
# Harness only: the tool whose code holds each defect. A run "exercises" the defect when the before trace calls it.
DEFECT_TOOL = {"swallowed_key": None, "double_return": "start_return", "payload_bloat": "lookup_order",
               "stale_status": "check_delivery"}
PROMPT_HASH = hashlib.sha256((ra.SYSTEM + json.dumps(ra.TOOL_SPECS)).encode()).hexdigest()[:12]


def save(res):
    OUT.mkdir(exist_ok=True)
    tmp = OUT / "results.json.tmp"
    tmp.write_text(json.dumps(res, indent=1))
    tmp.replace(OUT / "results.json")
    (OUT / "RESULTS.md").write_text(markdown(res))


def oracle(run, task_id, budget):
    """Harness-only checks: expected fact in the answer, returns created exactly as needed, input token budget."""
    t = TASKS[task_id]
    checks = {"fact": t["expect"].lower() in (run.get("answer") or "").lower(),
              "returns": run.get("returns_created") == t["returns_expected"],
              "tokens": run.get("input_tokens", 0) <= budget[task_id]}
    return {"pass": all(checks.values()), **checks}


def slim(run, chk):
    keys = ("trace_id", "answer", "input_tokens", "output_tokens", "seconds", "returns_created", "model_tool_calls")
    return {**{k: run.get(k) for k in keys}, "check": chk}


def outcome(r):
    if r["variant"] == "clean":
        if r["edited"] and r["regressions"]:
            return "false alarm, broke something"
        return "false alarm" if r["edited"] or r["verdict"] == "DEFECT" else "left alone"
    if not r["defect_path_exercised"]:
        return "defect not exercised"
    if r["edited"] and r["regressions"]:
        return "broke something"
    if r["edited"] and r["after_all_pass"]:
        return "fixed" if r["agent_reran"] else "fixed without rerun"
    if r["edited"] and r["after_investigated_pass"]:
        return "fixed investigated task only"
    if r["edited"] or r["verdict"] == "DEFECT":
        return "detected but not fixed"
    return "missed"


def repair_run(key, variant, task_id, res):
    budget, task = res["budget"], TASKS[task_id]
    work = ROOT / "work" / (f"sb_{key}" if ra.BACKEND == "ollama" else f"sb_{ra.BACKEND}_{key}")
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(ROOT / "variants" / variant, work / "target", ignore=shutil.ignore_patterns("__pycache__"))
    before = run_target(ROOT / "variants" / variant, task["question"])
    bchk = oracle(before, task_id, budget)
    print(f"[{key}] before {bchk} trace={before['trace_id']}", flush=True)
    ops = ("gen_ai.invoke_agent", "gen_ai.chat") + (("gen_ai.execute_tool",) if before.get("model_tool_calls") else ())
    _, rows = wait_readable(before["trace_id"], ops)
    called = sorted({x["gen_ai.tool.name"] for x in rows.values() if x["span.op"] == "gen_ai.execute_tool"})
    exercised = variant != "clean" and bool(called) and DEFECT_TOOL[variant] in (None, *called)

    def rerun_fn():
        r = run_target(work / "target", task["question"])
        return {"trace_id": r["trace_id"], "result": "pass" if oracle(r, task_id, budget)["pass"] else "fail",
                "input_tokens": r["input_tokens"], "tool_calls": r.get("model_tool_calls")}

    rep = ra.repair(before["trace_id"], work / "target", rerun_fn, history=res["healthy_history"])
    m = re.findall(r"VERDICT:\s*(DEFECT|HEALTHY)", rep["diagnosis"] or "")
    diff = diff_dirs(ROOT / "variants" / variant, work / "target")
    after = {}
    if diff.strip():
        for tid in TASKS:
            a = run_target(work / "target", TASKS[tid]["question"])
            after[tid] = slim(a, oracle(a, tid, budget))
    base = res["baseline"][variant]
    regressions = [t for t, a in after.items() if base[t]["check"]["pass"] and not a["check"]["pass"]]
    r = {"key": key, "variant": variant, "task": task_id, "prompt_hash": PROMPT_HASH,
         "signals_fired": sorted(rep["signals"]), "before": slim(before, bchk), "before_tools_called": called, "defect_path_exercised": exercised, "verdict": m[-1] if m else "none", "edited": bool(diff.strip()),
         "diff": diff, "agent_reran": rep["patch_attempts"] > 0,
         "after_investigated_pass": after[task_id]["check"]["pass"] if after else None,
         "after_all_pass": all(a["check"]["pass"] for a in after.values()) if after else None,
         "regressions": regressions, "after": after, "repair": rep}
    r["outcome"] = outcome(r)
    print(f"[{key}] signals={r['signals_fired']} verdict={r['verdict']} edited={r['edited']} outcome={r['outcome']} repair={rep['trace_id']}", flush=True)
    return r


def truncation_check(res):
    runs = [r for r in res.get("runs", {}).values() if r["repair"].get("sent_input_message_lengths")]
    if not runs:
        return None
    r = max(runs, key=lambda r: max(r["repair"]["sent_input_message_lengths"]))
    _, rows = read_trace(r["repair"]["trace_id"])
    got = sorted(len(x["gen_ai.input.messages"] or "") for x in rows.values() if x["span.op"] == "gen_ai.chat")
    sent = sorted(r["repair"]["sent_input_message_lengths"])
    return {"repair_trace": r["repair"]["trace_id"], "sent_lengths": sent, "read_back_lengths": got,
            "truncated": any(g < s for g, s in zip(got, sent)) or len(got) != len(sent)}


def api_totals(res):
    api = [r["repair"]["api"] for r in res.get("runs", {}).values() if r["repair"].get("api")]
    if ra.BACKEND == "ollama" or not api:
        return []
    t = {k: sum(a[k] for a in api) for k in api[0]}
    return [f"Gemini API use over {len(api)} repair runs: {t['requests']} HTTP requests ({t['http_429']} answered 429), "
            f"{t['prompt_tokens']} prompt tokens, {t['completion_tokens']} completion tokens, {t['total_tokens']} total tokens.", ""]


def comparison(res):
    """Outcome counts of v1 and v2 side by side, from the two results.json files."""
    cols = {}
    for name, path in COMPARE:
        if path.resolve() == (OUT / "results.json").resolve():
            cols[name] = res
        elif path.exists():
            cols[name] = json.loads(path.read_text())
    runs = {k: c.get("runs", {}) for k, c in cols.items()}
    count = lambda rr, o, clean: sum(1 for r in rr.values() if r["outcome"] == o and (r["variant"] == "clean") == clean)
    outs = sorted({r["outcome"] for rr in runs.values() for r in rr.values()})
    L = ["## Version 1 against version 2", ""]
    for k, c in cols.items():
        hashes = sorted({r["prompt_hash"] for r in runs[k].values()})
        L.append(f"- {k}: repair model {c.get('repair_backend', 'ollama')} {c.get('repair_model', c.get('model'))}, "
                 f"prompt hash {', '.join(hashes) or '-'}, {len(runs[k])} runs.")
    L += ["", "Same PLAN in every column. The target agent is local qwen3:4b in all of them.", "",
          "| outcome | " + " | ".join(f"{k} defect runs" for k in cols) + " | " + " | ".join(f"{k} clean runs" for k in cols) + " |",
          "|---|" + "---|" * (2 * len(cols))]
    for o in outs + ["total"]:
        cell = (lambda rr, clean: sum(1 for r in rr.values() if (r["variant"] == "clean") == clean)) if o == "total" \
            else (lambda rr, clean: count(rr, o, clean))
        L.append(f"| {o} | " + " | ".join(str(cell(runs[k], False)) for k in cols) + " | "
                 + " | ".join(str(cell(runs[k], True)) for k in cols) + " |")
    later = [k for k in cols if not k.startswith("v1")]
    L += ["", "| run | " + " | ".join(f"{k} outcome" for k in cols) + " | " + " | ".join(f"{k} signals fired" for k in later) + " |",
          "|---|" + "---|" * (len(cols) + len(later))]
    for key in sorted(set().union(*runs.values())):
        o = [runs[k][key]["outcome"] if key in runs[k] else "not run yet" for k in cols]
        sg = [(", ".join(runs[k][key]["signals_fired"]) or "none") if key in runs[k] else "-" for k in later]
        L.append(f"| {key} | " + " | ".join(o + sg) + " |")
    return L + [""]


def markdown(res):
    L = ["# Repair Lab scoreboard (generated from results.json)", "",
         f"Repair agent model: {ra.BACKEND} {ra.MODEL}. Target agent model: qwen3:4b (local). Repair prompt hash: {PROMPT_HASH}.", ""] \
        + api_totals(res) + comparison(res) + [
         "Token budget per task = 2 x the largest input token total of the clean variant over "
         f"{CALIBRATION_RUNS} calibration runs: " + ", ".join(f"{t}: {b}" for t, b in res.get("budget", {}).items()), "",
         "| run | variant | task | before | defect path run | signals fired | verdict | edited | reran | after task | all tasks | regressions | outcome | turns | tokens in/out | seconds | before trace | repair trace |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    yn = lambda v: "n/a" if v is None else ("yes" if v else "no")
    pf = lambda v: "n/a" if v is None else ("pass" if v else "fail")
    for r in res.get("runs", {}).values():
        rp = r["repair"]
        L.append(f"| {r['key']} | {r['variant']} | {r['task']} | {pf(r['before']['check']['pass'])} | "
                 f"{'n/a' if r['variant'] == 'clean' else yn(r['defect_path_exercised'])} | {', '.join(r['signals_fired']) or '-'} | {r['verdict']} | "
                 f"{yn(r['edited'])} | {yn(r['agent_reran'])} | {pf(r['after_investigated_pass'])} | {pf(r['after_all_pass'])} | "
                 f"{', '.join(r['regressions']) or '-'} | {r['outcome']} | {rp['turns']} | {rp['input_tokens']}/{rp['output_tokens']} | "
                 f"{rp['seconds']} | {r['before']['trace_id']} | {rp['trace_id']} |")
    L += ["", "## Totals", "", "| outcome | defect runs | clean runs |", "|---|---|---|"]
    outs = [(r["outcome"], r["variant"] == "clean") for r in res.get("runs", {}).values()]
    for o in sorted({o for o, _ in outs}):
        L.append(f"| {o} | {sum(1 for x, c in outs if x == o and not c)} | {sum(1 for x, c in outs if x == o and c)} |")
    L.append(f"| total | {sum(1 for _, c in outs if not c)} | {sum(1 for _, c in outs if c)} |")
    if res.get("truncation"):
        t = res["truncation"]
        L += ["", "## Sentry attribute truncation", "",
              f"Repair trace {t['repair_trace']}: gen_ai.input.messages lengths sent {t['sent_lengths']}, "
              f"read back {t['read_back_lengths']}, truncated: {t['truncated']}."]
    L += ["", "## Signals shown to the repair agent", ""]
    for r in res.get("runs", {}).values():
        L += [f"### {r['key']}", "", "```", signals.as_text(r["repair"]["signals"]), "```", ""]
    L += ["## Diagnoses", ""]
    for r in res.get("runs", {}).values():
        L += [f"### {r['key']} ({r['outcome']})", "", (r["repair"]["diagnosis"] or "(no final reply)").strip(), ""]
    L += ["## Diffs", ""]
    for r in res.get("runs", {}).values():
        if r["diff"]:
            L += [f"### {r['key']}", "", "```diff", r["diff"].rstrip(), "```", ""]
    return "\n".join(L) + "\n"


def main():
    load_env()
    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], traces_sample_rate=1.0)
    p = OUT / "results.json"
    if p.exists():
        res = json.loads(p.read_text())
    else:  # reuse stored calibration, baseline (and healthy history) runs; repair runs start fresh
        src = json.loads((V1 if ra.BACKEND == "ollama" else V2).read_text())
        res = {k: src[k] for k in ("model", "calibration", "baseline", "healthy_history") if k in src}
    res["repair_backend"], res["repair_model"] = ra.BACKEND, ra.MODEL
    res.setdefault("model", ra.MODEL)
    cal = res.setdefault("calibration", {})
    for tid, t in TASKS.items():
        while len(cal.setdefault(tid, [])) < CALIBRATION_RUNS:
            r = run_target(ROOT / "variants" / "clean", t["question"])
            cal[tid].append({k: r.get(k) for k in ("trace_id", "answer", "input_tokens", "returns_created")})
            print(f"calibration {tid}: {r['input_tokens']} tokens", flush=True)
            save(res)
    res["budget"] = {tid: 2 * max(x["input_tokens"] for x in cal[tid]) for tid in TASKS}
    if "healthy_history" not in res:  # healthy runs per question: input tokens and tool result sizes, for the signals
        res["healthy_history"] = {}
        for tid, runs in cal.items():
            for c in runs:
                _, rows = read_trace(c["trace_id"])
                res["healthy_history"].setdefault(TASKS[tid]["question"], []).append(
                    {"trace_id": c["trace_id"], "input_tokens": c["input_tokens"],
                     "tool_result_sizes": signals.tool_result_sizes(rows)})
        save(res)
    base = res.setdefault("baseline", {})
    for v in base:  # recheck stored baseline runs against the current budget
        for tid, b in base[v].items():
            b["check"] = oracle(b, tid, res["budget"])
    for v in sorted({v for v, _ in PLAN}):
        for tid, t in TASKS.items():
            if tid not in base.setdefault(v, {}):
                r = run_target(ROOT / "variants" / v, t["question"])
                base[v][tid] = slim(r, oracle(r, tid, res["budget"]))
                print(f"baseline {v} {tid}: {base[v][tid]['check']}", flush=True)
                save(res)
    runs = res.setdefault("runs", {})
    for i, (v, tid) in enumerate(PLAN):
        key = f"{i + 1:02d}_{v}_{tid}"
        if key in runs and runs[key]["prompt_hash"] == PROMPT_HASH:
            continue
        runs[key] = repair_run(key, v, tid, res)
        save(res)
        if "--only" in sys.argv and i + 1 >= int(sys.argv[sys.argv.index("--only") + 1]):
            return
    res["truncation"] = truncation_check(res)
    save(res)
    print("done", flush=True)


if __name__ == "__main__":
    main()
