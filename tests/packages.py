"""Verify the second SDK format and the exact shipped loader in isolated paths."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
from zipfile import ZipFile

from verify import ROOT, run
from expanded import check
from release import EXPORTS, INFO, PROFILE, RUNTIME, ZIP, validate, inventory


def runtime(archive, work):
    dest = work / 'isolated runtime'
    with ZipFile(archive) as z:
        z.extractall(dest)
    types = (dest / 'occt.d.mts').read_text()
    assert (dest / 'occt.d.ts').read_text() == types
    api = types.split('interface EmbindModule {')[1].split('\n}')[0]
    assert sorted(re.findall(r'^  (\w+)\(', api, re.M)) == EXPORTS
    doc = (dest / 'README.md').read_text()
    assert all(f'`{name}(' in doc for name in EXPORTS)
    shutil.copyfile(ROOT / 'examples/consumer/probe.mts', dest / 'probe.mts')
    shutil.copyfile(ROOT / 'tests/worker.mjs', dest / 'worker.mjs')
    run(ROOT / 'node_modules/.bin/tsc', '--strict', '--ignoreConfig', '--target', 'ES2022',
        '--module', 'nodenext', dest / 'probe.mts')
    print(run('node', ROOT / 'tests/run.mjs', dest, timeout=240), flush=True)
    for item in json.loads((dest / 'checks.json').read_text()).values():
        assert item['build'] == INFO, item


def packages(out):
    release = out / 'release'
    work = out / PROFILE
    validate(release, os.environ['RELEASE_COMMIT'])
    runtime(release / RUNTIME, work)
    with ZipFile(release / ZIP) as z:
        z.extractall(work / 'second SDK')
    sdk, = (work / 'second SDK').iterdir()
    first, = (work / 'SDK relocated').iterdir()
    assert inventory(sdk) == inventory(first)
    assert (sdk / 'manifest.json').read_bytes() == (first / 'manifest.json').read_bytes()
    assert (sdk / 'README.md').is_file()
    check(sdk, work, 1)


if __name__ == '__main__':
    packages(Path(sys.argv[1]).resolve())
