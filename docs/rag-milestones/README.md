# SupplyShieldAI RAG Milestone Records

This directory is the implementation record for RAG 9.3 through RAG 10.0.
Each milestone file is updated in the same work session as its code and test
changes. It explains what was required, what changed, why it changed, where it
lives, how it was verified, and what benefit it provides.

## Records

| Milestone | Record | Status |
| --- | --- | --- |
| RAG 9.3 | [Evidence extraction and validation](RAG-9.3-EVIDENCE-EXTRACTION-AND-VALIDATION.md) | VERIFIED |
| RAG 9.4 | [Deterministic recovery evaluation](RAG-9.4-DETERMINISTIC-RECOVERY-EVALUATION.md) | VERIFIED |
| RAG 9.5 | [RAG retrieval integration](RAG-9.5-RAG-RETRIEVAL-INTEGRATION.md) | VERIFIED |
| RAG 9.6 | [Evidence-backed explanations and API](RAG-9.6-EVIDENCE-BACKED-EXPLANATIONS-AND-API.md) | VERIFIED |
| RAG 9.7 | [Testing and real-data validation](RAG-9.7-TESTING-AND-REAL-DATA-VALIDATION.md) | VERIFIED |
| RAG 9.8 | [Production readiness](RAG-9.8-PRODUCTION-READINESS.md) | VERIFIED |
| RAG 9.9 | [Integration and reliability](RAG-9.9-INTEGRATION-AND-RELIABILITY.md) | VERIFIED |
| RAG 10.0 | [End-to-end architecture and validation](RAG-10.0-END-TO-END-ARCHITECTURE.md) | VERIFIED |

The cross-milestone requirements and their current state are maintained in the
[requirements register](REQUIREMENTS-REGISTER.md).

## Update workflow

1. Review the requirements register before changing code.
2. Update the relevant milestone record before implementation when scope or
   acceptance criteria change.
3. Record implementation decisions and affected files in the same session as
   the code change.
4. Record every verification command and its actual result. Never record a
   test as passed without executing it.
5. Update the requirements register and the main project roadmap after the
   milestone reaches a new status.
6. Keep deferred RAG 9.8–10.0 extensions separate from verified behavior and
   approved business rules.

Status values use the project convention: `PLANNED`, `IN_PROGRESS`,
`IMPLEMENTED`, `VERIFIED`, `BLOCKED`, and `DEPRECATED`.

No credentials, tokens, private document contents, or environment secrets may
be stored in these records.
