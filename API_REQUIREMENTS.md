# Evently dashboard API requirements

## Existing routes

The Live dashboard follows the route signatures in `main.py` and the response models in `schemas.py`.

| Method and path | Request | Successful response |
| --- | --- | --- |
| `GET /events` | No parameters | Array of events, newest first |
| `GET /events/{event_id}` | Integer path parameter | One event object, or `404` for a missing ID |
| `POST /events` | JSON body with `event_type` (string) and `data` (JSON object) | Created event. The API saves the event and queues a pending delivery per registered endpoint in the same transaction. The worker processes the queue separately. |
| `POST /endpoints` | URL-encoded `name` and `url` query parameters | Created endpoint |
| `GET /deliveries` | No parameters | Array of delivery summaries with `id`, `event_id`, `endpoint_id`, `status`, `created_at`, and `updated_at`, newest first |
| `GET /deliveries/{delivery_id}` | Integer path parameter | Delivery summary with an `attempts` array, or `404` for a missing ID |

An event contains `id`, `event_type`, `data`, and `created_at`. An endpoint contains `id`, `name`, `url`, and `created_at`. IDs are integers and timestamps are ISO 8601 strings with an offset. The frontend reads FastAPI's string `detail` and its field-level validation errors.

Deliveries use `pending`, `retry`, `success`, and `failed`. The dashboard polls visible Live views while deliveries are `pending` or `retry`. Each attempt contains `attempt_number`, nullable `response_status`, and nullable `error_message`. Retry limits and scheduling timestamps are stored in the database and would require response schema changes to appear in the dashboard.

### Delivery worker in this checkout

- `get_pending_delivery` uses Python `or` on SQLAlchemy expressions, so the query selects only `retry` rows and newly queued deliveries can stay `pending`. [Repository](repository.py)
- `process_delivery` reads an attempt counter from the delivery record, calls the mapped retry timestamp as a function, and constructs an `HTTPStatusError` without its required request. These paths can fail before an attempt is saved. [Delivery service](services/delivery_service.py)

## API additions for the dashboard

These contracts extend the current API. The dashboard surfaces unavailable Live states for the missing features.

| Method and path | Dashboard need |
| --- | --- |
| `GET /overview?from=<timestamp>&to=<timestamp>&interval=<duration>` | Return aggregate event and delivery counts, success rate, registered endpoint count, delivery activity buckets, and endpoint health for the requested period. |
| `GET /endpoints` | List endpoints with search, sorting, and pagination. Include per-endpoint delivery totals and statuses where available. |
| `GET /endpoints/{endpoint_id}` | Return endpoint metadata; support a stable link from delivery details. |
| `GET /deliveries` | List deliveries with filters for event ID, endpoint ID, status, event type, last HTTP status, and creation time range. Provide stable descending creation order and cursor pagination. |
| `GET /deliveries/{delivery_id}` | Add destination metadata and expand attempt details. |

- **Overview.** Compute global aggregates from the complete dataset. Use `success / (success + failed)` for the terminal delivery success rate and return `null` when no deliveries have finished. Return bucket start timestamps and separate success and failed counts, including zero-volume buckets. Define endpoint health over the selected period using delivery status counts.
- **Events.** Add server-side search by event ID and type, date range, sort order, and cursor pagination when list volume grows. Supply per-event counts by delivery status in summaries and expose related deliveries through `GET /deliveries?event_id=…`.
- **Deliveries.** Add event type, endpoint name, attempt total, and nullable last HTTP status to list items. Add the associated event payload, destination URL, and retry scheduling metadata to details. Expand attempts with `id`, `created_at`, and nullable `response_body`. Define response body size limits and signal truncation if applied.
- **Pagination and errors.** Return `{items, next_cursor}` for paginated lists with a nullable `next_cursor`. Use timezone-aware ISO 8601 timestamps and the existing delivery status values. Return `404` for unknown IDs and consistent validation error details.

## Future write operations

- Endpoint update and deactivation, event subscriptions, and endpoint-scoped test events need dedicated contracts. Public endpoint responses should expose signing configuration status without including signing secrets.
- `POST /deliveries/{delivery_id}/retry` should define which states are eligible, how duplicate requests are handled, and how retries append attempts. Define retry policy and signing-secret rotation separately.
- The backend owns destination validation and outbound request policy, including SSRF protection. The frontend validates URL syntax for form feedback.

## Browser access

The Vite development server can proxy requests to the API. For deployment, serve the API through the frontend's origin or configure the API's CORS policy to allow the dashboard origin, `GET`, `POST`, and the `Content-Type` request header. The frontend's public base URL must not contain credentials.
