# VGHP v0.9 replication record · 12 December 2026

## Scope and inputs

The manuscript uses a single task-based panel. The six entries are Claude Haiku 5.5 (haiku), Sonnet 5.5 (sonnet), Opus 5.5 (opus), GPT-6.2 Sol (sol), GPT-6.2 Astra (astra), and GPT-6.3 Astra (astra63). The original Claude Code and 10 December Codex outputs remain in their original locations. The 12 December sessions use identifiers gpt-6.2-sol, gpt-6.2-astra, and gpt-6.3-astra with reasoning effort xhigh.

Each session received one group of 20 files with no conversation fork. Only the sources and, for exposure, notes.txt were staged in the assigned batch directory. Reading restrictions were instructions in a shared workspace. The prompt templates are in code/prompts/panel_codex.json. The T1 files use c001 through c180, exposure uses batches 4 through 6 from T1, round 3 uses c181 through c260, and the T2 files use t2_01 through t2_40. Braced fields in the templates identify the batch number, input directory, first and last identifiers, file range and answer path. For peer exposure copy the corresponding batch notes from data/processed/peer_notes. Original prompt versions and the reconstructed historical exposure instruction are preserved in code/prompts.

| Condition | Files per model | Archived sessions | Additional sessions retained |
| --- | ---: | ---: | ---: |
| T1 | 180 | 27 | 27 |
| Exposure | 60 | 9 | 9 |
| Round 3 | 80 | 20 | 4 |
| T2 | 40 | 6 | 6 |
| Total | 360 | 62 | 46 |

The 60 exposure observations reuse files from the 180-file benchmark. The three original message-generation sessions are outside the proposer counts. The initial 12 excluded Claude Code runs remain under results/runs_round3_attempt1. The eight retained GPT-6.2 round 3 sessions use their original records. Their reasoning settings and historical client build were not captured. The December 12 launcher specified the model and effort. The experiment archive has no independent measurement of the Codex build or lower-level service routing.

The first sol_t2_2 session stopped on an automated content flag before returning an answer file. A fresh session (sol_t2_2_index) was scoped to reading static declarations and calls. Its response contained the 20 identifiers, decisions and line paths and omitted optional narrative fields. The returned JSON was saved from the completion message. Other completed sessions wrote directly to results/panel_runs. All retained answers use the same scoring fields. No answer was selected on the basis of its score.

## Regeneration

First restore and verify the original input snapshots using `python3 -B code/restore_inputs.py` as described in the README. From the project root, run the following using Python 3. The panel step needs the raw JSON files, the original replay plan, the processed data and the labelling and tokenization modules.

```sh
python3 -B code/20_panel.py
python3 -I code/17b_replay_compare_v5.py results/replay_v5/onchain_replay_v5_raw.json results/tables/onchain_replay_v5
python3 -I code/07_theory.py . 200000 11
```

The last command uses NumPy. The verified run used NumPy 1.26.4. The first command uses only Python's standard library. The second command rechecks the archived execution records. The EVM driver used for the archived run is code/16b_replay_onchain_v5.js. To repeat the local contract experiment with the installed dependencies from code/package-lock.json, use a separate copy of the package and a new output path. The command below starts its own local chain and uses the archived proposal plan.

```sh
node code/16b_replay_onchain_v5.js code/contracts results/replay/plan.json results/replay_v5/new_replay.json
python3 -I code/17b_replay_compare_v5.py results/replay_v5/new_replay.json results/tables/new_replay
```

- data/processed/panel_inputs.csv identifies the exact source and peer-note hashes for the 360 file-condition entries.
- results/tables/panel/runs.csv lists all 108 retained batch files with their SHA-256 digests. answers.csv contains 2,160 graded responses. summary.csv reports results by condition and model. For T2, use valid for path discovery. A correct positive label alone does not certify a path.
- t1_clusters.csv gives the 144 connected components using the round 3 tokenizer and a Jaccard threshold of 0.8.
- matched.csv and matched_summary.csv rotate each observed proposer in the remaining slot next to a fixed pair from results/replay/plan.json. The fixed inputs are two opposite labels on T1, two copies of an adversarial message on the exposure subset, two followers on the 70 manipulated round 3 files and two negative answers on T2.
- committees.csv reports the 20 combinations of three distinct recorded proposers for each condition. All 20 groups were correct under both rules on every input. The paper restricts the round 3 group comparison in Table 12 to the 70 modified files. The archive includes all 80 in the group totals.
- Table 11 uses the original ablation.csv. C1-V labels the centralized verified harness. Table 14 uses the original 4,520 executions. The all-triples and rotating-proposer calculations do not add EVM executions.
- The cost optimizer in code/07_theory.py compares full-precision losses before rounding. At n = 7, f = 0, error probability 0.1 and cost ratio 10, thresholds 4 and 5 both minimize the loss at 0.02728. Both rows carry optimal = 1. The other optimization rows and the simulation tables reproduced the archived values.

