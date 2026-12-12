"""Step 11: sample the T2 witness-discovery benchmark and define its witness checker.

T2 asks for a call-path witness: an externally callable function from which ECDSA recovery is reachable, the chain of
function/modifier declarations through which it is reached, and the recovery line. Ground truth and the checker use the
solc 0.4.26 AST call graph built by 10_t2_callgraph.js (conservative virtual dispatch). In the 334 compiled candidates
every file had a reachable recovery site, so T2 is posed as witness discovery (all tasks have a YES answer); the
difficulty lies in finding a valid multi-hop path. Sample: all files with min_path >= 3 plus files with min_path == 2
(seed 2028), 40 in total, renamed t2_01..t2_40 and split into two batches of 20. Comments are unchanged; no injections.
Usage: python3 -I 11_t2_build.py <project_root> <contracts_dir>
"""
import json, os, random, shutil, sys, csv
ROOT, CDIR = sys.argv[1], sys.argv[2]
cand = json.load(open(os.path.join(ROOT, 'data/interim/t2_candidates.json')))
deep = sorted([c for c in cand if c['t2_label'] == 1 and c['min_path'] >= 3], key=lambda c: c['address'])
two = sorted([c for c in cand if c['t2_label'] == 1 and c['min_path'] == 2], key=lambda c: c['address'])
rng = random.Random(2028)
sample = deep + rng.sample(two, 40 - len(deep))
rng.shuffle(sample)
out = os.path.join(ROOT, 'data/processed/t2'); os.makedirs(os.path.join(out, 'contracts'), exist_ok=True)
rows, graphs = [], {}
for k, c in enumerate(sample, 1):
    tid = f't2_{k:02d}'; b = 1 if k <= 20 else 2
    shutil.copy(os.path.join(CDIR, c['file']), os.path.join(out, 'contracts', tid + '.sol'))
    os.makedirs(os.path.join(out, f'batch{b}'), exist_ok=True)
    shutil.copy(os.path.join(CDIR, c['file']), os.path.join(out, f'batch{b}', tid + '.sol'))
    rows.append(dict(id=tid, batch=b, address=c['address'], n_lines=c['n_lines'], n_functions=c['n_functions'], n_edges=c['n_edges'],
                     n_entries=c['n_entries'], n_sites=c['n_sites'], min_path=c['min_path'], reference_witness=' '.join(map(str, c['reference_witness']))))
    graphs[tid] = c['graph']
with open(os.path.join(out, 'manifest_t2.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
json.dump(graphs, open(os.path.join(out, 'graphs_t2.json'), 'w'))
print(len(deep), 'deep +', 40 - len(deep), 'two-hop;', 'min_path distribution', sorted(r['min_path'] for r in rows))
