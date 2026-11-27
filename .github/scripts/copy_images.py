"""Copies every photo the site still loads from Squarespace into assets/uploads/
and points the site's content at the copies. Run once by the copy-images workflow."""
import os, re, unicodedata, urllib.parse, urllib.request

ROOT = os.getcwd()
DEST = os.path.join(ROOT, 'assets', 'uploads')
os.makedirs(DEST, exist_ok=True)
LINK = re.compile(r'https?://(?:images\.squarespace-cdn\.com|static1\.squarespace\.com)/[^\s"\'\)\]<>]+')
SKIP_DIRS = {'.git', '.github', 'assets', '_site', 'node_modules', 'vendor'}
TYPES = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/gif': 'gif', 'image/webp': 'webp', 'image/svg+xml': 'svg'}

files = []
for base, dirs, names in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    files += [os.path.join(base, n) for n in names if n.endswith(('.md', '.yml', '.yaml', '.html'))]

links = sorted({u for f in files for u in LINK.findall(open(f, encoding='utf-8').read())})

def clean_name(url):
    name = urllib.parse.unquote_plus(urllib.parse.urlparse(url).path.rsplit('/', 1)[-1])
    name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    name = re.sub(r'[^A-Za-z0-9.]+', '-', name).strip('-.').lower()
    stem, dot, ext = name.rpartition('.')
    if not dot:
        stem, ext = name, ''
    return (stem or 'image')[:60].strip('-'), ext

used, mapping, report = set(os.listdir(DEST)), {}, []
for url in links:
    stem, ext = clean_name(url)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (3dots site image copy)'})
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
            ctype = r.headers.get('Content-Type', '').split(';')[0].strip().lower()
    except Exception as e:
        report.append(f'FAILED {url} ({e})')
        continue
    if not data or not ctype.startswith('image/'):
        report.append(f'NOT AN IMAGE {url} ({ctype})')
        continue
    ext = TYPES.get(ctype, ext or 'img')
    name, n = f'{stem}.{ext}', 2
    while name in used:
        name, n = f'{stem}-{n}.{ext}', n + 1
    used.add(name)
    with open(os.path.join(DEST, name), 'wb') as out:
        out.write(data)
    mapping[url] = '/assets/uploads/' + name
    report.append(f'ok {name} {len(data)} bytes')

changed = 0
for f in files:
    text = open(f, encoding='utf-8').read()
    new = text
    for url in sorted(mapping, key=len, reverse=True):
        new = new.replace(url, mapping[url])
    if new != text:
        with open(f, 'w', encoding='utf-8') as out:
            out.write(new)
        changed += 1

summary = f'copied {len(mapping)} of {len(links)} images; updated {changed} files'
print(summary)
print('\n'.join(report))
with open(os.path.join(ROOT, '.github', 'scripts', 'copy-report.txt'), 'w', encoding='utf-8') as out:
    out.write(summary + '\n' + '\n'.join(report) + '\n')
