"""Milestone 1: broken run -> repair agent reads the trace from Sentry and patches a copy -> rerun passes."""
import argparse, difflib, json, os, shutil, subprocess, sys, time
from pathlib import Path
import sentry_sdk
from repair.sentry_read import load_env, wait_readable
from repair.agent import MODEL, repair

ROOT = Path(__file__).resolve().parent
PY = str(ROOT / ".venv/bin/python")


def run_target(target_dir, question):
    out = subprocess.run([PY, str(target_dir / "agent.py"), question], capture_output=True, text=True,
                         timeout=900, env=os.environ)
    if out.returncode != 0:
        return {"trace_id": None, "answer": "", "error": out.stderr[-2000:], "input_tokens": 0,
                "output_tokens": 0, "seconds": 0}
    return json.loads(out.stdout.strip().splitlines()[-1])


def check(run, expect):
    return "pass" if expect.lower() in (run.get("answer") or "").lower() else "fail"


def diff_dirs(a, b):
    lines = []
    for fb in sorted(p for p in b.rglob("*") if p.is_file()):
        rel = fb.relative_to(b)
        fa = a / rel
        old = fa.read_text().splitlines(True) if fa.exists() else []
        lines += difflib.unified_diff(old, fb.read_text().splitlines(True), f"target/{rel}", f"patched/{rel}")
    return "".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="t1")
    task = next(t for t in json.loads((ROOT / "tasks.json").read_text()) if t["id"] == ap.parse_args().task)
    load_env()
    run_id = time.strftime("%Y%m%d-%H%M%S")
    work = ROOT / "work" / run_id
    shutil.copytree(ROOT / "target", work / "target", ignore=shutil.ignore_patterns("__pycache__"))

    before = run_target(ROOT / "target", task["question"])
    before["check"] = check(before, task["expect"])
    print(f"before: {before['check']} trace={before['trace_id']} answer={before['answer'][:200]!r}", flush=True)
    if not before["trace_id"]:
        sys.exit(f"target run crashed: {before.get('error')}")
    wait_readable(before["trace_id"], ("gen_ai.invoke_agent", "gen_ai.chat"))

    def rerun_fn():
        r = run_target(work / "target", task["question"])
        print(f"  rerun: {check(r, task['expect'])} trace={r['trace_id']}", flush=True)
        return {"trace_id": r["trace_id"], "result": check(r, task["expect"])}

    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], traces_sample_rate=1.0)
    rep = repair(before["trace_id"], work / "target", rerun_fn)
    print(f"repair: attempts={rep['patch_attempts']} turns={rep['turns']} trace={rep['trace_id']}", flush=True)

    after = run_target(work / "target", task["question"])
    after["check"] = check(after, task["expect"])
    print(f"after: {after['check']} trace={after['trace_id']} answer={after['answer'][:200]!r}", flush=True)
    diff = diff_dirs(ROOT / "target", work / "target")

    report = {
        "run_id": run_id, "model": MODEL, "task_id": task["id"],
        "before": {k: before.get(k) for k in ("trace_id", "check", "answer", "input_tokens", "output_tokens", "seconds")},
        "repair": rep,
        "diff": diff,
        "after": {k: after.get(k) for k in ("trace_id", "check", "answer", "input_tokens", "output_tokens", "seconds")},
    }
    (work / "report.json").write_text(json.dumps(report, indent=2))
    print(diff or "(empty diff)")
    print(f"report: {work / 'report.json'}")
    ok = before["check"] == "fail" and after["check"] == "pass" and diff.strip()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
