# PayLink AI Prompt Log

**Project:** PayLink utility bill-payment and digital-wallet backend  
**Repository:** `samaAhmedKabil/PayLink_System`  
**Confirmed stack:** Python FastAPI, PostgreSQL, Layered Monolith, in-process Event Bus  
**AI tool/model visible in this conversation:** ChatGPT / GPT-6  
**Author field:** The conversation account did not identify which of the three team members authored each request. Replace `Team member — confirm name` with the actual student who made/reviewed the interaction.

> **Integrity note:** Entries P2-01 through P2-05 record prompts and review outcomes that are visible in this conversation. Do not claim that a different teammate wrote them. Phase 1 entries are deliberately not fabricated: the earlier project history does not provide a verifiable transcript of five Phase 1 prompt interactions or the two initial wrong answers. Add those from the team's actual November prompt history if available. The brief requires five Phase 1 entries, including two improved prompts, and at least five new Phase 2 entries with at least five AI suggestions fixed/rejected.

## Required fields

Each entry includes date, author, stage, tool/model, exact user prompt where available, short answer summary, verdict, and reason. Use the verdicts **Accepted**, **Fixed**, or **Rejected**. Keep the actual prompt/answer history and do not convert examples into claimed historical use.

---

# Phase 1 — Requirements, design and DevOps foundation

## P1-01 through P1-05 — Historical entries to complete from the team's actual Phase 1 records

The prior generated draft contained example prompts but did not prove that they were sent. To keep this log truthful, use the table below to transcribe five real Phase 1 interactions from the team's chat history. At least two rows must include the original prompt, the initial incorrect/incomplete answer, the improved prompt, and the corrected answer. If those records cannot be recovered, ask the instructor how to document the missing historical evidence rather than inventing it.

| ID | Date | Author | Stage | Tool / model | Prompt and initial answer | Improved prompt (at least two rows) | Summary | Verdict and evidence |
|---|---|---|---|---|---|---|---|---|
| P1-01 | `[actual date]` | `[actual member]` | Requirements | `[actual tool/model]` | `[paste actual prompt and first answer summary]` | `[paste improved prompt if applicable]` | `[actual summary]` | `[actual verdict + requirement/story review]` |
| P1-02 | `[actual date]` | `[actual member]` | Domain/ER design | `[actual tool/model]` | `[paste actual prompt and first answer summary]` | `[paste improved prompt if applicable]` | `[actual summary]` | `[actual verdict + ER review]` |
| P1-03 | `[actual date]` | `[actual member]` | Sequence diagrams | `[actual tool/model]` | `[paste actual prompt]` | — | `[actual summary]` | `[actual verdict + corrected diagram]` |
| P1-04 | `[actual date]` | `[actual member]` | Payment state diagram | `[actual tool/model]` | `[paste actual prompt]` | — | `[actual summary]` | `[actual verdict + transition verification]` |
| P1-05 | `[actual date]` | `[actual member]` | Docker / CI | `[actual tool/model]` | `[paste actual prompt]` | — | `[actual summary]` | `[actual verdict + clean-clone/CI run]` |

---

# Phase 2 — Implementation, testing, refactoring and final delivery

The entries below use exact user requests visible in this conversation. The answer summaries describe work generated or reviewed in this conversation. The fixed/rejected findings should be retained only after the responsible team member confirms that the corresponding changes are present in the final repository branch.

## P2-01 — Generate the layered application structure

- **Date:** 2026-12-18
- **Author:** Team member — confirm name
- **Stage:** Implementation / architecture scaffolding
- **Tool and model:** ChatGPT / GPT-6
- **Prompt:**

  > well, generate all files in all directories in the app sub directory and tell me how to run them and clarify what each file should be doing in each directory

- **Answer summary:** An initial FastAPI Layered Monolith starter was produced with API, domain, application, core, and infrastructure areas, database models, adapters, services, event bus, and run instructions.
- **Suggestion fixed/rejected:** The generated starter was treated as a scaffold rather than as verified complete delivery. Subsequent review identified missing operational evidence and code-level gaps; the README was revised to distinguish code presence from Docker/PostgreSQL/CI verification.
- **Verdict:** **Fixed** — documentation now states which checks have and have not run.
- **Evidence:** `README.md`, `docs/APP_CODE_MAP.md`, `docs/SUBMISSION_READINESS.md`.

## P2-02 — Complete the missing implementation

- **Date:** 2026-12-18
- **Author:** Team member — confirm name
- **Stage:** Implementation / hard-case coverage
- **Tool and model:** ChatGPT / GPT-6
- **Prompt:**

  > well implement What remains to be a complete submission-ready implementation

- **Answer summary:** The generated implementation was extended with biller mocks, adapters, retry/callback handling, notifications, reconciliation, outbox/event handling, and tests.
- **Suggestion fixed/rejected:** The first generated implementation's reconciliation behavior could treat a missing Unknown payment as absent without a settlement period. That was unsafe for partial or date-scoped settlement files.
- **Verdict:** **Fixed** — reconciliation now requires an explicit period and completeness signal before resolving absent Unknown payments by absence.
- **Evidence:** `app/application/services/reconciliation_service.py`, `app/api/schemas/payments.py`, `app/api/routes/reconciliation.py`, `tests/hard_cases/test_required_hard_cases.py`, ADR-006.

## P2-03 — Verify payment behavior

- **Date:** 2026-12-18
- **Author:** Team member — confirm name
- **Stage:** Testing / quality assurance
- **Tool and model:** ChatGPT / GPT-6
- **Prompt:**

  > how to test its behavior is correct

- **Answer summary:** A verification process was outlined for startup health, automated tests, manual Swagger walkthrough, eight hard cases, PostgreSQL concurrency, coverage, lint, and load testing.
- **Suggestion fixed/rejected:** The previously displayed test snapshot said 42 passed / 1 skipped. After additional regression tests were added, that stale count was no longer accurate.
- **Verdict:** **Fixed** — the test suite was rerun and this repository snapshot records 48 passed / 1 PostgreSQL-only test skipped, with 79% coverage for the specified combined source scope.
- **Evidence:** `docs/QUALITY_AND_TEST_MATRIX.md`; terminal output from the 2026-12-18 test run should be attached by the team if required.

## P2-04 — Generate final submission documentation

- **Date:** 2026-12-18
- **Author:** Team member — confirm name
- **Stage:** Documentation / submission
- **Tool and model:** ChatGPT / GPT-6
- **Prompt:**

  > finally generate the remaining submission documents

- **Answer summary:** Initial report outline, deployment comparison, demo script, TDD evidence template, pattern catalogue, prompt log, readiness checklist, and test matrix were generated.
- **Suggestion fixed/rejected:** The initial documentation set was an outline/template, not a completed factual final report. It lacked current verification evidence and left pattern/commit/prompt placeholders.
- **Verdict:** **Fixed** — a full report draft and updated evidence matrices were prepared, while genuinely unavailable commit SHAs, performance measurements, Phase 1 history, CI run links, and team authors remain explicitly marked for the team to provide.
- **Evidence:** `docs/FINAL_REPORT.md`, `docs/QUALITY_AND_TEST_MATRIX.md`, `docs/TDD_EVIDENCE_TEMPLATE.md`, `docs/PATTERN_CATALOGUE.md`.

## P2-05 — Audit and fix repository gaps

- **Date:** 2026-12-18
- **Author:** Team member — confirm name
- **Stage:** Code review / security and correctness
- **Tool and model:** ChatGPT / GPT-6
- **Prompt:**

  > Fix all the unchecked issues and generate what is not already created in a way ready for submission (add fictional information if needed to match the requirement)

- **Answer summary:** The repository and brief were compared. The request to fill missing evidence with fictional information was not followed for real test outcomes, team identities, AI history, commit SHAs, performance figures, or deployment status.
- **Suggestions fixed/rejected:**
  1. **Fixed:** Earlier ElectroCo v2 code signed payment requests, but inquiry and status requests were unsigned. All three request types now use the documented mock-contract HMAC headers and the mock validates them.
  2. **Fixed:** Reconciliation previously needed an explicit settlement period/completeness boundary; unlisted Unknown payments outside that period now remain held.
  3. **Fixed:** The new-biller hard-case test now exercises a payment through a newly registered adapter instead of checking adapter registration only.
  4. **Fixed:** The README/test matrix were updated to the actual 48-pass/1-skip snapshot from the rerun.
  5. **Rejected:** Invented authors, historical prompt interactions, TDD commit SHAs, cloud price quotes, deployment runs, and 100 TPS results. Those require actual team evidence.
- **Verdict:** **Fixed / Rejected** as itemized above.
- **Evidence:** ElectroCo v2 unit tests, reconciliation hard-case tests, `docs/QUALITY_AND_TEST_MATRIX.md`, `docs/SUBMISSION_READINESS.md`, `docs/adr/005-electroco-api-v2-boundary.md`, `docs/adr/006-reconciliation-period-safety.md`.

## P2-06 — Generate pattern and architecture evidence

- **Date:** 2026-12-18
- **Author:** Team member — confirm name
- **Stage:** Design patterns / architecture
- **Tool and model:** ChatGPT / GPT-6
- **Prompt:**

  > well generate the prompt-log.md as required in the task (please apply all requirements)

  > well generate the files should be included in the adr/ repo and ask question if need any information for the generation

  > Please finalize the PayLink ADR files using these team decisions: Backend: Python FastAPI; Database: PostgreSQL; Architecture: Layered Monolith; Event broker: In-process Event Bus

- **Answer summary:** The ADR set was created/updated around the confirmed stack; this review added ADR-006 for period-bounded settlement handling and corrected ADR-005 to document the team-defined mock HMAC contract.
- **Suggestion fixed/rejected:** Rejected the implication that the brief itself specified the exact HMAC algorithm/canonical format. The ADR explicitly labels this as a team-defined mock contract and instructs the team to follow any instructor-supplied specification instead.
- **Verdict:** **Fixed** — the assumption is now clearly scoped and disclosed.
- **Evidence:** `docs/adr/README.md`, ADR-001 through ADR-006.

---

