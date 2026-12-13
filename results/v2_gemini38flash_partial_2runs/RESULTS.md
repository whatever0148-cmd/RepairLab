# Repair Lab scoreboard (generated from results.json)

Repair agent model: gemini gemini-3.8-flash. Target agent model: qwen3:4b (local). Repair prompt hash: db7689777fe1.

Gemini API use over 2 repair runs: 16 HTTP requests (0 answered 429), 63607 prompt tokens, 790 completion tokens, 70241 total tokens.

## Version 1 against version 2

- v1 local: repair model ollama qwen3:4b, prompt hash 4363d7d09f05, 11 runs.
- v2 local: repair model ollama qwen3:4b, prompt hash db7689777fe1, 11 runs.
- v2 gemini: repair model gemini gemini-3.8-flash, prompt hash db7689777fe1, 2 runs.

Same PLAN in every column. The target agent is local qwen3:4b in all of them.

| outcome | v1 local defect runs | v2 local defect runs | v2 gemini defect runs | v1 local clean runs | v2 local clean runs | v2 gemini clean runs |
|---|---|---|---|---|---|---|
| defect not exercised | 1 | 1 | 0 | 0 | 0 | 0 |
| fixed | 0 | 2 | 1 | 0 | 0 | 0 |
| fixed without rerun | 1 | 3 | 0 | 0 | 0 | 0 |
| left alone | 0 | 0 | 0 | 3 | 3 | 1 |
| missed | 6 | 2 | 0 | 0 | 0 | 0 |
| total | 8 | 8 | 1 | 3 | 3 | 1 |

| run | v1 local outcome | v2 local outcome | v2 gemini outcome | v2 local signals fired | v2 gemini signals fired |
|---|---|---|---|---|---|
| 01_swallowed_key_t1 | missed | fixed without rerun | fixed | negative_result_for_existing_value | negative_result_for_existing_value |
| 02_clean_t1 | left alone | left alone | left alone | none | none |
| 03_double_return_t3 | fixed without rerun | missed | not run yet | repeated_tool_call | - |
| 04_payload_bloat_t4 | missed | fixed | not run yet | oversized_tool_result, token_use_vs_healthy | - |
| 05_stale_status_t1 | missed | missed | not run yet | tool_result_vs_data_file | - |
| 06_clean_t2 | left alone | left alone | not run yet | none | - |
| 07_swallowed_key_t2 | missed | fixed without rerun | not run yet | negative_result_for_existing_value | - |
| 08_double_return_t3 | missed | fixed | not run yet | repeated_tool_call | - |
| 09_payload_bloat_t4 | missed | fixed without rerun | not run yet | oversized_tool_result, token_use_vs_healthy | - |
| 10_stale_status_t2 | defect not exercised | defect not exercised | not run yet | none | - |
| 11_clean_t3 | left alone | left alone | not run yet | none | - |

Token budget per task = 2 x the largest input token total of the clean variant over 3 calibration runs: t1: 3218, t2: 6780, t3: 2128, t4: 2078

| run | variant | task | before | defect path run | signals fired | verdict | edited | reran | after task | all tasks | regressions | outcome | turns | tokens in/out | seconds | before trace | repair trace |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01_swallowed_key_t1 | swallowed_key | t1 | fail | yes | negative_result_for_existing_value | DEFECT | yes | yes | pass | pass | - | fixed | 9 | 45893/457 | 1059.21 | be8e0afa106d4549b0b6f48ebae52dce | 9009812ae7d14c13b3521cde8aed0693 |
| 02_clean_t1 | clean | t1 | pass | n/a | - | HEALTHY | no | no | n/a | n/a | - | left alone | 6 | 17714/333 | 362.75 | 19e70d0b1979402cb5a0da34927298c4 | 1cdd1313ff774cc591b6ab9cda86acfc |

## Totals

| outcome | defect runs | clean runs |
|---|---|---|
| fixed | 1 | 0 |
| left alone | 0 | 1 |
| total | 1 | 1 |

## Signals shown to the repair agent

### 01_swallowed_key_t1

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- negative_result_for_existing_value: tool check_delivery returned {"found": false} for argument value 'A-1042', and that value appears verbatim in data file history.json, orders.json.
- negative_result_for_existing_value: tool lookup_order returned {"found": false} for argument value 'A-1042', and that value appears verbatim in data file history.json, orders.json.
```

### 02_clean_t1

```
Signals: none fired. (Signals are computed facts about the trace, not verdicts.)
```

## Diagnoses

### 01_swallowed_key_t1 (fixed)

In `agent.py`, the helper function `find_order` attempted to look up orders using `o["id"] == order_id`. However, in `orders.json`, the field identifying each order is `"order_id"`, not `"id"`. This caused a `KeyError: 'id'` inside tool executions, which `call_tool` caught and swallowed by returning `{"found": False}`. Consequently, `check_delivery` and `lookup_order` failed to find existing orders like `A-1042`.

I updated `find_order` in `agent.py` to check `o.get("order_id") == order_id or o.get("id") == order_id`. Rerunning the task confirmed the fix and passed successfully.

VERDICT: DEFECT

### 02_clean_t1 (left alone)

The trace and source code show no defect in this run:

1. **User Question**: The user asked for the location and estimated arrival time of order A-1042 ("Hi, where is my order A-1042? When will it arrive?").
2. **Execution & Tool Usage**: The model called `lookup_order` and `check_delivery` for order A-1042. Both tools executed successfully with status `ok` and returned accurate tracking and delivery details (`status: "in transit"`, `carrier: "ParcelOne"`, `eta: "2026-12-16"`).
3. **Response**: The model provided a concise and accurate response stating that the order is in transit with ParcelOne and expected to arrive by December 16, 2026.
4. **Signals & Spans**: No signals fired, and all Sentry spans completed with status `ok` without errors or exceptions.

No changes were made to the source code.

VERDICT: HEALTHY

## Diffs

### 01_swallowed_key_t1

```diff
--- target/agent.py
+++ patched/agent.py
@@ -15,7 +15,7 @@
 
 def find_order(order_id):
     for o in ORDERS:
-        if o["id"] == order_id:
+        if o.get("order_id") == order_id or o.get("id") == order_id:
             return o
     return None
```

