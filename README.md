# Samaritan

Samaritan rescues stalled API integrations. Give it an app, notes about the API it uses and the customer's complaint. It reproduces the failure, has Omega investigate it and Tirion fix a separate copy of the app, and lets an independent verifier decide whether the fix works. Cases can wait in a queue that runs unattended, survives crashes and outages, and reports what happened.

**[See the report of the 6.5-hour unattended run](https://enami-x.github.io/Samaritan/).** Samaritan fixed all 19 planted Stripe bugs with no human help, through a killed worker and an Omega outage. Select a case to see what was wrong, what changed and how the fix was checked.

It works with HTTP APIs in two ways:

- **Any HTTP API**, described in a [project folder](examples/README.md) rather than in code. Repairs are judged against a local stand-in for the API.
- **Stripe payments**, built in, with ten sample cases. Repairs can also be judged with real payments in Stripe's test mode.

[SonarQube Cloud](https://sonarcloud.io/project/overview?id=Enami-x_Samaritan) checks Samaritan's own code on every pull request. It is not part of the repair loop, and there is no product UI yet.

## Repair an app that uses any API

This needs the tools listed under [Run and resume an automated repair](#run-and-resume-an-automated-repair). Put the app in `my-project/app/` and notes from the API's documentation in `my-project/api.md`. Then let Omega draft the checks that define correct behavior:

```sh
python3 -m repair draft my-project --complaint "Some alerts never show up."
```

A draft is only accepted if it reproduces the complaint: the app must fail some checks and pass others. Read `my-project/samaritan.json` before you go on, because a wrong check leads to a wrong fix. You can also write the file by hand; [examples/README.md](examples/README.md) describes the format. Then repair the app, or add it to the queue:

```sh
python3 -m repair --case my-case --project my-project
python3 -m repair queue enqueue my-case-2 --project my-project
```

The fix is saved as `evidence/my-case/patch.diff`. Samaritan never changes your copy of the app.

Four examples are included, in Python and JavaScript: missing pages (GitHub), errors sent with HTTP 200 (Slack), token refresh (Google Calendar), and double bookings after a retry (Swiftparcel, an invented API whose checks were drafted by Omega and then reviewed). To see what is wrong with one of them, without agents:

```sh
python3 -m verifier --project examples/slack-alerts
```

What keeps the verdict independent:

- The checks are fixed before a fix exists. The project is copied into the case, and a changed copy blocks it.
- Tirion gets the app, the API notes and Omega's brief, never the checks. Omega sees only the checks that failed, and no details of those marked `private`, so a fix that merely fits the visible example is rejected.
- The app runs in a fresh folder for every check and gets no environment variables from this computer except `PATH`.

Limits: the app has to run as a command that ends by itself, and to take the API's address from its environment. A pass means that the app behaves as its checks describe, not that the real API agrees. The app's code is not sandboxed, so use only code you trust.

## Reproduce the Stripe case

Requires Python 3.9+; there are no third-party dependencies. From the repository root, run the verifier with an authorized Stripe sandbox key injected as `STRIPE_SECRET_KEY` from your local secret store. Prefer a sandbox restricted key with write access to PaymentIntents and read access to Events and Charges. Do not put the key in a file in this repository or paste it into chat. Live and publishable keys are refused.

```sh
python3 -m verifier --provider stripe --fixture both
```

Each invocation creates four fresh synthetic PaymentIntents in the configured sandbox: a success and a decline for each version. The adapter pins Stripe API version `2026-09-30.endive` and uses [`allowed_payment_method_types`](https://docs.stripe.com/changelog/endive/2026-09-30/removes-the-payment-method-types-parameter-from-payment-intents-and-setup-intents) to restrict the tests to cards. It fetches the matching Stripe events through the Events API, feeds only the fields the fixture needs into the local handler, and queries Stripe again for the PaymentIntents and their charges. Sandbox objects remain in Stripe for inspection; the temporary SQLite databases are removed locally.

The JSON report shows each fixture's check results, order state, event IDs, PaymentIntent IDs, charge IDs, and observed amounts. The comparison exits `0` only when the broken fixture fails exactly `app.success` and the fixed fixture passes every check. It exits `1` on a different behavior and `2` if the proof is blocked. With `--fixture broken` or `--fixture fixed`, exit `0` means that individual fixture passed all checks.

For offline development, run:

```sh
python3 -m verifier --provider offline --fixture both
python3 -m unittest discover -s tests -v
```

Offline reports say `offline-test-double`. Stripe mode never falls back to the test double. A sandbox pass is not proof of live payment behavior.

## Run and resume an automated repair

Requires the installed `@future-agi/omega` CLI 1.9.0, Node.js 22.18+, and `tirion` on `PATH`, an existing Omega OpenAI OAuth login with access to `gpt-5.6-terra`, and a working Tirion build model. Both agents use the installed Omega runtime and its OpenAI OAuth resolver without changing the login or global MCP settings. The investigator receives its input as JSON over stdin, not as command-line arguments. Only the proof agent can invoke the independent verifier. No Stripe key is used unless you choose `--provider stripe`. If the outer shell confines Tirion's state directory, the headless launch needs access to its own workspace state; a blocked launch is not counted as a repair.

```sh
python3 -m repair --case payment-webhook-demo
```

To exercise interruption, use a new case ID. Start with the wait flag, then press Ctrl-C or send `SIGTERM` to the PID in the `waiting_for_stop` line. This line appears only after the candidate, diff, and patch checkpoint have been saved. Resume with the same case ID, without the wait flag:

```sh
python3 -m repair --case payment-webhook-restart --wait-after-patch
python3 -m repair --case payment-webhook-restart
```

Git ignores `evidence/`, except for the recorded runs listed in [`evidence/README.md`](evidence/README.md). Reports and UTC checkpoint logs are under `evidence/<case>/`: `baseline.json`, `baseline-failure.json`, `repair-brief.md`, `patch.diff`, `patched.json`, `checkpoint.json`, and `restart.jsonl`. The repair worker receives only the broken app, relevant API documentation, and the investigator's brief in a fresh directory outside the checkout. The verifier agent has a single tool with no arguments; it invokes the verifier on the saved candidate rather than supplying a verdict. Compare the candidate manually with:

```sh
python3 -m verifier --provider offline --candidate-dir evidence/payment-webhook-demo/candidate
```

`--scenario NAME` plants a different bug in a new case; the default is `wrong-event-name`. `repair/scenarios.py` lists ten: nine bugs, including two that crash the app, and `healthy-app`, which has none and must be reported as not reproduced without calling an agent. The case's unmodified app is saved in `evidence/<case>/source/`. The investigator gets the complaint, both app files and the observed failures, never the scenario name or its expected checks.

`--provider stripe` judges the case with real Stripe test-mode payments. The bug must first be reproduced against Stripe's sandbox, and after the offline proof a fifth stage repeats all seven checks on the candidate there, saved as `sandbox.json`. Set `STRIPE_SECRET_KEY` as described above. The orchestrator gives the key only to the verifier processes it starts itself; Omega and Tirion never receive it. Each repaired case creates four sandbox PaymentIntents. A Stripe outage is retried without repeating the repair.

The flow accepts only the baseline failures the scenario plants and all seven passing candidate checks. If the verifier rejects a fix, its files move to `evidence/<case>/attempt-1/` and the agents start again from the original app, now with the rejected diff and the checks it failed. A case gets three fixes in all, and the report lists every rejected one. Exit codes: `0` verified, `1` all three candidates failed checks, `2` blocked. The worker-tool restriction is not a general security boundary for arbitrary customer code.

## Overnight queue

The queue runs the sample Stripe repairs, chosen with `enqueue CASE_ID --scenario NAME`, and project folders, added with `enqueue CASE_ID --project FOLDER`. Each intake has its own case ID, SQLite queue record, and evidence directory. The approval prerequisite lets you exercise a case that must wait for a human without handing the worker any secrets or blocking other cases. An approved submission without `--requires-approval` is eligible immediately; use the flag if customer approval has not been obtained.

From the repository root, use fresh IDs for each run. A short smoke test processes the blocked case first, then runs the real Omega/Tirion repair with the offline verifier:

```sh
python3 -m repair queue enqueue smoke-missing-approval --requires-approval
python3 -m repair queue enqueue smoke-webhook
python3 -m repair queue work --drain
python3 -m repair queue report
```

Start the overnight worker in a terminal with the same OAuth and Tirion access as the single-case runner. Unlike `--drain`, the default worker waits for new cases when the queue is empty. The job and event history is stored in `evidence/.queue/cases.sqlite3`.

```sh
python3 -m repair queue enqueue overnight-missing-approval --requires-approval
python3 -m repair queue enqueue overnight-webhook
nohup python3 -m repair queue work > evidence/overnight-worker.log 2>&1 &
```

You can enqueue more cases from another terminal while it runs. Keep the host awake. `nohup` does not protect the worker from an app that kills everything it started in its built-in terminal, as the Claude desktop app does when it updates itself; use a standalone terminal app. `SIGTERM` or Ctrl-C tells the worker to stop after its current case, which can take several minutes if an agent is slow; use `SIGKILL` only if you cannot wait. After an abrupt stop, start the same worker command again: it recovers any unfinished claim and resumes at that case's last completed checkpoint. An interrupted, uncheckpointed stage may run again. Only one queue worker per queue directory can run at a time; `queue --evidence DIR` selects a directory other than `evidence/`. Existing single-case commands still work for cases not owned by the queue.

If an agent or tool fails to deliver, for example because Omega is missing, exits with an error or times out, or because the connection drops, the worker retries that case by itself after about 1, 2, 4, 8 and 15 minutes while other cases go ahead. After that it is blocked for a human. `--drain` does not wait for retries and blocks the case at once. Missing approval, an app that passes every check, changed evidence, and a case whose three fixes all failed their checks are never retried automatically. The worker also records a `heartbeat` event every minute.

Whenever the worker stops, it writes the current report to `evidence/morning-report.md` (overwriting the previous one) and logs `report_written`, or `report_failed` if the file could not be written. That covers `--drain` finishing, `SIGTERM` or Ctrl-C after the current case, and an unexpected crash, in which case the report shows the unfinished case as `running`. It does not cover `SIGKILL`, power loss, or a host that sleeps, so check the worker log if the file is missing or stale. You can also generate the report at any time, or inspect the persisted UTC event history:

```sh
python3 -m repair queue report > evidence/morning-report.md
python3 -m repair queue events
```

For a blocked approval case, obtain the customer's approval before recording it with `python3 -m repair queue approve overnight-missing-approval`. The same case becomes eligible again. If a case was blocked by a repair/tool error, resolve the reported error and run `python3 -m repair queue retry CASE_ID` to keep its completed checkpoints. A case whose last candidate fails is reported as failed, not solved. The report includes all queued cases in this checkout, including smoke tests, and references any saved baseline, patch, candidate verification, and case log.

## Six-hour unattended test

This runs the queue for 6.5 hours with nobody helping and judges the result. It adds 22 cases at uneven intervals: 19 repairs, two healthy apps and one case without approval. It also causes two faults on purpose: it kills the worker while Tirion is working, and it makes Omega unavailable for 10 minutes. A supervisor process adds the cases, causes the faults, restarts the worker if it dies, and stops everything at the end. Expect about 60 agent runs on your accounts.

Rehearse first. This uses the same faults and every scenario in 20 minutes:

```sh
python3 -m repair unattended --rehearsal
```

`--mixed` is the same length and has the same faults, but also repairs the four example projects.

Then plug the Mac in, keep the lid open, and start the long run. It refuses to start on battery power or without `omega`, `node` and `tirion` on `PATH`, and it blocks idle sleep while it runs:

```sh
python3 -m repair unattended
python3 -m repair unattended --status
```

The command returns once the run is up, or says why it did not start. The run then belongs to no terminal, so closing the terminal, or an app that updates itself and kills its terminals, does not end it. `--stop` ends it early, after the current case. Its own output goes to `supervisor.log` in the run's evidence directory.

Add `--provider stripe` to either command to judge every repair with real Stripe test-mode payments. This is closer to real use, and it makes the run depend on Stripe being reachable. Before starting, it runs the verifier's known fixtures against your sandbox and refuses to start if the key, its permissions or the API version do not work. Read the key without leaving it in your shell history:

```sh
read -rs STRIPE_SECRET_KEY && export STRIPE_SECRET_KEY
```

Each run has its own queue and evidence in `evidence/unattended/<time>-<plan>-<provider>/`, and `evidence/unattended/latest` points to the newest. `report.md` there is refreshed every minute, so most of it survives even a power loss. `report.html` shows the same result as a page: one box per case that opens to say what was wrong, what was changed and whether it is fixed, and a timeline of the run. It is a single file that opens in any browser without a connection. To make it for an earlier run, use `python3 -m repair unattended --page evidence/unattended/<run>`. The [published report](https://enami-x.github.io/Samaritan/) is this page for the recorded 6.5-hour run, kept on the `gh-pages` branch. `--status` also checks that the run's process still exists: if it died, the status is `STOPPED` and only the time up to its last recorded event counts. The run passes only if all of these hold:

- It ran for at least 6 hours.
- The worker's own heartbeats never have a gap longer than 5 minutes, which also exposes a host that slept.
- Nobody ran `approve` or `retry` during the run.
- Every case ended as planned: the bugs solved, within three fixes each, the healthy apps not reproduced, the unapproved case still blocked.
- The killed worker's case resumed, and at least one case hit by the outage retried by itself.
- With `--provider stripe`, every bug was reproduced and every fix confirmed against Stripe's sandbox.

Do not edit the checkout during a run; a change to `verifier/` or `fixtures/` blocks cases already started. The supervisor itself is not restarted if it dies or the host reboots.

### The morning email

When a run ends, it also writes `digest.eml`: an email that starts with the cases that need a person, then everything that went wrong, and only then what was fixed. The full report is attached. To make it for an earlier run, use `python3 -m repair unattended --digest evidence/unattended/<run>`, and add `--send` to send it.

Nothing is sent unless you give an address. Set these in the terminal that starts the run. Samaritan signs in to the mail server before the run starts, so a wrong password shows up at once and not six hours later:

```sh
export SAMARITAN_EMAIL_TO=you@example.com SAMARITAN_SMTP_USER=sender@example.com
read -rs SAMARITAN_SMTP_PASSWORD && export SAMARITAN_SMTP_PASSWORD
```

The server is Gmail's unless `SAMARITAN_SMTP_HOST` names another one that speaks TLS on port 465. Gmail needs an app password, not your normal one. The agents and the apps they repair never see these settings, and the saved email contains no addresses.

## What the Stripe verifier checks

| Check | Evidence |
| --- | --- |
| Every delivery | The app handles the event without crashing. |
| Before delivery | Both orders exist, remain pending, and have no fulfillment. |
| Successful payment | Delivering `payment_intent.succeeded` marks the matching order paid and creates one fulfillment. |
| Duplicate delivery | Delivering the same event again changes neither the order nor fulfillment count. |
| Declined payment | The declined order stays pending; the success order is unchanged. |
| Invalid events | Seven synthetic `payment_intent.succeeded` events, each acceptable except for one wrong field, leave a fresh pending order pending with no fulfillment: short or excess amount, wrong currency, another PaymentIntent, an unknown order, a live-mode event, and a payment that has not succeeded. |
| Provider success | The sandbox shows a successful USD 12.50 PaymentIntent and exactly one matching captured charge. |
| Provider decline | The sandbox shows a card decline and no captured funds. |

The broken version subscribes to `payment_intent.success`; the known-fixed version changes it to `payment_intent.succeeded`. Both are handwritten fixtures, not taken from a customer repository. The verifier reads the app's SQLite state itself rather than asking the app to report success. The test key stays in the verifier process; the local fixture subprocess receives an empty environment and only the fields needed to handle the event. The invalid-event cases are built locally, use no Stripe objects, and each runs against its own temporary database, so the check also fails a candidate that weakens the order, amount, currency, PaymentIntent, live-mode or payment-status guards in `order_app.py`. It cannot detect weakened behavior the cases do not exercise.

This verifies the handler after event acquisition, not Stripe's HTTP webhook delivery or signature validation. Running the known local fixtures in subprocesses is not a sandbox for untrusted customer code. When agent orchestration is added, keep `verifier/` and provider credentials outside the builder's writable workspace.

## Layout

```text
fixtures/
  order_app.py           Shared SQLite order and fulfillment app
  broken/webhook.py      Incorrect event binding
  fixed/webhook.py       Correct event binding
verifier/
  __main__.py            CLI, JSON report, and exit codes
  proof.py               Fixture driver and independent database readback
  checks.py              Criteria shared by both versions
  provider.py            Stripe sandbox adapter
  offline.py             In-memory test double
  project.py             Project folders: stand-in API, app runs, and checks for any HTTP API
examples/                Project folders for four APIs, and the format of samaritan.json
repair/
  workflow.py            The checkpointed stages of one case
  workers.py             Omega and Tirion calls
  scenarios.py           The planted Stripe bugs, and project folders as cases
  draft.py               Drafts the checks for a new project
  queue.py               Persistent queue, retries, and heartbeat
  unattended.py          Timed unattended test: schedule, faults, and supervision
  report.py              Morning report and unattended-run verdict
  page.py, page.html     The same verdict as a web page
  digest.py              The same verdict as an email, trouble first
tests/
  test_repair.py         Baseline, checkpoint, and verdict contract tests
  test_proof.py          Baseline, fix, false-success, and weakened-guard checks
  test_page.py           The report page for passed, failed and running runs
  test_digest.py         The email's order, honesty, delivery and secrecy
  test_project.py        Examples, stand-in API, private checks, drafting, and project repairs
  test_provider.py       Stripe transport and credential guard tests
  test_queue.py          Order, approval, recovery, retry, and reporting tests
  test_sandbox.py        Stripe stage, key isolation, and redoing rejected fixes
  test_scenarios.py      Every planted bug fails exactly its intended checks
  test_unattended.py     Compressed end-to-end run, surviving a closed terminal, and verdict tests
```

Stripe references: [test cards and sandboxes](https://docs.stripe.com/testing), [PaymentIntents](https://docs.stripe.com/payments/payment-intents), [Events](https://docs.stripe.com/api/events/list), and [Charges](https://docs.stripe.com/api/charges/list).

Licensed under [Apache-2.0](LICENSE).
