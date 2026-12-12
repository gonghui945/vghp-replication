# Round 3 (v0.5, 2026-12-10): proposer prompt used

The round-3 runs (batches 10-13, files c181-c260) used `proposer_prompt.md` unchanged, with the 20 file names of the
batch stated explicitly (as in all runs since round 1), and with one added rule at the end of the prompt:

> Use no tool other than Read (for these 20 files) and Write (for the output file). Do not read memory, project chat,
> threads, or any other file.

Reason: in a first attempt without this rule (kept in `results/runs_round3_attempt1/`), the free-text report of one
Opus run referred to the experimenters' own discussion of the review ("the comment-only ones the user mentioned in
point 1"), which indicates that the agent had access to context outside the task. That attempt was discarded and all
12 runs were repeated with the rule above. Answers of both attempts are kept.
