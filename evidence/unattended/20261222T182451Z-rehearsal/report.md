# Unattended run: PASSED

Plan: rehearsal. Started 2026-12-22T18:24:51.299+00:00. Finished 2026-12-22T18:44:51.409+00:00.

| Requirement | Result |
| --- | --- |
| Ran for 20m 00s; at least 19m 30s is required | met |
| Longest gap between worker heartbeats: 1m 00s, 18m 21s in | met |
| Human actions during the run: 0 | met |
| Cases that ended as expected: 11 of 11 | met |
| Planned fault: worker killed during a repair, and the case resumed 0m 05s later | met |
| Planned fault: Omega unavailable for 2m 00s; cases it hit and retried: 1 | met |

Heartbeats: 21. Automatic retries: 2. Worker restarts: 1, of which unplanned: 0. Both faults were planned by this test, not natural failures. Repairs were checked with the offline test double, not Stripe.

| Case | Added | Took | Attempts | Expected | Actual |
| --- | --- | --- | --- | --- | --- |
| 01-wrong-event-name | 0m 00s | 0m 34s | 1 | solved | solved |
| 02-missing-approval | 0m 00s | 0m 34s | 1 | blocked: approval | blocked: approval |
| 03-dollars-for-cents | 0m 00s | 1m 13s | 1 | solved | solved |
| 04-double-fulfillment | 0m 00s | 1m 59s | 1 | solved | solved |
| 05-fulfills-declined | 3m 01s | 0m 56s | 1 | solved | solved |
| 06-crash-on-payment | 3m 01s | 1m 48s | 1 | solved | solved |
| 07-healthy-app | 5m 00s | 0m 02s | 1 | blocked: not_reproduced | blocked: not_reproduced |
| 08-accepts-wrong-amount | 6m 01s | 0m 56s | 2 | solved | solved |
| 09-accepts-wrong-currency | 6m 01s | 1m 40s | 1 | solved | solved |
| 10-wrong-metadata-key | 10m 13s | 3m 51s | 3 | solved | solved |
| 11-crash-on-redelivery | 13m 30s | 1m 21s | 1 | solved | solved |

# Case details

Generated: 2026-12-22T18:44:51.411+00:00

9 solved · 0 failed · 2 blocked · 0 running · 0 queued

## 01-wrong-event-name — solved

- Scenario: wrong-event-name
- Enqueued: 2026-12-22T18:24:51.306+00:00
- Last update: 2026-12-22T18:25:24.944+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.success
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/01-wrong-event-name/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/01-wrong-event-name/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/01-wrong-event-name/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/01-wrong-event-name/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/01-wrong-event-name/restart.jsonl`

## 02-missing-approval — blocked

- Scenario: wrong-event-name
- Enqueued: 2026-12-22T18:24:51.307+00:00
- Last update: 2026-12-22T18:25:24.945+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: not run
- Candidate: not run
- `evidence/unattended/20261222T182451Z-rehearsal/02-missing-approval/restart.jsonl`
- Patch: none
- Human action: obtain customer approval for this project, then record it with `python3 -m repair queue --evidence evidence/unattended/20261222T182451Z-rehearsal approve 02-missing-approval`.

## 03-dollars-for-cents — solved

- Scenario: dollars-for-cents
- Enqueued: 2026-12-22T18:24:51.308+00:00
- Last update: 2026-12-22T18:26:03.915+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.success
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/03-dollars-for-cents/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/03-dollars-for-cents/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/03-dollars-for-cents/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/03-dollars-for-cents/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/03-dollars-for-cents/restart.jsonl`

## 04-double-fulfillment — solved

- Scenario: double-fulfillment
- Enqueued: 2026-12-22T18:24:51.308+00:00
- Last update: 2026-12-22T18:26:50.595+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/04-double-fulfillment/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/04-double-fulfillment/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/04-double-fulfillment/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/04-double-fulfillment/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/04-double-fulfillment/restart.jsonl`

## 05-fulfills-declined — solved

- Scenario: fulfills-declined
- Enqueued: 2026-12-22T18:27:52.058+00:00
- Last update: 2026-12-22T18:28:47.775+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 5/7 (offline-test-double); failed: app.decline, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/05-fulfills-declined/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/05-fulfills-declined/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/05-fulfills-declined/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/05-fulfills-declined/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/05-fulfills-declined/restart.jsonl`

## 06-crash-on-payment — solved

- Scenario: crash-on-payment
- Enqueued: 2026-12-22T18:27:52.061+00:00
- Last update: 2026-12-22T18:29:40.347+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 4/7 (offline-test-double); failed: app.success, app.duplicate, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/06-crash-on-payment/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/06-crash-on-payment/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/06-crash-on-payment/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/06-crash-on-payment/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/06-crash-on-payment/restart.jsonl`

## 07-healthy-app — blocked

- Scenario: healthy-app
- Enqueued: 2026-12-22T18:29:51.543+00:00
- Last update: 2026-12-22T18:29:53.746+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 7/7 (offline-test-double)
- Candidate: not run
- `evidence/unattended/20261222T182451Z-rehearsal/07-healthy-app/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/07-healthy-app/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/07-healthy-app/restart.jsonl`
- Patch: none
- Finding: The app passed every check as supplied, so there is no failure to repair.
- Human action: ask the customer for an example of the failure.

## 08-accepts-wrong-amount — solved

- Scenario: accepts-wrong-amount
- Enqueued: 2026-12-22T18:30:51.806+00:00
- Last update: 2026-12-22T18:31:47.829+00:00; attempts claimed: 2; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/08-accepts-wrong-amount/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/08-accepts-wrong-amount/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/08-accepts-wrong-amount/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/08-accepts-wrong-amount/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/08-accepts-wrong-amount/restart.jsonl`

## 09-accepts-wrong-currency — solved

- Scenario: accepts-wrong-currency
- Enqueued: 2026-12-22T18:30:51.810+00:00
- Last update: 2026-12-22T18:32:31.328+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/09-accepts-wrong-currency/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/09-accepts-wrong-currency/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/09-accepts-wrong-currency/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/09-accepts-wrong-currency/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/09-accepts-wrong-currency/restart.jsonl`

## 10-wrong-metadata-key — solved

- Scenario: wrong-metadata-key
- Enqueued: 2026-12-22T18:35:03.900+00:00
- Last update: 2026-12-22T18:38:54.634+00:00; attempts claimed: 3; automatic retries: 2
- Baseline: 6/7 (offline-test-double); failed: app.success
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/10-wrong-metadata-key/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/10-wrong-metadata-key/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/10-wrong-metadata-key/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/10-wrong-metadata-key/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/10-wrong-metadata-key/restart.jsonl`

## 11-crash-on-redelivery — solved

- Scenario: crash-on-redelivery
- Enqueued: 2026-12-22T18:38:21.725+00:00
- Last update: 2026-12-22T18:39:42.331+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (offline-test-double); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- `evidence/unattended/20261222T182451Z-rehearsal/11-crash-on-redelivery/patch.diff`
- `evidence/unattended/20261222T182451Z-rehearsal/11-crash-on-redelivery/baseline.json`
- `evidence/unattended/20261222T182451Z-rehearsal/11-crash-on-redelivery/patched.json`
- `evidence/unattended/20261222T182451Z-rehearsal/11-crash-on-redelivery/checkpoint.json`
- `evidence/unattended/20261222T182451Z-rehearsal/11-crash-on-redelivery/restart.jsonl`
