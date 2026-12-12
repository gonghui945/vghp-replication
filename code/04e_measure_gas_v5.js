// Step 4e (v0.7): gas of VGHPCommitV5 (V4 + rejection open after early YES, settlement after the verify deadline, per-task
// verifier set, createTask parameter checks); same scenarios as 4c/4d on ganache (Shanghai), solc-js 0.8.26, optimizer 200.
// Scenarios per task, 20 tasks each: (A) YES path: 3 proposers commit+reveal (2 YES with valid witness, 1 Byzantine NO),
// 3 verifiers attest (claim-level, bound to the witness they checked), finalizeYes, time advanced past verifyEnd, 3 settles.
// (B) NO path: 3 proposers commit+reveal NO, time advanced past verifyEnd, finalize, 3 settles.
// (C) adversarial YES path: 1 Byzantine YES with invalid witness rejected by 2 verifiers, 1 non-revealer, 1 honest NO ->
//     escalate (noReveals=1 < q0=2), settle applies invalid-evidence penalty and non-reveal slashing.
// Usage: NODE_PATH=.../node_modules node 04e_measure_gas_v5.js <VGHPCommitV5.sol> <out.json>
const fs = require('fs'); const solc = require('solc'); const ganache = require('ganache'); const { ethers } = require('ethers');
(async () => {
  const src = fs.readFileSync(process.argv[2], 'utf8');
  const input = { language: 'Solidity', sources: { 'V2.sol': { content: src } },
    settings: { optimizer: { enabled: true, runs: 200 }, outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } } } };
  const out = JSON.parse(solc.compile(JSON.stringify(input)));
  if (out.errors && out.errors.some(e => e.severity === 'error')) { console.error(out.errors); process.exit(1); }
  const c = out.contracts['V2.sol'].VGHPCommitV5;
  const eth = ganache.provider({ logging: { quiet: true }, wallet: { totalAccounts: 8 }, chain: { hardfork: 'shanghai' } });
  const provider = new ethers.BrowserProvider(eth); provider.estimateGas = async () => 3000000n;
  const S = await Promise.all([...Array(7).keys()].map(i => provider.getSigner(i)));
  const A = await Promise.all(S.map(s => s.getAddress()));
  const ct = await new ethers.ContractFactory(c.abi, c.evm.bytecode.object, S[0]).deploy(); const dep = await ct.deploymentTransaction().wait();
  const g = {}; const rec = (k, r) => { (g[k] = g[k] || []).push(Number(r.gasUsed)); return r; };
  const tx = async (k, p) => rec(k, await (await p).wait());
  rec('deploy', dep);
  for (const v of [4, 5, 6]) await tx('setVerifier', ct.setVerifier(A[v], true));
  const bond = ethers.parseEther('1'); const IN = ethers.id('input'), POL = ethers.id('policy');
  const advance = async s => { await eth.request({ method: 'evm_increaseTime', params: [s] }); await eth.request({ method: 'evm_mine', params: [] }); };
  const outcomes = {};
  const runTask = async (tag, t, labels, reveals, votes, fin) => {
    const id = ethers.id(tag + t);
    await tx('createTask', ct.createTask(id, 600, 600, 1200, 2, 2, bond, IN, POL, [A[1], A[2], A[3]]));
    const ev = [1, 2, 3].map(k => ethers.id(`ev${tag}${t}-${k}`)); const salt = [1, 2, 3].map(k => ethers.id(`salt${tag}${t}-${k}`));
    for (let k = 0; k < 3; k++) {
      const cm = await ct.commitmentOf(id, A[k + 1], labels[k], ev[k], salt[k]);
      await tx('commit', ct.connect(S[k + 1]).commit(id, cm, { value: bond }));
    }
    await advance(601);
    for (let k = 0; k < 3; k++) if (reveals[k]) await tx('reveal', ct.connect(S[k + 1]).reveal(id, labels[k], ev[k], salt[k]));
    for (const [v, p, ok] of votes) { if (ok) await tx('attest', ct.connect(S[v]).attest(id, A[p], IN, POL, ev[p - 1])); else await tx('reject', ct.connect(S[v]).reject(id, A[p], ev[p - 1])); }
    if (fin === 'yes') { await advance(601); await tx('finalizeYes', ct.finalizeYes(id)); await advance(601); }   // V5: settle after verifyEnd
    else { await advance(1201); await tx('finalize', ct.finalize(id)); }
    for (let k = 0; k < 3; k++) await tx('settle_' + tag, ct.settle(id, A[k + 1]));
    outcomes[tag] = Number((await ct.tasks(id)).phase);
  };
  for (let t = 0; t < 20; t++) {
    await runTask('A', t, [1, 1, 0], [1, 1, 1], [[4, 1, true], [5, 1, true], [6, 2, true]], 'yes');
    await runTask('B', t, [0, 0, 0], [1, 1, 1], [], 'no');
    await runTask('C', t, [1, 0, 0], [1, 0, 1], [[4, 1, false], [5, 1, false]], 'no');
  }
  const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
  const sm = Object.fromEntries(Object.entries(g).map(([k, v]) => [k, { n: v.length, mean: Math.round(mean(v)), min: Math.min(...v), max: Math.max(...v) }]));
  const m = k => sm[k].mean;
  const perA = m('createTask') + 3 * m('commit') + 3 * m('reveal') + 3 * m('attest') + m('finalizeYes') + 3 * m('settle_A');
  const perB = m('createTask') + 3 * m('commit') + 3 * m('reveal') + m('finalize') + 3 * m('settle_B');
  const res = { solc: solc.version(), optimizer_runs: 200, hardfork: 'shanghai', q: 2, q0: 2, gas: sm,
    outcomes_phase_enum: outcomes, per_task_yes_path: perA, per_task_no_path: perB,
    note: 'Phase enum: 2=FinalYes, 3=FinalNo, 4=Escalated. Averages over 20 tasks per scenario; ganache 7.9.2 receipts.' };
  fs.writeFileSync(process.argv[3], JSON.stringify(res, null, 2)); console.log(JSON.stringify(res, null, 2));
})().catch(e => { console.error(e); process.exit(1); });
