# Samaritan

Samaritan rescues stalled API integrations. The independent verifier runs the same six deterministic checks against a known baseline, a reference implementation, or a generated candidate. The one-case repair workflow uses Omega to investigate and trigger proof and Tirion to edit a separate customer-app copy. SonarQube and the product UI are not wired up.

## Reproduce the case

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

Requires the installed `@future-agi/omega` CLI 1.9.0, Node.js 22.18+, and `tirion` on `PATH`, an existing Omega OpenAI OAuth login with access to `gpt-5.6-terra`, and a working Tirion build model. Both agents use the installed Omega runtime and its OpenAI OAuth resolver without changing the login or global MCP settings. The investigator receives its input as JSON over stdin, not as command-line arguments. Only the proof agent can invoke the independent verifier. No Stripe key is used. If the outer shell confines Tirion's state directory, the headless launch needs access to its own workspace state; a blocked launch is not counted as a repair.

```sh
python3 -m repair --case payment-webhook-demo
```

To exercise interruption, use a new case ID. Start with the wait flag, then press Ctrl-C or send `SIGTERM` to the PID in the `waiting_for_stop` line. This line appears only after the candidate, diff, and patch checkpoint have been saved. Resume with the same case ID, without the wait flag:

```sh
python3 -m repair --case payment-webhook-restart --wait-after-patch
python3 -m repair --case payment-webhook-restart
```

Reports and UTC checkpoint logs are under `evidence/<case>/`: `baseline.json`, `baseline-failure.json`, `repair-brief.md`, `patch.diff`, `patched.json`, `checkpoint.json`, and `restart.jsonl`. The repair worker receives only the broken app, relevant API documentation, and the investigator's brief in a fresh directory outside the checkout. The verifier agent has a single tool with no arguments; it invokes the verifier on the saved candidate rather than supplying a verdict. Compare the candidate manually with:

```sh
python3 -m verifier --provider offline --candidate-dir evidence/payment-webhook-demo/candidate
```

The flow accepts only the intended baseline failure and all six passing candidate checks. Exit codes: `0` verified, `1` candidate failed checks, `2` blocked. This milestone executes synthetic source only; the worker-tool restriction is not a general security boundary for arbitrary customer code.

## What the verifier checks

| Check | Evidence |
| --- | --- |
| Before delivery | Both orders exist, remain pending, and have no fulfillment. |
| Successful payment | Delivering `payment_intent.succeeded` marks the matching order paid and creates one fulfillment. |
| Duplicate delivery | Delivering the same event again changes neither the order nor fulfillment count. |
| Declined payment | The declined order stays pending; the success order is unchanged. |
| Provider success | The sandbox shows a successful USD 12.50 PaymentIntent and exactly one matching captured charge. |
| Provider decline | The sandbox shows a card decline and no captured funds. |

The broken version subscribes to `payment_intent.success`; the known-fixed version changes it to `payment_intent.succeeded`. Both are handwritten fixtures, not taken from a customer repository. The verifier reads the app's SQLite state itself rather than asking the app to report success. The test key stays in the verifier process; the local fixture subprocess receives an empty environment and only the fields needed to handle the event.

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
repair/                  Omega/Tirion workflow, local proof tool, and checkpoints
tests/
  test_repair.py         Baseline, checkpoint, and verdict contract tests
  test_proof.py          Baseline, fix, and false-success checks
  test_provider.py       Stripe transport and credential guard tests
```

Stripe references: [test cards and sandboxes](https://docs.stripe.com/testing), [PaymentIntents](https://docs.stripe.com/payments/payment-intents), [Events](https://docs.stripe.com/api/events/list), and [Charges](https://docs.stripe.com/api/charges/list).

Licensed under [Apache-2.0](LICENSE).
