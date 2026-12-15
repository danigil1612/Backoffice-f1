# Communication protocol

Custom JSON protocol over TCP. The client opens one connection, sends a request
and waits for its response before sending the next one. The server attends many
connections at the same time.

The messages described here travel encrypted, after the session establishment
explained in [Secure communication](security.md).

## Framing

TCP is a byte stream without message boundaries, so every message is **one JSON
object in one line, UTF-8, ended with `\n`**. JSON escapes the line breaks inside
texts, so the delimiter can never appear in the content. A message can have at
most 524,288 bytes (512 KiB), encrypted and including the final `\n`.

## Request

| Field | Type | Description |
|---|---|---|
| `operation` | text | `<entity>.<action>` |
| `payload` | object | Operation parameters (optional, `{}` by default) |
| `request_id` | integer | Copied to the response (optional) |

```json
{"operation": "driver.get", "payload": {"id": 1}, "request_id": 7}
```

## Response

| Field | Type | Description |
|---|---|---|
| `status` | text | `ok` or `error` |
| `data` | any | Result, or `null` |
| `error` | object | `code` and `message`, or `null` |
| `request_id` | integer | The one in the request, or `null` if the request was invalid or had none |

```json
{"status": "ok", "data": {"id": 1, "name": "Max Verstappen", "nationality": "Netherlands", "number": 1}, "error": null, "request_id": 7}
```

```json
{"status": "error", "data": null, "error": {"code": "NOT_FOUND", "message": "Driver with id 1 does not exist"}, "request_id": 7}
```

## Operations

Available for `driver`, `car`, `track`, `race`, `tyre` and `race_result`:

| Operation | Payload | Result |
|---|---|---|
| `<entity>.create` | `{"data": {...}}` | The created entity |
| `<entity>.get` | `{"id": 1}` | The entity |
| `<entity>.list` | `{"filters": {...}, "page": 1, "page_size": 50}`, all optional | List of entities |
| `<entity>.update` | `{"id": 1, "data": {...}}`, only the fields to change | The updated entity |
| `<entity>.delete` | `{"id": 1}` | `null` |

Deleting a track also deletes its races, and deleting a race or a driver also
deletes its results (and the car of the driver). A tyre in use cannot be deleted.

Text filters match part of the value; other filters must be equal. The maximum
`page_size` is 50.

Only for race results:

| Operation | Payload | Result |
|---|---|---|
| `race_result.podium` | `{"race_id": 1}` | The first three results |
| `race_result.add_tyre_usage` | `{"data": {...}}` | The created tyre usage |
| `race_result.list_tyre_usages` | `{"id": 1}` | Tyre usages of one result |

Session establishment, only as the first message and without encryption:

| Operation | Payload | Result |
|---|---|---|
| `session.open` | `{"certificate": "<PEM>", "challenge": "<random hex>"}` | `{"certificate": "<PEM>", "encrypted_key": "<base64>", "signature": "<base64>"}` |

## Entity fields

`*` marks a required field. Integers go from 1 to 2147483647 and dates use
the ISO 8601 format, for example `2026-05-24`. The server generates `id`.

| Entity | Fields |
|---|---|
| `driver` | `name`*, `nationality`*, `number`* (unique) |
| `car` | `chassis_code`* (unique), `engine_supplier`*, `horsepower`*, `weight_kg`*, `driver_id`* (unique) |
| `track` | `name`*, `country`*, `length_km`* |
| `race` | `grand_prix_name`*, `date`*, `season`*, `track_id`* |
| `tyre` | `compound_name`* (unique), `description` |
| `race_result` | `final_position`*, `points`* (can be 0), `total_time`, `driver_id`*, `race_id`* |
| tyre usage | `result_id`*, `stint`*, `tyre_id`*, `laps`*, `usage_number`* |

## Error handling

| Code | Cause |
|---|---|
| `BAD_REQUEST` | Invalid JSON, wrong message structure or message too long |
| `UNKNOWN_OPERATION` | The operation does not exist |
| `VALIDATION_ERROR` | Missing, unknown or invalid fields |
| `NOT_FOUND` | There is no entity with that id |
| `CONFLICT` | Duplicated value, related entity missing or in use, or entity deleted by another client at the same time |
| `SECURITY_ERROR` | Authentication failed; the server disconnects |
| `INTERNAL_ERROR` | Unexpected failure; the details are only in the server log |

The connection is closed without an answer if an encrypted message was altered,
repeated or not encrypted, and also after a failed session establishment.

In any other case it stays open after an error, except when a message is too long:
the server tries to answer `BAD_REQUEST` and disconnects, because it cannot know where
the next message starts. A client that is idle for 10 minutes is disconnected too.
