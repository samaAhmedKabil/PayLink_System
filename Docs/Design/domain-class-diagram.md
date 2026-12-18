# Domain Class Diagram (PayLink), version 3

Source: Mermaid. Put this file in `/docs/design/`. It replaces `domain-class-diagram.md` and `domain-class-diagrams-split.md` (version 2): one file, one model.

Built from the clean user stories (`payment_system_user_stories_clean_LV`) and the project brief. The model is cut into seven diagrams (four for the data, three for the design patterns) so that every image stays readable in the PDF. A class with no attributes is only there to show a link to another part.

Rules reflected here:

- All amounts are `BigDecimal` (exact decimal, never floating point).
- A balance is never stored. It is computed from `LedgerEntry` rows (FR-5).
- Fees, limits, promotions and timeouts are configuration rows, not code (FR-16, FR-24).
- One account class: `Account` (customer, agent, admin, support employee and the PayLink system account are all accounts with a type).
- Payment states use exactly the names of the state diagram: Initiated, FundsHeld, SentToBiller, Unknown, Completed, Failed, Rejected, Refunded.

## Part 1: Accounts and Wallet

```mermaid
classDiagram
direction LR

class Account {
  +UUID id
  +String name
  +String phone
  +String email
  +AccountType type
  +VerificationLevel level
  +AccountStatus status
  +String terminalCode
  +Instant createdAt
  +upgradeToVerified()
  +isBlocked() boolean
}
class AccountType {
  <<enumeration>>
  CUSTOMER
  AGENT
  ADMIN
  SUPPORT
  SYSTEM
}
class VerificationRequest {
  +UUID id
  +String documentRef
  +VerificationStatus status
  +Instant submittedAt
}
class AccountBlock {
  +UUID id
  +BlockSource source
  +String reason
  +String blockedBy
  +Instant blockedAt
  +Instant until
  +String unblockedBy
  +Instant unblockedAt
  +boolean active
}
class Wallet {
  +UUID id
  +String currency
  +availableBalance() BigDecimal
  +heldBalance() BigDecimal
  +totalBalance() BigDecimal
}
class LedgerEntry {
  +UUID id
  +EntryType type
  +BigDecimal availableDelta
  +BigDecimal heldDelta
  +String reason
  +Instant createdAt
}
class EntryType {
  <<enumeration>>
  TOPUP
  HOLD
  RELEASE
  CHARGE
  FEE_INCOME
  COMMISSION
  REFUND
}
class Hold {
  +UUID id
  +BigDecimal amount
  +HoldStatus status
  +Instant createdAt
  +Instant closedAt
}
class HoldStatus {
  <<enumeration>>
  ACTIVE
  CAPTURED
  RELEASED
}
class TopUp {
  +UUID id
  +BigDecimal amount
  +TopUpSource source
  +Instant createdAt
}
class Payment
class RefundRequest

Account "1" --> "0..1" Wallet : owns
Account "1" --> "*" VerificationRequest : submits
Account "1" --> "*" AccountBlock : has
Account "0..1" --> "*" TopUp : agent who took the cash
Wallet "1" --> "*" LedgerEntry : balance is the sum of
Wallet "1" --> "*" Hold
Wallet "1" --> "*" TopUp
TopUp "0..1" --> "1" LedgerEntry : recorded as TOPUP
Hold "0..1" --> "1" Payment : reserves money for
LedgerEntry "*" --> "0..1" Payment : caused by
LedgerEntry "*" --> "0..1" RefundRequest : caused by
Account ..> AccountType
LedgerEntry ..> EntryType
Hold ..> HoldStatus
```

Other enumerations used above: `VerificationLevel` (BASIC, VERIFIED), `AccountStatus` (ACTIVE, BLOCKED), `VerificationStatus` (PENDING, APPROVED, REJECTED), `BlockSource` (VELOCITY_RULE, SUPPORT), `TopUpSource` (SIMULATED_CARD, AGENT_CASH).

`terminalCode` is filled only for agent accounts (the agent's PayLink terminal). `Wallet` belongs to customers, agents and the system account; admin and support accounts have none.

## Part 2: Biller Catalog and Fees

```mermaid
classDiagram
direction LR

class Biller {
  +UUID id
  +String code
  +String name
  +BillerCategory category
  +Protocol protocol
  +boolean active
}
class BillerService {
  +UUID id
  +String name
  +BigDecimal minAmount
  +BigDecimal maxAmount
  +boolean active
}
class InputField {
  +String name
  +String label
  +String validationPattern
  +boolean required
}
class FeeRule {
  +UUID id
  +FeeType strategy
  +String params
}
class Promotion {
  +UUID id
  +BigDecimal feeAmount
  +LocalDate startDate
  +LocalDate endDate
  +boolean active
}
class AppSetting {
  +String key
  +String value
  +String updatedBy
  +Instant updatedAt
}
class Payment

Biller "1" --> "*" BillerService : offers
Biller "1" --> "*" Promotion : fee promotion for
BillerService "1" --> "*" InputField : requires
BillerService "1" --> "*" FeeRule : priced by
BillerService "1" --> "*" Payment : paid to
```

Enumerations used above: `BillerCategory` (ELECTRICITY, WATER, MOBILE_TOPUP, INTERNET), `Protocol` (REST_JSON, SOAP_XML, ASYNC_CALLBACK, BATCH_CSV), `FeeType` (FIXED, PERCENTAGE, TIERED).

`Promotion` is the promotion period of the brief: during it the fee of one chosen biller is `feeAmount` (0), between configurable start and end dates. `AppSetting` holds the limits (basic and verified daily limit, single payment limit), the velocity rule, the biller timeout, the retry delays, the notification retry count and the commission percentage; it has no arrows because every module reads it by key.

## Part 3: Payment

```mermaid
classDiagram
direction LR

class Payment {
  +UUID id
  +String reference
  +String idempotencyKey
  +BigDecimal billAmount
  +BigDecimal feeAmount
  +BigDecimal totalAmount
  +PaymentStatus status
  +String billerReference
  +String inputs
  +String failureReason
  +int retryCount
  +Instant nextRetryAt
  +Instant createdAt
  +Instant updatedAt
}
class PaymentStatus {
  <<enumeration>>
  Initiated
  FundsHeld
  SentToBiller
  Unknown
  Completed
  Failed
  Rejected
  Refunded
}
class PaymentStatusHistory {
  +UUID id
  +PaymentStatus fromStatus
  +PaymentStatus toStatus
  +String reason
  +Instant at
}
class RefundRequest {
  +UUID id
  +String reason
  +RefundStatus status
  +String requestedBy
  +String approvedBy
  +Instant requestedAt
  +Instant decidedAt
}
class CallbackLog {
  +UUID id
  +String billerReference
  +String result
  +boolean duplicate
  +Instant receivedAt
}
class Account
class BillerService
class Hold
class LedgerEntry

Account "1" --> "*" Payment : customer who owns the wallet
Account "0..1" --> "*" Payment : agent who paid for the customer
BillerService "1" --> "*" Payment : paid to
Hold "0..1" --> "1" Payment : reserves money for
LedgerEntry "*" --> "0..1" Payment : caused by
Payment "1" --> "*" PaymentStatusHistory : tracks
Payment "1" --> "*" RefundRequest : completed payment refund
Payment "0..1" --> "*" CallbackLog : receives
Payment ..> PaymentStatus
```

`RefundStatus` is REQUESTED, APPROVED, REJECTED, PROCESSED.

`Refunded` (a payment state) means the held money went back to the customer wallet after a payment that Failed. The refund of a Completed payment (FR-27) is a separate `RefundRequest`; the payment stays Completed and a REFUND ledger entry is written.

## Part 4: Notifications, Audit and Reconciliation

```mermaid
classDiagram
direction LR

class Notification {
  +UUID id
  +Channel channel
  +String recipient
  +int attempts
  +NotificationStatus status
  +Instant updatedAt
}
class NotificationTemplate {
  +String code
  +Channel channel
  +String subject
  +String body
}
class AuditLogEntry {
  +UUID id
  +String actor
  +String actorRole
  +String action
  +String reason
  +String entityType
  +String entityId
  +BigDecimal amount
  +Instant at
}
class SettlementFile {
  +UUID id
  +String billerCode
  +LocalDate date
  +Instant receivedAt
}
class SettlementLine {
  +String billerReference
  +BigDecimal amount
  +String status
}
class ReconciliationReport {
  +UUID id
  +LocalDate date
  +int totalPayments
  +BigDecimal feesEarned
  +BigDecimal commissionsPaid
  +int failedPayments
}
class Difference {
  +DifferenceType type
  +String note
}
class DailyTotalsReport {
  <<read model>>
  +LocalDate date
  +BigDecimal totalPayments
  +BigDecimal feesEarned
  +BigDecimal commissionsPaid
  +Map failuresPerBiller
}
class Payment
class Account

NotificationTemplate "1" --> "*" Notification : message text for
Account "1" --> "*" Notification : recipient
Payment "0..1" --> "*" Notification : triggers
AuditLogEntry "*" --> "0..1" Payment : about
SettlementFile "1" --> "*" SettlementLine
SettlementFile "1" --> "0..1" ReconciliationReport : compared in
ReconciliationReport "1" --> "*" Difference : lists
Difference "*" --> "0..1" Payment
```

Enumerations used above: `Channel` (SMS, PUSH, EMAIL), `NotificationStatus` (PENDING, SENT, UNDELIVERED), `DifferenceType` (MISSING_IN_PAYLINK, MISSING_IN_SETTLEMENT, STATUS_MISMATCH, AMOUNT_MISMATCH).

`ReconciliationReport` is made from one settlement file (one biller, one day): payments, fees earned, commissions paid, failures, and the list of differences for support (FR-26). `DailyTotalsReport` (FR-28) adds the same figures for all billers when the admin asks; it is computed from payments and ledger entries and is not a stored table.

## Part 5: State pattern (payment life cycle)

```mermaid
classDiagram
direction TB

class Payment {
  -PaymentState state
  +markFundsHeld()
  +reject(reason)
  +sendToBiller()
  +complete()
  +fail(reason)
  +markUnknown()
  +refund()
}
class PaymentState {
  <<interface>>
  +markFundsHeld(Payment)
  +reject(Payment, reason)
  +sendToBiller(Payment)
  +complete(Payment)
  +fail(Payment, reason)
  +markUnknown(Payment)
  +refund(Payment)
}
class InitiatedState
class FundsHeldState
class SentToBillerState
class UnknownState
class FailedState
class CompletedState {
  final
}
class RejectedState {
  final
}
class RefundedState {
  final
}
Payment o--> PaymentState
PaymentState <|.. InitiatedState
PaymentState <|.. FundsHeldState
PaymentState <|.. SentToBillerState
PaymentState <|.. UnknownState
PaymentState <|.. FailedState
PaymentState <|.. CompletedState
PaymentState <|.. RejectedState
PaymentState <|.. RefundedState
```

Each state class allows only the transitions of the state diagram. Any other call throws `IllegalStateTransitionException`. `CompletedState`, `RejectedState` and `RefundedState` are final.

## Part 6: Strategy pattern (fees) and Chain of Responsibility (fraud checks)

```mermaid
classDiagram
direction TB

class PaymentService {
  +pay(PayCommand) Payment
}
class FeeStrategy {
  <<interface>>
  +calculate(BigDecimal amount) BigDecimal
}
class FixedFee
class PercentageFee
class TieredFee
class PromotionFee {
  -Promotion promotion
  -FeeStrategy delegate
}
class FeeCalculator {
  +calculate(BillerService, BigDecimal, LocalDate) BigDecimal
}
class CommissionCalculator {
  +commission(BigDecimal fee) BigDecimal
}
class FraudRule {
  <<interface>>
  +check(FraudContext) FraudResult
  +setNext(FraudRule)
}
class BlockedAccountRule
class SingleLimitRule
class DailyLimitRule
class VelocityRule
class FraudChain {
  +evaluate(FraudContext) FraudResult
}
class SettingsProvider {
  +getAmount(key) BigDecimal
  +getInt(key) int
}

PaymentService --> FeeCalculator
PaymentService --> FraudChain
FeeStrategy <|.. FixedFee
FeeStrategy <|.. PercentageFee
FeeStrategy <|.. TieredFee
FeeStrategy <|.. PromotionFee
PromotionFee o--> FeeStrategy : wraps
FeeCalculator --> FeeStrategy : picks from FeeRule
FraudRule <|.. BlockedAccountRule
FraudRule <|.. SingleLimitRule
FraudRule <|.. DailyLimitRule
FraudRule <|.. VelocityRule
FraudChain --> FraudRule : first rule
FraudChain --> SettingsProvider : limits and velocity
FeeCalculator --> SettingsProvider
```

## Part 7: Adapter and Factory (billers), Observer (notifications) and services

```mermaid
classDiagram
direction TB

class BillerAdapter {
  <<interface>>
  +inquire(request) BillInquiry
  +pay(request) BillerResponse
  +queryStatus(reference) BillerResponse
}
class ElectroCoAdapter
class AquaCoAdapter
class TopUpNetAdapter
class NetCoAdapter {
  optional
}
class BillerAdapterFactory {
  +forBiller(String code) BillerAdapter
}
class PaymentEventListener {
  <<interface>>
  +onEvent(PaymentEvent)
}
class NotificationListener
class AuditListener
class NotificationChannel {
  <<interface>>
  +send(Notification) boolean
}
class SmsChannel
class PushChannel
class EmailChannel
class PaymentService {
  +pay(PayCommand) Payment
  +handleCallback(reference, result)
  +retryUnknown(reference)
}
class RefundService {
  +releaseFailed(Payment)
  +requestRefund(Payment, reason)
  +approve(RefundRequest, approver)
}
class ReconciliationService {
  +reconcile(SettlementFile) ReconciliationReport
}

BillerAdapter <|.. ElectroCoAdapter
BillerAdapter <|.. AquaCoAdapter
BillerAdapter <|.. TopUpNetAdapter
BillerAdapter <|.. NetCoAdapter
BillerAdapterFactory ..> BillerAdapter : creates
PaymentEventListener <|.. NotificationListener
PaymentEventListener <|.. AuditListener
NotificationChannel <|.. SmsChannel
NotificationChannel <|.. PushChannel
NotificationChannel <|.. EmailChannel
NotificationListener --> NotificationChannel
PaymentService --> BillerAdapterFactory
PaymentService --> RefundService
PaymentService ..> PaymentEventListener : publishes events
ReconciliationService --> PaymentService : marks failed
```

## Decisions and problems found in the user stories

The numbers in the story headings repeat (Story 15 appears twice, Story 31 three times), so this list uses the FR numbers of the brief.

1. **Payment states.** The stories now use FundsHeld, SentToBiller and Refunded, but the FR-13 story (timeout) still says "Progress". It must be SentToBiller. This model follows the brief (section 2.5) and the state diagram.
2. **FR-1 and FR-2 write a ledger entry** for registration and for the verification upgrade. No money moves in either, and the ledger records money only, so the model records them in the audit log instead. FR-1 also adds a welcome SMS, which is a notification to the new account.
3. **FR-4 (top-up)** starts with "a customer with available balance". A top-up must not need an existing balance. The model has a `TopUp` class (simulated card or agent cash) and a TOPUP ledger entry.
4. **The story labelled FR-11** is titled "Two Payments, Balance Covers One" but its text is still the duplicate-payment scenario of FR-10, and FR-11 in the brief is the payment life cycle. The two-payments case is hard case 4 of section 2.7: one payment succeeds, the other is Rejected, and the balance never goes negative. Its text should describe that.
5. **FR-27 (refund of a completed payment)** conflicts with Completed being final. Decision: the payment stays Completed; a separate `RefundRequest` and a REFUND ledger entry carry the refund. The state Refunded is only for failed payments.
6. **FR-26 and FR-28** list the same figures. Decision: the reconciliation report is made from one settlement file (with its differences); the daily totals cover all billers and are computed.
7. **FR-17 (agent)** asks the customer to authorize the agent, which the brief does not require. The agent's commission is a COMMISSION ledger entry in the agent wallet (and also in the audit log), credited only when the payment completes. The `terminalCode` of the agent account identifies the terminal.
8. **FR-15 (TopUpNet)** says "top-up reference input"; the brief says mobile top-up needs a phone number. The input fields are configuration (`InputField`), so either works.
9. **FR-19 (velocity)** needs a block with an end time, so `AccountBlock` has `until`; support blocks (FR-21) use the same table with another `source`.
10. **Promotion.** One `Promotion` per biller with start and end dates. Decision to confirm: both the start date and the end date count as inside the promotion period (this is the boundary of the "promotion edge cases" story).
