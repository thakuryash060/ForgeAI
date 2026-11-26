# ForgeAI Structured Requirements Document

## 1. Original Requester Brief
> I need a developer support assistant for the NimbusPay REST API that explains bearer token rotation, idempotency key retention windows, per-minute rate limits, webhook HMAC signature verification, and looks up HTTP error codes and SLA credits from our error code CSV.

## 2. Scope, Audience & Tone
- **Scope:** NimbusPay REST API
- **Target Audience:** developers
- **Tone & Persona:** technical

## 3. Must-Answer Topics (Grounded in Corpus)
- Bearer Token Rotation
- Idempotency Key Retention Windows
- Per-Minute Rate Limits
- Webhook HMAC Signature Verification
- HTTP Error Codes and SLA Credits from Error Code CSV

## 4. Must-Refuse Topics (Out-of-Scope & Ungroundable Gaps)
- Claims that are unsupported or not covered by the documents
- Claims that are out of scope of the documents
- webhook HMAC signature verification

## 5. Groundability Guard Flagged Gaps
- **FLAGGED GAP:** Claims that are unsupported or not covered by the documents
- **FLAGGED GAP:** webhook HMAC signature verification

## 6. Tool Necessity Audit
- **`csv_lookup`** [ATTACHED]: Corpus contains CSV table(s) (api_error_codes_and_sla.csv) requiring exact row/column lookup.
- **`calculator`** [ATTACHED]: Brief/domain involves quantitative cost, quantity, discount, or order arithmetic.
- **`http_api`** [ATTACHED]: Brief explicitly requests live weather/meteorological data via Open-Meteo HTTP API.
- **`current_date`** [REJECTED]: Static policy/catalogue answers do not require live system clock queries.

## 7. Intake Interview Q&A (Max 5 Questions)
- **context: Could you please provide more details on the error codes and their corresponding HTTP status, retryable, default backoff sec, and SLA credit pct in the error code CSV?**
  - *Answer:* The error codes in the CSV are categorized by HTTP status, and each entry includes the retryable status, default backoff sec, and SLA credit pct. This information is essential for developers to understand the expected behavior and response times for different error scenarios.
- **context: Could you explain the concept of per-minute rate limits and how they are enforced in the NimbusPay REST API?**
  - *Answer:* The per-minute rate limits in the API are enforced by setting up a webhook with a HMAC signature verification. The rate limits are managed to ensure fair usage and prevent abuse.
- **context: Could you provide an example of how to use the idempotency key retention windows in the NimbusPay REST API?**
  - *Answer:* The idempotency key retention windows are used to ensure that the same request is not processed multiple times. For example, if a request is retried due to a temporary error, the idempotency key is retained for a certain period, and the request is processed only once.
- **context: Could you explain the process of looking up HTTP error codes and SLA credits from the error code CSV?**
  - *Answer:* To look up an HTTP error code, developers can search for the error code in the error code CSV. The SLA credit pct is associated with the error code, indicating the expected service level agreement (SLA) credit for that error. This information is crucial for understanding the expected response times and service quality.
- **context: Could you provide an example of how to verify the HMAC signature in a webhook request for the NimbusPay REST API?**
  - *Answer:* To verify the HMAC signature in a webhook request, developers need to include the secret key in the request headers and ensure that the signature matches the expected signature generated from the request body and the secret key. This is a crucial step in ensuring the integrity and authenticity of the request.
