# ER Diagram (PostgreSQL schema), version 3

Source: Mermaid. Put this file in `/docs/design/`. The schema has 24 tables. It is drawn as one overview (tables and relationships only) and four parts with all columns, so every image stays readable in the PDF. A table with no columns in a part is only there to show the link to another part. It matches the domain class diagram (version 3): every stored class has a table with the same name in snake_case. Enumerations are `varchar` columns with the allowed values in the comment.

Design rules reflected here:

- No balance column anywhere: the balance is the sum of `ledger_entries` (`available_delta` and `held_delta`), FR-5.
- `payments.idempotency_key` is `UNIQUE`: one payment per key even when two identical requests arrive together, FR-10.
- `payments.biller_reference` has an index (unique per biller): it is the key that matches a TopUpNet callback, a re-query and a settlement line to the payment, FR-14 and FR-26.
- All amounts are `decimal` (exact), never floating point.
- Limits, velocity rule, timeouts, retry delays and commission percentage are rows in `app_settings`; fees are rows in `fee_rules` and `promotions`, so an admin can change them without redeploying, FR-24.
- `ledger_entries` has three optional links (`payment_id`, `top_up_id`, `refund_request_id`); at most one is filled. The wallet balance query never needs them.
- Registration and verification upgrade write no ledger entry (no money moves); they are recorded in `audit_log`.
- `DailyTotalsReport` (FR-28) is not a table: it is computed from `payments` and `ledger_entries`.

## Overview: all tables and relationships

```mermaid
erDiagram
  ACCOUNTS ||--o| WALLETS : owns
  ACCOUNTS ||--o{ VERIFICATION_REQUESTS : submits
  ACCOUNTS ||--o{ ACCOUNT_BLOCKS : has
  ACCOUNTS |o--o{ TOP_UPS : "agent who took the cash"
  ACCOUNTS ||--o{ NOTIFICATIONS : receives
  WALLETS ||--o{ LEDGER_ENTRIES : "balance is sum of"
  WALLETS ||--o{ HOLDS : has
  WALLETS ||--o{ TOP_UPS : receives
  TOP_UPS |o--o{ LEDGER_ENTRIES : "recorded as"
  PAYMENTS ||--o| HOLDS : reserves
  PAYMENTS |o--o{ LEDGER_ENTRIES : causes
  REFUND_REQUESTS |o--o{ LEDGER_ENTRIES : causes
  ACCOUNTS ||--o{ PAYMENTS : customer
  ACCOUNTS |o--o{ PAYMENTS : agent
  BILLERS ||--o{ BILLER_SERVICES : offers
  BILLERS ||--o{ PROMOTIONS : "fee promotion for"
  BILLER_SERVICES ||--o{ INPUT_FIELDS : requires
  BILLER_SERVICES ||--o{ FEE_RULES : "priced by"
  BILLER_SERVICES ||--o{ PAYMENTS : "paid to"
  PAYMENTS ||--o{ PAYMENT_STATUS_HISTORY : tracks
  PAYMENTS ||--o{ REFUND_REQUESTS : "refund of completed payment"
  PAYMENTS |o--o{ CALLBACK_LOGS : receives
  PAYMENTS |o--o{ NOTIFICATIONS : triggers
  NOTIFICATION_TEMPLATES ||--o{ NOTIFICATIONS : "text for"
  PAYMENTS |o--o{ AUDIT_LOG : "is about"
  PAYMENTS |o--o{ DIFFERENCES : "may appear in"
  SETTLEMENT_FILES ||--o{ SETTLEMENT_LINES : contains
  SETTLEMENT_FILES ||--o| RECONCILIATION_REPORTS : "compared in"
  RECONCILIATION_REPORTS ||--o{ DIFFERENCES : lists
```

## Part 1: Accounts and Wallet

```mermaid
erDiagram
  ACCOUNTS ||--o| WALLETS : owns
  ACCOUNTS ||--o{ VERIFICATION_REQUESTS : submits
  ACCOUNTS ||--o{ ACCOUNT_BLOCKS : has
  ACCOUNTS |o--o{ TOP_UPS : "agent who took the cash"
  ACCOUNTS ||--o{ NOTIFICATIONS : receives
  WALLETS ||--o{ LEDGER_ENTRIES : "balance is sum of"
  WALLETS ||--o{ HOLDS : has
  WALLETS ||--o{ TOP_UPS : receives
  TOP_UPS |o--o{ LEDGER_ENTRIES : "recorded as"
  PAYMENTS ||--o| HOLDS : reserves
  PAYMENTS |o--o{ LEDGER_ENTRIES : causes
  REFUND_REQUESTS |o--o{ LEDGER_ENTRIES : causes
  ACCOUNTS ||--o{ PAYMENTS : customer
  ACCOUNTS |o--o{ PAYMENTS : agent

  ACCOUNTS {
    uuid id PK
    varchar name
    varchar phone UK
    varchar email
    varchar type "CUSTOMER, AGENT, ADMIN, SUPPORT, SYSTEM"
    varchar verification_level "BASIC, VERIFIED"
    varchar status "ACTIVE, BLOCKED"
    varchar terminal_code UK "nullable, only for AGENT"
    timestamp created_at
  }

  VERIFICATION_REQUESTS {
    uuid id PK
    uuid account_id FK
    varchar document_ref
    varchar status "PENDING, APPROVED, REJECTED"
    timestamp submitted_at
  }

  ACCOUNT_BLOCKS {
    uuid id PK
    uuid account_id FK
    varchar source "VELOCITY_RULE, SUPPORT"
    varchar reason
    varchar blocked_by
    timestamp blocked_at
    timestamp until "nullable, set for the timed velocity block"
    varchar unblocked_by "nullable"
    timestamp unblocked_at "nullable"
    boolean active
  }

  WALLETS {
    uuid id PK
    uuid account_id FK, UK
    varchar currency "EGP"
  }

  LEDGER_ENTRIES {
    uuid id PK
    uuid wallet_id FK
    uuid payment_id FK "nullable"
    uuid top_up_id FK "nullable"
    uuid refund_request_id FK "nullable"
    varchar type "TOPUP, HOLD, RELEASE, CHARGE, FEE_INCOME, COMMISSION, REFUND"
    decimal available_delta
    decimal held_delta
    varchar reason
    timestamp created_at
  }

  HOLDS {
    uuid id PK
    uuid wallet_id FK
    uuid payment_id FK, UK
    decimal amount
    varchar status "ACTIVE, CAPTURED, RELEASED"
    timestamp created_at
    timestamp closed_at "nullable"
  }

  TOP_UPS {
    uuid id PK
    uuid wallet_id FK
    uuid agent_id FK "nullable, set for agent cash"
    decimal amount
    varchar source "SIMULATED_CARD, AGENT_CASH"
    timestamp created_at
  }
```

## Part 2: Biller Catalog and Fees

```mermaid
erDiagram
  BILLERS ||--o{ BILLER_SERVICES : offers
  BILLERS ||--o{ PROMOTIONS : "fee promotion for"
  BILLER_SERVICES ||--o{ INPUT_FIELDS : requires
  BILLER_SERVICES ||--o{ FEE_RULES : "priced by"
  BILLER_SERVICES ||--o{ PAYMENTS : "paid to"

  BILLERS {
    uuid id PK
    varchar code UK "ELECTROCO, AQUACO, TOPUPNET, NETCO"
    varchar name
    varchar category "ELECTRICITY, WATER, MOBILE_TOPUP, INTERNET"
    varchar protocol "REST_JSON, SOAP_XML, ASYNC_CALLBACK, BATCH_CSV"
    boolean active
  }

  BILLER_SERVICES {
    uuid id PK
    uuid biller_id FK
    varchar name
    decimal min_amount
    decimal max_amount
    boolean active
  }

  INPUT_FIELDS {
    uuid id PK
    uuid biller_service_id FK
    varchar name "meterNumber, accountNumber, topUpReference"
    varchar label
    varchar validation_pattern
    boolean required
  }

  FEE_RULES {
    uuid id PK
    uuid biller_service_id FK
    varchar strategy "FIXED, PERCENTAGE, TIERED"
    jsonb params "amount, percent and minimum, or tiers"
  }

  PROMOTIONS {
    uuid id PK
    uuid biller_id FK
    decimal fee_amount "0 during the promotion"
    date start_date
    date end_date
    boolean active
  }

  APP_SETTINGS {
    varchar setting_key PK "limits, velocity rule, timeouts, retry delays, commission percent"
    varchar setting_value
    varchar updated_by
    timestamp updated_at
  }
```

## Part 3: Payment

```mermaid
erDiagram
  PAYMENTS ||--o| HOLDS : reserves
  PAYMENTS |o--o{ LEDGER_ENTRIES : causes
  REFUND_REQUESTS |o--o{ LEDGER_ENTRIES : causes
  ACCOUNTS ||--o{ PAYMENTS : customer
  ACCOUNTS |o--o{ PAYMENTS : agent
  BILLER_SERVICES ||--o{ PAYMENTS : "paid to"
  PAYMENTS ||--o{ PAYMENT_STATUS_HISTORY : tracks
  PAYMENTS ||--o{ REFUND_REQUESTS : "refund of completed payment"
  PAYMENTS |o--o{ CALLBACK_LOGS : receives
  PAYMENTS |o--o{ NOTIFICATIONS : triggers
  PAYMENTS |o--o{ AUDIT_LOG : "is about"
  PAYMENTS |o--o{ DIFFERENCES : "may appear in"

  PAYMENTS {
    uuid id PK
    varchar reference UK
    varchar idempotency_key UK
    uuid account_id FK "customer who owns the wallet"
    uuid agent_id FK "nullable, set when an agent paid"
    uuid biller_service_id FK
    jsonb inputs "meter number, account number, top-up reference"
    decimal bill_amount
    decimal fee_amount
    decimal total_amount
    varchar status "Initiated, FundsHeld, SentToBiller, Unknown, Completed, Failed, Rejected, Refunded"
    varchar biller_reference "indexed, matches callbacks and settlement lines"
    varchar failure_reason "nullable"
    int retry_count
    timestamp next_retry_at "nullable"
    timestamp created_at
    timestamp updated_at
  }

  PAYMENT_STATUS_HISTORY {
    uuid id PK
    uuid payment_id FK
    varchar from_status
    varchar to_status
    varchar reason
    timestamp at
  }

  REFUND_REQUESTS {
    uuid id PK
    uuid payment_id FK
    varchar reason
    varchar status "REQUESTED, APPROVED, REJECTED, PROCESSED"
    varchar requested_by
    varchar approved_by "nullable"
    timestamp requested_at
    timestamp decided_at "nullable"
  }

  CALLBACK_LOGS {
    uuid id PK
    uuid payment_id FK "nullable, empty if the reference is unknown"
    varchar biller_reference
    varchar result "SUCCESS, FAILED"
    boolean duplicate "true when ignored as a repeat"
    timestamp received_at
  }
```

## Part 4: Notifications, Audit and Reconciliation

```mermaid
erDiagram
  ACCOUNTS ||--o{ NOTIFICATIONS : receives
  PAYMENTS |o--o{ NOTIFICATIONS : triggers
  NOTIFICATION_TEMPLATES ||--o{ NOTIFICATIONS : "text for"
  PAYMENTS |o--o{ AUDIT_LOG : "is about"
  PAYMENTS |o--o{ DIFFERENCES : "may appear in"
  SETTLEMENT_FILES ||--o{ SETTLEMENT_LINES : contains
  SETTLEMENT_FILES ||--o| RECONCILIATION_REPORTS : "compared in"
  RECONCILIATION_REPORTS ||--o{ DIFFERENCES : lists

  NOTIFICATION_TEMPLATES {
    varchar code PK
    varchar channel "SMS, PUSH, EMAIL"
    varchar subject
    varchar body
  }

  NOTIFICATIONS {
    uuid id PK
    uuid account_id FK
    uuid payment_id FK "nullable"
    varchar template_code FK
    varchar channel "SMS, PUSH, EMAIL"
    varchar recipient
    int attempts
    varchar status "PENDING, SENT, UNDELIVERED"
    timestamp updated_at
  }

  AUDIT_LOG {
    uuid id PK
    varchar actor "who"
    varchar actor_role
    varchar action "what"
    varchar reason "why"
    varchar entity_type
    varchar entity_id
    uuid payment_id FK "nullable"
    decimal amount "nullable, for money movements"
    timestamp at "when"
  }

  SETTLEMENT_FILES {
    uuid id PK
    varchar biller_code
    date file_date
    timestamp received_at
  }

  SETTLEMENT_LINES {
    uuid id PK
    uuid settlement_file_id FK
    varchar biller_reference
    decimal amount
    varchar status
  }

  RECONCILIATION_REPORTS {
    uuid id PK
    uuid settlement_file_id FK, UK
    date report_date
    int total_payments
    decimal fees_earned
    decimal commissions_paid
    int failed_payments
    timestamp created_at
  }

  DIFFERENCES {
    uuid id PK
    uuid report_id FK
    uuid payment_id FK "nullable"
    varchar type "MISSING_IN_PAYLINK, MISSING_IN_SETTLEMENT, STATUS_MISMATCH, AMOUNT_MISMATCH"
    varchar note
  }
```

`APP_SETTINGS` has no arrows because every module reads it by key. `AUDIT_LOG` points to any entity through `entity_type` and `entity_id`, and to a payment through the optional `payment_id`.
