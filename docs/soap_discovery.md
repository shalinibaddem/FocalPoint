# SOAP Core Discovery

## Endpoint and Contract

- Sandbox root: `http://d1zpa9eaxy19y4.cloudfront.net`
- SOAP endpoint: `http://d1zpa9eaxy19y4.cloudfront.net/core`
- Protocol: SOAP 1.1, POST to `/core`
- Namespace: `http://starrhealth.example/core/v1`
- Required header: `SOAPAction: http://starrhealth.example/core/v1/<Operation>`
- No WSDL was exposed at common WSDL locations.

## Verified Operations

- `Login(Username, Password) -> SessionToken, ExpiresInSeconds`
- `GetPolicy(SessionToken, PolicyNumber) -> Policy fields`
- `SubmitClaimDecision(SessionToken, ClaimId, Decision, PayableAmount, Remarks, RequestId) -> ReferenceNumber, Status`
- `GetClaimStatus(SessionToken, ClaimId) -> Status, ReferenceNumber, PayableAmount`

## Live Verification

Observed during discovery:

- Login response returned within approximately 6 seconds.
- `GetPolicy` for `STH2400074` returned `Plan=SMART`, member details and sum insured within approximately 5 seconds.
- Service may take 2–6 seconds per response.

## Session Behavior

The sandbox documents these limits:

- Sessions expire after 5 minutes.
- Sessions expire after 25 calls.
- A `SESSION_EXPIRED` fault requires a new login.

The adapter re-authenticates once and retries the original operation after `SESSION_EXPIRED`.

## Retry and Idempotency Design

- Use bounded exponential backoff for transient transport failures and `SYSTEM_BUSY`.
- Reconcile status after an ambiguous timeout before retrying a submission.
- Persist a stable `RequestId` for every submission.
- `RequestId` is idempotent: repeated submission with the same ID returns the first result.
- Retry submission only after reconciliation/renewal decisions prevent duplicate business actions.

## Faults

- `SESSION_EXPIRED`
- `POLICY_NOT_FOUND`
- `INVALID_REQUEST`
- `SYSTEM_BUSY`

## Security

Set credentials through `SOAP_USERNAME` and `SOAP_PASSWORD`. Never store sandbox or production credentials in source code or `.env` files.
