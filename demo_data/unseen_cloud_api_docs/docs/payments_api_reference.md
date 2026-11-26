# NimbusPay REST API v3 Developer Reference

## Section 1. Authentication, Bearer Tokens and Idempotency
All API requests must be made over TLS 1.3 to `https://api.nimbuspay.io/v3` using an `Authorization: Bearer np_live_...` header. Live secret keys rotate every 90 calendar days, with a 48-hour dual-key overlap grace period during rotation.

POST requests to `/v3/charges` and `/v3/refunds` must include an `Idempotency-Key` UUIDv4 header. NimbusPay caches idempotency responses for 24 hours; re-sending an identical key with a different payload returns HTTP 409.

## Section 2. Rate Limits and Webhook Retry Backoff
Standard merchant API keys are rate-limited to 120 requests per minute with a burst allowance of 25 concurrent requests. Enterprise tier keys allow 600 requests per minute.

Failed webhook deliveries are retried up to 5 times over 24 hours using exponential backoff starting at 60 seconds. Every webhook payload is signed with HMAC-SHA256 in the `X-Nimbus-Signature-256` header and must be acknowledged with HTTP 200 within 5000 milliseconds or the delivery is marked timed out.
