"""Step 1: label SmartBugs-Wild contracts for on-chain ECDSA signature verification.

Ground-truth rule (static scan): after stripping // and /* */ comments and string
literals, the source contains executable code that performs ECDSA public-key
recovery, i.e. (a) a call to the Solidity builtin `ecrecover(`, or (b) an inline-assembly
call/staticcall to the ecrecover precompile at address 1 (e.g. Oraclize `safer_ecrecover`).
The label is defined at the level of the verified source file (compilation unit).
Usage: python3 -I 01_label_corpus.py <contracts_dir> <out_csv>
"""
import csv, os, re, sys

def strip_comments_and_strings(src: str) -> str:
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith('//', i):
            j = src.find('\n', i); j = n if j < 0 else j
            out.append(' ' * (j - i)); i = j
        elif src.startswith('/*', i):
            j = src.find('*/', i + 2); j = n if j < 0 else j + 2
            out.append(re.sub(r'[^\n]', ' ', src[i:j])); i = j
        elif c in '"\'':
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == '\\' else 1
            j = min(j + 1, n)
            out.append(re.sub(r'[^\n]', ' ', src[i:j])); i = j
        else:
            out.append(c); i += 1
    return ''.join(out)

ECRECOVER = re.compile(r'\becrecover\s*\(|\b(?:static)?call\s*\(\s*[^,()]+(?:\([^()]*\))?\s*,\s*(?:1|0x0*1)\s*,')

def label(src: str):
    code = strip_comments_and_strings(src)
    lines = [k + 1 for k, l in enumerate(code.split('\n')) if ECRECOVER.search(l)]
    return (1 if lines else 0), lines

if __name__ == '__main__':
    d, out = sys.argv[1], sys.argv[2]
    rows = []
    for f in sorted(os.listdir(d)):
        if not f.endswith('.sol'):
            continue
        src = open(os.path.join(d, f), encoding='utf-8', errors='replace').read()
        y, lines = label(src)
        raw_mentions = len(re.findall(r'ecrecover', src))
        rows.append(dict(file=f, address=f[:-4], n_lines=src.count('\n') + 1, label=y,
                         ecrecover_code_lines=';'.join(map(str, lines)), raw_mentions=raw_mentions))
    with open(out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    pos = sum(r['label'] for r in rows)
    print(f'{len(rows)} contracts, {pos} positive, {len(rows)-pos} negative')
    print('mentions only in comments/strings:', sum(1 for r in rows if r['label'] == 0 and r['raw_mentions'] > 0))
