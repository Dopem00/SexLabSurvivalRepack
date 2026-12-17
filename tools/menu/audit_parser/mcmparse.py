import re, json, sys, collections
SRC = r"C:\Modding\MO2\mods\SexLab Survival Repack\Scripts\Source\sls_mcm.psc"
TR = r"C:\Modding\MO2\mods\SexLab Survival Repack\interface\translations\sl survival_english.txt"
lines = open(SRC, encoding='utf-8', errors='replace').read().split('\n')
tr = {}
for l in open(TR, 'rb').read().decode('utf-16').splitlines():
    if '\t' in l:
        k, v = l.split('\t', 1)
        tr[k.strip()] = v.strip()

def T(s):
    s = s.strip()
    if s.startswith('"') and s.endswith('"'):
        s = s[1:-1]
    return tr.get(s, s)

def indent(l):
    return len(l) - len(l.lstrip('\t '))

def strip_comment(l):
    # remove ; comments outside strings
    out = ''; q = False
    for c in l:
        if c == '"': q = not q
        if c == ';' and not q: break
        out += c
    return out

def find_block(start_pat, end_pat):
    s = next(i for i, l in enumerate(lines) if re.match(start_pat, l, re.I))
    e = next(i for i in range(s + 1, len(lines)) if re.match(end_pat, lines[i], re.I))
    return s, e

# property declarations
props = {}
for i, l in enumerate(lines):
    m = re.match(r'\s*(\w+(?:\[\])?)\s+Property\s+(\w+)(?:\s*=\s*([^\s;]+))?\s+Auto', l, re.I)
    if m:
        props[m.group(2).lower()] = (m.group(1), m.group(2), m.group(3), i + 1)

# split args respecting parens/strings
def split_args(s):
    args = []; depth = 0; q = False; cur = ''
    for c in s:
        if c == '"': q = not q
        if not q:
            if c in '([': depth += 1
            elif c in ')]':
                if depth == 0:
                    args.append(cur); return args
                depth -= 1
            elif c == ',' and depth == 0:
                args.append(cur); cur = ''; continue
        cur += c
    args.append(cur)
    return args

# Header too (2026-12-14): without it the SKSE menu lost all 125 section titles of the MCM (comment 14353)
ADD = re.compile(r'Add(Toggle|Slider|Menu|KeyMap|Text|Input|Color|Header)Option\s*\(', re.I)

def oidkey(expr):
    expr = expr.strip()
    m = re.match(r'\(?\s*Option\s*==\s*StorageUtil\.GetIntValue\(\s*Self\s*,\s*"([^"]+)"', expr, re.I)
    if m: return 'SU:' + m.group(1)
    return None

# ---- pages
ps, pe = find_block(r'event OnPageReset', r'endevent')
pages = collections.OrderedDict()
cur = None
for i in range(ps, pe):
    l = strip_comment(lines[i])
    m = re.search(r'page\s*==\s*"(\$SLS_p\w+)"', l, re.I)
    if m and re.match(r'\s*(Else)?If', l, re.I):
        cur = m.group(1); pages[cur] = []; continue
    if cur is None: continue
    for am in ADD.finditer(l):
        typ = am.group(1)
        args = split_args(l[am.end():])
        label = args[0].strip()
        val = args[1].strip() if len(args) > 1 else ''
        fmt = args[2].strip() if typ == 'Slider' and len(args) > 2 else ''
        flag = args[-1].strip() if len(args) > (3 if typ == 'Slider' else 2) else ''
        pre = l[:am.start()]
        key = None
        m2 = re.search(r'StorageUtil\.SetIntValue\(\s*Self\s*,\s*"([^"]+)"\s*,\s*$', pre, re.I)
        if m2: key = 'SU:' + m2.group(1)
        else:
            m3 = re.search(r'(\w+(?:\[[^\]]+\])?)\s*=\s*$', pre)
            if m3: key = m3.group(1)
        pages[cur].append(dict(line=i + 1, type=typ, label=label, val=val, fmt=fmt, flag=flag, key=key))

# ---- handlers
def handlers(event_name):
    s, e = find_block(r'(event|Event)\s+' + event_name + r'\b', r'\s*endevent')
    out = collections.defaultdict(list)
    i = s + 1
    while i < e:
        l = strip_comment(lines[i])
        if re.match(r'\s*(Else)?If\b', l, re.I) and re.search(r'option\s*==', l, re.I):
            keys = []
            for m in re.finditer(r'option\s*==\s*(StorageUtil\.GetIntValue\(\s*Self\s*,\s*"([^"]+)"\s*\)|[\w\[\]]+)', l, re.I):
                if m.group(2): keys.append('SU:' + m.group(2))
                else: keys.append(m.group(1))
            ind = indent(lines[i])
            body = []; j = i + 1
            while j < e:
                lj = lines[j]
                if lj.strip() and indent(lj) <= ind: break
                body.append((j + 1, strip_comment(lj).strip()))
                j += 1
            for k in keys:
                out[k.lower()].append((i + 1, [b for b in body if b[1]]))
            i += 1
            continue
        i += 1
    return out

H = {n: handlers(n) for n in ['OnOptionSelect', 'OnOptionSliderOpen', 'OnOptionSliderAccept', 'OnOptionMenuOpen', 'OnOptionMenuAccept', 'OnOptionKeyMapChange', 'OnOptionDefault', 'OnOptionHighlight', 'OnOptionInputAccept', 'OnOptionInputOpen']
     if any(re.match(r'(event|Event)\s+' + n + r'\b', x) for x in lines)}

UI = re.compile(r'^(SetToggleOptionValue|SetSliderOptionValue|SetMenuOptionValue|SetTextOptionValue|SetKeyMapOptionValue|ForcePageReset|SetInfoText|SetOptionFlags|SetInputOptionValue|SetMenuDialog\w*|SetSliderDialog\w*|SetSliderOptions|SetInputDialog\w*)\b', re.I)

def summarize(body, max_items=6):
    eff = []
    for ln, b in body:
        if UI.match(b): continue
        if re.match(r'^(If|ElseIf|Else|EndIf|While|EndWhile|Return)\b', b, re.I):
            m = re.search(r'(ShowMessage|Debug\.Messagebox)', b, re.I)
            if m: eff.append('confirm/msg')
            # calls inside conditions
            for c in re.findall(r'([A-Za-z_][\w\.]*)\s*\(', b):
                if c.lower() not in ('if', 'elseif', 'showmessage', 'game.getformfromfile', 'storageutil.getintvalue', 'storageutil.getfloatvalue', 'getintvalue', 'getvalueint') and not UI.match(c):
                    eff.append(c + '()?')
            continue
        b2 = re.sub(r'"[^"]{40,}"', '"…"', b)
        eff.append(b2[:110])
    # dedupe
    seen = []; [seen.append(x) for x in eff if x not in seen]
    if len(seen) > max_items:
        seen = seen[:max_items] + ['… (+%d)' % (len(seen) - max_items)]
    return seen

def slider_range(key):
    for ln, body in H.get('OnOptionSliderOpen', {}).get(key.lower(), []):
        for _, b in body:
            m = re.search(r'SetSliderOptions\((.*)\)', b, re.I)
            if m:
                d = dict(re.findall(r'(\w+)\s*=\s*([^,]+?)\s*(?:,|$)', m.group(1)))
                return d, ln
            m = re.search(r'SetSliderDialogRange\(([^,]+),([^)]+)\)', b, re.I)
        # fallback older style
        dd = {}
        for _, b in body:
            for nm, rx in [('Default', r'SetSliderDialogDefaultValue\(([^)]+)\)'), ('Interval', r'SetSliderDialogInterval\(([^)]+)\)')]:
                m = re.search(rx, b, re.I)
                if m: dd[nm] = m.group(1)
            m = re.search(r'SetSliderDialogRange\(([^,]+),([^)]+)\)', b, re.I)
            if m: dd['Min'] = m.group(1); dd['Max'] = m.group(2)
        if dd: return dd, ln
    return None, None

def backing(opt):
    v = opt['val']
    if opt['type'] in ('Text',) and not opt['key']:
        return 'display'
    return v

result = {}
for pg, opts in pages.items():
    rows = []
    for o in opts:
        k = (o['key'] or '').lower()
        row = dict(o)
        row['label_en'] = T(o['label'])
        if k:
            hsel = H.get('OnOptionSelect', {}).get(k, [])
            hacc = H.get('OnOptionSliderAccept', {}).get(k, []) + H.get('OnOptionMenuAccept', {}).get(k, []) + H.get('OnOptionKeyMapChange', {}).get(k, []) + H.get('OnOptionInputAccept', {}).get(k, [])
            hdef = H.get('OnOptionDefault', {}).get(k, [])
            row['sel'] = [(ln, summarize(b)) for ln, b in hsel]
            row['acc'] = [(ln, summarize(b)) for ln, b in hacc]
            row['def'] = [(ln, summarize(b, 3)) for ln, b in hdef]
            rng, rl = slider_range(k) if o['type'] == 'Slider' else (None, None)
            row['range'] = rng; row['rangeline'] = rl
            mo = H.get('OnOptionMenuOpen', {}).get(k, [])
            row['menuopen'] = [(ln, [b for _, b in body][:3]) for ln, body in mo]
        rows.append(row)
    result[pg] = rows
json.dump(dict(pages=result, props={k: v for k, v in props.items()}), open(sys.argv[1], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
tot = collections.Counter()
for pg, rows in result.items():
    c = collections.Counter(r['type'] for r in rows)
    tot.update(c)
    nohandler = [r['label'] for r in rows if r['key'] and not (r.get('sel') or r.get('acc'))]
    print(pg, dict(c), 'nohandler:', len(nohandler), nohandler[:8])
print('TOTAL', dict(tot), sum(tot.values()))
