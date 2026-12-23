"""Google sign-in for the calendar sync. Tokens are kept in token.json."""

import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TOKENS = Path("token.json")


def load():
    return json.loads(TOKENS.read_text())


def refresh(tokens):
    """Exchange the refresh token for a new access token."""
    form = urlencode({"client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
                      "refresh_token": tokens["refresh_token"], "grant_type": "refresh_token"})
    request = Request(os.environ["GOOGLE_TOKEN_URL"], data=form.encode())
    with urlopen(request, timeout=5) as response:
        granted = json.load(response)
    TOKENS.write_text(json.dumps(granted))
    return tokens
