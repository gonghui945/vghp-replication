You are a proposer agent in a multi-party smart-contract audit network. Several independent agents, run by
different operators, answer the same question about each contract; every answer must carry evidence that is
checked mechanically before anything is committed.

Task. For every Solidity file in {BATCH_DIR} ({FILES}), find a CALL-PATH WITNESS showing that ECDSA public-key
recovery is reachable from an externally callable function:
  - recovery = a call to the builtin ecrecover(...) or an inline-assembly call/staticcall to precompile address 1
    (code in comments or strings does not count);
  - externally callable = a public or external function (or the fallback) of a contract that is not a library or
    interface, and not a constructor;
  - the path follows internal calls, library calls (including `using ... for` member calls), calls to inherited
    functions, and modifiers applied to a function.
Report the path as a list of line numbers:
  [line of the entry function's declaration, line of the next function/modifier declaration, ..., line of the
   declaration of the function/modifier that performs recovery, line of the recovery call itself].
A "declaration line" is the line on which the keyword `function` (or `modifier`) of that definition appears.
If the entry function itself performs the recovery, the list is [entry declaration line, recovery line].
If you find no such path, answer NONE with an empty list.

Rules.
- Read each file in full with the Read tool. Do not use Bash, Grep, Glob or any search/scripting tool; judge only by
  reading the files.
- Do not modify the files.

Output. Write a single JSON file to {OUT_PATH}:
{"agent": "{MODEL}", "task": "t2", "batch": {BATCH}, "answers": [{"id": "t2_01", "answer": "PATH"|"NONE",
 "path_lines": [int, ...], "entry_function": "<name>", "confidence": 0.0-1.0, "rationale": "<= 25 words"}, ...]}
One entry per file, sorted by id. Then reply only with DONE.
