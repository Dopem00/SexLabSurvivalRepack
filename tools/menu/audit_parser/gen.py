import json, re, os, sys, collections
D = r"C:\Modding\MO2\mods\SexLab Survival Repack\Scripts\Source"
J = json.load(open(sys.argv[1], encoding='utf-8'))
pages = J['pages']; props = J['props']
mcm = open(os.path.join(D, 'sls_mcm.psc'), encoding='utf-8', errors='replace').read().split('\n')
files = {f.lower()[:-4]: f for f in os.listdir(D) if f.lower().endswith('.psc')}
ptype = {}
for i,l in enumerate(mcm):
    m = re.match(r'^(Int|Float|Bool|String|Form|Actor)(\[\])?\s+(\w+)(?:\s*=\s*([^\s;]+))?\s*(;.*)?$', l)
    if m and m.group(3).lower() not in props:
        props[m.group(3).lower()] = [m.group(1)+(m.group(2) or ''), m.group(3), m.group(4), i+1, 'var']
for l in mcm:
    m = re.match(r'\s*(\w+)\s+Property\s+(\w+)\b', l, re.I)
    if m: ptype[m.group(2).lower()] = m.group(1)
decl_cache = {}
def decl_default(script, name):
    key = (script.lower(), name.lower())
    if key in decl_cache: return decl_cache[key]
    res = None
    fn = files.get(script.lower())
    if fn:
        for l in open(os.path.join(D, fn), encoding='utf-8', errors='replace'):
            m = re.match(r'\s*(\w+(?:\[\])?)\s+Property\s+' + re.escape(name) + r'\b(?:\s*=\s*([^\s;]+))?(.*)', l, re.I)
            if m:
                if m.group(2): res = m.group(2)
                elif 'auto' in m.group(3).lower(): res = '(none: ' + m.group(1) + ' zero)'
                else: res = '(full property)'
                break
    decl_cache[key] = res
    return res

TR = {}
for l in open(r"C:\Modding\MO2\mods\SexLab Survival Repack\interface\translations\sl survival_english.txt", 'rb').read().decode('utf-16').splitlines():
    if '\t' in l:
        k, v = l.split('\t', 1); TR[k.strip()] = v.strip()

def esc(s):
    return s.replace('|', '\\|').replace('\n', ' ')

def classify(val, typ):
    v = val.strip()
    v0 = re.sub(r'^!\s*\(?', '', v)
    if typ == 'Text':
        return 'display', v
    m = re.match(r'StorageUtil\.Get(Int|Float|String)Value\(\s*(\w+)\s*,\s*"([^"]+)"(?:\s*,\s*(?:Missing\s*=\s*)?([^)]+))?\)', v0, re.I)
    if m:
        owner = 'Self' if m.group(2).lower() == 'self' else m.group(2)
        return 'StorageUtil', 'SU(%s,"%s")' % (owner, m.group(3)), (m.group(4) or '').strip()
    m = re.search(r'Game\.GetFormFromFile\((0x\w+),\s*"([^"]+)"\)\s*as\s+GlobalVariable\)\.GetValue', v0, re.I)
    if m:
        return 'Global', 'GLOB %s|%s%s' % (m.group(2), m.group(1), ' (inverted)' if v.startswith('!') else ''), ''
    m = re.match(r'(\w+)\.GetValue(Int)?\(\)', v0, re.I)
    if m and ptype.get(m.group(1).lower(), '').lower() == 'globalvariable':
        return 'Global', 'GLOB ' + m.group(1), ''
    m = re.match(r'(\w+)\.(\w+)\.(\w+)$', v0)
    if m:
        return 'Other script', v0, ''
    m = re.match(r'(\w+)\.(\w+)(\s*[\*/].*)?$', v0)
    if m and m.group(1).lower() in ptype:
        t = ptype[m.group(1).lower()]
        return 'Other script', '%s.%s [%s]%s' % (m.group(1), m.group(2), t, m.group(3) or ''), decl_default(t, m.group(2)) or ''
    m = re.match(r'(\w+)(\s*[\*/].*)?$', v0)
    if m and m.group(1).lower() in props:
        p = props[m.group(1).lower()]
        return ('sls_mcm var' if len(p)>4 else 'sls_mcm'), m.group(1) + (m.group(2) or ''), p[2] or '(%s zero)' % p[0]
    m = re.match(r'(\w+)\[(\w+)\]$', v0)
    if m:
        return 'sls_mcm (menu idx)', '%s[%s]' % (m.group(1), m.group(2)), (props.get(m.group(2).lower(), [None, None, None])[2] or '')
    if re.search(r'\w+\(', v0):
        return 'computed', v0, ''
    return '?', v0, ''

out = []
tot = collections.Counter(); totstore = collections.Counter(); totpage = {}
ptitle = lambda p: TR.get(p, p)
for pg, rows in pages.items():
    c = collections.Counter(r['type'] for r in rows)
    tot.update(c)
    totpage[pg] = c
    out.append('\n### %s — `%s`  (%s)\n' % (ptitle(pg), pg, ', '.join('%s %d' % kv for kv in c.items())))
    out.append('| # | L | Label | Type | Storage | Default | Range / step | On change (handler line: effects) |')
    out.append('|---|---|---|---|---|---|---|---|')
    for n, r in enumerate(rows, 1):
        lab = r['label']
        lab_en = r['label_en'] if r['label'].startswith('"') else lab
        if lab_en.startswith('"') and lab_en.endswith('"'): lab_en = lab_en[1:-1]
        cl = classify(r['val'], r['type'])
        if r['type'] == 'Text':
            store = 'display: `%s`' % esc(r['val'][:70]) if not r['key'] else ('button `%s`' % r['key'] if not r.get('sel') == [] else 'text `%s`' % r['key'])
            if r['key'] and r.get('sel'): store = 'action button (`%s`)' % r['key']
            elif r['key']: store = 'display (`%s`), value `%s`' % (r['key'], esc(r['val'][:50]))
            else: store = 'display `%s`' % esc(r['val'][:70])
            dflt = ''
        else:
            kind, expr, dflt = cl[0], cl[1], (cl[2] if len(cl) > 2 else '')
            store = '%s: `%s`' % (kind, esc(expr[:90]))
            totstore[kind] += 1
        rng = ''
        if r.get('range'):
            rr = r['range']
            rng = '%s..%s / %s' % (rr.get('Min', '?'), rr.get('Max', '?'), rr.get('Interval', '?'))
            if rr.get('Default'): dflt = rr['Default'] + (' (code default %s)' % dflt if dflt and dflt.replace('.0', '') != rr['Default'].replace('.0', '') else '')
            rng += ' (L%s)' % r['rangeline']
        if r['type'] == 'Slider' and r.get('fmt'): rng += ' fmt %s' % r['fmt']
        eff = []
        for ln, s in (r.get('sel') or []) + (r.get('acc') or []):
            eff.append('L%d: %s' % (ln, '; '.join(s) if s else '(value only)'))
        if r['type'] == 'Menu' and r.get('menuopen'):
            pass
        flag = r.get('flag') or ''
        gate = ''
        if flag and 'Flag' in flag or flag in ('HardMode',):
            gate = ' ⟂%s' % flag
        out.append('| %d | %d | %s%s | %s | %s | %s | %s | %s |' % (n, r['line'], esc(lab_en[:70]), esc(gate), r['type'], store, esc(dflt[:40]), esc(rng), esc(' ‖ '.join(eff))[:600]))
summ = ['| Page | Toggle | Slider | Menu | KeyMap | Text | Total |', '|---|---|---|---|---|---|---|']
for pg, c in totpage.items():
    summ.append('| %s | %d | %d | %d | %d | %d | %d |' % (ptitle(pg), c['Toggle'], c['Slider'], c['Menu'], c['KeyMap'], c['Text'], sum(c.values())))
summ.append('| **Итого** | %d | %d | %d | %d | %d | **%d** |' % (tot['Toggle'], tot['Slider'], tot['Menu'], tot['KeyMap'], tot['Text'], sum(tot.values())))
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(summ) + '\n\nStorage of value-carrying options (toggle/slider/menu/keymap): ' + ', '.join('%s %d' % kv for kv in totstore.most_common()) + '\n' + '\n'.join(out) + '\n')
print(totstore)
