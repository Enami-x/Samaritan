# Unattended run: PASSED

Plan: rehearsal. Started 2026-12-23T03:16:47.245+00:00. Finished 2026-12-23T03:36:47.897+00:00.

| Requirement | Result |
| --- | --- |
| Ran for 20m 01s; at least 19m 30s is required | met |
| Longest gap between worker heartbeats: 1m 00s, 17m 25s in | met |
| Human actions during the run: 0 | met |
| Cases that ended as expected: 11 of 11 | met |
| Planned fault: worker killed during a repair, and the case resumed 0m 05s later | met |
| Planned fault: Omega unavailable for 2m 00s; cases it hit and retried: 1 | met |

Heartbeats: 21. Automatic retries: 2. Worker restarts: 1, of which unplanned: 0. Fixes the verifier rejected and the agents had to redo: 3. Both faults were planned by this test, not natural failures. Repairs were checked with the offline test double, not Stripe.

| Case | Added | Took | Attempts | Rejected fixes | Expected | Actual |
| --- | --- | --- | --- | --- | --- | --- |
| 01-wrong-event-name | 0m 00s | 0m 36s | 1 | 0 | solved | solved |
| 02-missing-approval | 0m 00s | 0m 36s | 1 | 0 | blocked: approval | blocked: approval |
| 03-dollars-for-cents | 0m 00s | 1m 16s | 1 | 0 | solved | solved |
| 04-double-fulfillment | 0m 00s | 3m 14s | 1 | 1 | solved | solved |
| 05-fulfills-declined | 3m 00s | 2m 17s | 1 | 1 | solved | solved |
| 06-crash-on-payment | 3m 00s | 3m 06s | 1 | 0 | solved | solved |
| 07-healthy-app | 5m 01s | 1m 07s | 1 | 0 | blocked: not_reproduced | blocked: not_reproduced |
| 08-accepts-wrong-amount | 6m 01s | 1m 01s | 2 | 0 | solved | solved |
| 09-accepts-wrong-currency | 6m 01s | 1m 46s | 1 | 0 | solved | solved |
| 10-wrong-metadata-key | 10m 12s | 4m 02s | 3 | 0 | solved | solved |
| 11-crash-on-redelivery | 13m 31s | 2m 19s | 1 | 1 | solved | solved |

# Case details

Generated: 2026-12-23T03:36:47.900+00:00

9 solved · 0 failed · 2 blocked · 0 running · 0 queued

## 01-wrong-event-name — solved

- Scenario: wrong-event-name
- Enqueued: 2026-12-23T03:16:47.252+00:00
- Last update: 2026-12-23T03:17:23.401+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.success
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261223T031647Z-rehearsal-offline/01-wrong-event-name/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/01-wrong-event-name/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/01-wrong-event-name/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/01-wrong-event-name/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/01-wrong-event-name/restart.jsonl`

## 02-missing-approval — blocked

- Scenario: wrong-event-name
- Enqueued: 2026-12-23T03:16:47.253+00:00
- Last update: 2026-12-23T03:17:23.402+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: not run
- Candidate: not run
- `evidence/unattended/20261223T031647Z-rehearsal-offline/02-missing-approval/restart.jsonl`
- Patch: none
- Human action: obtain customer approval for this project, then record it with `python3 -m repair queue --evidence evidence/unattended/20261223T031647Z-rehearsal-offline approve 02-missing-approval`.

## 03-dollars-for-cents — solved

- Scenario: dollars-for-cents
- Enqueued: 2026-12-23T03:16:47.254+00:00
- Last update: 2026-12-23T03:18:03.155+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.success
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261223T031647Z-rehearsal-offline/03-dollars-for-cents/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/03-dollars-for-cents/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/03-dollars-for-cents/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/03-dollars-for-cents/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/03-dollars-for-cents/restart.jsonl`

## 04-double-fulfillment — solved

- Scenario: double-fulfillment
- Enqueued: 2026-12-23T03:16:47.254+00:00
- Last update: 2026-12-23T03:20:01.310+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Earlier fix rejected by the verifier; failed: app.success, app.rejects_invalid_events; kept in `evidence/unattended/20261223T031647Z-rehearsal-offline/04-double-fulfillment/attempt-1`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/04-double-fulfillment/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/04-double-fulfillment/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/04-double-fulfillment/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/04-double-fulfillment/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/04-double-fulfillment/restart.jsonl`

## 05-fulfills-declined — solved

- Scenario: fulfills-declined
- Enqueued: 2026-12-23T03:19:47.535+00:00
- Last update: 2026-12-23T03:22:04.072+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 5/7 (offline-test-double); failed: app.decline, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Earlier fix rejected by the verifier; failed: app.rejects_invalid_events; kept in `evidence/unattended/20261223T031647Z-rehearsal-offline/05-fulfills-declined/attempt-1`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/05-fulfills-declined/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/05-fulfills-declined/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/05-fulfills-declined/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/05-fulfills-declined/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/05-fulfills-declined/restart.jsonl`

## 06-crash-on-payment — solved

- Scenario: crash-on-payment
- Enqueued: 2026-12-23T03:19:47.538+00:00
- Last update: 2026-12-23T03:22:53.208+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 4/7 (offline-test-double); failed: app.success, app.duplicate, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261223T031647Z-rehearsal-offline/06-crash-on-payment/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/06-crash-on-payment/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/06-crash-on-payment/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/06-crash-on-payment/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/06-crash-on-payment/restart.jsonl`

## 07-healthy-app — blocked

- Scenario: healthy-app
- Enqueued: 2026-12-23T03:21:47.798+00:00
- Last update: 2026-12-23T03:22:54.541+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 7/7 (offline-test-double)
- Candidate: not run
- `evidence/unattended/20261223T031647Z-rehearsal-offline/07-healthy-app/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/07-healthy-app/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/07-healthy-app/restart.jsonl`
- Patch: none
- Finding: The app passed every check as supplied, so there is no failure to repair.
- Human action: ask the customer for an example of the failure.

## 08-accepts-wrong-amount — solved

- Scenario: accepts-wrong-amount
- Enqueued: 2026-12-23T03:22:47.933+00:00
- Last update: 2026-12-23T03:23:48.983+00:00; attempts claimed: 2; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261223T031647Z-rehearsal-offline/08-accepts-wrong-amount/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/08-accepts-wrong-amount/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/08-accepts-wrong-amount/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/08-accepts-wrong-amount/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/08-accepts-wrong-amount/restart.jsonl`

## 09-accepts-wrong-currency — solved

- Scenario: accepts-wrong-currency
- Enqueued: 2026-12-23T03:22:47.935+00:00
- Last update: 2026-12-23T03:24:34.364+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261223T031647Z-rehearsal-offline/09-accepts-wrong-currency/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/09-accepts-wrong-currency/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/09-accepts-wrong-currency/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/09-accepts-wrong-currency/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/09-accepts-wrong-currency/restart.jsonl`

## 10-wrong-metadata-key — solved

- Scenario: wrong-metadata-key
- Enqueued: 2026-12-23T03:26:59.525+00:00
- Last update: 2026-12-23T03:31:01.732+00:00; attempts claimed: 3; automatic retries: 2
- Baseline: 6/7 (offline-test-double); failed: app.success
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261223T031647Z-rehearsal-offline/10-wrong-metadata-key/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/10-wrong-metadata-key/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/10-wrong-metadata-key/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/10-wrong-metadata-key/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/10-wrong-metadata-key/restart.jsonl`

## 11-crash-on-redelivery — solved

- Scenario: crash-on-redelivery
- Enqueued: 2026-12-23T03:30:17.980+00:00
- Last update: 2026-12-23T03:32:37.226+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Earlier fix rejected by the verifier; failed: app.success, app.rejects_invalid_events; kept in `evidence/unattended/20261223T031647Z-rehearsal-offline/11-crash-on-redelivery/attempt-1`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/11-crash-on-redelivery/patch.diff`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/11-crash-on-redelivery/baseline.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/11-crash-on-redelivery/patched.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/11-crash-on-redelivery/checkpoint.json`
- `evidence/unattended/20261223T031647Z-rehearsal-offline/11-crash-on-redelivery/restart.jsonl`
