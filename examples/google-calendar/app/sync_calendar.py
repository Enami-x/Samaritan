"""Print the titles of a calendar's events as JSON."""

import json
import os
import sys
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import google_auth


def get_events(calendar, tokens):
    url = f"{os.environ['GOOGLE_CALENDAR_URL']}/calendars/{quote(calendar, safe='')}/events"
    request = Request(url, headers={"Authorization": f"Bearer {tokens['access_token']}"})
    with urlopen(request, timeout=5) as response:
        return json.load(response)["items"]


def main(calendar):
    tokens = google_auth.load()
    try:
        events = get_events(calendar, tokens)
    except HTTPError as error:
        if error.code != 401:
            raise
        events = get_events(calendar, google_auth.refresh(tokens))
    print(json.dumps([event.get("summary", "(No title)") for event in events]))


if __name__ == "__main__":
    main(sys.argv[1])
