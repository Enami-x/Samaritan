# Samaritan morning report

Generated: 2026-12-23T03:36:47.863+00:00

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
