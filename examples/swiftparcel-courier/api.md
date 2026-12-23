# Swiftparcel courier API v2

`POST /v2/parcels` books a parcel. Send `X-Api-Key` and a JSON body with `recipient`, `postcode` and `weight_grams`. The answer is HTTP 201 with `{"tracking_code": "SP123", "status": "booked"}`.

Every booking is charged. Our servers sometimes return HTTP 502 or close the connection after a parcel was already booked, so it is safe to repeat a request only with the same `Idempotency-Key` header as the first time. A repeated key returns the original booking and is not charged again. A new key always creates a new parcel. Use a different key for each parcel, at most 64 characters.

Invalid requests get HTTP 422 with `{"error": "..."}`. Do not repeat them.
