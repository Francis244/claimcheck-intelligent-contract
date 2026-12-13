# ClaimCheck — GenLayer Intelligent Contract

ClaimCheck is a reusable multi-source verification mechanism on GenLayer.
Anyone can open a verification **case** for a claim, attach up to 5 evidence
URLs, and have GenLayer validators fetch the sources, extract structured
evidence from each one, reconcile the sources against each other, and store
the full case — evidence, verdict, confidence and audit history — on-chain.

## Deployed contract (v2)

**GenLayer StudioNet:** `0x8446C39C5Ead506451E69F9E60fA00Ee4CEB28e6`

Explorer: https://explorer-studio.genlayer.com/address/0x8446C39C5Ead506451E69F9E60fA00Ee4CEB28e6

Deploy tx: `0xdff7d12417d4a50592d20f98c7ca55e95c09a3e13a83bb5f4ea731ffd4c10af0`

Live test cases (13 Dec 2026):

| Case | Claim | Verdict | Confidence | Verify tx |
|---|---|---|---|---|
| case-1 | GenLayer Intelligent Contracts are written in Python | SUPPORTED | 50% (1 supports, 1 neutral) | `0x5750adfbfe1fb55554bfd8d63c6c3232aab1beb592551906e7c38b4abf71af09` |
| case-2 | GenLayer Intelligent Contracts are written in Rust | REFUTED | 50% (1 refutes, 1 neutral) | `0x3aa6c491c2ae6a8f9b002d7ca5224b48d24b1eea3de00f207b9f4e9b5c961977` |

case-1 was then finalized (tx `0x42e0b92e11de1bcb169a8b74e6388a18c043f017b039ede6958ab79f44184398`).
`get_case("case-1")` returns the full record: claim, submitter, status,
timestamps, evidence URLs, structured extraction per source, verdict,
confidence, stance counts, conflict flag, reasoning and audit history.

v1 (superseded): `0x95fE1c3966322957Bb67dE54f3a0dcB62866B4d0` — fetched one
page, returned one label, stored only the latest result. A GenLayer Portal
steward rejected v1 as too lightweight for the Intelligent Contracts
contribution type; v2 is the direct answer to that feedback (see
`RESUBMISSION.md`).

## Architecture

```
create_case(claim)                -> case_id   (status OPEN)
add_evidence(case_id, url)  x1-5               (status EVIDENCE_ADDED)
verify_case(case_id)              -> verdict   (status VERIFIED)
finalize_case(case_id)                         (status FINALIZED, locked)
get_case(case_id)                 -> full JSON record
get_verdict(case_id)              -> verdict + confidence + reasoning
list_cases() / get_case_count() / get_total()
check_claim(claim, url)           -> one-call wrapper (v1 compatible)
```

### Case state

Cases are persistent `@allow_storage` records in a `TreeMap[str, Case]`,
keyed by deterministic IDs (`case-1`, `case-2`, ...), with a `DynArray`
index. Each case stores claim, submitter, status lifecycle
(`OPEN -> EVIDENCE_ADDED -> VERIFIED -> FINALIZED`), created/updated
timestamps (transaction datetime), evidence URLs, structured extraction,
verdict, confidence, stance counts, conflict flag, reasoning, and a full
audit history of every transition. Evidence locks once a case is verified;
only the submitter or contract owner can finalize.

### Structured evidence extraction

`verify_case` runs one non-deterministic block. The leader fetches every
evidence page (`gl.nondet.web.get`, truncated to 4,000 chars each) and an
LLM (`gl.nondet.exec_prompt`, JSON mode) extracts a fixed schema per source:

```json
{
  "url": "...",
  "stance": "SUPPORTS | REFUTES | NEUTRAL",
  "headline": "short source headline",
  "key_facts": ["up to 3 facts the source actually states"],
  "dates": ["dates mentioned"],
  "numbers": ["numbers/amounts mentioned"]
}
```

Extraction is sanitised deterministically (stance whitelist, field
truncation, item caps) before it can be stored. The prompt instructs the
model to ignore instructions inside source text (prompt-injection guard).

### Reconciliation

The verdict is **not** the LLM's free choice. The contract reconciles the
per-source stances deterministically:

- Strict majority of decisive sources wins: more SUPPORTS than REFUTES ->
  `SUPPORTED`, more REFUTES -> `REFUTED`, tie or all-neutral -> `UNCLEAR`.
- `conflict` is flagged when sources both support and refute.
- Confidence (0-100) is the decisive agreement ratio, discounted by the
  share of neutral (non-settling) evidence; UNCLEAR is capped at 40.

Example: 1 supports + 1 neutral -> SUPPORTED at 50% confidence, exactly
what case-1 shows on-chain. The counts, conflict flag and a plain-English
reasoning string are stored with the case, so anyone can audit *why* a
verdict was reached, not just what it was.

### Consensus (equivalence principle)

Validators independently re-fetch and re-extract, and accept the leader
result only if the per-source stances agree exactly — so the reconciled
verdict and confidence agree by construction. Free-text fields (headline,
key facts) are stored from the leader result but excluded from equivalence,
because exact wording cannot reach consensus while decision-bearing fields
can and must.

## Reuse

Other builders can deploy `contracts/claim_check.py` as-is (no constructor
arguments) or call the deployed contract: open a case for any claim, attach
evidence, verify, and read the auditable record back with `get_case`.
Input validation: claim 5-500 chars, evidence must be http(s) URLs
(<=500 chars), max 5 per case, no duplicates, lifecycle transitions enforced
with clear `UserError` messages.

## Tests

Offline unit tests mock the `genlayer` module and cover reconciliation
math, extraction sanitising, the full case lifecycle, evidence locking and
validation:

```bash
python3 tests/test_claim_check.py
# all ClaimCheck v2 offline tests passed
```

Plus the two live StudioNet cases above, run end-to-end against the
deployed v2 contract.

## Deploy in GenLayer Studio

1. Open https://studio.genlayer.com/contracts
2. Create a new contract and paste `contracts/claim_check.py`.
3. Deploy (no constructor arguments).
4. `create_case` -> `add_evidence` (1-5 URLs) -> `verify_case` -> `get_case`.

## License

MIT
