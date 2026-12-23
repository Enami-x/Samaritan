# Slack Web API: chat.postMessage

`POST /chat.postMessage` with a JSON body of `channel` and `text` posts a message. Send the bot token as `Authorization: Bearer <token>`.

Slack answers most requests with HTTP 200, including ones that failed. The JSON body says what happened: `{"ok": true, "ts": "..."}` when the message was posted, or `{"ok": false, "error": "channel_not_found"}` when it was not. Other errors include `not_in_channel`, `invalid_auth` and `is_archived`.

When an app sends too many messages, Slack answers with HTTP 429 and a `Retry-After` header in seconds. The message was not posted.

References: [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage) and [evaluating responses](https://docs.slack.dev/apis/web-api/#responses).
