// Step 10 (T2 benchmark): call-graph reachability of ECDSA recovery from externally callable functions.
// For each T1-positive SmartBugs-Wild file (solc 0.4.x pragma, 60-600 lines) the file is compiled with solc-js 0.4.26
// (the version pragma is relaxed to ^0.4.0 for compilation only) and the compact AST is used to build a call graph:
//   nodes  = implemented functions and modifiers; edges = Identifier/MemberAccess references to them, modifier
//            invocations, plus conservative virtual-dispatch edges (a call to B.f also reaches every f with the same
//            name and parameter count in contracts that inherit from B);
//   sites  = functions/modifiers whose comment- and string-stripped source contains a T1 recovery pattern;
//   entries= public/external non-constructor functions (and the fallback) of non-library, non-interface contracts.
// T2 label: YES if some site is reachable from an entry, NO otherwise. min_path = fewest functions on such a path.
// Usage: NODE_PATH=/tmp/solcold/node_modules node 10_t2_callgraph.js <labels_all.csv> <contracts_dir> <exclude_manifest.csv> <out.json>
const fs = require('fs'); const path = require('path'); const solc = require('solc0426');
const [labels, cdir, manifest, OUT] = process.argv.slice(2);
const strip = s => s.replace(/\/\*[\s\S]*?\*\//g, m => m.replace(/[^\n]/g, ' ')).replace(/\/\/[^\n]*/g, m => ' '.repeat(m.length))
  .replace(/"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'/g, m => '"' + ' '.repeat(Math.max(0, m.length - 2)) + '"');
const REC = /\becrecover\s*\(|\b(?:static)?call\s*\(\s*[^,()]+(?:\([^()]*\))?\s*,\s*(?:1|0x0*1)\s*,/;
const exclude = new Set(fs.readFileSync(manifest, 'utf8').split('\n').slice(1).map(l => l.split(',')[2]).filter(Boolean));
const rows = fs.readFileSync(labels, 'utf8').trim().split('\n'); const hdr = rows[0].split(',');
const recs = rows.slice(1).map(l => { const v = l.split(','); return Object.fromEntries(hdr.map((h, i) => [h, v[i]])); })
  .filter(r => r.label === '1' && +r.n_lines >= 60 && +r.n_lines <= 600 && !exclude.has(r.address));
const out = []; let nComp = 0, nFail = 0, nSkip = 0;
for (const r of recs) {
  const file = path.join(cdir, r.file); let src = fs.readFileSync(file, 'utf8');
  const pm = src.match(/pragma\s+solidity\s+([^;]+);/); if (!pm || !/0\.4\./.test(pm[1])) { nSkip++; continue; }
  const csrc = src.replace(/pragma\s+solidity\s+[^;]+;/g, m => { const p = 'pragma solidity ^0.4.0;'; return p + ' '.repeat(Math.max(0, m.length - p.length)); });
  const input = { language: 'Solidity', sources: { 'f.sol': { content: csrc } }, settings: { outputSelection: { '*': { '': ['ast'] } } } };
  let o; try { o = JSON.parse(solc.compileStandardWrapper(JSON.stringify(input))); } catch (e) { nFail++; continue; }
  if (!o.sources || !o.sources['f.sol'] || (o.errors || []).some(e => e.severity === 'error')) { nFail++; continue; }
  nComp++;
  const ast = o.sources['f.sol'].ast; const lineOf = off => src.slice(0, off).split('\n').length; const stripped = strip(src);
  const defs = {}; const contracts = {}; const byName = Object.create(null);
  const walk = (n, f) => { if (!n || typeof n !== 'object') return; f(n); for (const k in n) { const v = n[k]; if (Array.isArray(v)) v.forEach(x => walk(x, f)); else if (v && typeof v === 'object') walk(v, f); } };
  for (const c of ast.nodes.filter(n => n.nodeType === 'ContractDefinition')) {
    contracts[c.id] = { name: c.name, kind: c.contractKind, bases: c.linearizedBaseContracts || [c.id] };
    for (const d of c.nodes) {
      if ((d.nodeType === 'FunctionDefinition' && d.implemented !== false && d.body) || d.nodeType === 'ModifierDefinition') {
        const [s, l] = d.src.split(':').map(Number);
        const isCtor = d.nodeType === 'FunctionDefinition' && (d.isConstructor || d.kind === 'constructor' || d.name === c.name);
        defs[d.id] = { id: d.id, name: d.name, type: d.nodeType === 'ModifierDefinition' ? 'modifier' : 'function', contract: c.id, cname: c.name, ckind: c.contractKind,
          vis: d.visibility, ctor: isCtor, nparams: d.parameters ? d.parameters.parameters.length : 0, line: lineOf(s), endLine: lineOf(s + l), node: d,
          site: REC.test(stripped.slice(s, s + l)), siteLines: [] };
        const body = stripped.slice(s, s + l).split('\n'); body.forEach((ln, k) => { if (REC.test(ln)) defs[d.id].siteLines.push(defs[d.id].line + k); });
        (byName[d.name] = byName[d.name] || []).push(d.id);
      }
    }
  }
  const edges = {}; for (const id in defs) edges[id] = new Set();
  for (const id in defs) walk(defs[id].node.body || defs[id].node, n => { const ref = n.referencedDeclaration; if (ref != null && defs[ref] && +ref !== +id) edges[id].add(ref); });
  for (const id in defs) for (const m of (defs[id].node.modifiers || [])) { const ref = m.modifierName && m.modifierName.referencedDeclaration; if (ref != null && defs[ref]) edges[id].add(ref); }
  // conservative virtual dispatch
  for (const id in defs) for (const ref of [...edges[id]]) { const t = defs[ref]; for (const cand of byName[t.name] || []) { const d = defs[cand]; if (d.type === t.type && d.nparams === t.nparams && contracts[d.contract].bases.includes(t.contract)) edges[id].add(cand); } }
  const entries = Object.values(defs).filter(d => d.type === 'function' && !d.ctor && (d.vis === 'public' || d.vis === 'external') && d.ckind === 'contract').map(d => d.id);
  // BFS from all entries
  const dist = {}, prev = {}; const qd = []; for (const e of entries) { dist[e] = 1; prev[e] = null; qd.push(e); }
  while (qd.length) { const u = qd.shift(); for (const v of edges[u]) if (dist[v] == null) { dist[v] = dist[u] + 1; prev[v] = u; qd.push(v); } }
  const sites = Object.values(defs).filter(d => d.site); const reach = sites.filter(d => dist[d.id] != null);
  let best = null; for (const d of reach) if (!best || dist[d.id] < dist[best.id]) best = d;
  const witness = best ? (() => { const p = []; for (let u = best.id; u != null; u = prev[u]) p.unshift(defs[u].line); p.push(best.siteLines[0]); return p; })() : [];
  out.push({ file: r.file, address: r.address, n_lines: +r.n_lines, n_functions: Object.keys(defs).length, n_edges: Object.values(edges).reduce((a, s) => a + s.size, 0),
    n_entries: entries.length, n_sites: sites.length, site_lines: sites.flatMap(d => d.siteLines), t2_label: reach.length ? 1 : 0, min_path: best ? dist[best.id] : null, reference_witness: witness,
    graph: { defs: Object.fromEntries(Object.values(defs).map(d => [d.id, { name: d.name, type: d.type, contract: d.cname, ckind: d.ckind, vis: d.vis, ctor: d.ctor, line: d.line, endLine: d.endLine, siteLines: d.siteLines }])),
             edges: Object.fromEntries(Object.entries(edges).map(([k, s]) => [k, [...s]])), entries } });
}
fs.writeFileSync(OUT, JSON.stringify(out));
const pos = out.filter(x => x.t2_label === 1), neg = out.filter(x => x.t2_label === 0);
console.log(JSON.stringify({ candidates: recs.length, skipped_non_04: nSkip, compile_failed: nFail, compiled: nComp, t2_yes: pos.length, t2_yes_path_ge2: pos.filter(x => x.min_path >= 2).length, t2_yes_path_ge3: pos.filter(x => x.min_path >= 3).length, t2_no: neg.length }));
