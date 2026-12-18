# PayLink — AI Prompt Log

> **Submission note — verify this log before submitting.** This file is a structured draft based on the PayLink Student Brief. The prompts and example critiques below are proposed entries, not proof that these exact prompts were sent or that an AI tool returned the described answers. Replace every bracketed field, retain only interactions that actually occurred, and update each answer summary and verdict to match the team's real AI interaction and review. Do not report an AI suggestion as rejected or fixed unless the team actually evaluated and rejected or changed it.

## Project and logging rules

- **Project:** PayLink — utility bill payment and digital wallet backend.
- **Repository location:** `/docs/prompt-log.md`.
- **Team members:** `[Member 1 name]`, `[Member 2 name]`, `[Member 3 name]`.
- **Technology stack:** `[Chosen language/framework]`, `[database]`, `[test framework]`.
- **AI tool(s) used:** `[Enter the actual tool and model for each entry]`.

For every entry, record the actual date, author, project stage, tool/model, prompt, short summary of the response, and a reasoned verdict: **Accepted**, **Fixed**, or **Rejected**. Prompts should state the role, project context, constraints, and desired output format. The team must understand and test any AI-assisted work before committing it. If AI generated more than half of a change, identify the AI tool in the corresponding commit message. A teammate must review every pull request. Never provide passwords, real personal data, or another team's code to an AI tool.

---

# Phase 1 — Requirements, design and DevOps foundation

The Phase 1 log must contain at least five entries. At least two entries must show that an initial AI answer was incorrect or incomplete and that the prompt was improved to obtain a more useful answer. The first two entries below are drafted to document that process; complete them only if they reflect what actually happened.

## P1-01 — User stories and acceptance criteria

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Requirements
- **Tool and model:** `[Actual AI tool and model]`
- **Initial prompt:**

  > Act as a business analyst. Review the PayLink project brief and list user stories for the system. Include acceptance criteria.

- **Initial answer summary / issue found:**

  `[Describe the actual first answer. Example of an issue to check: the answer may have listed features but not expressed acceptance criteria consistently as Given/When/Then, or may have omitted one or more mandatory FR-1 to FR-28 requirements. Do not claim this happened unless it did.]`

- **Improved prompt:**

  > Act as a business analyst working only from the supplied PayLink Student Brief. Produce at least 25 user stories and preserve every functional requirement marked Must. Map each story to its FR identifier and priority (Must, Should, or Could). For every story, write testable acceptance criteria using separate Given, When, and Then statements. Do not invent features or change the stated business rules. Identify any requirement that is ambiguous instead of silently making an assumption. Return the result as numbered plain text with a requirements traceability table.

- **Answer summary:** `[Summarize the actual response and state which stories/criteria were retained or changed.]`
- **Verdict:** `[Fixed / Accepted / Rejected — choose the truthful result]`
- **Reason:** `[Explain what the improved prompt corrected and how the team checked coverage against the brief.]`

## P1-02 — Wallet and ledger data model

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Design — domain model / ER diagram
- **Tool and model:** `[Actual AI tool and model]`
- **Initial prompt:**

  > Suggest the database entities needed for a digital wallet and bill-payment application.

- **Initial answer summary / issue found:**

  `[Describe the actual first answer. Example of an issue to check: it may have represented the wallet using one directly overwritten balance and omitted the held balance or ledger-based calculation. Do not claim this happened unless it did.]`

- **Improved prompt:**

  > Act as a data architect. Use the PayLink brief as the source of truth. Propose a relational ER model with at least 10 tables. The wallet must support available and held balances. Every money movement must create a ledger entry, and balances must be derived from ledger entries rather than directly overwritten. Include customers, agents, wallets, ledger entries, billers, services, payments, fees, commissions, notifications, and audit records where appropriate. Show primary keys, foreign keys, cardinalities, and the purpose of each table. Do not add unsupported business rules. Return a clear entity-and-relationship specification that can be converted into an ER diagram.

- **Answer summary:** `[Summarize the actual proposed model and the team's review of it.]`
- **Verdict:** `[Fixed / Accepted / Rejected — choose the truthful result]`
- **Reason:** `[Explain how the model was checked against the ledger, held-funds, audit and 10-table requirements.]`

## P1-03 — Payment sequence diagram

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Design — sequence diagram
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a software architect. Based only on the PayLink brief, describe the sequence of interactions for a customer paying a bill. Include the customer/API, payment processing, fraud checks, fee calculation, wallet hold, biller adapter, biller response, ledger/audit recording, and customer notification. Show the successful response path and the failed or timed-out response paths separately. Ensure funds are held before contacting the biller. A timeout must lead to Unknown, with funds remaining held. Return ordered participants and messages suitable for a Mermaid or PlantUML sequence diagram. Do not invent endpoints or implementation details.

- **Answer summary:** `[Summarize the actual sequence returned and the changes made after reviewing it.]`
- **Verdict:** `[Accepted / Fixed / Rejected]`
- **Reason:** `[Explain how the sequence was checked against section 2.2 and the payment lifecycle in section 2.5.]`

## P1-04 — Payment lifecycle state diagram

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Design — state diagram
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a software designer. Convert the exact PayLink payment lifecycle in section 2.5 into a state diagram. Include Initiated, FundsHeld, SentToBiller, Completed, Failed, Unknown, Rejected, and Refunded. Include only the transitions stated in the brief: Initiated to FundsHeld or Rejected; FundsHeld to SentToBiller; SentToBiller to Completed, Failed, or Unknown; Unknown to Completed or Failed; and Failed to Refunded when the hold is released. Mark Completed, Rejected, and Refunded as final states. Add a note that an Unknown payment is not automatically refunded and its funds remain held. Return Mermaid stateDiagram-v2 syntax and a transition table for verification.

- **Answer summary:** `[Summarize the actual diagram and any corrections made.]`
- **Verdict:** `[Accepted / Fixed / Rejected]`
- **Reason:** `[Explain how every transition was checked against section 2.5.]`

## P1-05 — Docker and initial CI workflow

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** DevOps foundation
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a DevOps engineer. For our selected PayLink stack `[insert actual framework, language and database]`, outline a minimal development Dockerfile, docker-compose configuration for an initially empty application and relational database, and a GitHub Actions workflow. The workflow must run on every push, build the application, run linting, and execute at least one test. Do not include real credentials; use environment-variable placeholders. Explain how a teammate can clone the repository and verify the stack with `docker compose up`. Return separate file outlines and a verification checklist, not an untested claim that the configuration works.

- **Answer summary:** `[Summarize the actual files or guidance returned.]`
- **Verdict:** `[Accepted / Fixed / Rejected]`
- **Reason:** `[Record what was tested from a clean clone and what had to be changed.]`

---

# Phase 2 — Complete system, tests, patterns, architecture and deployment

The Phase 2 log must contain at least five new entries. The brief specifically requires at least five AI suggestions to be **rejected or fixed**, with the reason. The entries below provide candidate prompts and review points. Complete them using the team's actual prompts, outputs, tests and decisions; do not leave the example critique as though it were a verified AI response.

## P2-01 — Biller Adapter and Factory design

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Implementation / Design patterns — Adapter and Factory
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a senior backend engineer. Review our PayLink biller-integration requirements. ElectroCo uses REST/JSON with immediate confirmation; AquaCo uses SOAP-style XML over HTTP and has different field names and error codes; TopUpNet uses REST/JSON with an asynchronous callback. Propose a common biller interface and explain how Adapter and Factory can isolate each provider's protocol from Payment Processing. Keep provider-specific field mapping, amount conversion, error translation, timeout handling, and callback details inside the relevant integration. Return an interface outline, adapter responsibilities, a factory responsibility, and test cases. Do not put provider-specific conditionals in the payment orchestration module.

- **AI answer summary:** `[Summarize the actual suggested design.]`
- **Suggestion rejected or fixed:** `[Describe the actual suggestion that was rejected or modified. Review carefully for any design that puts provider-specific protocol logic or a large biller switch statement in Payment Processing.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[Explain why the final design better isolates protocols. Reference the tests or commit that verifies it.]`

## P2-02 — Fee Strategy rules

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Implementation / Design patterns — Strategy
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a backend engineer implementing PayLink fee calculation. Design interchangeable fee strategies for electricity, water, mobile top-up, and internet. Preserve the exact rules: electricity and water have a fixed 2.50 EGP fee; mobile top-up is 1.5% with a minimum of 1 EGP; internet costs 2 EGP up to and including 200 EGP and 4 EGP above 200 EGP. A configured promotion can make the fee zero for one selected biller within a start/end date range. Use exact decimal arithmetic, not floating point. Return the strategy responsibilities, boundary cases, and unit-test cases. Do not invent rounding rules that are absent from the brief; flag any unresolved rounding detail.

- **AI answer summary:** `[Summarize the actual suggestion.]`
- **Suggestion rejected or fixed:** `[For example, record if an answer omitted the mobile minimum, used the wrong internet boundary, ignored promotion dates, or used floating-point arithmetic — only if that actually occurred.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[Explain the corrected rule and tests for 200 EGP, values above 200 EGP, the 1 EGP minimum, and promotion boundaries.]`

## P2-03 — Payment State pattern and legal transitions

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Implementation / Design patterns — State
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a software designer. Help review our PayLink payment State pattern against the lifecycle in section 2.5 of the brief. The legal transitions are: Initiated → FundsHeld or Rejected; FundsHeld → SentToBiller; SentToBiller → Completed, Failed, or Unknown; Unknown → Completed or Failed; Failed → Refunded when the hold is released. Completed, Rejected, and Refunded are final. An Unknown payment must keep its funds held and must not be automatically refunded. Identify invalid transitions and propose tests for them. Do not add transitions that are not in the brief.

- **AI answer summary:** `[Summarize the actual response.]`
- **Suggestion rejected or fixed:** `[Describe any actual invalid transition, missing state, incorrect final-state behavior, or incorrect refund suggestion.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[Reference the transition tests and the state diagram.]`

## P2-04 — Idempotency and duplicate payment protection

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Implementation / Payment correctness
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a backend engineer reviewing idempotent payment processing. In PayLink, a repeated request with the same idempotency key must return the original payment result and must not create a second charge, second biller payment, or duplicate ledger movement. Propose a safe approach that considers concurrent requests, persistence, transaction boundaries, and a database uniqueness constraint. Explain how the existing result is returned for a duplicate key. Include automated tests for sequential duplicates and simultaneous duplicate requests. Do not claim that an in-memory check alone is safe for multiple application instances.

- **AI answer summary:** `[Summarize the actual response.]`
- **Suggestion rejected or fixed:** `[Describe any actual suggestion that did not handle concurrent requests, persisted keys, or original-result retrieval.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[Record the duplicate-request test results and the resulting database/application changes.]`

## P2-05 — Timeout and Unknown payment handling

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Implementation / Payment lifecycle and resilience
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a payment-systems engineer. Review the PayLink timeout requirement. Live billers have a 10-second timeout. If no answer arrives, the payment must transition from SentToBiller to Unknown. The held money must remain held because the biller may have received the payment. Unknown payments are re-queried up to three times after 1, 5, and 15 minutes and then wait for reconciliation. A later confirmation moves Unknown to Completed; a later refusal or reconciliation result proving no payment moves it to Failed. Explain the implementation and tests. Do not automatically refund an Unknown payment.

- **AI answer summary:** `[Summarize the actual response.]`
- **Suggestion rejected or fixed:** `[Record whether the AI actually proposed releasing the hold or marking the payment Failed immediately on timeout. If so, explain the correction.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[Reference the timeout test showing Unknown and a still-held balance, plus retry and reconciliation tests.]`

## P2-06 — Duplicate asynchronous callbacks

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Implementation / TopUpNet integration
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as an integration engineer. TopUpNet first responds with `accepted` and later calls our callback URL with `success` or `failed`. The callback may be delivered more than once. Propose a design that authenticates or validates the callback according to the mock contract, identifies the payment reference, applies a valid result only once, ignores and logs duplicate callbacks, and prevents duplicate ledger entries or notifications. Include tests for duplicate success callbacks and conflicting or late callback results. Do not assume callback delivery is exactly once.

- **AI answer summary:** `[Summarize the actual response.]`
- **Suggestion rejected or fixed:** `[Describe any actual proposal that could process a duplicate callback more than once or create duplicate financial records.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[Reference callback tests, payment reference handling and duplicate-event logs.]`

## P2-07 — Notification failure must not undo a completed payment

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Implementation / Notifications and event-driven architecture
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a distributed-systems engineer. In PayLink, a successful biller confirmation completes the payment. SMS, email, and push notifications are separate delivery operations. A notification provider outage must not reverse or roll back a completed payment. Propose an event-driven approach in which payment completion is recorded reliably and notification delivery can be retried three times before the notification is marked undelivered. Explain how duplicate event delivery is handled. Include tests where payment completes while the SMS provider is unavailable.

- **AI answer summary:** `[Summarize the actual response.]`
- **Suggestion rejected or fixed:** `[Describe any actual suggestion that made notification delivery part of the financial transaction or allowed a notification failure to undo payment completion.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[Reference the provider-outage test and the event/notification retry behavior.]`

## P2-08 — ElectroCo API v2 change isolation

- **Date:** `[YYYY-MM-DD — enter actual date]`
- **Author:** `[Member name]`
- **Stage:** Change request / Biller Integration
- **Tool and model:** `[Actual AI tool and model]`
- **Prompt:**

  > Act as a software architect reviewing a provider API migration. PayLink's ElectroCo API v2 changes request/response field names, represents amounts in piasters instead of pounds, and requires every request to be signed. Propose changes confined to the ElectroCo integration and its configuration. Keep the public biller interface and Payment Processing contract unchanged. Explain where amount conversion and request signing belong, how errors are translated, and how to test the v1-to-v2 behavior. Do not change AquaCo, TopUpNet, wallet, fee, or payment-processing modules unless you can demonstrate that the existing integration boundary is insufficient; explain any such limitation instead of silently broadening the change.

- **AI answer summary:** `[Summarize the actual response.]`
- **Suggestion rejected or fixed:** `[Record any actual suggestion that changed shared payment logic or unrelated biller integrations, or any incorrect amount conversion/signing approach.]`
- **Verdict:** `[Fixed / Rejected / Accepted]`
- **Reason and evidence:** `[List the exact files changed and demonstrate that unrelated modules were not modified.]`
