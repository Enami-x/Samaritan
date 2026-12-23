# Unattended run: PASSED

Plan: full. Started 2026-12-23T05:07:35.534+00:00. Finished 2026-12-23T11:37:36.085+00:00.

| Requirement | Result |
| --- | --- |
| Ran for 6h 30m; at least 6h 00m is required | met |
| Longest gap between worker heartbeats: 1m 00s, 2h 49m in | met |
| Human actions during the run: 0 | met |
| Cases that ended as expected: 22 of 22 | met |
| Planned fault: worker killed during a repair, and the case resumed 0m 05s later | met |
| Planned fault: Omega unavailable for 10m 00s; cases it hit and retried: 2 | met |
| Bugs reproduced and fixes confirmed against Stripe's sandbox: 19 of 19 | met |

Heartbeats: 391. Automatic retries: 7. Worker restarts: 1, of which unplanned: 0. Fixes the verifier rejected and the agents had to redo: 0. Both faults were planned by this test, not natural failures. Payments were real Stripe test-mode payments, not live ones.

| Case | Added | Took | Attempts | Rejected fixes | Expected | Actual |
| --- | --- | --- | --- | --- | --- | --- |
| 01-wrong-event-name | 0m 00s | 0m 54s | 1 | 0 | solved | solved |
| 02-missing-approval | 0m 00s | 0m 54s | 1 | 0 | blocked: approval | blocked: approval |
| 03-dollars-for-cents | 0m 00s | 1m 50s | 1 | 0 | solved | solved |
| 04-double-fulfillment | 0m 00s | 2m 51s | 1 | 0 | solved | solved |
| 05-fulfills-declined | 20m 01s | 1m 13s | 1 | 0 | solved | solved |
| 06-crash-on-payment | 47m 00s | 1m 02s | 1 | 0 | solved | solved |
| 07-healthy-app | 1h 10m | 0m 09s | 1 | 0 | blocked: not_reproduced | blocked: not_reproduced |
| 08-accepts-wrong-amount | 1h 35m | 1m 05s | 1 | 0 | solved | solved |
| 09-wrong-metadata-key | 1h 58m | 1m 03s | 1 | 0 | solved | solved |
| 10-crash-on-redelivery | 2h 20m | 1m 04s | 1 | 0 | solved | solved |
| 11-double-fulfillment | 2h 30m | 1m 21s | 2 | 0 | solved | solved |
| 12-accepts-wrong-currency | 2h 30m | 2m 17s | 1 | 0 | solved | solved |
| 13-dollars-for-cents | 3h 05m | 1m 03s | 1 | 0 | solved | solved |
| 14-accepts-wrong-amount | 3h 35m | 1m 03s | 1 | 0 | solved | solved |
| 15-fulfills-declined | 4h 01m | 16m 13s | 5 | 0 | solved | solved |
| 16-crash-on-payment | 4h 03m | 8m 13s | 4 | 0 | solved | solved |
| 17-wrong-event-name | 5h 30m | 0m 58s | 1 | 0 | solved | solved |
| 18-healthy-app | 5h 30m | 1m 05s | 1 | 0 | blocked: not_reproduced | blocked: not_reproduced |
| 19-double-fulfillment | 5h 30m | 2m 12s | 1 | 0 | solved | solved |
| 20-accepts-wrong-currency | 5h 30m | 3m 09s | 1 | 0 | solved | solved |
| 21-crash-on-redelivery | 5h 55m | 1m 04s | 1 | 0 | solved | solved |
| 22-wrong-metadata-key | 6h 10m | 0m 59s | 1 | 0 | solved | solved |

# Case details

Generated: 2026-12-23T11:37:36.094+00:00

19 solved · 0 failed · 3 blocked · 0 running · 0 queued

## 01-wrong-event-name — solved

- Scenario: wrong-event-name
- Enqueued: 2026-12-23T05:07:35.544+00:00
- Last update: 2026-12-23T05:08:29.695+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/01-wrong-event-name/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/01-wrong-event-name/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/01-wrong-event-name/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/01-wrong-event-name/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/01-wrong-event-name/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/01-wrong-event-name/restart.jsonl`

## 02-missing-approval — blocked

- Scenario: wrong-event-name
- Enqueued: 2026-12-23T05:07:35.545+00:00
- Last update: 2026-12-23T05:08:29.697+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: not run
- Candidate: not run
- `evidence/unattended/20261223T050735Z-full-stripe/02-missing-approval/restart.jsonl`
- Patch: none
- Human action: obtain customer approval for this project, then record it with `python3 -m repair queue --evidence evidence/unattended/20261223T050735Z-full-stripe approve 02-missing-approval`.

## 03-dollars-for-cents — solved

- Scenario: dollars-for-cents
- Enqueued: 2026-12-23T05:07:35.546+00:00
- Last update: 2026-12-23T05:09:25.561+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/03-dollars-for-cents/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/03-dollars-for-cents/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/03-dollars-for-cents/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/03-dollars-for-cents/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/03-dollars-for-cents/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/03-dollars-for-cents/restart.jsonl`

## 04-double-fulfillment — solved

- Scenario: double-fulfillment
- Enqueued: 2026-12-23T05:07:35.547+00:00
- Last update: 2026-12-23T05:10:26.697+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/04-double-fulfillment/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/04-double-fulfillment/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/04-double-fulfillment/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/04-double-fulfillment/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/04-double-fulfillment/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/04-double-fulfillment/restart.jsonl`

## 05-fulfills-declined — solved

- Scenario: fulfills-declined
- Enqueued: 2026-12-23T05:27:36.202+00:00
- Last update: 2026-12-23T05:28:49.550+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 5/7 (stripe-sandbox); failed: app.decline, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/05-fulfills-declined/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/05-fulfills-declined/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/05-fulfills-declined/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/05-fulfills-declined/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/05-fulfills-declined/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/05-fulfills-declined/restart.jsonl`

## 06-crash-on-payment — solved

- Scenario: crash-on-payment
- Enqueued: 2026-12-23T05:54:35.537+00:00
- Last update: 2026-12-23T05:55:37.704+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 4/7 (stripe-sandbox); failed: app.success, app.duplicate, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/06-crash-on-payment/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/06-crash-on-payment/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/06-crash-on-payment/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/06-crash-on-payment/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/06-crash-on-payment/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/06-crash-on-payment/restart.jsonl`

## 07-healthy-app — blocked

- Scenario: healthy-app
- Enqueued: 2026-12-23T06:17:36.221+00:00
- Last update: 2026-12-23T06:17:45.093+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 7/7 (stripe-sandbox)
- Candidate: not run
- `evidence/unattended/20261223T050735Z-full-stripe/07-healthy-app/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/07-healthy-app/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/07-healthy-app/restart.jsonl`
- Patch: none
- Finding: The app passed every check as supplied, so there is no failure to repair.
- Human action: ask the customer for an example of the failure.

## 08-accepts-wrong-amount — solved

- Scenario: accepts-wrong-amount
- Enqueued: 2026-12-23T06:42:35.597+00:00
- Last update: 2026-12-23T06:43:40.224+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/08-accepts-wrong-amount/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/08-accepts-wrong-amount/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/08-accepts-wrong-amount/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/08-accepts-wrong-amount/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/08-accepts-wrong-amount/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/08-accepts-wrong-amount/restart.jsonl`

## 09-wrong-metadata-key — solved

- Scenario: wrong-metadata-key
- Enqueued: 2026-12-23T07:05:35.796+00:00
- Last update: 2026-12-23T07:06:38.724+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/09-wrong-metadata-key/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/09-wrong-metadata-key/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/09-wrong-metadata-key/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/09-wrong-metadata-key/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/09-wrong-metadata-key/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/09-wrong-metadata-key/restart.jsonl`

## 10-crash-on-redelivery — solved

- Scenario: crash-on-redelivery
- Enqueued: 2026-12-23T07:27:35.768+00:00
- Last update: 2026-12-23T07:28:39.421+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/10-crash-on-redelivery/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/10-crash-on-redelivery/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/10-crash-on-redelivery/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/10-crash-on-redelivery/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/10-crash-on-redelivery/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/10-crash-on-redelivery/restart.jsonl`

## 11-double-fulfillment — solved

- Scenario: double-fulfillment
- Enqueued: 2026-12-23T07:37:36.222+00:00
- Last update: 2026-12-23T07:38:56.941+00:00; attempts claimed: 2; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/11-double-fulfillment/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/11-double-fulfillment/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/11-double-fulfillment/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/11-double-fulfillment/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/11-double-fulfillment/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/11-double-fulfillment/restart.jsonl`

## 12-accepts-wrong-currency — solved

- Scenario: accepts-wrong-currency
- Enqueued: 2026-12-23T07:37:36.225+00:00
- Last update: 2026-12-23T07:39:53.631+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/12-accepts-wrong-currency/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/12-accepts-wrong-currency/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/12-accepts-wrong-currency/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/12-accepts-wrong-currency/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/12-accepts-wrong-currency/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/12-accepts-wrong-currency/restart.jsonl`

## 13-dollars-for-cents — solved

- Scenario: dollars-for-cents
- Enqueued: 2026-12-23T08:12:35.955+00:00
- Last update: 2026-12-23T08:13:39.145+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/13-dollars-for-cents/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/13-dollars-for-cents/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/13-dollars-for-cents/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/13-dollars-for-cents/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/13-dollars-for-cents/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/13-dollars-for-cents/restart.jsonl`

## 14-accepts-wrong-amount — solved

- Scenario: accepts-wrong-amount
- Enqueued: 2026-12-23T08:42:36.122+00:00
- Last update: 2026-12-23T08:43:39.155+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/14-accepts-wrong-amount/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/14-accepts-wrong-amount/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/14-accepts-wrong-amount/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/14-accepts-wrong-amount/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/14-accepts-wrong-amount/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/14-accepts-wrong-amount/restart.jsonl`

## 15-fulfills-declined — solved

- Scenario: fulfills-declined
- Enqueued: 2026-12-23T09:08:35.751+00:00
- Last update: 2026-12-23T09:24:48.360+00:00; attempts claimed: 5; automatic retries: 4
- Baseline: 5/7 (stripe-sandbox); failed: app.decline, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/15-fulfills-declined/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/15-fulfills-declined/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/15-fulfills-declined/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/15-fulfills-declined/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/15-fulfills-declined/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/15-fulfills-declined/restart.jsonl`

## 16-crash-on-payment — solved

- Scenario: crash-on-payment
- Enqueued: 2026-12-23T09:10:35.939+00:00
- Last update: 2026-12-23T09:18:49.339+00:00; attempts claimed: 4; automatic retries: 3
- Baseline: 4/7 (stripe-sandbox); failed: app.success, app.duplicate, app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/16-crash-on-payment/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/16-crash-on-payment/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/16-crash-on-payment/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/16-crash-on-payment/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/16-crash-on-payment/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/16-crash-on-payment/restart.jsonl`

## 17-wrong-event-name — solved

- Scenario: wrong-event-name
- Enqueued: 2026-12-23T10:37:36.228+00:00
- Last update: 2026-12-23T10:38:34.055+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/17-wrong-event-name/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/17-wrong-event-name/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/17-wrong-event-name/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/17-wrong-event-name/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/17-wrong-event-name/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/17-wrong-event-name/restart.jsonl`

## 18-healthy-app — blocked

- Scenario: healthy-app
- Enqueued: 2026-12-23T10:37:36.233+00:00
- Last update: 2026-12-23T10:38:41.631+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 7/7 (stripe-sandbox)
- Candidate: not run
- `evidence/unattended/20261223T050735Z-full-stripe/18-healthy-app/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/18-healthy-app/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/18-healthy-app/restart.jsonl`
- Patch: none
- Finding: The app passed every check as supplied, so there is no failure to repair.
- Human action: ask the customer for an example of the failure.

## 19-double-fulfillment — solved

- Scenario: double-fulfillment
- Enqueued: 2026-12-23T10:37:36.234+00:00
- Last update: 2026-12-23T10:39:48.378+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/19-double-fulfillment/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/19-double-fulfillment/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/19-double-fulfillment/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/19-double-fulfillment/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/19-double-fulfillment/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/19-double-fulfillment/restart.jsonl`

## 20-accepts-wrong-currency — solved

- Scenario: accepts-wrong-currency
- Enqueued: 2026-12-23T10:37:36.235+00:00
- Last update: 2026-12-23T10:40:44.994+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.rejects_invalid_events
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/20-accepts-wrong-currency/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/20-accepts-wrong-currency/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/20-accepts-wrong-currency/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/20-accepts-wrong-currency/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/20-accepts-wrong-currency/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/20-accepts-wrong-currency/restart.jsonl`

## 21-crash-on-redelivery — solved

- Scenario: crash-on-redelivery
- Enqueued: 2026-12-23T11:02:36.262+00:00
- Last update: 2026-12-23T11:03:39.927+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.duplicate
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/21-crash-on-redelivery/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/21-crash-on-redelivery/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/21-crash-on-redelivery/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/21-crash-on-redelivery/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/21-crash-on-redelivery/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/21-crash-on-redelivery/restart.jsonl`

## 22-wrong-metadata-key — solved

- Scenario: wrong-metadata-key
- Enqueued: 2026-12-23T11:17:35.906+00:00
- Last update: 2026-12-23T11:18:34.432+00:00; attempts claimed: 1; automatic retries: 0
- Baseline: 6/7 (stripe-sandbox); failed: app.success
- Candidate: 7/7 (offline-test-double)
- Candidate against Stripe: 7/7 (stripe-sandbox)
- `evidence/unattended/20261223T050735Z-full-stripe/22-wrong-metadata-key/patch.diff`
- `evidence/unattended/20261223T050735Z-full-stripe/22-wrong-metadata-key/baseline.json`
- `evidence/unattended/20261223T050735Z-full-stripe/22-wrong-metadata-key/patched.json`
- `evidence/unattended/20261223T050735Z-full-stripe/22-wrong-metadata-key/sandbox.json`
- `evidence/unattended/20261223T050735Z-full-stripe/22-wrong-metadata-key/checkpoint.json`
- `evidence/unattended/20261223T050735Z-full-stripe/22-wrong-metadata-key/restart.jsonl`
