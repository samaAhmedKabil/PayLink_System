# **User Stories for PayLink Payment System** 

**STORY 1: Customer Registration (FR-1 Must) Given a new user accessing the PayLink system for the first time When the user completes the registration form with required information Then the system creates a customer account with basic verification level And the system displays the initial available balance of 0 EGP And a ledger entry is created for the account registration And the user receives a welcome SMS notification** 

**STORY 2: Customer Verification Upgrade (FR-2 Should) Given a customer with basic verification level When the customer submits additional verification documents Then the system upgrades the customer to verified status And the system raises the wallet limits for the customer And a ledger entry is created for the verification upgrade** 

**STORY 3: View Wallet Balance (FR-3 Must) Given a registered customer with wallet funds (available and held) When the customer requests their wallet balance Then the system displays the available balance and held balance separately And the system shows the total balance (available + held) And the system displays recent transaction history** 

## **STORY 4:** **<u>Top Up Wallet (FR-4 Must)</u>** 

**Given a registered customer with available balance in their wallet When the customer initiates a wallet top-up using a simulated card or agent cash Then the system credits the top-up amount to the available balance And a ledger entry is created recording the top-up transaction And the system displays the updated available balance** 

## **STORY 5: Balance Changes Create Ledger Entry (FR-5 Must)** 

**Given any customer account with existing ledger entries When any balance change occurs (top-up, payment, hold, release) Then the system creates a new ledger entry recording the transaction And all balances are computed from the ledger, not stored as standalone values And the ledger maintains a complete audit trail of all money movements** 

**STORY 6: Admin Can Manage Billers (FR-6 Must) Given an admin user with system administration privileges When the admin adds a new biller with its configuration details Then the system persists the biller configuration And the new biller appears in the customer-facing biller list And the admin can edit the biller’s fee structure and limits And the admin can disable a biller (making it unavailable to customers)** 

Page 1 

**STORY 7: View Biller List and Required Input Fields (FR-7 Must)** 

**Given a registered customer When the customer requests to view available billers Then the system displays the list of active billers And each biller shows the required input fields (e.g., meter number, account number) And the input fields are specific to each biller’s format** 

## **STORY 8: Bill Inquiry (FR-8 Must)** 

**Given a registered customer viewing a biller’s input fields When the customer enters the required biller-specific information (e.g., meter number) Then the system performs a bill inquiry and returns the bill amount And the system calculates and displays the service fee And the system displays the total amount (bill amount + service fee)** 

## **STORY 9: Pay Bill from Wallet (FR-9 Must)** 

**Given a customer with sufficient available balance in their wallet When the customer confirms payment of a bill Then the system deducts the total amount (bill + fee) from available balance And funds are held (FundsHeld) before the biller is called (SentToBiller) And a ledger entry is created for the payment transaction And the customer receives SMS and push notification on completion** 

**STORY 10:** **<u>Idempotency Key (FR-10 Must)</u> Given a customer initiating a payment request When the customer sends a payment request with a specific idempotency key And the same idempotency key is used for a repeated request Then the system returns the original payment result And no duplicate ledger entries are created And no double charges occur** 

**STORY 11:** **<u>Two Payments, Balance Covers One (FR-11 Must)</u> Given a customer who previously made a payment with an idempotency key When the customer attempts the same payment again Then the system prevents the duplicate payment And the customer is informed the payment was already processed And only one ledger entry is created, so the balance covers one payment** 

**STORY 12: Funds Held Before Biller Call (FR-12 Must) Given a customer initiating a bill payment When the customer confirms the payment Then the system holds the payment amount from available balance (FundsHeld) And the biller is called only after funds are held (SentToBiller) And if the payment fails, the held funds are released back to available balance (Refunded)** 

**STORY 13:** **<u>Payment Timeout and Retry (FR-13 Must)</u> Given a payment in Progress state waiting for biller response When the biller response times out Then the payment status becomes Unknown And the system re-queries the payment according to retry rules** 

Page 2 

**STORY 14: Asynchronous Callbacks from TopUpNet (FR-14 Must) Given the system receiving an asynchronous callback from TopUpNet When the callback contains a payment status update Then the system processes the callback and updates the payment status And the system ignores duplicate callbacks (same reference)** 

**STORY 15: Multiple Biller Support (FR-15 Must) Given the PayLink system is operational When customers view available billers Then the system supports at least 3 billers with different formats ElectroCo: meter number input AquaCo: account number input TopUpNet: top-up reference input And NetCo batch processing is optional STORY 15: Fee Rules Including Promotion Period (FR-16 Must) Given a customer performing a bill inquiry or payment When the system calculates service fees Then the system follows the fee rules in section 2.6 And any applicable promotion period fees are applied And fees are clearly displayed before the customer confirms payment** 

**STORY 16: Agent Payment and Commission (FR-17 Should) Given a customer authorizing an agent to pay on their behalf When the agent processes the payment Then the system deducts from the customer’s wallet and processes the payment And the agent earns a commission on the payment And the commission amount is recorded in the audit log** 

**STORY 17:** **<u>Payment Limits Rejection (FR-18 Must)</u> Given a customer attempting a payment When the payment amount exceeds the single-payment limit Or when the payment exceeds the daily limit Then the system rejects the payment And a clear reason is displayed to the customer** 

**STORY 18: Rate Limiting Block (FR-19 Should) Given a customer making multiple payments When more than 5 payments are attempted in 60 seconds Then the system blocks the account for 10 minutes And the customer receives a notification about the block** 

**STORY 19:** **<u>Support Employee Can Search Payment by Reference (FR-20 Must)</u> Given a support employee with search privileges When the support employee searches for a payment by its reference ID Then the system returns the payment record And the system displays the full payment history** 

Page 3 

**STORY 20:** **<u>Support Employee Can Block and Unblock Account (FR-21 Should)</u> Given a customer account in normal state When a support employee blocks the account Then the account is blocked and no payments can be made And the support employee can later unblock the account And the system records the block/unblock action in the audit log** 

**STORY 21: Customer Receives SMS and Push Notification (FR-22 Must) Given a customer completing a payment When the payment is completed successfully Then the customer receives an SMS notification And the customer receives a push notification And on payment failure, the customer receives SMS and push notification** 

**STORY 22: Failed Notification Retry (FR-23 Should) Given a customer whose notification (SMS or push) failed to deliver When the initial notification delivery fails Then the system retries the notification 3 times And after 3 failed attempts, the notification is marked as undelivered** 

## **STORY 23: Admin Can Edit Fee and Limit Values Without Redeploy (FR-24 Should)** 

**Given an admin user with configuration edit privileges When the admin modifies fee values or payment limits Then the changes take effect immediately And the system does not require a redeployment** 

**STORY 24: Audit Log for Every Money Movement (FR-25 Must) Given any money movement (top-up, payment, hold, release, refund) When the money movement occurs Then the system writes a record to the audit log And each audit record includes: who (user/agent/admin), when (timestamp), and why (action type)** 

**STORY 25: Daily Reconciliation Report (FR-26 Should) Given the end of a business day When the system generates the daily reconciliation report Then the report includes payments, fees earned, commissions paid And the report includes failures per biller And the report is generated from the biller settlement file** 

**STORY 26: Customer Refund Request (FR-27 Could) Given a customer who has completed a payment When the customer requests a refund of a completed payment Then the system allows the customer to request a refund And support approves the refund request And the refund is processed with a separate RefundRequest ledger entry And the payment remains Completed** 

Page 4 

**STORY 27: Admin View Daily Totals (FR-28 Could) Given an admin user accessing daily statistics When the admin requests daily totals Then the system displays: total payments And total fees earned And total commissions paid And failures per biller** 

**STORY 28: Duplicate Payment Prevention (FR-10 Idempotency Follow-up) Given a customer who previously made a payment with an idempotency key When the customer attempts the same payment again Then the system prevents the duplicate payment And the customer is informed the payment was already processed** 

**STORY 29: Fee Promotion Period Edge Cases (FR-16 Follow-up) Given a bill inquiry or payment at the boundary of a promotion period When the promotion period starts or ends Then the correct fee is applied (promotion vs standard)** 

**STORY 30: Correctness – Zero Double Charges (Non-Functional)** 

**Given concurrent payment requests and duplicate idempotency key attempts When the system processes payments under concurrent load Then no double charges occur And no negative balances result** 

## **STORY 31:** **<u>Performance – 100 Payments/Second (Non-Functional)</u>** 

**Given the system processing payments against mock billers When the system sustains 100 payments per second for one minute Then all payments are processed successfully And system response time remains within acceptable limits** 

**STORY 31: Resilience – Biller Outage (Non-Functional)** 

**Given one biller is experiencing an outage When payments for other billers are attempted Then payments to non-outage billers continue normally And the outage biller does not block other payments** 

**STORY 31: Modifiability – Add New Biller (Non-Functional) Given the current PayLink system with existing billers When a new biller is added with its integration and configuration Then only the Biller Integration module and configuration are changed And existing billers are unaffected** 

**STORY 32: Auditability – 100% Money Movement Coverage (Non-Functional) Given a complete day of system operation with many money movements When the audit log is inspected Then every money movement has a corresponding audit record And each audit record includes who, when, and why** 

Page 5 

**STORY 33:** **<u>Testability – 70% Line Coverage (Non-Functional)</u> Given the domain logic codebase When CI runs the test suite Then at least 70% line coverage is achieved on domain logic** 

Page 6 

