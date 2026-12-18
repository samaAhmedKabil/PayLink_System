# Sequence Diagram: Refund a Failed Payment (version 11)

Source: Mermaid. Put this file in `/docs/design/`.

Built from the clean user stories (FR-12 funds released when the payment fails, FR-13, FR-14, FR-22, FR-23, FR-25) and the brief (sections 2.5 and 2.7). It uses the same payment states as the state diagram and the same classes as the domain class diagram (version 3).

What changed from version 10: the billers are drawn as one participant (ElectroCo, AquaCo or TopUpNet), so the image is narrower and easier to read.

`Refunded` here means the held amount was returned to the customer wallet after a payment that Failed (state diagram: Failed to Refunded, hold released to the wallet). It is not the refund of a completed payment: that is a `RefundRequest` (FR-27) where the payment stays Completed.

Consistency with the state diagram: SentToBiller to Failed (biller refuses), Unknown to Failed (later refusal, or reconciliation finds no payment), then Failed to Refunded. Refunded is final.

A payment in Unknown is never refunded automatically: money is returned only after the payment is Failed. The agent commission is credited only when a payment completes, so a failed payment has none to reverse. The wallet that gets the money back is the customer wallet, even if an agent started the payment.

```mermaid
sequenceDiagram
autonumber
participant B as Biller (ElectroCo, AquaCo or TopUpNet)
participant R as Retry or Reconciliation
participant PS as PaymentService
participant P as Payment
participant PH as PaymentStatusHistory
participant CL as CallbackLog
participant W as Wallet
participant H as Hold
participant L as LedgerEntry
participant AU as AuditLogEntry
participant N as Notification
actor C as Customer

alt Biller refuses (for example an AquaCo error code), state SentToBiller
  B-->>PS: refused with error code
  PS->>P: SentToBiller to Failed, keep a clear reason
  P->>PH: save history row
else TopUpNet callback says failed (FR-14)
  B->>PS: callback (biller reference, result failed)
  PS->>CL: look for an earlier callback with the same biller reference
  CL-->>PS: not found (first time)
  PS->>CL: save CallbackLog (duplicate = false)
  PS->>P: SentToBiller to Failed
  P->>PH: save history row
else Unknown payment is resolved as not paid (FR-13)
  R->>B: re-query the payment status
  B-->>R: refused or not found
  R->>PS: later refusal, or reconciliation finds no payment
  PS->>P: Unknown to Failed
  P->>PH: save history row
end

PS->>AU: record the failure and the reason

PS->>W: release the Hold of this payment (customer wallet)
W->>H: read the Hold status
alt Hold is ACTIVE (first release)
  H-->>W: ACTIVE
  W->>H: ACTIVE to RELEASED
  W->>L: add RELEASE entry (available plus total, held minus total)
  W-->>PS: Hold released
  PS->>AU: record the release (who, when, why)
  PS->>P: Failed to Refunded (final)
  P->>PH: save history row
  Note over PS,N: The customer is notified only now, after the Hold is released
  PS->>N: send failure SMS and push notification (FR-22)
  N-->>C: clear reason and confirmation that the money is back in the wallet
  alt Notification fails
    loop 3 retries
      N->>N: try to send again
    end
    N->>N: mark as undelivered (FR-23)
  end
else Hold already RELEASED (repeated call)
  H-->>W: RELEASED
  W-->>PS: nothing to do, no second RELEASE entry
  PS->>AU: record that the repeated release was ignored
end
```
