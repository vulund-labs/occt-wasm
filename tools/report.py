"""Select among passing results from tests/verify.py --bench and native readback."""
import json
from pathlib import Path
import sys
from kernel import LOCK, sha

root = Path(sys.argv[1])
rows = []
for profile in LOCK['profiles']:
    result = root / profile
    records = result / 'bin'
    raw = json.loads((records / 'benchmark.json').read_text())
    checks = json.loads((records / 'checks.json').read_text())
    if not (records / 'native.log').read_text().startswith('Native readback, shared solids'):
        raise ValueError(f'missing native verification for {profile}')
    timing = raw['timingsMs']
    for op in ('init', 'cut', 'mesh', 'import', 'export', 'total'):
        if len(timing[op]['samples']) != (10 if op == 'init' else 30):
            raise ValueError(f'incomplete {op} samples')
    edits = json.loads((result / 'incremental.json').read_text())
    if len(edits['seconds']) != 5:
        raise ValueError('incomplete edits')
    build, = root.glob(f'occt-wasm-*-{profile}.json')
    cold = json.loads(build.read_text())
    rows.append(dict(profile=profile, medianMs=timing['total']['median'],
                     p95Ms=timing['total']['p95'], initMs=timing['init']['median'],
                     brotli=raw['brotli6'], wasm=raw['raw'], heap=raw['heap'],
                     rssKiB=raw['rssKiB'], node=raw['node'], chrome=checks['browser']['version'],
                     cold=cold, editMedianSec=edits['median']))
if len({(row['node'], row['chrome'], row['cold']['jobs']) for row in rows}) != 1:
    raise ValueError('different runtimes or build parallelism')
limit = min(row['medianMs'] for row in rows) * 1.05
winner = min((r for r in rows if r['medianMs'] <= limit), key=lambda r: r['brotli'])
print(json.dumps(dict(selected=winner['profile'], step=sha(root / 'shared.step'), rows=rows), indent=2))
