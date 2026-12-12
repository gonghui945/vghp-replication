// Step 9c (v0.7): gas scaling of VGHPCommitV5 (V4 + settlement after the verify deadline, per-task verifier set) with the number of proposers n and verifiers m, compared with a minimal
// on-chain majority-vote contract (VoteBaseline). Local ganache (Shanghai), solc-js 0.8.26, optimizer 200.
// YES path per task: createTask, n commits, n reveals (ceil(n/2) YES with distinct valid witnesses, rest NO), m attestations
// (q = floor(m/2)+1), finalizeYes, n settlements after the verify deadline. NO path: createTask, n commits, n NO reveals, finalize after deadline, n settlements.
// Baseline: createTask, n votes, finalize. Three tasks per configuration; the mean is reported.
// Usage: NODE_PATH=.../node_modules node 09c_gas_scaling_v5.js <contracts_dir> <out.json>
const fs = require('fs'); const path = require('path'); const solc = require('solc'); const ganache = require('ganache'); const { ethers } = require('ethers');
const [dir, OUT] = process.argv.slice(2);
function compile(file, name) {
  const input = { language: 'Solidity', sources: { [file]: { content: fs.readFileSync(path.join(dir, file), 'utf8') } },
    settings: { optimizer: { enabled: true, runs: 200 }, outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } } } };
  const out = JSON.parse(solc.compile(JSON.stringify(input)));
  if (out.errors && out.errors.some(e => e.severity === 'error')) { console.error(out.errors); process.exit(1); }
  return out.contracts[file][name];
}
(async () => {
  const V3 = compile('VGHPCommitV5.sol', 'VGHPCommitV5'), VB = compile('VoteBaseline.sol', 'VoteBaseline');
  const eth = ganache.provider({ logging: { quiet: true }, wallet: { totalAccounts: 102, defaultBalance: 1e6 }, chain: { hardfork: 'shanghai' }, miner: { blockGasLimit: 60000000 } });
  const provider = new ethers.BrowserProvider(eth); provider.estimateGas = async () => 3000000n;
  const S = await Promise.all([...Array(102).keys()].map(i => provider.getSigner(i))); const A = await Promise.all(S.map(s => s.getAddress()));
  const advance = async s => { await eth.request({ method: 'evm_increaseTime', params: [s] }); await eth.request({ method: 'evm_mine', params: [] }); };
  const dep = async c => { const ct = await new ethers.ContractFactory(c.abi, c.evm.bytecode.object, S[0]).deploy(); await ct.waitForDeployment(); return ct; };
  const ct = await dep(V3), vb = await dep(VB);
  const PROP = i => 1 + i, VERI = j => 51 + j;   // up to 50 proposers and 50 verifiers
  for (let j = 0; j < 50; j++) await (await ct.setVerifier(A[VERI(j)], true)).wait();
  const g = async p => Number((await (await p).wait()).gasUsed);
  const BOND = ethers.parseEther('1'), IN = ethers.id('in'), POL = ethers.id('pol');
  const configs = [[3, 3], [5, 5], [7, 7], [10, 10], [20, 20], [50, 50], [10, 3], [3, 10], [50, 3], [3, 50]];
  const rows = []; let tc = 0;
  for (const [n, m] of configs) {
    const acc = { yes: [], no: [], base: [] };
    for (let rep = 0; rep < 3; rep++) {
      // YES path
      let id = ethers.id('y' + (tc++)); let G = 0; const q = Math.floor(m / 2) + 1, q0 = Math.floor(n / 2) + 1;
      G += await g(ct.createTask(id, 100, 100, 200, q, q0, BOND, IN, POL, [...Array(n).keys()].map(i => A[PROP(i)])));
      const subs = [...Array(n).keys()].map(i => ({ p: PROP(i), label: i < Math.ceil(n / 2) ? 1 : 0, ev: i < Math.ceil(n / 2) ? ethers.id(`w${tc}-${i}`) : ethers.ZeroHash, salt: ethers.id(`s${tc}-${i}`) }));
      for (const s of subs) G += await g(ct.connect(S[s.p]).commit(id, await ct.commitmentOf(id, A[s.p], s.label, s.ev, s.salt), { value: BOND }));
      await advance(101);
      for (const s of subs) G += await g(ct.connect(S[s.p]).reveal(id, s.label, s.ev, s.salt));
      const yesSubs = subs.filter(s => s.label === 1);
      for (let j = 0; j < m; j++) { const s = yesSubs[j % yesSubs.length]; G += await g(ct.connect(S[VERI(j)]).attest(id, A[s.p], IN, POL, s.ev)); }
      await advance(101); G += await g(ct.finalizeYes(id)); await advance(101);   // V5: settle after verifyEnd
      for (const s of subs) G += await g(ct.settle(id, A[s.p]));
      acc.yes.push(G);
      // NO path
      id = ethers.id('n' + (tc++)); G = 0;
      G += await g(ct.createTask(id, 100, 100, 200, q, q0, BOND, IN, POL, [...Array(n).keys()].map(i => A[PROP(i)])));
      const nsubs = [...Array(n).keys()].map(i => ({ p: PROP(i), label: 0, ev: ethers.ZeroHash, salt: ethers.id(`t${tc}-${i}`) }));
      for (const s of nsubs) G += await g(ct.connect(S[s.p]).commit(id, await ct.commitmentOf(id, A[s.p], 0, s.ev, s.salt), { value: BOND }));
      await advance(101);
      for (const s of nsubs) G += await g(ct.connect(S[s.p]).reveal(id, 0, s.ev, s.salt));
      await advance(201); G += await g(ct.finalize(id));
      for (const s of nsubs) G += await g(ct.settle(id, A[s.p]));
      acc.no.push(G);
      // baseline vote
      id = ethers.id('b' + (tc++)); G = 0;
      G += await g(vb.createTask(id, n));
      for (let i = 0; i < n; i++) G += await g(vb.connect(S[PROP(i)]).vote(id, i < Math.ceil(n / 2) ? 1 : 0));
      G += await g(vb.finalize(id));
      acc.base.push(G);
    }
    const mean = a => Math.round(a.reduce((x, y) => x + y, 0) / a.length);
    const row = { n, m, vghp_yes_path: mean(acc.yes), vghp_no_path: mean(acc.no), vote_baseline: mean(acc.base) };
    row.yes_over_baseline = +(row.vghp_yes_path / row.vote_baseline).toFixed(2); rows.push(row); console.log(JSON.stringify(row));
  }
  // least-squares fit of the YES path: G = a + b n + c m
  const X = rows.map(r => [1, r.n, r.m]), y = rows.map(r => r.vghp_yes_path);
  const XtX = [0, 1, 2].map(i => [0, 1, 2].map(j => X.reduce((s, x) => s + x[i] * x[j], 0))), Xty = [0, 1, 2].map(i => X.reduce((s, x, k) => s + x[i] * y[k], 0));
  const solve = (M, b) => { const a = M.map((r, i) => [...r, b[i]]); for (let i = 0; i < 3; i++) { let p = i; for (let k = i + 1; k < 3; k++) if (Math.abs(a[k][i]) > Math.abs(a[p][i])) p = k; [a[i], a[p]] = [a[p], a[i]]; for (let k = 0; k < 3; k++) if (k !== i) { const f = a[k][i] / a[i][i]; for (let j = i; j < 4; j++) a[k][j] -= f * a[i][j]; } } return a.map((r, i) => r[3] / r[i]); };
  const [a0, b1, c1] = solve(XtX, Xty); const pred = rows.map(r => a0 + b1 * r.n + c1 * r.m);
  const ss = y.reduce((s, v) => s + (v - y.reduce((p, q) => p + q, 0) / y.length) ** 2, 0), sr = y.reduce((s, v, k) => s + (v - pred[k]) ** 2, 0);
  const res = { solc: solc.version(), hardfork: 'shanghai', rows, fit_yes_path: { G0: Math.round(a0), per_proposer: Math.round(b1), per_verifier: Math.round(c1), r2: +(1 - sr / ss).toFixed(6), max_abs_residual: Math.round(Math.max(...y.map((v, k) => Math.abs(v - pred[k])))) } };
  fs.writeFileSync(OUT, JSON.stringify(res, null, 2)); console.log(JSON.stringify(res.fit_yes_path));
})().catch(e => { console.error(e); process.exit(1); });
