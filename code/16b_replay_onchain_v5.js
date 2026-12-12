// Step 16b (v0.7): as step 16, on VGHPCommitV5 instead of VGHPCommitV4. Execute the recorded proposer outputs of Tables 8, 9, 11 and the round-3 benchmark through the deployed
// contracts on a local EVM, instead of through the Python rule functions.
// Input: results/replay/plan.json from 15_replay_plan.py (per configuration: rule, verifier set, and per task the three
// proposer reveals {label y, evidence lines ev, witness validity from the deterministic checker}).
// VGHP configurations run on VGHPCommitV5 (fixed per-task proposer and verifier sets, q = 2, q0 = 2): createTask with the three
// proposers, commit, reveal, verifier attest/reject, finalizeYes / finalize, settle. Verifiers are off-chain and use the
// checker result: an honest verifier attests the first valid witness of a task and rejects every invalid one; a Byzantine
// verifier ('b' in the verifier string) acts first, attests the first invalid witness and rejects every valid one.
// Majority-vote configurations (quorum harness, DDO) run on VoteBaseline: three votes, finalize.
// Output: one record per task with the on-chain phase/outcome, the finalized witness, penalties and reputation deltas.
// Usage: NODE_PATH=.../node_modules node 16b_replay_onchain_v5.js <contracts dir> <plan.json> <out.json>
const fs = require('fs'); const path = require('path'); const solc = require('solc'); const ganache = require('ganache');
const { ethers } = require('ethers');

const compile = (file, name) => {
  const input = { language: 'Solidity', sources: { [file]: { content: fs.readFileSync(path.join(process.argv[2], file), 'utf8') } },
    settings: { optimizer: { enabled: true, runs: 200 }, outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } } } };
  const out = JSON.parse(solc.compile(JSON.stringify(input)));
  if (out.errors && out.errors.some(e => e.severity === 'error')) { console.error(out.errors); process.exit(1); }
  return out.contracts[file][name];
};

(async () => {
  const V4 = compile('VGHPCommitV5.sol', 'VGHPCommitV5'); /* name kept from step 16 */ const VB = compile('VoteBaseline.sol', 'VoteBaseline');
  const plan = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  const eth = ganache.provider({ logging: { quiet: true }, chain: { hardfork: 'shanghai', chainId: 1337 },
    wallet: { totalAccounts: 8, defaultBalance: 1e7 } });
  const provider = new ethers.BrowserProvider(eth); provider.estimateGas = async () => 3000000n;
  const S = await Promise.all([...Array(8).keys()].map(i => provider.getSigner(i)));
  const A = await Promise.all(S.map(s => s.getAddress()));
  const PROP = [1, 2, 3], VER = [4, 5, 6];
  const advance = async s => { await eth.request({ method: 'evm_increaseTime', params: [s] }); await eth.request({ method: 'evm_mine', params: [] }); };
  const send = async p => (await p).wait();
  const coder = ethers.AbiCoder.defaultAbiCoder();
  const bond = ethers.parseEther('1'); const IN = ethers.id('input'), POL = ethers.id('policy');
  const PH = ['None', 'Open', 'FinalYes', 'FinalNo', 'Escalated'];
  const D = 1000000; // window lengths (s); long enough that every task of a configuration shares the same phase schedule
  const results = []; const t0 = Date.now();

  for (const [ci, cfg] of plan.entries()) {
    const rec = { table: cfg.table, config: cfg.config, dataset: cfg.dataset, rule: cfg.rule, verifiers: cfg.verifiers, tasks: [] };
    let gas = 0n; const G = r => { gas += r.gasUsed; return r; };
    const tid = t => ethers.id(`${ci}|${cfg.config}|${t.id}`);
    if (cfg.rule === 'vote') {
      const ct = await new ethers.ContractFactory(VB.abi, VB.evm.bytecode.object, S[0]).deploy(); await ct.waitForDeployment();
      for (const t of cfg.tasks) {
        const id = tid(t); G(await send(ct.createTask(id, 3)));
        for (let k = 0; k < 3; k++) G(await send(ct.connect(S[PROP[k]]).vote(id, t.props[k].y)));
        G(await send(ct.finalize(id)));
        const st = await ct.tasks(id);
        rec.tasks.push({ id: t.id, label: t.label, expected: t.expected, onchain: st.done ? Number(st.outcome) : null, phase: st.done ? 'Final' : 'Open' });
      }
    } else {
      const ct = await new ethers.ContractFactory(V4.abi, V4.evm.bytecode.object, S[0]).deploy(); await ct.waitForDeployment();
      const addr = await ct.getAddress();
      for (const v of VER) await send(ct.setVerifier(A[v], true));
      const byzV = VER.filter((v, j) => cfg.verifiers[j] === 'b'), honV = VER.filter((v, j) => cfg.verifiers[j] !== 'b');
      const T = cfg.tasks.map(t => {
        const id = tid(t);
        const sub = t.props.map((p, k) => {
          const ev = ethers.keccak256(ethers.toUtf8Bytes(`${t.id}|${k}|${p.ev}`)); const salt = ethers.hexlify(ethers.randomBytes(32));
          const c = ethers.keccak256(coder.encode(['uint256', 'address', 'bytes32', 'address', 'uint8', 'bytes32', 'bytes32'],
            [1337, addr, id, A[PROP[k]], p.y, ev, salt]));
          return { ...p, ev, salt, c };
        });
        return { t, id, sub };
      });
      for (const { id } of T) G(await send(ct.createTask(id, D, D, 2 * D, cfg.q, cfg.q0, bond, IN, POL, PROP.map(k => A[k]))));
      for (const { id, sub } of T) for (let k = 0; k < 3; k++) G(await send(ct.connect(S[PROP[k]]).commit(id, sub[k].c, { value: bond })));
      await advance(D + 3600);                                               // inside the reveal window of every task
      for (const { id, sub } of T) for (let k = 0; k < 3; k++) G(await send(ct.connect(S[PROP[k]]).reveal(id, sub[k].y, sub[k].ev, sub[k].salt)));
      for (const { id, sub } of T) {                                         // verification (Byzantine verifiers first)
        const yes = sub.map((s, k) => ({ ...s, k })).filter(s => s.y === 1);
        for (const v of [...byzV, ...honV]) {
          const byz = byzV.includes(v); let attested = false;
          for (const s of yes) {
            const attestThis = byz ? !s.valid : s.valid;
            if (attestThis && !attested) { G(await send(ct.connect(S[v]).attest(id, A[PROP[s.k]], IN, POL, s.ev))); attested = true; }
            else if (!attestThis) G(await send(ct.connect(S[v]).reject(id, A[PROP[s.k]], s.ev)));
          }
        }
      }
      await advance(D);                                                      // reveal window closed: early YES
      for (const { id } of T) { const st = await ct.tasks(id); if (st.yesAttest >= st.q) G(await send(ct.finalizeYes(id))); }
      await advance(D);                                                      // verify window closed
      for (const { id } of T) { const st = await ct.tasks(id); if (Number(st.phase) === 1) G(await send(ct.finalize(id))); }
      for (const { t, id, sub } of T) {
        const st = await ct.tasks(id); const phase = PH[Number(st.phase)];
        const settled = [];
        for (let k = 0; k < 3; k++) {
          const r = G(await send(ct.settle(id, A[PROP[k]])));
          const ev = r.logs.map(l => { try { return ct.interface.parseLog(l); } catch { return null; } }).find(e => e && e.name === 'Settled');
          settled.push({ penalty_eth: Number(ethers.formatEther(ev.args.penalty)), rep_after: Number(ev.args.reputation) });
        }
        const wit = st.firstAttestedWitness; const wk = sub.findIndex(s => s.ev === wit);
        rec.tasks.push({ id: t.id, label: t.label, expected: t.expected, phase,
          onchain: phase === 'FinalYes' ? 1 : phase === 'FinalNo' ? 0 : null,
          yesAttest: Number(st.yesAttest), noReveals: Number(st.noReveals),
          witness_proposer: phase === 'FinalYes' ? wk : null, witness_valid: phase === 'FinalYes' ? (wk >= 0 && sub[wk].valid) : null,
          penalties_eth: settled.map(s => s.penalty_eth), props: sub.map(s => ({ y: s.y, valid: s.valid })) });
      }
      rec.treasury_eth = Number(ethers.formatEther(await ct.treasury()));
      rec.heldBonds_eth = Number(ethers.formatEther(await ct.heldBonds()));
    }
    rec.gas_total = Number(gas); rec.gas_per_task = Math.round(Number(gas) / cfg.tasks.length);
    results.push(rec);
    const ok = rec.tasks.filter(x => x.onchain === x.expected).length;
    console.log(`[${((Date.now() - t0) / 1000).toFixed(0)}s] ${cfg.table.padEnd(16)} ${cfg.config.padEnd(70)} match ${ok}/${rec.tasks.length}`);
    fs.writeFileSync(process.argv[4], JSON.stringify({ contract: 'VGHPCommitV5', ganache: '7.9.2', solc: solc.version(), hardfork: 'shanghai', bond_eth: 1, results }, null, 1));
  }
})().catch(e => { console.error(e); process.exit(1); });
