# Samaritan morning report

Generated: 2026-12-22T18:00:35.437+00:00

2 solved · 0 failed · 2 blocked · 0 running · 0 queued

## smoke-missing-approval — blocked

- Enqueued: 2026-12-22T17:18:59.452+00:00
- Last update: 2026-12-22T17:19:08.322+00:00; attempts claimed: 1
- Baseline: not run
- Candidate: not run
- `evidence/smoke-missing-approval/restart.jsonl`
- Patch: none
- Human action: obtain customer approval for this project, then record it with `python3 -m repair queue approve smoke-missing-approval`.

## smoke-webhook — solved

- Enqueued: 2026-12-22T17:18:59.534+00:00
- Last update: 2026-12-22T17:19:42.703+00:00; attempts claimed: 1
- Baseline: 5/6 (offline-test-double); failed: app.success
- Candidate: 6/6 (offline-test-double)
- `evidence/smoke-webhook/patch.diff`
- `evidence/smoke-webhook/baseline.json`
- `evidence/smoke-webhook/patched.json`
- `evidence/smoke-webhook/checkpoint.json`
- `evidence/smoke-webhook/restart.jsonl`

## smoke2-missing-approval — blocked

- Enqueued: 2026-12-22T17:54:35.989+00:00
- Last update: 2026-12-22T17:54:47.874+00:00; attempts claimed: 1
- Baseline: not run
- Candidate: not run
- `evidence/smoke2-missing-approval/restart.jsonl`
- Patch: none
- Human action: obtain customer approval for this project, then record it with `python3 -m repair queue approve smoke2-missing-approval`.

## smoke2-webhook — solved

- Enqueued: 2026-12-22T17:54:44.116+00:00
- Last update: 2026-12-22T18:00:35.436+00:00; attempts claimed: 2
- Baseline: 6/7 (offline-test-double); failed: app.success
- Candidate: 7/7 (offline-test-double)
- `evidence/smoke2-webhook/patch.diff`
- `evidence/smoke2-webhook/baseline.json`
- `evidence/smoke2-webhook/patched.json`
- `evidence/smoke2-webhook/checkpoint.json`
- `evidence/smoke2-webhook/restart.jsonl`
