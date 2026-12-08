"""Check a composition against the studio's five rules (docs/skills/five-rules.md).

    python scripts/check_rules.py projects/<id>/versions/vNN

Reads the version's index.html (and storyboard/frames.json when it exists) and prints JSON:

    {"ok": bool, "problems": [{"rule", "code", "detail"}], "warnings": [...],
     "fonts": [...], "eases": [...], "frames": {"plain": n, "edited": n, "unlabeled": n}}

Problems (exit 1): more than one font family in use, italic text, rounded corners / 3D tilt /
rotation on an image or video (an element marked data-role="presenter" is skipped: a presenter
bubble is a look the creator chose), and storyboard frames without a plain/edited label or with
no plain beat at all. Warnings (exit 0): more than two different easings, no plain beat yet
because frames.json does not exist. The check reads code only; it never renders, never writes.
"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobscope  # noqa: E402  (RULING R51: every path stays inside the job folder)

GENERIC = {'serif', 'sans-serif', 'monospace', 'cursive', 'fantasy', 'system-ui', 'ui-sans-serif', 'ui-serif',
           'ui-monospace', 'inherit', 'initial', 'unset', 'revert', 'emoji', 'math', 'fangsong'}
CSS_RULE = re.compile(r'([^{}]+)\{([^{}]*)\}')
TAG = re.compile(r'<(img|video)\b([^>]*)>', re.I)
ATTR = re.compile(r'([\w:-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')')
SIZE = re.compile(r'(?:^|\s)(?:\d*\.?\d+(?:px|em|rem|%|vw|vh|vmin|vmax|pt)|xx?-small|small|medium|xx?-large|large)'
                  r'(?:\s*/\s*[\w.%-]+)?\s+(.+)$')
EASE = re.compile(r'\bease\s*:\s*([\'"])([^\'"]+)\1')
ROUND = re.compile(r'border-radius\s*:\s*([^;]+)', re.I)
TILT = re.compile(r'(perspective|rotate[XYZ3d]*\s*\(|rotate\s*:)', re.I)
GSAP_TILT = re.compile(r'\b(rotation[XYZ]?|rotate[XYZ]?|transformPerspective|skew[XY]?)\s*:', re.I)


def _strip_comments(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def _families(value):
    out = []
    for part in value.split(','):
        name = part.strip().strip('\'"').strip()
        if name and name.lower() not in GENERIC and not name.startswith('var('):
            out.append(name)
    return out


def _declarations(css):
    """(selector, body) for each rule, @font-face blocks excluded."""
    for selector, body in CSS_RULE.findall(css):
        selector = selector.strip()
        if '@font-face' in selector:
            continue
        yield selector.split('}')[-1].strip(), body


def _font_use(body):
    fonts, italic = [], False
    for prop, value in re.findall(r'(font-family|font-style|font)\s*:\s*([^;]+)', body, re.I):
        prop, value = prop.lower(), value.strip()
        if prop == 'font-family':
            fonts += _families(value)
        elif prop == 'font-style':
            italic = italic or 'italic' in value.lower() or 'oblique' in value.lower()
        else:
            italic = italic or bool(re.search(r'\b(italic|oblique)\b', value, re.I))
            match = SIZE.search(value)
            if match:
                fonts += _families(match.group(1))
    return fonts, italic


def _nonzero_radius(value):
    return any(float(n) > 0 for n in re.findall(r'(\d*\.?\d+)', value))


def _media(html):
    out = []
    for tag, attrs in TAG.findall(html):
        values = {m.group(1).lower(): m.group(3) if m.group(3) is not None else m.group(4) for m in ATTR.finditer(attrs)}
        out.append({'tag': tag.lower(), 'id': values.get('id', ''), 'classes': values.get('class', '').split(),
                    'style': values.get('style', ''), 'presenter': values.get('data-role', '') == 'presenter',
                    'src': values.get('src', '')})
    return out


def _compound_hits(compound, item):
    match = re.match(r'^([a-zA-Z][\w-]*|\*)?(.*)$', compound)
    tag, rest = match.group(1), match.group(2)
    if tag and tag != '*' and tag.lower() != item['tag']:
        return False
    ids, classes = re.findall(r'#([\w-]+)', rest), re.findall(r'\.([\w-]+)', rest)
    if not tag and not ids and not classes:
        return False
    return all(i == item['id'] for i in ids) and all(c in item['classes'] for c in classes)


def _selector_hits(selector, item):
    for part in selector.split(','):
        words = re.sub(r'::?[\w-]+(\([^)]*\))?', '', part).replace('>', ' ').replace('+', ' ').replace('~', ' ').split()
        if words and _compound_hits(words[-1], item):
            return True
    return False


def check(folder):
    folder = Path(folder)
    problems, warnings = [], []
    try:
        html = (folder / 'index.html').read_text(encoding='utf-8')
    except OSError:
        return {'ok': False, 'problems': [{'rule': 0, 'code': 'rules.no-index', 'detail': 'index.html is missing'}],
                'warnings': [], 'fonts': [], 'eases': [], 'frames': None}
    css = _strip_comments('\n'.join(re.findall(r'<style[^>]*>(.*?)</style>', html, re.S | re.I)))
    scripts = '\n'.join(re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S | re.I))
    inline = re.findall(r'\bstyle\s*=\s*"([^"]*)"', html, re.I) + re.findall(r"\bstyle\s*=\s*'([^']*)'", html, re.I)

    fonts, italic = [], False
    for _selector, body in _declarations(css):
        f, i = _font_use(body)
        fonts += f
        italic = italic or i
    for body in inline:
        f, i = _font_use(body)
        fonts += f
        italic = italic or i
    for value in re.findall(r'fontFamily\s*:\s*([\'"])(.+?)\1', scripts):
        fonts += _families(value[1])
    used = sorted(set(fonts), key=fonts.index)
    if len(used) > 1:
        problems.append({'rule': 2, 'code': 'rules.fonts', 'detail': f'{len(used)} font families: {", ".join(used)}'})
    if italic:
        problems.append({'rule': 2, 'code': 'rules.italic', 'detail': 'italic or oblique text'})

    for item in _media(html):
        if item['presenter']:
            continue
        bodies = [item['style']] + [body for selector, body in _declarations(css) if _selector_hits(selector, item)]
        name = item['id'] or item['src'] or item['tag']
        if any(_nonzero_radius(m) for body in bodies for m in ROUND.findall(body)):
            problems.append({'rule': 3, 'code': 'rules.rounded-media', 'detail': f'rounded corners on {name}'})
        if any(TILT.search(body) for body in bodies):
            problems.append({'rule': 3, 'code': 'rules.tilted-media', 'detail': f'rotation or 3D tilt on {name}'})
        targets = [f'#{item["id"]}'] if item['id'] else []
        targets += [f'.{c}' for c in item['classes']]
        for target in targets:
            for call in re.findall(rf'\.(?:to|from|fromTo|set)\(\s*[\'"][^\'"]*{re.escape(target)}(?![\w-])[^\'"]*[\'"]([^;]*)',
                                   scripts):
                if GSAP_TILT.search(call):
                    problems.append({'rule': 3, 'code': 'rules.tilted-media', 'detail': f'animated rotation on {name}'})
                    break

    eases = sorted(set(match[1] for match in EASE.findall(scripts)))
    if len(eases) > 2:
        warnings.append({'rule': 4, 'code': 'rules.eases', 'detail': f'{len(eases)} different easings: {", ".join(eases)}'})

    frames = None
    board = folder / 'storyboard' / 'frames.json'
    if board.exists():
        try:
            rows = json.loads(board.read_text(encoding='utf-8'))
            labels = [str(r.get('edit', '')).strip().lower() for r in rows]
        except (ValueError, AttributeError, TypeError):
            rows, labels = [], []
            problems.append({'rule': 5, 'code': 'rules.frames', 'detail': 'storyboard/frames.json cannot be read'})
        frames = {'plain': labels.count('plain'), 'edited': labels.count('edited'),
                  'unlabeled': sum(1 for x in labels if x not in ('plain', 'edited'))}
        if frames['unlabeled']:
            problems.append({'rule': 5, 'code': 'rules.unlabeled',
                             'detail': f'{frames["unlabeled"]} frame(s) without "edit": "plain" or "edited"'})
        if rows and not frames['plain']:
            problems.append({'rule': 5, 'code': 'rules.no-plain', 'detail': 'no plain beat in the storyboard'})
    else:
        warnings.append({'rule': 5, 'code': 'rules.no-frames',
                         'detail': 'storyboard/frames.json not written yet: run again after the stills'})
    return {'ok': not problems, 'problems': problems, 'warnings': warnings, 'fonts': used, 'eases': eases,
            'frames': frames}


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):  # Hebrew JSON on a Windows pipe/console
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args(argv)
    if (code := jobscope.refuse(args.folder)) is not None:
        return code
    result = check(args.folder)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
