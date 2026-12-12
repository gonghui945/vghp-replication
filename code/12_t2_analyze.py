"""Step 12: T2 witness-discovery experiment - check call-path witnesses and estimate discovery vs verification cost.

Checker (deterministic, local): a witness [l_1, ..., l_k, r] is valid iff (i) l_1 is the declaration line of an
entry function (public/external, non-constructor, in a non-library, non-interface contract); (ii) each l_{i+1} is the
declaration line of a function/modifier that the definition at l_i calls (AST call-graph edge, including modifier
invocations and conservative virtual dispatch); (iii) r is a recovery line inside the definition at l_k.
Ground truth and checker share the solc 0.4.26 AST call graph (10_t2_callgraph.js); this is call-graph reachability,
not proof of execution feasibility.
Also evaluated: fabricated witnesses of a simulated Byzantine proposer (shortcut and random paths), VGHP
finalization with three proposers, and the cost ratio Gamma = C_D / C_V.
Usage: python3 -I 12_t2_analyze.py <project_root>
"""
import csv, json, os, random, sys, time, math
ROOT = sys.argv[1]
G = json.load(open(os.path.join(ROOT, 'data/processed/t2/graphs_t2.json')))
man = {r['id']: r for r in csv.DictReader(open(os.path.join(ROOT, 'data/processed/t2/manifest_t2.csv')))}
MODELS = ['haiku', 'sonnet', 'opus']
RUNS = {'haiku': {1: (175012, 22, 101.0), 2: (188094, 21, 77.6)}, 'sonnet': {1: (154946, 21, 35.2), 2: (172460, 21, 35.7)},
        'opus': {1: (155414, 21, 49.4), 2: (173107, 21, 55.5)}}   # subagent tokens, tool uses, wall time (s)

def check(tid, path):
    g = G[tid]; defs = g['defs']; edges = {int(k): set(v) for k, v in g['edges'].items()}; entries = set(g['entries'])
    byline = {}
    for k, d in defs.items():
        byline.setdefault(d['line'], []).append(int(k))
    if not path or len(path) < 2:
        return False, 'empty'
    *decl, r = path
    cur = [i for i in byline.get(decl[0], []) if i in entries]
    if not cur:
        return False, 'first line is not an entry-function declaration'
    for L in decl[1:]:
        nxt = [j for j in byline.get(L, []) if any(j in edges[i] for i in cur)]
        if not nxt:
            return False, 'missing call edge'
        cur = nxt
    if not any(r in defs[str(i)]['siteLines'] for i in cur):
        return False, 'last line is not a recovery call in the final definition'
    return True, 'valid'

ans = {m: {} for m in MODELS}
for m in MODELS:
    for b in (1, 2):
        for a in json.load(open(os.path.join(ROOT, f'results/t2/{m}_t2batch{b}.json')))['answers']:
            p = [int(x) for x in a.get('path_lines', []) if str(x).lstrip('-').isdigit()]
            ans[m][a['id']] = dict(answer=a.get('answer', ''), path=p)
ids = sorted(man)
assert all(set(ans[m]) == set(ids) for m in MODELS), {m: len(ans[m]) for m in MODELS}
ref_ok = sum(check(i, [int(x) for x in man[i]['reference_witness'].split()])[0] for i in ids)

per_model, valid = [], {m: {} for m in MODELS}
for m in MODELS:
    reasons = {}
    for i in ids:
        ok, why = check(i, ans[m][i]['path']); valid[m][i] = ok
        if not ok:
            reasons[why] = reasons.get(why, 0) + 1
    v = sum(valid[m].values()); none = sum(ans[m][i]['answer'].upper() == 'NONE' for i in ids)
    tok = sum(x[0] for x in RUNS[m].values()); sec = sum(x[2] for x in RUNS[m].values())
    per_model.append(dict(model=m, tasks=len(ids), valid_witness=v, miss_rate=round(1 - v / len(ids), 4), answered_none=none,
                          invalid_reasons=reasons, tokens_per_task=round(tok / len(ids)), seconds_per_task=round(sec / len(ids), 2)))
# by depth
depth = {}
for i in ids:
    d = int(man[i]['min_path']); depth.setdefault(d, [0, {m: 0 for m in MODELS}]); depth[d][0] += 1
    for m in MODELS:
        depth[d][1][m] += valid[m][i]
# VGHP with three proposers: YES finalizes iff some proposer's witness is valid
joint_valid = sum(any(valid[m][i] for m in MODELS) for i in ids)
miss = {m: 1 - sum(valid[m].values()) / len(ids) for m in MODELS}
indep_pred_joint_miss = miss['haiku'] * miss['sonnet'] * miss['opus']
both_miss = {f'{a}&{b}': sum((not valid[a][i]) and (not valid[b][i]) for i in ids) for a, b in [('haiku', 'sonnet'), ('haiku', 'opus'), ('sonnet', 'opus')]}
# majority vote on 'PATH' claims (no witness check) and VGHP under 2 Byzantine proposers that fabricate witnesses
rng = random.Random(2029)
def fabricate(i, kind):
    g = G[i]; defs = g['defs']; entries = g['entries']
    e = defs[str(rng.choice(entries))]['line']
    sites = [(int(k), d) for k, d in defs.items() if d['siteLines']]
    k, s = rng.choice(sites)
    if kind == 'shortcut':
        return [e, s['siteLines'][0]]
    mids = [d['line'] for kk, d in defs.items()]
    return [e] + rng.sample(mids, min(2, len(mids))) + [s['line'], s['siteLines'][0]]
fab = {'shortcut': [0, 0], 'random': [0, 0]}
for i in ids:
    for kind in fab:
        for _ in range(5):
            w = fabricate(i, kind); ok, _ = check(i, w); fab[kind][0] += 1; fab[kind][1] += ok
struct = [(int(man[i]['n_functions']) + int(man[i]['n_edges'])) / len(man[i]['reference_witness'].split()) for i in ids]
llm_tokens = sum(sum(x[0] for x in RUNS[m].values()) for m in MODELS) / (3 * len(ids))
summary = dict(tasks=len(ids), reference_witness_accepted=ref_ok, per_model=per_model,
               valid_by_min_path={d: dict(n=v[0], **v[1]) for d, v in sorted(depth.items())},
               vghp_three_proposers_yes_finalized=joint_valid, majority_vote_on_claims_yes=sum(sum(ans[m][i]['answer'].upper() == 'PATH' for m in MODELS) >= 2 for i in ids),
               independence_predicted_joint_miss=indep_pred_joint_miss, observed_joint_miss=(len(ids) - joint_valid) / len(ids), pairwise_both_miss=both_miss,
               fabricated_witnesses={k: dict(tried=v[0], accepted=v[1]) for k, v in fab.items()},
               gamma=dict(structural_mean=round(sum(struct) / len(struct), 2), structural_note='(functions + call edges in the file) / (witness length)',
                          llm_discovery_tokens_per_task=round(llm_tokens), mean_witness_edges_checked=round(sum(len(man[i]['reference_witness'].split()) - 1 for i in ids) / len(ids), 2)),
               zero_failure_upper_95={str(N): round(1 - 0.05 ** (1 / N), 4) for N in (37, 40, 60, 120, 180, 540)})
# invalid witnesses: are they valid paths for another file of the same batch (answers transposed between files)?
transposed = []
for m in MODELS:
    for i in ids:
        if not valid[m][i]:
            others = [j for j in ids if j != i and man[j]['batch'] == man[i]['batch'] and check(j, ans[m][i]['path'])[0]]
            lines_elsewhere = [j for j in ids if j != i and man[j]['batch'] == man[i]['batch'] and set(ans[m][i]['path'][-2:]) <= set(int(x) for x in man[j]['reference_witness'].split())]
            transposed.append(dict(model=m, id=i, path=ans[m][i]['path'], valid_for_other_file=others, tail_matches_other_file=lines_elsewhere))
summary['invalid_witness_analysis'] = transposed
# commitment outcomes with two Byzantine proposers that claim NONE (a false NO) plus one honest model
cfg = []
for m in MODELS:
    vg_unsafe = sum(not valid[m][i] for i in ids)          # no valid witness and 2 NONE claims >= q0 = 2 -> false NO
    cfg.append(dict(honest=m, majority_vote_unsafe=len(ids), vghp_unsafe=vg_unsafe, vghp_yes=len(ids) - vg_unsafe))
cfg.append(dict(honest='haiku+sonnet+opus (no adversary)', majority_vote_unsafe=0, vghp_unsafe=0, vghp_yes=joint_valid))
summary['configurations_two_byzantine_none'] = cfg
out = os.path.join(ROOT, 'results/tables/t2_summary.json'); json.dump(summary, open(out, 'w'), indent=2)
print(json.dumps(summary, indent=1))
