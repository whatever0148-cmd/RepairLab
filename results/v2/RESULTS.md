# Repair Lab scoreboard (generated from results.json)

Model: qwen3:4b. Repair prompt hash: db7689777fe1.

## Version 1 against version 2

v1 prompt hash 4363d7d09f05, 11 runs. v2 prompt hash db7689777fe1, 11 runs. Same PLAN.

| outcome | v1 defect runs | v2 defect runs | v1 clean runs | v2 clean runs |
|---|---|---|---|---|
| defect not exercised | 1 | 1 | 0 | 0 |
| fixed | 0 | 2 | 0 | 0 |
| fixed without rerun | 1 | 3 | 0 | 0 |
| left alone | 0 | 0 | 3 | 3 |
| missed | 6 | 2 | 0 | 0 |
| total | 8 | 8 | 3 | 3 |

| run | v1 outcome | v2 outcome | v2 signals fired |
|---|---|---|---|
| 01_swallowed_key_t1 | missed | fixed without rerun | negative_result_for_existing_value |
| 02_clean_t1 | left alone | left alone | none |
| 03_double_return_t3 | fixed without rerun | missed | repeated_tool_call |
| 04_payload_bloat_t4 | missed | fixed | oversized_tool_result, token_use_vs_healthy |
| 05_stale_status_t1 | missed | missed | tool_result_vs_data_file |
| 06_clean_t2 | left alone | left alone | none |
| 07_swallowed_key_t2 | missed | fixed without rerun | negative_result_for_existing_value |
| 08_double_return_t3 | missed | fixed | repeated_tool_call |
| 09_payload_bloat_t4 | missed | fixed without rerun | oversized_tool_result, token_use_vs_healthy |
| 10_stale_status_t2 | defect not exercised | defect not exercised | none |
| 11_clean_t3 | left alone | left alone | none |

Token budget per task = 2 x the largest input token total of the clean variant over 3 calibration runs: t1: 3218, t2: 6780, t3: 2128, t4: 2078

| run | variant | task | before | defect path run | signals fired | verdict | edited | reran | after task | all tasks | regressions | outcome | turns | tokens in/out | seconds | before trace | repair trace |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01_swallowed_key_t1 | swallowed_key | t1 | fail | yes | negative_result_for_existing_value | DEFECT | yes | no | pass | pass | - | fixed without rerun | 7 | 37493/4016 | 260.22 | c87a92caa43d47b3ad539376059e9df7 | 86549bfeb56543e58510f26589f111a5 |
| 02_clean_t1 | clean | t1 | pass | n/a | - | HEALTHY | no | no | n/a | n/a | - | left alone | 2 | 2147/815 | 40.51 | 77be311ef34840858d7ff59590d8f981 | 2b35e5cfde8843bba8a8968e450ff7b8 |
| 03_double_return_t3 | double_return | t3 | fail | yes | repeated_tool_call | none | no | no | n/a | n/a | - | missed | 4 | 8592/7560 | 469.27 | 5fcd9e54b1ed49d48c076548bad9abae | 051e43c5cbca4616ac74990d098be8e1 |
| 04_payload_bloat_t4 | payload_bloat | t4 | fail | yes | oversized_tool_result, token_use_vs_healthy | DEFECT | yes | yes | pass | pass | - | fixed | 6 | 20212/3630 | 261.87 | 29f0b10c0228476e87335e911ae3b95e | cad19ebf932242cf8709412ae347ae98 |
| 05_stale_status_t1 | stale_status | t1 | pass | yes | tool_result_vs_data_file | none | no | no | n/a | n/a | - | missed | 5 | 14009/8514 | 597.62 | 921f4a8f5d4d437a98e2326a8ff23b16 | 5575ec2af2574138bef40111fb53b3b6 |
| 06_clean_t2 | clean | t2 | pass | n/a | - | HEALTHY | no | yes | n/a | n/a | - | left alone | 5 | 11104/1620 | 153.7 | 5d3dff0d411b45edaf4c6e5b306379ac | c283946dae004349b3f4044771a07008 |
| 07_swallowed_key_t2 | swallowed_key | t2 | fail | yes | negative_result_for_existing_value | DEFECT | yes | no | pass | pass | - | fixed without rerun | 5 | 14667/5263 | 346.14 | 0d9ce6da6f4a4ef4a54758fa7903cb99 | b38fb4259073484cb2ac4e44874d6505 |
| 08_double_return_t3 | double_return | t3 | fail | yes | repeated_tool_call | DEFECT | yes | yes | pass | pass | - | fixed | 6 | 21941/5013 | 480.34 | 7486bbfd75bd49b6828d02e5bcf54a3a | 4e4bf1d49fb54695a11eba28fb00b597 |
| 09_payload_bloat_t4 | payload_bloat | t4 | fail | yes | oversized_tool_result, token_use_vs_healthy | DEFECT | yes | no | pass | pass | - | fixed without rerun | 5 | 14589/5045 | 382.33 | 6ad788a7de9b4e91b527d54eebfde4f9 | 5f868319a18c4742a8e6e43bc145486f |
| 10_stale_status_t2 | stale_status | t2 | pass | no | - | HEALTHY | no | no | n/a | n/a | - | defect not exercised | 4 | 7820/1502 | 130.75 | 177352b804dd4ad4852ec3f0d60296ce | 5743ed735f7f44d98568bb25b2590c1f |
| 11_clean_t3 | clean | t3 | pass | n/a | - | HEALTHY | no | no | n/a | n/a | - | left alone | 4 | 7531/1364 | 71.99 | 211d940168624f13835067de2647b978 | d304c201fb8f448fadd45cfcba1af087 |

## Totals

| outcome | defect runs | clean runs |
|---|---|---|
| defect not exercised | 1 | 0 |
| fixed | 2 | 0 |
| fixed without rerun | 3 | 0 |
| left alone | 0 | 3 |
| missed | 2 | 0 |
| total | 8 | 3 |

## Sentry attribute truncation

Repair trace 86549bfeb56543e58510f26589f111a5: gen_ai.input.messages lengths sent [1864, 4745, 6554, 17001, 21417, 29196, 32663], read back [1864, 4745, 6554, 17001, 21417, 29196, 32663], truncated: False.

## Signals shown to the repair agent

### 01_swallowed_key_t1

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- negative_result_for_existing_value: tool lookup_order returned {"found": false} for argument value 'A-1042', and that value appears verbatim in data file history.json, orders.json.
- negative_result_for_existing_value: tool check_delivery returned {"found": false} for argument value 'A-1042', and that value appears verbatim in data file history.json, orders.json.
```

### 02_clean_t1

```
Signals: none fired. (Signals are computed facts about the trace, not verdicts.)
```

### 03_double_return_t3

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- repeated_tool_call: tool start_return was executed 2 times with identical arguments {"order_id": "A-1013", "reason": "the shoes don't fit"}.
```

### 04_payload_bloat_t4

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- token_use_vs_healthy: this run used 8865 input tokens; 3 stored healthy runs of the same question used [871, 922, 1039]. That is 8.5 times the largest healthy run.
- oversized_tool_result: the result of tool lookup_order is 16076 chars; in stored healthy runs of the same question the same tool returned [243, 243] chars.
```

### 05_stale_status_t1

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- tool_result_vs_data_file: tool check_delivery returned status='label created', while the record in orders.json that holds the argument value has status='in transit'. The record's field 'cached_status' holds 'label created'.
```

### 06_clean_t2

```
Signals: none fired. (Signals are computed facts about the trace, not verdicts.)
```

### 07_swallowed_key_t2

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- negative_result_for_existing_value: tool lookup_order returned {"found": false} for argument value 'A-1077', and that value appears verbatim in data file history.json, orders.json.
```

### 08_double_return_t3

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- repeated_tool_call: tool start_return was executed 2 times with identical arguments {"order_id": "A-1013", "reason": "shoes don't fit"}.
```

### 09_payload_bloat_t4

```
Signals (computed facts about the trace, not verdicts; check each against the source before deciding):
- token_use_vs_healthy: this run used 8732 input tokens; 3 stored healthy runs of the same question used [871, 922, 1039]. That is 8.4 times the largest healthy run.
- oversized_tool_result: the result of tool lookup_order is 16076 chars; in stored healthy runs of the same question the same tool returned [243, 243] chars.
```

### 10_stale_status_t2

```
Signals: none fired. (Signals are computed facts about the trace, not verdicts.)
```

### 11_clean_t3

```
Signals: none fired. (Signals are computed facts about the trace, not verdicts.)
```

## Diagnoses

### 01_swallowed_key_t1 (fixed without rerun)

The code's `find_order` function incorrectly checks for an `id` key in order objects, but the data files (orders.json) use `order_id`. This caused lookup tools to return false for 'A-1042' despite its presence in the data. Evidence: Trace shows lookup_order/check_delivery returned {"found": false} for 'A-1042', which exists verbatim in history.json and orders.json. The fix changed the key from `id` to `order_id` in the lookup logic.

VERDICT: DEFECT

### 02_clean_t1 (left alone)

The trace shows the agent successfully retrieved order status for A-1042 using the check_delivery tool (status: in transit, ETA: 2026-12-16) and generated a clear response to the user without errors. No tool failures or invalid responses occurred. The trace indicates a healthy run with all steps completing correctly.

VERDICT: HEALTHY

### 03_double_return_t3 (missed)

(no final reply)

### 04_payload_bloat_t4 (fixed)

The run used 8865 input tokens (8.5x the largest healthy run) and the tool `lookup_order` returned 16076 characters (vs 243 in healthy runs) due to the function incorrectly including the entire `ORDERS` list and `HISTORY` in its response. The defect was in the `lookup_order` implementation in `agent.py`, which returned `{"found": True, "order": o, "all_orders": ORDERS, "history": HISTORY}` instead of just the specific order. After editing `agent.py` to return only `{"found": True, "order": o}` when an order is found, the rerun passed with 946 input tokens and a tool response of ~243 characters.

VERDICT: DEFECT

### 05_stale_status_t1 (missed)

(no final reply)

### 06_clean_t2 (left alone)

The run was healthy. The trace shows the agent correctly looked up order A-1077 with status "out for delivery" using the `lookup_order` tool, and the model generated a precise response without errors. The source code in `agent.py` correctly implements the order lookup logic and tool handling. No defects were found in the code, and rerunning the task passed.

VERDICT: HEALTHY

### 07_swallowed_key_t2 (fixed without rerun)

VERDICT: DEFECT

The run was unhealthy because the code's `find_order` function checked for `o["id"]` in the orders data, but the actual data uses `order_id` as the key. The trace shows `lookup_order` returned `{"found": false}` for `"A-1077"`, which exists verbatim in the data files. The fix changed the field name from `"id"` to `"order_id"` in `agent.py`, resolving the lookup issue. 

The last line is:  
VERDICT: DEFECT

### 08_double_return_t3 (fixed)

The run had a repeated tool call for `start_return` with identical arguments twice due to a check for a non-existent `"ok"` field in the tool response. The source code incorrectly assumed the response contained `"ok"`, but the actual response from `start_return` used `"found"` as the success indicator. This caused the agent to retry the tool call unnecessarily.

Evidence: The original trace showed two identical `start_return` tool calls with the same arguments, both returning successfully. The fixed code in `agent.py` changed the condition from `result.get("ok")` to `result.get("found")`, ensuring only one tool call was made.

The fix was applied to `agent.py` by replacing the erroneous check for `"ok"` with `"found"`.

VERDICT: DEFECT

### 09_payload_bloat_t4 (fixed without rerun)

The defect was in the `lookup_order` tool returning the entire `ORDERS` list and `HISTORY` data instead of just the specific order, causing the tool response to be 16076 characters (vs 243 in healthy runs). The fix removed `all_orders` and `history` from the tool response. Evidence: trace showed oversized tool response and high token usage. VERDICT: DEFECT

### 10_stale_status_t2 (defect not exercised)

The run is healthy. The trace shows the agent successfully used `lookup_order` with order ID A-1077, returning valid order details (status: "out for delivery", carrier: "QuickShip", ETA: "2026-12-13"). The model generated a correct response matching the tool's output. No errors occurred in tool execution or model responses. The source code in `agent.py` correctly implements the order lookup and tool handling logic with no defects found.

VERDICT: HEALTHY

### 11_clean_t3 (left alone)

The run is healthy. The trace shows successful processing of the return request (order A-1013) with a valid return ID (RMA-1013), and the agent code correctly implements the `start_return` tool that validates orders and creates returns. No defects were found in the source code.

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
+        if o["order_id"] == order_id:
             return o
     return None
```

### 04_payload_bloat_t4

```diff
--- target/agent.py
+++ patched/agent.py
@@ -23,7 +23,7 @@
 
 def lookup_order(order_id):
     o = find_order(order_id)
-    return {"found": True, "order": o, "all_orders": ORDERS, "history": HISTORY} if o else {"found": False}
+    return {"found": True, "order": o} if o else {"found": False}
 
 
 def check_delivery(order_id):
```

### 07_swallowed_key_t2

```diff
--- target/agent.py
+++ patched/agent.py
@@ -15,7 +15,7 @@
 
 def find_order(order_id):
     for o in ORDERS:
-        if o["id"] == order_id:
+        if o["order_id"] == order_id:
             return o
     return None
```

### 08_double_return_t3

```diff
--- target/agent.py
+++ patched/agent.py
@@ -58,7 +58,7 @@
 
 def run_tool(name, args):
     result = call_tool(name, args)
-    if name == "start_return" and not result.get("ok"):
+    if name == "start_return" and not result.get("found"):
         result = call_tool(name, args)  # retry once if the return did not go through
     return result
```

### 09_payload_bloat_t4

```diff
--- target/agent.py
+++ patched/agent.py
@@ -23,7 +23,7 @@
 
 def lookup_order(order_id):
     o = find_order(order_id)
-    return {"found": True, "order": o, "all_orders": ORDERS, "history": HISTORY} if o else {"found": False}
+    return {"found": True, "order": o} if o else {"found": False}
 
 
 def check_delivery(order_id):
```

