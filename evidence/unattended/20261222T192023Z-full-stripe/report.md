# Unattended run: RUNNING

Plan: full. Started 2026-12-22T19:20:23.981+00:00. Now 2026-12-22T23:35:22.156+00:00.

| Requirement | Result |
| --- | --- |
| Ran for 4h 14m; at least 6h 00m is required | not yet |
| Longest gap between worker heartbeats: 1m 00s, 1h 48m in | met |
| Human actions during the run: 0 | met |
| Cases that ended as expected: 14 of 22 | not yet |
| Planned fault: worker killed during a repair, and the case resumed 0m 05s later | met |
| Planned fault: Omega unavailable for 10m 01s; cases it hit and retried: 2 | met |
| Bugs reproduced and fixes confirmed against Stripe's sandbox: 12 of 19 | not yet |

Heartbeats: 256. Automatic retries: 7. Worker restarts: 1, of which unplanned: 0. Both faults were planned by this test, not natural failures. Payments were real Stripe test-mode payments, not live ones.

| Case | Added | Took | Attempts | Expected | Actual |
| --- | --- | --- | --- | --- | --- |
| 01-wrong-event-name | 0m 00s | 0m 52s | 1 | solved | solved |
| 02-missing-approval | 0m 00s | 0m 52s | 1 | blocked: approval | blocked: approval |
| 03-dollars-for-cents | 0m 00s | 1m 48s | 1 | solved | solved |
| 04-double-fulfillment | 0m 00s | 2m 43s | 1 | solved | solved |
| 05-fulfills-declined | 20m 01s | 1m 07s | 1 | solved | solved |
| 06-crash-on-payment | 47m 01s | 1m 13s | 1 | solved | solved |
| 07-healthy-app | 1h 10m | 0m 09s | 1 | blocked: not_reproduced | blocked: not_reproduced |
| 08-accepts-wrong-amount | 1h 35m | 1m 08s | 1 | solved | solved |
| 09-wrong-metadata-key | 1h 58m | 0m 57s | 1 | solved | solved |
| 10-crash-on-redelivery | 2h 20m | 1m 06s | 1 | solved | solved |
| 11-double-fulfillment | 2h 30m | 1m 00s | 2 | solved | solved |
| 12-accepts-wrong-currency | 2h 30m | 1m 51s | 1 | solved | failed (unexpected) |
| 13-dollars-for-cents | 3h 05m | 0m 55s | 1 | solved | solved |
| 14-accepts-wrong-amount | 3h 35m | 1m 03s | 1 | solved | solved |
| 15-fulfills-declined | 4h 01m |  | 4 | solved | queued |
| 16-crash-on-payment | 4h 03m | 8m 19s | 4 | solved | solved |
| 17-wrong-event-name | not yet | | | solved | |
| 18-healthy-app | not yet | | | blocked: not_reproduced | |
| 19-double-fulfillment | not yet | | | solved | |
| 20-accepts-wrong-currency | not yet | | | solved | |
| 21-crash-on-redelivery | not yet | | | solved | |
| 22-wrong-metadata-key | not yet | | | solved | |

# Case details

Generated: 2026-12-22T23:35:22.159+00:00

12 solved · 1 failed · 2 blocked · 0 running · 1 queued

## 01-wrong-event-name — solved

- Scenario: wrong-event-name
- Enqueued: 2026-12-22T19:20:23.990+00:00
- Last update: 2026-12-22T19:21:16.043+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/01-wrong-event-name/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/01-wrong-event-name/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/01-wrong-event-name/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/01-wrong-event-name/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/01-wrong-event-name/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/01-wrong-event-name/restart.jsonl`

## 02-missing-approval — blocked

- Scenario: wrong-event-name
- Enqueued: 2026-12-22T19:20:23.991+00:00
- Last update: 2026-12-22T19:21:16.045+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: not run
- Candidate: not run
- `evidence/unattended/20261222T192023Z-full-stripe/02-missing-approval/restart.jsonl`
- Patch: none
- Human action: obtain customer approval for this project, then record it with `python3 -m repair queue --evidence evidence/unattended/20261222T192023Z-full-stripe approve 02-missing-approval`.

## 03-dollars-for-cents — solved

- Scenario: dollars-for-cents
- Enqueued: 2026-12-22T19:20:23.991+00:00
- Last update: 2026-12-22T19:22:12.137+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/03-dollars-for-cents/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/03-dollars-for-cents/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/03-dollars-for-cents/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/03-dollars-for-cents/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/03-dollars-for-cents/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/03-dollars-for-cents/restart.jsonl`

## 04-double-fulfillment — solved

- Scenario: double-fulfillment
- Enqueued: 2026-12-22T19:20:23.992+00:00
- Last update: 2026-12-22T19:23:06.690+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/04-double-fulfillment/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/04-double-fulfillment/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/04-double-fulfillment/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/04-double-fulfillment/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/04-double-fulfillment/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/04-double-fulfillment/restart.jsonl`

## 05-fulfills-declined — solved

- Scenario: fulfills-declined
- Enqueued: 2026-12-22T19:40:24.587+00:00
- Last update: 2026-12-22T19:41:31.646+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 5/7 (stripe-sandbox); failed: app.decline, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/05-fulfills-declined/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/05-fulfills-declined/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/05-fulfills-declined/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/05-fulfills-declined/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/05-fulfills-declined/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/05-fulfills-declined/restart.jsonl`

## 06-crash-on-payment — solved

- Scenario: crash-on-payment
- Enqueued: 2026-12-22T20:07:24.919+00:00
- Last update: 2026-12-22T20:08:37.921+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 4/7 (stripe-sandbox); failed: app.success, app.duplicate, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/06-crash-on-payment/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/06-crash-on-payment/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/06-crash-on-payment/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/06-crash-on-payment/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/06-crash-on-payment/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/06-crash-on-payment/restart.jsonl`

## 07-healthy-app — blocked

- Scenario: healthy-app
- Enqueued: 2026-12-22T20:30:24.975+00:00
- Last update: 2026-12-22T20:30:34.158+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 7/7 (stripe-sandbox)
- Candidate: not run
- `evidence/unattended/20261222T192023Z-full-stripe/07-healthy-app/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/07-healthy-app/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/07-healthy-app/restart.jsonl`
- Patch: none
- Finding: The app passed every check as supplied, so there is no failure to repair.
- Human action: ask the customer for an example of the failure.

## 08-accepts-wrong-amount — solved

- Scenario: accepts-wrong-amount
- Enqueued: 2026-12-22T20:55:24.945+00:00
- Last update: 2026-12-22T20:56:33.038+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/08-accepts-wrong-amount/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/08-accepts-wrong-amount/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/08-accepts-wrong-amount/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/08-accepts-wrong-amount/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/08-accepts-wrong-amount/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/08-accepts-wrong-amount/restart.jsonl`

## 09-wrong-metadata-key — solved

- Scenario: wrong-metadata-key
- Enqueued: 2026-12-22T21:18:24.312+00:00
- Last update: 2026-12-22T21:19:21.725+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/09-wrong-metadata-key/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/09-wrong-metadata-key/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/09-wrong-metadata-key/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/09-wrong-metadata-key/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/09-wrong-metadata-key/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/09-wrong-metadata-key/restart.jsonl`

## 10-crash-on-redelivery — solved

- Scenario: crash-on-redelivery
- Enqueued: 2026-12-22T21:40:24.317+00:00
- Last update: 2026-12-22T21:41:30.747+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/10-crash-on-redelivery/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/10-crash-on-redelivery/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/10-crash-on-redelivery/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/10-crash-on-redelivery/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/10-crash-on-redelivery/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/10-crash-on-redelivery/restart.jsonl`

## 11-double-fulfillment — solved

- Scenario: double-fulfillment
- Enqueued: 2026-12-22T21:50:24.341+00:00
- Last update: 2026-12-22T21:51:24.675+00:00; attempts claimed: 2; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/11-double-fulfillment/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/11-double-fulfillment/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/11-double-fulfillment/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/11-double-fulfillment/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/11-double-fulfillment/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/11-double-fulfillment/restart.jsonl`

## 12-accepts-wrong-currency — failed

- Scenario: accepts-wrong-currency
- Enqueued: 2026-12-22T21:50:24.344+00:00
- Last update: 2026-12-22T21:52:15.230+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.rejects_invalid_events
- Candidate: 5/7 (offline-test-double); failed: app.success, app.rejects_invalid_events
- `evidence/unattended/20261222T192023Z-full-stripe/12-accepts-wrong-currency/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/12-accepts-wrong-currency/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/12-accepts-wrong-currency/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/12-accepts-wrong-currency/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/12-accepts-wrong-currency/restart.jsonl`
- Human action: inspect the failed independent checks and review the candidate diff.

## 13-dollars-for-cents — solved

- Scenario: dollars-for-cents
- Enqueued: 2026-12-22T22:25:24.649+00:00
- Last update: 2026-12-22T22:26:19.697+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/13-dollars-for-cents/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/13-dollars-for-cents/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/13-dollars-for-cents/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/13-dollars-for-cents/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/13-dollars-for-cents/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/13-dollars-for-cents/restart.jsonl`

## 14-accepts-wrong-amount — solved

- Scenario: accepts-wrong-amount
- Enqueued: 2026-12-22T22:55:24.566+00:00
- Last update: 2026-12-22T22:56:27.384+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/14-accepts-wrong-amount/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/14-accepts-wrong-amount/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/14-accepts-wrong-amount/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/14-accepts-wrong-amount/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/14-accepts-wrong-amount/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/14-accepts-wrong-amount/restart.jsonl`

## 15-fulfills-declined — queued

- Scenario: fulfills-declined
- Enqueued: 2026-12-22T23:21:24.489+00:00
- Last update: 2026-12-22T23:28:34.649+00:00; attempts claimed: 4; automatic retries: 4
- Baseline: 5/7 (stripe-sandbox); failed: app.decline, app.rejects_invalid_events
- Candidate: not run
- `evidence/unattended/20261222T192023Z-full-stripe/15-fulfills-declined/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/15-fulfills-declined/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/15-fulfills-declined/restart.jsonl`
- Patch: none
- Retrying automatically after 2026-12-22T23:36:34.649+00:00: Omega investigator exited 1: ENOENT: no such file or directory, open '/Users/abhi/Else/samaritan/evidence/unattended/20261222T192023Z-full-stripe/faults/package.json'

## 16-crash-on-payment — solved

- Scenario: crash-on-payment
- Enqueued: 2026-12-22T23:23:24.510+00:00
- Last update: 2026-12-22T23:31:43.088+00:00; attempts claimed: 4; automatic retries: 3
- Baseline: 4/7 (stripe-sandbox); failed: app.success, app.duplicate, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261222T192023Z-full-stripe/16-crash-on-payment/patch.diff`
- `evidence/unattended/20261222T192023Z-full-stripe/16-crash-on-payment/baseline.json`
- `evidence/unattended/20261222T192023Z-full-stripe/16-crash-on-payment/patched.json`
- `evidence/unattended/20261222T192023Z-full-stripe/16-crash-on-payment/sandbox.json`
- `evidence/unattended/20261222T192023Z-full-stripe/16-crash-on-payment/checkpoint.json`
- `evidence/unattended/20261222T192023Z-full-stripe/16-crash-on-payment/restart.jsonl`
