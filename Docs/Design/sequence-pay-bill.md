# Sequence Diagram: Pay a Bill (version 11, in three parts)

Source: Mermaid. Put this file in `/docs/design/`.

Built from the clean user stories and the brief (sections 2.2, 2.5 and 2.7). The flow is drawn in three parts so that each image stays readable in the PDF:

- **Part A:** bill inquiry, idempotency, fraud checks and the hold (ends when the payment is FundsHeld).
- **Part B:** ElectroCo and AquaCo answer in the same request (confirm, timeout, refuse).
- **Part C:** TopUpNet accepts first and sends a callback later.

It uses the same payment states as the state diagram (Initiated, FundsHeld, SentToBiller, Unknown, Completed, Failed, Rejected, Refunded) and the same classes as the domain class diagram (version 3). The story headings repeat some numbers, so the notes use the FR numbers of the brief.

What changed from version 10: the diagram is split into three parts, the hard case "two payments from the same wallet, the balance covers one" is shown at the hold step, and the fee step shows the `Promotion` class.

Actors from the use-case diagram: Customer, Agent (pays for a customer at the agent terminal, FR-17), ElectroCo and AquaCo (answer in the same request), TopUpNet (accepts first and sends a callback later, FR-14). Every reply to the payment request goes to whoever sent it, the Customer or the Agent. SMS and push notifications always go to the customer who owns the wallet.

Assumption to confirm: TopUpNet has no bill inquiry (the customer chooses the top-up amount), so Part A shows the inquiry with ElectroCo and AquaCo only, as in the use-case diagram.

## Part A: Inquiry, idempotency, fraud checks and hold

```mermaid
sequenceDiagram
autonumber
actor C as Customer
actor AG as Agent
participant PS as PaymentService
participant P as Payment
participant PH as PaymentStatusHistory
participant FEE as FeeCalculator
participant FR as FraudChain
participant W as Wallet
participant H as Hold
participant L as LedgerEntry
participant B as ElectroCo or AquaCo
participant AU as AuditLogEntry

Note over C,B: Inquire about a bill (FR-7 and FR-8)
C->>PS: choose biller and enter the required field
PS->>B: bill inquiry (meter number or account number)
B-->>PS: Provide bill details, amount
PS->>FEE: calculate service fee
Note over FEE: Active Promotion today? fee 0. Otherwise the fee rule (FR-16)
FEE-->>PS: fee
PS-->>C: bill amount, fee and total

Note over C,B: Pay bill (FR-9 and FR-10)
alt Customer pays
  C->>PS: Pay bill (with idempotency key)
else Agent pays for the customer (FR-17)
  AG->>PS: Pay bill for the customer (with idempotency key)
end
PS->>PS: check the idempotency key

alt Key already used (FR-10)
  alt Request came from the Customer
    PS-->>C: original result, already processed
  else Request came from the Agent
    PS-->>AG: original result, already processed
  end
else New request
  PS->>P: create Payment in state Initiated (account is the customer)
  P->>PH: save history row
  PS->>FR: check blocked account, single limit, daily limit, velocity
  alt A check fails (FR-18 and FR-19)
    FR-->>PS: rejected with reason
    PS->>P: Initiated to Rejected
    P->>PH: save history row
    PS->>AU: record the rejection and the reason
    PS-->>C: Rejected with a clear reason
    Note over PS,B: More than 5 payments in 60 seconds: AccountBlock for 10 minutes and the customer is notified (FR-19)
  else All checks pass
    Note over PS,B: Hard case 4, two payments from the same wallet at the same moment. The wallet is locked while the hold is made, so the requests run one after the other. The first holds the funds, the second finds too little balance and is Rejected. The balance never goes negative.
    PS->>W: hold total amount (bill plus fee) from the customer wallet
    alt Not enough available balance
      W-->>PS: insufficient funds
      PS->>P: Initiated to Rejected
      P->>PH: save history row
      PS->>AU: record the rejection and the reason
      PS-->>C: Rejected, insufficient balance
    else Funds held (FR-12)
      W->>H: create Hold (status ACTIVE)
      W->>L: add HOLD entry (available minus total, held plus total)
      W-->>PS: funds held
      PS->>P: Initiated to FundsHeld
      P->>PH: save history row
      PS->>AU: record the hold (who, when, why)
      Note over PS,B: The biller is called only after the funds are held. Continues in Part B (ElectroCo, AquaCo) or Part C (TopUpNet).
    end
  end
end
```

## Part B: ElectroCo and AquaCo answer in the same request

```mermaid
sequenceDiagram
autonumber
actor C as Customer
participant PS as PaymentService
participant P as Payment
participant PH as PaymentStatusHistory
participant W as Wallet
participant H as Hold
participant L as LedgerEntry
participant E as ElectroCo
participant Q as AquaCo
participant AU as AuditLogEntry
participant N as Notification

Note over PS,Q: Starts when the Payment is FundsHeld (end of Part A)
PS->>P: FundsHeld to SentToBiller
P->>PH: save history row

alt ElectroCo confirms
  PS->>E: pay (with the unique payment reference)
  E-->>PS: paid
  PS->>P: SentToBiller to Completed
  P->>PH: save history row
  PS->>W: capture the Hold
  W->>H: ACTIVE to CAPTURED
  W->>L: add CHARGE entry (customer) and FEE_INCOME entry (PayLink)
  opt The payment was made by an agent
    W->>L: add COMMISSION entry (agent wallet, only now)
  end
  PS->>AU: record every money movement (who, when, why)
  PS-->>C: Completed
  PS->>N: send SMS and push notification (FR-22)
  alt Notification fails
    loop 3 retries
      N->>N: try to send again
    end
    N->>N: mark as undelivered (FR-23)
  end

else ElectroCo does not answer in time (FR-13)
  PS->>E: pay (with the unique payment reference)
  E--xPS: timeout
  PS->>P: SentToBiller to Unknown
  P->>PH: save history row
  PS-->>C: payment is being processed
  Note over PS,H: The Hold stays ACTIVE. No automatic refund. The payment is re-queried after the configured retry delays, then it waits for reconciliation.
  opt Later result (retry, callback or settlement file)
    PS->>E: re-query the payment
    alt ElectroCo later confirms
      E-->>PS: paid
      PS->>P: Unknown to Completed
      P->>PH: save history row
      PS->>W: capture the Hold
      W->>H: ACTIVE to CAPTURED
      W->>L: add CHARGE and FEE_INCOME entries (and COMMISSION if an agent paid)
      PS->>AU: record every money movement (who, when, why)
      PS->>N: send SMS and push notification (same retry rule as above)
    else Later refusal, or reconciliation finds no payment
      E-->>PS: refused or not found
      PS->>P: Unknown to Failed
      P->>PH: save history row
      Note over PS,H: Continues in the refund sequence diagram: release the Hold once, RELEASE entry, Failed to Refunded, then the failure notification
    end
  end

else AquaCo refuses (error code)
  PS->>Q: pay (with the unique payment reference)
  Q-->>PS: refused with error code
  PS->>P: SentToBiller to Failed
  P->>PH: save history row (clear reason from the error code)
  Note over PS,H: Continues in the refund sequence diagram: release the Hold once, RELEASE entry, Failed to Refunded. The failure notification with the clear reason is sent only after the release.
end
```

## Part C: TopUpNet accepts first, callback later

```mermaid
sequenceDiagram
autonumber
actor C as Customer
participant PS as PaymentService
participant P as Payment
participant PH as PaymentStatusHistory
participant CL as CallbackLog
participant W as Wallet
participant H as Hold
participant L as LedgerEntry
participant T as TopUpNet
participant AU as AuditLogEntry
participant N as Notification

Note over PS,T: Starts when the Payment is FundsHeld (end of Part A)
PS->>P: FundsHeld to SentToBiller
P->>PH: save history row
PS->>T: pay (with the unique payment reference)
T-->>PS: accepted
PS-->>C: payment is being processed
Note over PS,T: The Payment stays SentToBiller until the callback arrives, minutes later (FR-14)

T->>PS: callback (biller reference, result)
PS->>P: find the Payment by biller reference
PS->>CL: look for an earlier callback with the same biller reference
alt No earlier callback (first time)
  CL-->>PS: not found
  PS->>CL: save CallbackLog (duplicate = false)
  alt Callback says success
    PS->>P: SentToBiller to Completed
    P->>PH: save history row
    PS->>W: capture the Hold
    W->>H: ACTIVE to CAPTURED
    W->>L: add CHARGE entry (customer) and FEE_INCOME entry (PayLink)
    opt The payment was made by an agent
      W->>L: add COMMISSION entry (agent wallet, only now)
    end
    PS->>AU: record every money movement (who, when, why)
    PS->>N: send SMS and push notification (FR-22)
    alt Notification fails
      loop 3 retries
        N->>N: try to send again
      end
      N->>N: mark as undelivered (FR-23)
    end
  else Callback says failed
    PS->>P: SentToBiller to Failed
    P->>PH: save history row
    Note over PS,H: Continues in the refund sequence diagram: release the Hold once, RELEASE entry, Failed to Refunded. The failure notification is sent only after the release.
  end
else Earlier callback found (duplicate)
  CL-->>PS: found
  PS->>CL: save CallbackLog (duplicate = true)
  PS-->>T: acknowledge, no change to the Payment
end
```
