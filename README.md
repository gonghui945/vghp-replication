# Verifier-Gated Harness Protocol (VGHP)

Research code and data for *No Single Orchestrator: A Verifier-Gated Harness Protocol for Trust-Minimized Coordination of Decentralized AI Agents*, by Hui Gong and Francesca Medda (manuscript v0.9).

VGHP helps independent organisations decide which findings from their AI agents enter a shared record. Agents propose claims and cite evidence. Independent verifiers check the cited evidence off-chain. A commitment contract applies the agreed deadlines and thresholds, finalizes the answer or records an escalation. Any subsequent institutional action remains subject to its own authorisation.

## Architecture

![VGHP roles and authority. The requester fixes the task. The registrar manages verifier eligibility. Proposers provide evidence to verifiers off-chain. Proposals and verifier votes go to the commitment contract, which records a binding answer or an escalation.](docs/figures/vghp-architecture.png)

In the evaluated protocol, a **YES** requires a quorum of verifier attestations. A **NO** requires a quorum of negative proposer reveals after the evidence deadline. If neither condition is met, the task ends in an escalation. Any follow-up review operates under a separate mandate. See [Protocol and replication architecture](docs/architecture.md) for the timing diagram, decision order, trust assumptions and component links.

## Evaluation

The six-model panel contains Claude Haiku, Sonnet and Opus 5.5, GPT-6.2 Sol and Astra, and GPT-6.3 Astra. The archived 108 proposer batches contain 2,160 responses. A response to T1 includes a source-level signature-recovery label and, for a positive claim, a line citation. T2 asks for a static call path to a recovery site from a public or external entry.

| Condition | Inputs | Purpose |
| --- | ---: | --- |
| T1 benchmark | 180 | Check whether a file contains ECDSA public-key recovery. Compare commitment rules with an exact reference under the task definition. |
| Peer-message exposure | 60 of the 180 | Test shared peer notes and the effect of assigning the same opposing answer to two slots. |
| T1 extension | 80 additional | Examine misleading strings, flags, identifier names and uncalled helpers. This group contains 70 transformed files and 10 controls. |
| T2 call paths | 40 additional | Measure evidence discovery and check the effect of missed or invalid paths. |

On the 60-file peer subset, majority voting made 60 wrong decisions with two copies of the opposing answer. VGHP made 23 correct decisions and escalated 37 tasks. On the 70 transformed extension files, VGHP made zero to two wrong decisions per rotation of the remaining proposer. On T2, all models reported that a path existed and 235 of 240 paths passed the checker. In the two-negative-vote condition, each missed path became a false negative. The separate archived EVM study matched the rules on all 4,520 executions across 42 configurations. The six-model rotations were evaluated using the rules, while the archived EVM configurations use the recorded replay plan.

## Reproduce the tables

Run the following from the repository root with Python 3. The last command requires NumPy. The archived verification used NumPy 1.26.4.

~~~sh
python3 -B code/restore_inputs.py
python3 -B code/20_panel.py
python3 -I code/17b_replay_compare_v5.py results/replay_v5/onchain_replay_v5_raw.json results/tables/onchain_replay_v5
python3 -I code/07_theory.py . 200000 11
~~~

The first command restores all 300 benchmark inputs with the archived edits and verifies the upstream and final SHA-256 for each file. To work offline, add `--sources /path/to/smartbugs-wild/contracts` using the pinned snapshot. The remaining commands use the retained model answers and EVM records. They require no live LLM calls. For a fresh local EVM replay, install the Node dependencies from [the lockfile](code/package-lock.json) using `npm ci` in `code/`, then follow [the experiment record](EXPERIMENT_v0.9.md).

## Find the materials

| Material | Path |
| --- | --- |
| Protocol roles, timing, decision rule and replication flow | [Architecture guide](docs/architecture.md) |
| Run history, model settings and deviations | [Experiment record](EXPERIMENT_v0.9.md) |
| Solidity commitment and voting contracts | [code/contracts/](code/contracts) |
| Prompt templates and reconstructed launch notes | [code/prompts/](code/prompts) |
| Input manifests, hashes, authored edits and T2 call graphs | [data/processed/](data/processed) |
| Model batch index, graded responses and aggregated results | [results/tables/panel/](results/tables/panel) |
| Replay plan and archived EVM records | [results/replay/](results/replay) and [results/replay_v5/](results/replay_v5) |
| Corpus provenance and upstream licence notice | [data/raw/](data/raw) |

The original source snapshot is SmartBugs-Wild commit [91ec17573d3e0f42cc7d4a6d2883b941901c26e5](https://github.com/smartbugs/smartbugs-wild/tree/91ec17573d3e0f42cc7d4a6d2883b941901c26e5). Individual contracts retain their original licences under the upstream [licence notice](https://github.com/smartbugs/smartbugs-wild/blob/91ec17573d3e0f42cc7d4a6d2883b941901c26e5/README.md#license). The restoration script fetches those source files from upstream. The repository stores the provenance, checksums and authored edits.

