# ADR-005: Isolating the ElectroCo API v2 Change

- **Status:** Proposed — implementation and mock-contract verification required
- **Date:** 2026-12-18
- **Decision owners:** Biller Integration owner and team reviewers
- **Backend:** Python FastAPI
- **Related ADRs:** ADR-001, ADR-002
- **Related requirement:** PayLink Student Brief, section 2.4

## 1. Context

The project brief states that ElectroCo will introduce API v2 with changed field names, amounts represented in piasters instead of pounds, and signed requests. The required outcome is that this change is absorbed by changing only the ElectroCo integration, not the rest of PayLink.

PayLink uses Python/FastAPI and a PostgreSQL-backed Layered Monolith. The rest of the application should use a provider-neutral internal biller contract. ElectroCo-specific field names, units, signing, and response parsing should not leak into Payment Processing, Accounts and Wallet, or Fees and Commissions.

## 2. Decision drivers

- Contain API-version-specific behavior inside the ElectroCo integration adapter/client.
- Preserve a stable internal request/response model for biller operations.
- Convert EGP to piasters at the integration boundary.
- Sign requests exactly as specified by the mock API v2 contract.
- Avoid modifying unrelated business layers for the provider change.
- Make the migration testable through ElectroCo-specific contract tests.

## 3. Considered options

### Option A: Put API v2 handling in Payment Processing

Payment Processing knows ElectroCo's new field names, piaster units, and signing requirements.

**Advantages**
- May appear quick for a single provider change.
- Provider formatting is visible at the point where payment is orchestrated.

**Disadvantages / trade-offs**
- Couples core payment logic to one biller's API version.
- Provider-specific fields and units can spread through other modules.
- Future biller changes require unrelated business code to be modified and retested.
- Makes the required integration-only change difficult to demonstrate.

### Option B: Isolate API v2 behavior in the ElectroCo integration — selected

The application uses a stable internal biller contract. The ElectroCo adapter maps requests to API v2 fields, converts EGP to piasters, signs requests, and maps provider responses/errors back into internal results.

**Advantages**
- Contains provider-specific changes in the integration layer.
- Keeps payment business rules independent of ElectroCo's field names and units.
- Allows adapter-only tests for mapping, conversion, signing, and response parsing.
- Supports the brief's modifiability requirement.

**Disadvantages / trade-offs**
- The adapter has more responsibilities and requires focused tests.
- Conversion and signing must follow the exact provider contract.
- Secrets must be injected securely through environment/configuration, not committed to the repository.

## 4. Decision

Use **Option B**. Keep the internal biller contract provider-neutral and implement ElectroCo API v2 compatibility in the ElectroCo integration adapter and its provider-specific configuration/supporting tests.

The adapter must:

1. Map internal request data to the exact API v2 field names in the mock contract.
2. Convert EGP amounts to piasters at the integration boundary using exact decimal/integer arithmetic and the conversion rules specified by the contract.
3. Sign each request using the exact algorithm, canonicalization rules, headers, and secret source specified by the mock API contract.
4. Parse API v2 responses and map provider-specific statuses/error codes to the internal biller result model.
5. Keep all API v2 details out of Payment Processing and other business modules.

No signing algorithm, secret value, header name, or canonicalization rule is invented in this ADR. Those details must come from the actual ElectroCo mock API v2 specification.

## 5. Rationale

The integration adapter is the boundary between PayLink's internal model and ElectroCo's external protocol. Placing field mapping, amount conversion, signing, and response translation there confines the change and allows the team to demonstrate isolation through tests and Git history.

## 6. Consequences

### Positive consequences

- Payment Processing does not need to know whether ElectroCo uses pounds or piasters externally.
- Provider-specific authentication and field names remain encapsulated.
- API v2 behavior can be tested independently.
- Other biller adapters and core modules should remain unchanged.

### Negative consequences / trade-offs

- The ElectroCo adapter becomes more complex.
- Incorrect unit conversion or signing can cause rejected or incorrect requests.
- The team must obtain and follow the exact mock API contract.
- Secrets need secure local and CI configuration.

## 7. Impact on PayLink

Expected code changes should be limited to the ElectroCo integration client/adapter, its provider-specific configuration, and relevant tests. Shared contracts should change only if the provider-neutral contract is demonstrably insufficient; any exception must be justified because the brief expects the change to be integration-only.

The final report must list the exact changed files and show through Git diff that unrelated modules were not modified for this change request.

## 8. Validation criteria

1. ElectroCo v2 request fields match the mock API contract.
2. EGP-to-piaster conversion is correct at boundary values and uses exact arithmetic.
3. Request signing passes the mock API's validation.
4. Responses and error codes map correctly to the internal result model.
5. ElectroCo v2 integration contract tests pass.
6. Git diff shows that changes are limited to the ElectroCo integration, its configuration, and relevant tests, with any exception explicitly justified.

## 9. Items to complete

- Obtain the exact ElectroCo API v2 mock contract.
- Record the required signing algorithm and canonical request format.
- Record amount conversion and rounding rules.
- Record how signing secrets are provided in local and CI environments.
- Replace this expected scope with the exact changed-file list after implementation.
