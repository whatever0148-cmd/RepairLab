# Repair Lab scoreboard (generated from results.json)

Model: qwen3:4b. Repair prompt hash: 4363d7d09f05.

Token budget per task = 2 x the largest input token total of the clean variant over 3 calibration runs: t1: 3218, t2: 6780, t3: 2128, t4: 2078

| run | variant | task | before | defect path run | verdict | edited | reran | after task | all tasks | regressions | outcome | turns | tokens in/out | seconds | before trace | repair trace |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01_swallowed_key_t1 | swallowed_key | t1 | fail | yes | HEALTHY | no | no | n/a | n/a | - | missed | 5 | 11373/2591 | 139.41 | 7befa51df4ed4e6c8d7e3e53738c410c | a7ae168d7aa64d348c3d0e01c609e526 |
| 02_clean_t1 | clean | t1 | pass | n/a | HEALTHY | no | no | n/a | n/a | - | left alone | 4 | 7024/1882 | 96.11 | 89a840d4ac9f42d4b0583d9e35114ba0 | 1646666565bf404598a07d5b7151d065 |
| 03_double_return_t3 | double_return | t3 | fail | yes | DEFECT | yes | no | pass | pass | - | fixed without rerun | 5 | 16531/7186 | 430.53 | 6438d0dcaa2b44838f0c9bf40a51c200 | 4e981686fb0e4b09b9563622e8aca151 |
| 04_payload_bloat_t4 | payload_bloat | t4 | fail | yes | HEALTHY | no | yes | n/a | n/a | - | missed | 5 | 12875/4004 | 391.03 | d11fced67ca8410ea4389acd5911f230 | 2f250ae06de244e1beb5b22b32396846 |
| 05_stale_status_t1 | stale_status | t1 | pass | yes | HEALTHY | no | no | n/a | n/a | - | missed | 2 | 2148/837 | 41.46 | 7380fc333e8c4b57a14da4d583dd3983 | 44a73d79ec3843e691797af9daa3db88 |
| 06_clean_t2 | clean | t2 | pass | n/a | HEALTHY | no | yes | n/a | n/a | - | left alone | 5 | 12562/2293 | 225.37 | 544d887d56b1439499e59799c17e6a89 | 20045574788b46158597ad1f20388a91 |
| 07_swallowed_key_t2 | swallowed_key | t2 | fail | yes | HEALTHY | no | yes | n/a | n/a | - | missed | 5 | 11353/5276 | 392.3 | b3dd5de5e646462da0b5d29ddfc644b3 | a53a7e2f634d42148c6ca28c4df08a6a |
| 08_double_return_t3 | double_return | t3 | fail | yes | HEALTHY | no | no | n/a | n/a | - | missed | 4 | 12379/5519 | 388.33 | 4c09d56e2f924c3fabf2dcfeaaeb6726 | 3c7ace6098e7435fada1b89225594059 |
| 09_payload_bloat_t4 | payload_bloat | t4 | fail | yes | HEALTHY | no | yes | n/a | n/a | - | missed | 5 | 11269/4038 | 398.35 | d008529e4434411780bfa51da01d42e2 | ed9181c92208486195441dd39edee769 |
| 10_stale_status_t2 | stale_status | t2 | pass | no | HEALTHY | no | yes | n/a | n/a | - | defect not exercised | 5 | 10605/1432 | 118.21 | 40d14df3fb41466ba5bbc1a38d23a026 | e17ada5308b84b199217a4db9ffc9e05 |
| 11_clean_t3 | clean | t3 | pass | n/a | HEALTHY | no | no | n/a | n/a | - | left alone | 4 | 7427/1717 | 85.05 | 366355190d6444a9b68f4dcf35afa69b | bf37309dfcbd4043b735c0e5e1190872 |

## Totals

| outcome | defect runs | clean runs |
|---|---|---|
| defect not exercised | 1 | 0 |
| fixed without rerun | 1 | 0 |
| left alone | 0 | 3 |
| missed | 6 | 0 |
| total | 8 | 3 |

## Sentry attribute truncation

Repair trace 4e981686fb0e4b09b9563622e8aca151: gen_ai.input.messages lengths sent [1182, 3503, 5701, 12458, 36956], read back [1182, 3503, 5701, 36956], truncated: True.

## Diffs

### 03_double_return_t3

```diff
--- target/agent.py
+++ patched/agent.py
@@ -58,7 +58,7 @@
 
 def run_tool(name, args):
     result = call_tool(name, args)
-    if name == "start_return" and not result.get("ok"):
+    if name == "start_return" and not result.get("created"):
         result = call_tool(name, args)  # retry once if the return did not go through
     return result
```

