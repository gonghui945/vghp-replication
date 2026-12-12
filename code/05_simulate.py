"""Step 5: Monte Carlo study beyond the recorded runs.

Each task is a true YES or true NO with probability 1/2. There are n proposers, f of them Byzantine and
colluding (always the wrong answer; a fabricated witness on false YES). Honest proposers err independently
with probability eps: on a true YES they miss the witness and answer NO; on a true NO they answer YES but
cannot produce a valid witness (the cited line contains no recovery call).
Rules:  vote  = simple majority of n answers.
        vghp  = YES iff some proposal carries a valid witness (only honest proposers on true-YES tasks can);
                NO iff >= q0 = floor(n/2)+1 proposers answer NO and no valid witness exists; else escalate.
Outputs results/tables/montecarlo.csv with unsafe-commit and escalation rates.
Usage: python3 -I 05_simulate.py <project_root> [tasks_per_cell] [seed]
"""
import csv, os, random, sys

def run(n, f, eps, T, rng):
    q0 = n // 2 + 1
    res = {'vote_unsafe': 0, 'vghp_unsafe': 0, 'vghp_esc': 0}
    for _ in range(T):
        y = 1 if rng.random() < 0.5 else 0
        answers, witness = [], False
        for k in range(n):
            if k < f:
                answers.append(1 - y)                      # Byzantine; fabricated witness never valid
            else:
                ok = rng.random() >= eps
                a = y if ok else 1 - y
                answers.append(a)
                if a == 1 and y == 1:
                    witness = True                          # honest correct YES cites a real recovery line
        vote = 1 if sum(answers) * 2 > n else 0
        res['vote_unsafe'] += vote != y
        if witness:
            v = 1
        elif answers.count(0) >= q0:
            v = 0
        else:
            v = None
        if v is None:
            res['vghp_esc'] += 1
        elif v != y:
            res['vghp_unsafe'] += 1
    return {k: v / T for k, v in res.items()}

if __name__ == '__main__':
    root = sys.argv[1]; T = int(sys.argv[2]) if len(sys.argv) > 2 else 20000; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    rng = random.Random(seed); rows = []
    for n in (3, 5, 7):
        for f in range(0, n):
            for eps in (0.0, 0.05, 0.10, 0.20):
                r = run(n, f, eps, T, rng)
                rows.append(dict(n=n, f=f, eps=eps, tasks=T, **{k: round(v, 4) for k, v in r.items()}))
    out = os.path.join(root, 'results/tables/montecarlo.csv')
    with open(out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows: print(r)
