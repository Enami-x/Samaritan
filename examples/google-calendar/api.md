# Google Calendar API and OAuth 2.0 token refresh

`GET /calendars/{calendarId}/events` with `Authorization: Bearer <access token>` returns `{"items": [...]}`. An event's title is in `summary`, which is left out when the event has no title.

Access tokens last about an hour. After that the API answers with HTTP 401. Get a new one from the token endpoint with a form-encoded `POST` of `client_id`, `client_secret`, `refresh_token` and `grant_type=refresh_token`.

The response contains the new `access_token`, with `expires_in`, `scope` and `token_type`. It normally does not contain a `refresh_token`: the existing one stays valid and must be kept for the next refresh.

References: [events: list](https://developers.google.com/workspace/calendar/api/v3/reference/events/list) and [refreshing an access token](https://developers.google.com/identity/protocols/oauth2/web-server#offline).
