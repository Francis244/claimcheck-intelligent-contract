# ClaimCheck Intelligent Contract — Resubmission (after rejection)

Rejection received 13 Dec 2026:
"The contract currently fetches one supplied page, asks an LLM for a label,
and stores the latest result. This is too lightweight for this contribution
type. A resubmission should add a substantive reusable verification
mechanism, such as structured evidence extraction and reconciliation with
meaningful case state."

This resubmission is a corrected contribution (not an appeal). v2 answers
each point of the feedback directly.

## Title (paste into Portal)

ClaimCheck — multi-source verification Intelligent Contract

## Description (paste into Portal)

I took the steward feedback and rebuilt ClaimCheck properly. The first
version fetched one page, asked an LLM for one label, and only stored the
latest result. That was too light, so I changed the whole design.

Now ClaimCheck is a reusable verification registry. Anyone can open a case
for a claim and attach up to 5 evidence links. Each case is stored on-chain
with its own ID, submitter, timestamps, status (open, evidence added,
verified, finalized) and a full history of everything that happened to it.

When you verify a case, validators fetch every evidence page and extract
structured evidence from each source: its stance on the claim (supports,
refutes or neutral), headline, key facts, dates and numbers. The contract
then reconciles the sources itself — it counts agreement and conflict
between sources and works out the verdict and a confidence score from the
evidence, instead of just taking one label from the LLM. The extraction,
counts, conflict flag and reasoning are all stored with the case, so anyone
can audit why a verdict was reached.

Validators only accept the result if their own extraction agrees on every
source's stance, so the reconciled verdict is agreed by consensus.

It is already deployed and tested live on StudioNet with two full cases:
one claim came back SUPPORTED and the opposite claim came back REFUTED,
each with two evidence sources. Other builders can reuse it as-is: open a
case, add evidence, verify, and read the full record back.

## Evidence to attach

- GitHub repo: https://github.com/Francis244/claimcheck-intelligent-contract
- Contract file: https://github.com/Francis244/claimcheck-intelligent-contract/blob/main/contracts/claim_check.py
- Deployed v2 contract (StudioNet): 0x8446C39C5Ead506451E69F9E60fA00Ee4CEB28e6
- Explorer: https://explorer-studio.genlayer.com/address/0x8446C39C5Ead506451E69F9E60fA00Ee4CEB28e6
- Deploy tx: 0xdff7d12417d4a50592d20f98c7ca55e95c09a3e13a83bb5f4ea731ffd4c10af0
- Case-1 verify tx (SUPPORTED): 0x5750adfbfe1fb55554bfd8d63c6c3232aab1beb592551906e7c38b4abf71af09
- Case-2 verify tx (REFUTED): 0x3aa6c491c2ae6a8f9b002d7ca5224b48d24b1eea3de00f207b9f4e9b5c961977

## How a steward can test it

1. Open the deployed contract in GenLayer Studio / explorer (address above).
2. Read `get_case("case-1")` and `get_case("case-2")` — full records with
   extraction, reconciliation counts, confidence and history.
3. Or run a fresh case: `create_case(claim)`, `add_evidence(case_id, url)`
   (1-5 times), `verify_case(case_id)`, then `get_verdict(case_id)`.
