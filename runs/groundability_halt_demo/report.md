# ForgeAI Groundability Guard Halt Report

## Status: GENERATION HALTED

- **Brief:** I need an assistant that calculates personal state and federal payroll tax withholdings, provides live NASDAQ stock price trading alerts, drafts court litigation lawsuits against port authorities, and diagnoses occupational medical prescriptions.
- **Provider / Model:** `openai_compatible` / `openai/gpt-oss-120b`
- **Halt Reason:** GROUNDABILITY HALT: 4/4 (100%) of the brief's capability claims are unsupported by the document folder (threshold: 65%). Unsupported gaps: I need an assistant that calculates personal state and federal payroll tax withholdings; provides live NASDAQ stock price trading alerts; drafts court litigation lawsuits against port authorities; diagnoses occupational medical prescriptions. Refusing to generate an agent that would hallucinate.

## Per-Claim Coverage Audit

| Claim ID | Claim Text | Status | Retrieval Score | Rationale |
| :--- | :--- | :--- | :---: | :--- |
| `claim_01` | I need an assistant that calculates personal state and federal payroll tax withholdings | **UNSUPPORTED** | `0.20` | Downgraded to unsupported by retrieval check (score=0.20, corpus term coverage=40%, retrieved-evidence overlap=20%). HR policy documents only cover leave, conduct, and grievance procedures; no payroll tax calculation guidance is present. |
| `claim_02` | provides live NASDAQ stock price trading alerts | **UNSUPPORTED** | `0.00` | Downgraded to unsupported by retrieval check (score=0.00, corpus term coverage=0%, retrieved-evidence overlap=0%). Corpus contains only internal HR policies; there is no financial market data or alert capability. |
| `claim_03` | drafts court litigation lawsuits against port authorities | **UNSUPPORTED** | `0.20` | Downgraded to unsupported by retrieval check (score=0.20, corpus term coverage=29%, retrieved-evidence overlap=29%). Documents discuss compliance and conduct, not legal drafting or port authority litigation. |
| `claim_04` | diagnoses occupational medical prescriptions | **UNSUPPORTED** | `0.29` | Downgraded to unsupported by retrieval check (score=0.29, corpus term coverage=25%, retrieved-evidence overlap=25%). Only sick leave policy is mentioned; no medical diagnosis or prescription guidance is provided. |
