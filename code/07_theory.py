"""Step 7: formal analysis checks (review items P1 'derive unsafe-commit probability', P1 'correlated
agent errors', P2 'optimise quorum against escalation cost').

Model as in 05_simulate.py: prior pi = P(true YES) = 1/2, n proposers, f Byzantine (always wrong, witness
never valid), h = n - f honest. Honest error probability eps (independent) or p ~ Beta(a,b) per task
(correlated: honest agents share the task-level difficulty p; mean eps = a/(a+b), pairwise corr rho = 1/(a+b+1)).
Closed forms (Decision risks theorem in Section 6 of v0.8):
  VGHP unsafe    = pi * E[p^h]                                   (all honest miss the witness on a true YES)
  VGHP escalate  = (1-pi) * P(C <= q0-1),  C = #honest correct on a true NO
  Vote unsafe    = P(f + W > n/2),          W = #honest wrong
Independent: E[p^h] = eps^h, C ~ Bin(h,1-eps), W ~ Bin(h,eps).
Correlated : E[p^h] = B(a+h,b)/B(a,b), W ~ BetaBin(h,a,b), C = h - W.
Part 3: witness-free claims (no witness exists for either label). Commit label L iff >= q0 votes for L
(q0 > n/2), else escalate. Loss L(q0) = Cu*P_unsafe + Ce*P_esc ; q0* = argmin.
Outputs: results/tables/theory_vs_mc.csv, correlated.csv, quorum_optimisation.csv
Usage: python3 -I 07_theory.py <project_root> [T] [seed]
"""
import csv, math, os, sys
import numpy as np
ROOT = sys.argv[1]; T = int(sys.argv[2]) if len(sys.argv) > 2 else 200000; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 11
rng = np.random.default_rng(seed); PI = 0.5
out = os.path.join(ROOT, 'results/tables')

def lbeta(a, b): return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
def binpmf(k, n, p): return math.comb(n, k) * p ** k * (1 - p) ** (n - k)
def bbpmf(k, n, a, b): return math.comb(n, k) * math.exp(lbeta(k + a, n - k + b) - lbeta(a, b))

def analytic(n, f, eps, rho=0.0):
    h = n - f; q0 = n // 2 + 1
    if rho == 0 or eps in (0.0,):
        pw = [binpmf(k, h, eps) for k in range(h + 1)]; Ep = eps ** h
    else:
        s = 1 / rho - 1; a, b = eps * s, (1 - eps) * s
        pw = [bbpmf(k, h, a, b) for k in range(h + 1)]; Ep = math.exp(lbeta(a + h, b) - lbeta(a, b))
    unsafe = PI * Ep
    esc = (1 - PI) * sum(pw[w] for w in range(h + 1) if h - w <= q0 - 1)
    vote = sum(pw[w] for w in range(h + 1) if (f + w) * 2 > n)
    return unsafe, esc, vote

def mc(n, f, eps, rho=0.0):
    return tuple(float(x) for x in _mc(n, f, eps, rho))

def _mc(n, f, eps, rho=0.0):
    h = n - f; q0 = n // 2 + 1
    y = rng.random(T) < PI
    if rho == 0 or eps == 0:
        p = np.full(T, eps)
    else:
        s = 1 / rho - 1; p = rng.beta(eps * s, (1 - eps) * s, T)
    wrong = (rng.random((T, h)) < p[:, None]).sum(1) if h else np.zeros(T, int)
    correct = h - wrong
    vote_wrong = (f + wrong) * 2 > n
    witness = y & (correct > 0)
    no_votes = np.where(y, f + wrong, correct)           # NO answers: on YES = byz + wrong honest; on NO = correct honest
    commit_no = (~witness) & (no_votes >= q0)
    unsafe = y & commit_no
    esc = (~witness) & (~commit_no)
    return unsafe.mean(), esc.mean(), vote_wrong.mean()

rows = []
for n in (3, 5, 7):
    for f in range(n):
        for eps in (0.0, 0.05, 0.10, 0.20):
            a = analytic(n, f, eps); m = mc(n, f, eps)
            rows.append(dict(n=n, f=f, eps=eps, T=T, vghp_unsafe_analytic=round(a[0], 6), vghp_unsafe_mc=round(m[0], 6),
                             vghp_esc_analytic=round(a[1], 6), vghp_esc_mc=round(m[1], 6),
                             vote_unsafe_analytic=round(a[2], 6), vote_unsafe_mc=round(m[2], 6)))
maxdev = max(max(abs(r['vghp_unsafe_analytic'] - r['vghp_unsafe_mc']), abs(r['vghp_esc_analytic'] - r['vghp_esc_mc']),
                 abs(r['vote_unsafe_analytic'] - r['vote_unsafe_mc'])) for r in rows)
with open(os.path.join(out, 'theory_vs_mc.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('theory vs MC: cells', len(rows), 'max abs deviation', round(maxdev, 5))

crow = []
for n in (5, 7):
    for f in range(0, n // 2 + 1):
        for rho in (0.0, 0.1, 0.3, 0.5):
            a = analytic(n, f, 0.1, rho); m = mc(n, f, 0.1, rho)
            crow.append(dict(n=n, f=f, eps=0.1, rho=rho, vghp_unsafe_analytic=round(a[0], 6), vghp_unsafe_mc=round(m[0], 6),
                             vghp_esc_analytic=round(a[1], 6), vghp_esc_mc=round(m[1], 6),
                             vote_unsafe_analytic=round(a[2], 6), vote_unsafe_mc=round(m[2], 6)))
with open(os.path.join(out, 'correlated.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(crow[0])); w.writeheader(); w.writerows(crow)
for r in crow: print(r)

qrow = []
for n in (7,):
    for f in (0, 1, 2):
        h = n - f; eps = 0.1
        pw = [binpmf(k, h, eps) for k in range(h + 1)]
        for ratio in (1, 10, 100, 1000):
            candidates = []
            for q0 in range(n // 2 + 1, n + 1):
                pu = sum(pw[w] for w in range(h + 1) if f + w >= q0)            # wrong label reaches q0
                pc = sum(pw[w] for w in range(h + 1) if h - w >= q0)            # correct label reaches q0
                pe = max(0.0, 1 - pu - pc)
                loss = ratio * pu + pe                                           # Ce = 1
                r = dict(n=n, f=f, eps=eps, Cu_over_Ce=ratio, q0=q0, p_unsafe=round(pu, 6), p_escalate=round(pe, 6), loss=round(loss, 6))
                candidates.append((loss, r))
            # Compare unrounded losses and keep all minimizers, including exact ties.
            minimum = min(loss for loss, row in candidates)
            for loss, row in candidates:
                row['optimal'] = int(math.isclose(loss, minimum, rel_tol=0, abs_tol=1e-12))
                qrow.append(row)
with open(os.path.join(out, 'quorum_optimisation.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(qrow[0])); w.writeheader(); w.writerows(qrow)
for r in qrow:
    if r['optimal']: print('optimal', r)
