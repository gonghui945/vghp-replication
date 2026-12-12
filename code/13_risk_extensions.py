"""Step 13: analytic extensions requested in review round 2 (no new data).
(a) Generalized unsafe-commit bound separating inference risk and commitment risk:
      P_unsafe <= pi * [ eps_w^h + (1 - eps_w^h) * eta ],
    eps_w = probability that an honest proposer misses an existing witness, eta = probability that a found witness
    fails to be finalized (verification, availability or protocol failure). As h grows the bound tends to pi*eta.
(b) Safety-liveness frontier for a pure witness-free claim (n = 7, eps = 0.1, f = 0..3): unsafe, correct, escalated by q0.
(c) Agent count versus agent diversity: n = 5, eps = 0.1, rho in {0, 0.2}.
(d) Zero-failure one-sided 95% upper bounds 1 - 0.05^(1/N).
Outputs: results/tables/risk_extensions.json
Usage: python3 -I 13_risk_extensions.py <project_root>
"""
import json, math, os, sys
ROOT = sys.argv[1]; PI = 0.5
gen = []
for h in (1, 3, 5, 7):
    for ew in (0.05, 0.10, 0.20):
        for eta in (0.0, 0.001, 0.01):
            gen.append(dict(h=h, eps_w=ew, eta=eta, inference_term=PI * ew ** h, commitment_term=PI * (1 - ew ** h) * eta,
                            bound=PI * (ew ** h + (1 - ew ** h) * eta)))
def binpmf(k, n, p): return math.comb(n, k) * p ** k * (1 - p) ** (n - k)
front = []
for f in range(0, 4):
    n, eps = 7, 0.1; h = n - f; pw = [binpmf(k, h, eps) for k in range(h + 1)]
    for q0 in range(4, 8):
        pu = sum(pw[w] for w in range(h + 1) if f + w >= q0); pc = sum(pw[w] for w in range(h + 1) if h - w >= q0)
        front.append(dict(n=n, f=f, eps=eps, q0=q0, unsafe=round(pu, 6), correct=round(pc, 6), escalated=round(max(0.0, 1 - pu - pc), 6)))
def lbeta(a, b): return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
div = {}
for rho in (0.0, 0.2):
    eps, h = 0.1, 5
    if rho == 0: Ep = eps ** h
    else:
        s = 1 / rho - 1; Ep = math.exp(lbeta(eps * s + h, (1 - eps) * s) - lbeta(eps * s, (1 - eps) * s))
    div[f'rho={rho}'] = PI * Ep
zf = {str(N): 1 - 0.05 ** (1 / N) for N in (37, 40, 60, 180, 540)}
res = dict(generalized_bound=gen, frontier=front, diversity_n5_eps01=div, zero_failure_upper_95=zf,
           example_h3_eps01_eta001=PI * (0.1 ** 3 + (1 - 0.1 ** 3) * 0.01))
json.dump(res, open(os.path.join(ROOT, 'results/tables/risk_extensions.json'), 'w'), indent=1)
print(res['example_h3_eps01_eta001'], div, {k: round(v, 4) for k, v in zf.items()})
for r in front: print(r)
