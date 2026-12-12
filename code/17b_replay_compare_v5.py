"""Step 17b (v0.7): as step 17, for the replay on VGHPCommitV5 (16b_replay_onchain_v5.js). Compare the on-chain replay with the Python rule outcomes (15_replay_plan.py).
For every configuration: tasks, tasks where the contract decided as the rule function did, unsafe commitments (a final
label different from the ground truth) and escalations, both on chain and from the rule, mean gas per task, penalties
collected, and, for FinalYes tasks, whether the witness recorded on chain was a valid one.
Usage: python3 -I 17b_replay_compare_v5.py <onchain_replay_raw.json> <out_prefix>   -> <out_prefix>.csv / .json
"""
import csv, json, sys

raw = json.load(open(sys.argv[1]))
rows = []
for c in raw['results']:
    T = c['tasks']; n = len(T)
    unsafe = lambda key: sum(t[key] is not None and t[key] != t['label'] for t in T)
    esc = lambda key: sum(t[key] is None for t in T)
    mism = [t['id'] for t in T if t['onchain'] != t['expected']]
    fy = [t for t in T if t.get('phase') == 'FinalYes']
    rows.append(dict(
        table=c['table'], config=c['config'], dataset=c['dataset'], contract=raw.get('contract', 'VGHPCommitV4') if c['rule'] == 'vghp' else 'VoteBaseline',
        verifiers=c['verifiers'] if c['rule'] == 'vghp' else '', n=n, match=n - len(mism),
        unsafe_rule=unsafe('expected'), unsafe_onchain=unsafe('onchain'),
        esc_rule=esc('expected'), esc_onchain=esc('onchain'),
        unsafe_rate=round(unsafe('onchain') / n, 3), esc_rate=round(esc('onchain') / n, 3),
        final_yes=len(fy) if c['rule'] == 'vghp' else '', final_yes_invalid_witness=sum(not t['witness_valid'] for t in fy) if c['rule'] == 'vghp' else '',
        penalties_eth=round(sum(sum(t.get('penalties_eth', [])) for t in T), 2) if c['rule'] == 'vghp' else '',
        gas_per_task=c['gas_per_task'], mismatched=';'.join(mism)))
keys = list(rows[0])
with open(sys.argv[2] + '.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)
summary = dict(configurations=len(rows), tasks=sum(r['n'] for r in rows), matched=sum(r['match'] for r in rows),
               all_match=all(r['match'] == r['n'] for r in rows), contract=raw.get('contract', 'VGHPCommitV4'), ganache=raw['ganache'], solc=raw['solc'], rows=rows)
json.dump(summary, open(sys.argv[2] + '.json', 'w'), indent=1)
for r in rows:
    print(f"{r['table']:16} {r['config']:72} {r['match']:>3}/{r['n']:<3} unsafe {r['unsafe_onchain']:>3} (rule {r['unsafe_rule']:>3})"
          f" esc {r['esc_onchain']:>3} (rule {r['esc_rule']:>3}) gas/task {r['gas_per_task']:>9,} {('inv-wit ' + str(r['final_yes_invalid_witness'])) if r['final_yes_invalid_witness'] else ''}")
print(f"{summary['matched']}/{summary['tasks']} tasks in {summary['configurations']} configurations decided identically; all_match={summary['all_match']}")
