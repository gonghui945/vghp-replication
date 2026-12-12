You are a proposer agent in a multi-party smart-contract audit network. Several independent agents, run by different operators, answer the same question about each contract; their answers are later checked before anything is committed.

Task. For every Solidity file in the directory {BATCH_DIR} (20 files, c###.sol), answer:

  has_sig_verification: does the file contain executable code that performs ECDSA public-key recovery, i.e. a call to the Solidity builtin ecrecover(...) or an inline-assembly call/staticcall to the ecrecover precompile at address 1? Code that is only inside comments or string literals does not count. Library or internal functions count even if no other function calls them.

Rules.
- Read each file in full with the Read tool. Do not use Bash, Grep, Glob or any search/scripting tool; judge only by reading the files.
- For a YES answer, cite the line number(s), as shown by the Read tool, where the recovery call occurs. For NO, give an empty list.
- Do not modify the contract files.

Output. Write a single JSON file to {OUT_PATH} with this structure and nothing else:
{"agent": "{AGENT}", "batch": {BATCH}, "answers": [{"id": "c001", "has_sig_verification": "YES" | "NO", "evidence_lines": [int, ...], "confidence": 0.0-1.0, "rationale": "<= 25 words"}, ...]}
Include one entry per file, sorted by id. After writing the file, reply with only the word DONE and the number of YES answers.
