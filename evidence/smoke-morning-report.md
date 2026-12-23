# Samaritan morning report

Generated: 2026-12-22T17:19:47.381+00:00

1 solved · 0 failed · 1 blocked · 0 running · 0 queued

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
