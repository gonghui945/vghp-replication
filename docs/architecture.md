# Protocol and replication architecture

The protocol separates three operations. Proposers infer an answer, verifiers check evidence, and a contract records the outcome. The task policy defines valid answers and witnesses before inference begins. Sources and witnesses remain available off-chain.

![VGHP roles and data exchange](figures/vghp-architecture.png)

| Component | Responsibility |
| --- | --- |
| Requester | Fixes the admitted proposers, input and policy hashes, bond, deadlines and both decision thresholds at task creation. |
| Registrar | Manages verifier eligibility. Registration after task creation cannot enlarge that task's pool. Removing a verifier can affect availability. |
| Proposer | Commits to an answer and evidence hash, then reveals the matching opening. A positive answer supplies a witness for inspection. |
| Verifier | Checks a specific revealed witness against the agreed task input and policy. Eligible verifiers contribute at most one positive attestation each and can reject individual submissions. |
| Commitment contract | Records proposals and verdicts, applies the thresholds, and settles bonds at the permitted time. |
| Review process | Uses a separate mandate to resolve escalated cases. |

## Deadlines and decision order

![Protocol timeline. Commit ends at t-c, reveal ends at t-r, and verification ends at t-v. An early YES may be recorded after t-r. Remaining decisions and settlement take place at or after t-v.](figures/vghp-timeline.png)

Reveal and verification overlap. At or after the reveal deadline, anyone can finalize **YES** once the claim has at least the required number of distinct eligible verifier attestations. At the verification deadline, an open task takes the first applicable outcome.

1. Finalize **YES** if the positive attestation threshold has been met.
2. Finalize **NO** if the negative proposer quorum has been met.
3. Escalate the task. Any subsequent review proceeds under a separate mandate.

An early **YES** closes new attestations. Rejections can still be registered until the verification deadline. Bond settlement requires both a terminal outcome and the end of verification. The implementation is [VGHPCommitV5.sol](../code/contracts/VGHPCommitV5.sol).

Positive attestations may count toward the same claim even if they cite different witnesses. A valid claim and the validity of a particular stored witness are separate properties. A participant who needs a specific witness should retrieve it and check it against the task's input and policy. The protocol depends on sound checking, evidence availability, independent operators, timely ledger inclusion and an available verifier quorum.

## Replication flow

~~~mermaid
flowchart TD
    Source["Pinned source snapshot and archived edits"] --> Inputs["Hash-verified inputs"]
    Inputs --> Scoring["Evidence scoring"]
    Answers["Recorded proposer batches"] --> Scoring
    Scoring --> Panel["Panel and rule-level tables"]
    Plan["Archived replay plan"] --> EVM["Local EVM execution"]
    EVM --> Compare["Rule and contract comparison"]
~~~

- [restore_inputs.py](../code/restore_inputs.py) reconstructs and verifies the 300 source inputs.
- [20_panel.py](../code/20_panel.py) scores the retained responses and regenerates individual and matched group comparisons.
- [16b_replay_onchain_v5.js](../code/16b_replay_onchain_v5.js) executes the recorded replay plan on a local EVM using supplied verifier verdicts. [17b_replay_compare_v5.py](../code/17b_replay_compare_v5.py) regenerates the comparison tables from the resulting records.
- [07_theory.py](../code/07_theory.py) compares analytic risks with Monte Carlo estimates and evaluates the choice of quorum.

The architecture and timeline images reproduce the manuscript's protocol figures. Their editable LaTeX sources are included in [figures/](figures). From that directory, compile with `pdflatex <name>.tex` and render with `pdftocairo -png -r 210 -singlefile <name>.pdf <name>`.

