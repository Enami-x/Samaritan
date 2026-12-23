# Project folders

A project folder describes an app and the HTTP API it uses, so Samaritan can repair it without any code written for that API:

```
my-project/
  app/            the customer's app
  api.md          notes from the API's documentation
  samaritan.json  how to run the app, and checks that say how it should behave
```

The examples here cover three APIs, two languages and three kinds of bug: `github-issues` (Python, missing pages), `slack-alerts` (JavaScript, errors sent with HTTP 200) and `google-calendar` (Python, token refresh).

## samaritan.json

| Field | Meaning |
| --- | --- |
| `api` | Name of the API. |
| `complaint` | What the customer reported, in their words. |
| `reference`, `app` | The notes file and the app folder. |
| `files` | The files in the app folder that a repair may change. |
| `run` | The command that runs the app once, as a list of words. It starts in a fresh copy of the app folder. |
| `env` | The app's environment variables, with made-up credentials. The app gets no others except `PATH` and `HOME`. `{api}` is replaced with the address of the local stand-in for the API. |
| `checks` | The checks, each with its own copy of the app and its own stand-in. |

A check has:

| Field | Meaning |
| --- | --- |
| `check` | A unique name that describes the behavior. |
| `api` | The replies of the stand-in: a list of `{"method", "path", "reply"}`, optionally limited by `query`, `headers` and `body`. The first entry that matches a call answers it. `reply` has `status` (default 200), `headers` and `body`, or `"drop": true` to cut the connection. A list of replies is used in order, and the last one repeats. A call that matches no entry gets a 404. |
| `steps` | Runs of the app, one after another in the same folder: `args` (added to the command), `input` (standard input), `exit` (the expected exit code, default 0, or `"error"` for any other) and `output` (the expected standard output; JSON is compared as data, a string as text). |
| `calls` | API calls to count: `method`, `path`, `times`, and optionally `query`, `headers` and `body`. `"same": ["headers.Idempotency-Key"]` requires one value in all matching calls, and `"distinct"` a different value in each. |
| `files` | Files the app should have written, with their expected content. |
| `private` | `true` hides the details of a failure from the agents. |

`query`, `headers` and `body` match when the call contains at least the listed values. JSON and form bodies are both matched as objects. Query and form values are strings. A check needs at least one `exit`, `output`, `calls` or `files`.

For each failure, write two checks with different data and make one private. A fix that only fits the example it was shown then fails.

Require only what the API or the customer requires. If the app is free to choose a value, such as an idempotency key or an ID, check that it is the `same` or `distinct`, not that it has a value you picked.

## Limits

- The app must run as a command that ends by itself and must take the API's address from its environment.
- The stand-in only knows what the checks say. A pass means the app behaves as the checks describe, not that the real API agrees.
- The app's code runs on this computer without a sandbox. Use only code you trust.
