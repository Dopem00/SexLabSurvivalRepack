# Build the SKSE Menu Framework option table for SL Survival from the MCM script (stage 2 of the cold audit).
#
# Input : audit_parser\mcmparse.py output (every Add*Option of sls_mcm.OnPageReset with its handlers) + the English
#         translation file. Output: Menu.json, read by SLSurvivalFramework.dll (src\SlsMenu.cpp).
#
# How an option is applied: the DLL does not re-implement any setting. It gives the option a fresh option ID (written
# into the MCM's own OID variable or StorageUtil key), sets StorageUtil "CurrentPage", and calls the MCM's own SkyUI
# handler (OnOptionSelect / OnOptionSliderAccept / OnOptionMenuAccept / OnOptionKeyMapChange) through
# sls_mcm.SLSFW_ApplyBatch after the SKSE menu closes. Options whose handler asks for confirmation are marked "confirm":
# the menu asks, and sls_mcm.ShowMessage answers yes while the batch runs (0.9.2). Values the DLL cannot read natively,
# ranges computed in code and the loop-built pages come from a runtime capture of the MCM page (sls_mcm.SLSFW_CapturePage).
#
# Reading values: the DLL reads the variables natively (no Papyrus call, no lock). "read" describes where.
#
# Run: python -I gen_menu.py   (rerunnable; regenerates audit_parser\mcm_now.json from the current sls_mcm.psc first)
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PARSER = os.path.join(HERE, 'audit_parser', 'mcmparse.py')
PARSED = os.path.join(HERE, 'audit_parser', 'mcm_now.json')
SRC = r'C:\Modding\MO2\work\SLS_integration\src\sls_mcm.psc'
TR = r'C:\Modding\MO2\mods\SexLab Survival Repack\interface\translations\sl survival_english.txt'
OUT = r'C:\Modding\MO2\work\SLSFramework\data\SKSE\Plugins\SLSurvivalFramework\Menu.json'  # shipped by the framework's package.ps1
if len(sys.argv) > 1:
    OUT = sys.argv[1]  # dry run: write elsewhere to compare with the shipped file

# pages built in loops or statistics: shipped empty and drawn from a runtime capture of the MCM page (SLSFW 0.9.2,
# sls_mcm.SLSFW_CapturePage)
DYNAMIC_PAGES = {'$SLS_pInnRoomPrices', '$SLS_pStatsInfo', '$SLS_pStatsInfo2'}
CTYPE = {'toggle': 'G', 'slider': 'S', 'menu': 'M', 'keymap': 'K', 'button': 'T', 'color': 'C'}

tr = {}
for line in open(TR, 'rb').read().decode('utf-16').splitlines():
    if '\t' in line:
        k, v = line.split('\t', 1)
        tr[k.strip().lower()] = v.strip().replace('\\n', '\n')


def T(s):
    s = (s or '').strip()
    if s.startswith('"') and s.endswith('"'):
        s = s[1:-1]
    return tr.get(s.lower(), s)


def fmt(f):
    """SkyUI slider format ("{1}%", "$SLS_Gold") -> printf."""
    f = T(f) if f else ''
    if not f:
        return '%.0f'
    out = re.sub(r'\{(\d)\}', lambda m: '%%.%sf' % m.group(1), f.replace('%', '%%'))
    return out if '%.' in out else out + ' %.0f'


GFF = re.compile(r'\(Game\.GetFormFromFile\((0x[0-9A-Fa-f]+),\s*"([^"]+)"\)\s*as\s*(\w+)\)')


def parse_read(v):
    """The value expression of an Add*Option call -> a read spec, or None if the DLL cannot read it natively."""
    v = v.strip()
    neg = False
    m = re.fullmatch(r'(.*?)\s+as\s+(Bool|Int|Float)', v)
    if m:
        v = m.group(1).strip()
    if v.startswith('!'):
        neg, v = True, v[1:].strip()
        m = re.fullmatch(r'(.*?)\s+as\s+(Bool|Int|Float)', v)
        if m:
            v = m.group(1).strip()
    spec = None
    m = re.fullmatch(r'StorageUtil\.Get(Int|Float)Value\((Self|None),\s*"([^"]+)"(?:,\s*(?:Missing\s*=\s*)?([-\d.]+))?\)', v)
    if m:
        spec = {'k': 'su', 'float': m.group(1) == 'Float', 'owner': m.group(2).lower(), 'key': m.group(3),
                'missing': float(m.group(4) or 0)}
    elif re.fullmatch(r'\w+(\.\w+)*', v):
        spec = {'k': 'var', 'path': v.split('.')}
    elif (m := re.fullmatch(r'(\w+(?:\.\w+)*)\.GetValue(Int)?\(\)', v)):
        spec = {'k': 'glob', 'path': m.group(1).split('.')}
    elif (m := re.fullmatch(GFF.pattern + r'\.GetValue(Int)?\(\)', v)) and m.group(3) == 'GlobalVariable':
        spec = {'k': 'globid', 'id': int(m.group(1), 16), 'plugin': m.group(2)}
    elif (m := re.fullmatch(GFF.pattern + r'\.(\w+)', v)):
        spec = {'k': 'script', 'id': int(m.group(1), 16), 'plugin': m.group(2), 'script': m.group(3),
                'prop': m.group(4)}
    if spec is not None and neg:
        spec['not'] = True
    return spec


def parse_menu(v):
    """"Arr[Idx]" -> {'k':'menu', items: read spec of a string array, index: read spec}."""
    m = re.fullmatch(r'([\w.]+)\[(.+)\]', v.strip())
    if not m:
        return None
    items, index = parse_read(m.group(1)), parse_read(m.group(2))
    if not items or items['k'] != 'var' or not index:
        return None
    return {'k': 'menu', 'items': items['path'], 'index': index}


# Buttons whose label the page code builds from variables (crosshair target, selected slot). The menu cannot know
# those values, so it names what the button does instead of showing the Papyrus expression (2026-12-14).
CODE_LABELS = {
    'StrongFemString': 'Add / Remove Strong Female (crosshair target)',
    'FollowerName + IsDynamicNpc': 'Track / Untrack Trauma (crosshair follower)',
    'AddRemoveString': 'Add / Remove Lactacid Voice (crosshair target)',
    'S1 + "$SLS_AddLicException"': 'Add / Remove Licence Exception (selected item)',
}


def code_label(raw):
    """Readable label for a label expression, or None when the label is a plain string."""
    raw = raw.strip()
    if raw in CODE_LABELS:
        return CODE_LABELS[raw]
    if '+' not in raw and not re.fullmatch(r'[A-Za-z_]\w*', raw):
        return None
    words = [T(s).strip().rstrip(':') for s in re.findall(r'"([^"]*)"', raw)]
    text = ' '.join(w for w in words if w)
    if not text:
        raise SystemExit('gen_menu: no readable label for %r - add it to CODE_LABELS' % raw)
    return text + (' (crosshair target)' if 'crosshair' in raw.lower() else '')


# Buttons that wipe lists or saved data at once although the MCM never asks: the menu asks first (2026-12-16).
ALWAYS_CONFIRM = {
    '$SLS_LicClearApiBlockForms',            # Clear Blocking Forms
    '$SLS_TradeRestrictResetAllMerchants',   # Reset All Merchants (also blanks the saved merchant json)
    '$SLS_BikiniClearList',                  # Clear Bikini Lists
}


def handler_lines(o):
    return [x for h in o.get('sel', []) + o.get('acc', []) for x in h[1]]


def main():
    subprocess.run([sys.executable, '-I', PARSER, PARSED], check=True, stdout=subprocess.DEVNULL)
    parsed = json.load(open(PARSED, encoding='utf-8'))
    info_id = 100000  # info texts: own id range, so the option ids stay what they were
    pages, stats = [], {'headers': 0, 'info': 0, 'dropped_texts': [], 'options': 0, 'confirm': 0, 'runtime_range': 0, 'unreadable': 0, 'dynamic_pages': sorted(DYNAMIC_PAGES)}
    oid = 0
    for page, opts in parsed['pages'].items():
        if page in DYNAMIC_PAGES:
            pages.append({'id': page, 'title': T(page), 'dynamic': True, 'items': []})
            continue
        items = []
        for o in opts:
            t = o['type']
            label = o.get('label_en') or T(o['label'])
            key = o.get('key') or ''
            if t == 'Text' and o.get('sel'):
                label = code_label(o['label']) or label
            if t == 'Header':
                # MCM section title: a separator line with text (an older DLL reads any unknown type the same way)
                label = label.strip().rstrip(':')
                if label and not label.startswith('$'):
                    items.append({'type': 'header', 'label': label})
                    stats['headers'] += 1
                continue
            if t == 'Text':
                # texts with a select handler are action buttons; the others show a value (hunger points, exp rank...):
                # label + the value from the page capture (SLSFW 0.9.5). A label the page code computes (crosshair
                # NPC, loop index) has no fixed text to show or to match the capture with: left out.
                if o.get('sel'):
                    kind = 'button'
                else:
                    lab = o['label'].strip()
                    if label and not label.startswith('$') and re.fullmatch(r'"[^"]*"', lab) and lab.strip('"').strip():
                        info_id += 1
                        items.append({'id': info_id, 'type': 'info', 'label': label.strip(), 'raw': lab.strip('"'), 'ctype': 'T'})
                        stats['info'] += 1
                    else:
                        stats['dropped_texts'].append(lab)
                    continue
            else:
                kind = t.lower()
            if not key:
                continue
            oid += 1
            item = {'id': oid, 'type': kind, 'label': label, 'line': o['line']}
            lab = o['label'].strip().strip('"')
            # the label exactly as the page code passes it: matched against the runtime capture of the page
            item['raw'], item['ctype'] = lab, CTYPE.get(kind, '?')
            info = tr.get((lab + '_Info').lower())
            if info:
                item['info'] = info
            if key.startswith('SU:'):
                item['oidSu'] = key[3:]
            else:
                item['oidVar'] = key
            if o.get('flag') == 'HardMode':
                item['hard'] = True
            if kind == 'keymap':
                # the keymap handler asks only when SkyUI reports a clash with a game control; the batch passes no
                # clash, and the menu checks clashes itself when a key is pressed (2026-12-16)
                pass
            elif lab in ALWAYS_CONFIRM or any('confirm/msg' in x for x in handler_lines(o)):
                item['confirm'] = True  # the menu asks first; the handler's ShowMessage then answers yes
                stats['confirm'] += 1
            if kind == 'menu':
                rd = parse_menu(o['val'])
            elif kind == 'button':
                rd = None
            else:
                rd = parse_read(o['val'])
            if kind != 'button':
                if rd is None:
                    stats['unreadable'] += 1
                else:
                    item['read'] = rd
            if kind == 'slider':
                r = o.get('range') or {}
                try:
                    item['min'], item['max'] = float(r['Min']), float(r['Max'])
                    item['step'] = float(r.get('Interval') or 1)
                    item['default'] = float(r['Default'])
                except (KeyError, TypeError, ValueError):
                    item['rangeRuntime'] = True  # range computed in code: taken from the page capture
                    stats['runtime_range'] += 1
                item['fmt'] = fmt(o.get('fmt'))
            items.append(item)
            stats['options'] += 1
        pages.append({'id': page, 'title': T(page), 'items': items})
    # menu option arrays hold $SLS_ keys set at runtime: ship the English strings so the DLL can show them
    strings = {k: v for k, v in tr.items() if k.startswith('$sls_')}
    json.dump({'version': 1, 'source': 'sls_mcm.psc', 'pages': pages, 'strings': strings}, open(OUT, 'w', encoding='utf-8'),
              indent=1, ensure_ascii=False)
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
