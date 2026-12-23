# Run log

[`2026-12-23-unattended-6h30m.log`](2026-12-23-unattended-6h30m.log) is the full log of the unattended run on 23 December 2026. It ran for **6h 30m** with no human actions. The verdict was **PASSED**: all 22 cases ended as expected, and the 19 planted bugs were fixed and confirmed against Stripe's sandbox.

| UTC | India time | What happened |
| --- | --- | --- |
| 05:07:35 | 10:37:35 | Run started |
| 07:38:09 | 13:08:09 | Planned fault: the worker was killed during a repair. A new one started 5 seconds later and finished the case |
| 09:07:35 | 14:37:35 | Planned fault: Omega unavailable for 10 minutes. The two cases it hit were retried and solved |
| 11:37:36 | 17:07:36 | Run finished |

Each line is one event, with its UTC time in `at`. The worker writes a `heartbeat` every minute, so any gap in the run would show.

New cases arrived on a schedule through the run, as they would overnight. Samaritan spent about 20 minutes of the 6h 30m working on cases, and the rest waiting for the next case or retry.

The log joins three records of the same run in time order: `supervisor.log`, `worker.log` and the heartbeats in the queue database. All three are in [`evidence/unattended/20261223T050735Z-full-stripe/`](../evidence/unattended/20261223T050735Z-full-stripe/), with the [verdict](../evidence/unattended/20261223T050735Z-full-stripe/report.md) and the files for every case. The same result is shown as [a web page](https://enami-x.github.io/Samaritan/).

An earlier attempt stopped after 4h 15m, when the app whose terminal it ran in updated itself. [`evidence/README.md`](../evidence/README.md) lists every recorded run, including that one.
