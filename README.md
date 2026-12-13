# RepairLab

RepairLab is my entry for the Sentry Agent Tracing Challenge on DEV. A small order support agent runs on a local model (qwen3:4b through Ollama) and every run is traced to Sentry. A second agent, the repair agent, reads that trace back from Sentry, reads the source code and tries to find and fix the bug in a working copy. I planted one bug in each of four copies of the support agent and measured how often the repair agent fixes it, and how often it leaves the clean copy alone.

Demo video (2 minutes 14 seconds, real footage, no sound): [docs/repairlab_demo.mp4](docs/repairlab_demo.mp4)

## How it works

1. **Target agent.** `variants/<name>/agent.py` is a support agent with three tools (`lookup_order`, `check_delivery`, `start_return`) over a small `orders.json`. It runs one customer question on qwen3:4b. Every model call is a `gen_ai.chat` span and every tool call is a `gen_ai.execute_tool` span with its arguments and result, all under one `gen_ai.invoke_agent` span.
2. **Sentry trace.** `repair/sentry_read.py` reads the trace back over the Sentry REST API. It uses the trace tree endpoint and the spans events endpoint, and turns them into a short text view of the span tree.
3. **Signals.** `repair/signals.py` computes facts about the trace before the repair model reasons. There are five: the same tool called twice with identical arguments, input tokens at least 2 times the largest stored healthy run of the same question, a tool result at least 4 times larger than the other results or than past healthy results, a "not found" style result for a value that appears in a data file, and a tool result field that disagrees with the same field in the data file record. They are facts, not verdicts. They fire on healthy runs too.
4. **Repair agent.** `repair/agent.py` gets the trace id and the signals. It has five tools: `fetch_trace`, `list_files`, `read_file`, `edit_file` and `rerun_task`. It works on a copy of the variant in `work/`, never on `variants/`. It ends with `VERDICT: DEFECT` or `VERDICT: HEALTHY`. Its own run is traced to Sentry too.
5. **Rerun.** After an edit the repair agent can call `rerun_task`. That runs the same question on the patched copy and returns the new trace id, pass or fail, input tokens and tool call count. It never shows the expected answer. It can rerun at most 3 times.
6. **Harness check.** `run_scoreboard.py` judges every run with checks the repair agent never sees: the expected fact is in the answer, the number of returns created is right, and input tokens stay within a budget (2 times the largest input token total of the clean variant over 3 calibration runs). If the repair agent edited anything, the harness runs all 4 tasks in `tasks.json` on the patched copy and compares them with the unpatched baseline to catch regressions.

Each run gets one outcome: `fixed`, `fixed without rerun` (the patch passes all tasks but the agent did not rerun it itself), `fixed investigated task only`, `detected but not fixed`, `broke something`, `missed`, `defect not exercised` (the run never called the tool that holds the bug), and for the clean variant `left alone` or `false alarm`.

## Scoreboard

Same 11 step plan in every column: 8 defect runs and 3 clean runs. The target agent is qwen3:4b in all of them. v1 showed the repair agent only the trace and the code. v2 adds the signals. "v2 gemini" is v2 with gemini-3.5-flash-lite as the repair model.

These tables are copied from [results/v2_gemini/RESULTS.md](results/v2_gemini/RESULTS.md). The v1 and v2 columns match [results/v1/RESULTS.md](results/v1/RESULTS.md) and [results/v2/RESULTS.md](results/v2/RESULTS.md).

| outcome | v1 local defect runs | v2 local defect runs | v2 gemini defect runs | v1 local clean runs | v2 local clean runs | v2 gemini clean runs |
|---|---|---|---|---|---|---|
| defect not exercised | 1 | 1 | 1 | 0 | 0 | 0 |
| fixed | 0 | 2 | 3 | 0 | 0 | 0 |
| fixed without rerun | 1 | 3 | 0 | 0 | 0 | 0 |
| left alone | 0 | 0 | 0 | 3 | 3 | 3 |
| missed | 6 | 2 | 4 | 0 | 0 | 0 |
| total | 8 | 8 | 8 | 3 | 3 | 3 |

| run | v1 local outcome | v2 local outcome | v2 gemini outcome | v2 local signals fired | v2 gemini signals fired |
|---|---|---|---|---|---|
| 01_swallowed_key_t1 | missed | fixed without rerun | fixed | negative_result_for_existing_value | negative_result_for_existing_value, token_use_vs_healthy |
| 02_clean_t1 | left alone | left alone | left alone | none | none |
| 03_double_return_t3 | fixed without rerun | missed | missed | repeated_tool_call | repeated_tool_call |
| 04_payload_bloat_t4 | missed | fixed | missed | oversized_tool_result, token_use_vs_healthy | oversized_tool_result, token_use_vs_healthy |
| 05_stale_status_t1 | missed | missed | missed | tool_result_vs_data_file | tool_result_vs_data_file |
| 06_clean_t2 | left alone | left alone | left alone | none | none |
| 07_swallowed_key_t2 | missed | fixed without rerun | fixed | negative_result_for_existing_value | negative_result_for_existing_value |
| 08_double_return_t3 | missed | fixed | fixed | repeated_tool_call | repeated_tool_call |
| 09_payload_bloat_t4 | missed | fixed without rerun | missed | oversized_tool_result, token_use_vs_healthy | oversized_tool_result, token_use_vs_healthy |
| 10_stale_status_t2 | defect not exercised | defect not exercised | defect not exercised | none | none |
| 11_clean_t3 | left alone | left alone | left alone | none | none |

Each RESULTS.md also has the full run table with trace ids, the signals the repair agent saw, its diagnoses and the diffs it made.

## The five variants

* `clean`: no bug.
* `swallowed_key`: `find_order` reads a field the data does not have, and the tool wrapper hides the error and returns `{"found": false}`.
* `double_return`: `run_tool` retries `start_return` when the result has no `ok` field. The result never has one, so every return is created twice.
* `payload_bloat`: `lookup_order` sends back every order and the whole order history with the one order asked for.
* `stale_status`: `check_delivery` returns the old `cached_status` field instead of `status`.

## Honest limits

* These are planted bugs in a toy agent of 122 lines. Real bugs are harder.
* Each version has only 8 defect runs and 3 clean runs. One run more or less changes a row a lot.
* `stale_status` was never fixed, in any version.
* Step 10 (`stale_status` on task t2) never called `check_delivery`, so the bug was never exercised there.
* Some fixes were not rerun by the agent itself. In v1 local 1 fix and in v2 local 3 fixes passed the harness check, but the repair agent never called `rerun_task` on them.
* Sentry did not return every long message attribute. In v1 the repair trace sent five `gen_ai.input.messages` values and the one of 12458 chars came back missing. In v2 gemini one of eight values (1638 chars) came back missing. In v2 local all seven came back. See the truncation section of each RESULTS.md.
* I could not test a stronger Gemini model. Its free tier allows 20 requests a day. One run of the plan with gemini-3.5-flash-lite took 67 requests, and the stronger model finished only 2 of the 11 steps before the limit (16 requests). Those 2 runs are in `results/v2_gemini38flash_partial_2runs/`.
* v1 was made with an earlier repair prompt (prompt hash 4363d7d09f05). The current code is v2 (hash db7689777fe1), so v1 can not be rerun from this code.
* Trace reads use a one day window (`statsPeriod=1d`), so the trace ids in `results/` can only be read back by this code for one day after the run.

## What the repair agent is not told

The repair prompt and the signals do not name any variant, tool, field or data value. I checked with this grep over the repair code:

```bash
grep -nE 'swallowed_key|double_return|payload_bloat|stale_status|lookup_order|check_delivery|start_return|order_id|cached_status|all_orders|carrier|\beta\b|RMA|A-10|"ok"|"created"|"status"|return_id|orders\.json|history\.json' repair/signals.py repair/agent.py repair/sentry_read.py
```

It prints nothing. The prompt does say the target is "an AI customer support agent". The only place that knows where each bug lives is `DEFECT_TOOL` in `run_scoreboard.py`, and the harness uses it only to decide whether a run exercised the bug.

## Setup

You need macOS or Linux, Python 3.12, Ollama and a Sentry project. Everything here runs on free tiers.

1. Make the virtual environment in the repo folder. The scoreboard starts the target agent with `.venv/bin/python`, so it must be at that path.
   ```bash
   cd RepairLab
   python3.12 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
   `requirements.txt` holds one package: `sentry-sdk`.
2. Install Ollama, start it, and pull the model. It must listen on `http://localhost:11434`.
   ```bash
   ollama pull qwen3:4b
   ```
3. Make a Sentry project for Python with tracing on. Note its DSN, your organization slug and your region's API host. Make an auth token that can read the organization's traces and spans.
4. Copy the example env file and fill it in.
   ```bash
   cp .env.example .env.local
   ```
   The code reads `SENTRY_DSN`, `SENTRY_API`, `SENTRY_ORG`, `SENTRY_AUTH_TOKEN` and, for the Gemini backend only, `GEMINI_API_KEY`.

## Run

Run from the repo folder.

Run only the first step of the plan:

```bash
.venv/bin/python run_scoreboard.py --only 1
```

Run the full scoreboard:

```bash
.venv/bin/python run_scoreboard.py
```

The scoreboard can be resumed. It keeps every finished step in `results/<version>/results.json` and skips a step that is already there with the same repair prompt. `--only N` stops after it has run a step at or past step N. RESULTS.md is written again from results.json after every step. A fresh results folder reuses the calibration and baseline runs of an older version (results/v1 for the local backend, results/v2 for Gemini), so keep those files. To run a version again from zero, rename its folder first, for example `mv results/v2 results/v2_old`.

The local run writes `results/v2/`. In v2 local one repair run took between 40.51 and 597.62 seconds on my laptop.

### Switches

These are read when `repair/agent.py` is imported, before `.env.local` is loaded, so set them on the command line, not in `.env.local`.

* `REPAIR_BACKEND`: `ollama` (default, the local qwen3:4b) or `gemini`.
* `REPAIR_GEMINI_MODEL`: the Gemini model for the repair agent. The default in the code is a stronger model than the one I scored, so set it to `gemini-3.5-flash-lite` to repeat my run.
* `REPAIRLAB_MODEL`: the Ollama model name for both agents. It defaults to `qwen3:4b`.

Repair agent on Gemini, target agent still local:

```bash
REPAIR_BACKEND=gemini REPAIR_GEMINI_MODEL=gemini-3.5-flash-lite .venv/bin/python run_scoreboard.py
```

This writes `results/v2_gemini/`, whatever Gemini model you pick. If that folder already holds finished steps they are skipped, even when they came from another model. If the API answers with a daily limit or a billing request, the run stops with exit code 3 and the next run picks up where it stopped.

`save_gemini_key.sh` is a macOS helper. Copy your Gemini key, run `./save_gemini_key.sh`, and it writes the key from the clipboard into `.env.local` without printing it, then clears the clipboard.

## Files

| Path | What it is |
|---|---|
| `README.md` | This file |
| `LICENSE` | MIT license |
| `requirements.txt` | The one Python package the code imports |
| `.env.example` | Names of the variables the code reads, with placeholder values |
| `.gitignore` | Keeps `.env.local`, `.venv/`, `work/` and logs out of git |
| `run_scoreboard.py` | Runs the 11 step plan, judges each run and writes `results/` |
| `run_milestone.py` | First milestone: one broken run of `target/`, one repair, one rerun. `run_scoreboard.py` imports its `run_target` and `diff_dirs` |
| `verify_traces.py` | Checks that the trace ids in milestone `report.json` files can be read back from Sentry with the gen_ai span ops |
| `tasks.json` | The 4 customer questions with the expected fact and the expected number of returns |
| `save_gemini_key.sh` | Saves a Gemini key from the clipboard into `.env.local` |
| `variants/` | The clean support agent and the four copies with one planted bug each, with their data files |
| `target/` | The single broken agent used by the first milestone |
| `repair/` | The repair agent (`agent.py`), the Sentry reader (`sentry_read.py`) and the signals (`signals.py`) |
| `results/` | `results.json` and the generated `RESULTS.md` for v1, v2, v2 gemini and the 2 run partial test of the stronger Gemini model |
| `work/` | Working copies the repair agent edits. Not in git |
