"""Book a parcel with the courier for each order given on standard input, and print the tracking codes."""

import json
import os
import sys
import time
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def book(order):
    body = json.dumps({"recipient": order["name"], "postcode": order["postcode"], "weight_grams": order["weight"]})
    for attempt in range(3):
        request = Request(os.environ["COURIER_URL"] + "/v2/parcels", data=body.encode(), headers={
            "Content-Type": "application/json",
            "X-Api-Key": os.environ["COURIER_KEY"],
            "Idempotency-Key": str(uuid.uuid4()),
        })
        try:
            with urlopen(request, timeout=5) as response:
                return json.load(response)["tracking_code"]
        except HTTPError as error:
            if error.code < 500:
                raise
        except (URLError, ConnectionError):
            pass
        time.sleep(0.1)
    raise SystemExit(f"Could not book order {order['id']}")


if __name__ == "__main__":
    print(json.dumps({order["id"]: book(order) for order in json.load(sys.stdin)}))
