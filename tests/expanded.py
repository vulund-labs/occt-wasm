"""Compile the second consumer from an independently extracted SDK ZIP."""
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import time

from verify import configure, run, ROOT, verify


def report(build, wasm, seconds):
    members = []
    for line in (build / 'members.tsv').read_text().splitlines()[1:]:
        name = line.split('\t')[1].split('/')[-1]
        if name.startswith('libTK') and '.a(' in name:
            members.append(name)
    libs = Counter(x.split('.a(')[0][3:] for x in members)
    assert 'TKMesh' in libs
    raw = wasm.stat().st_size
    size = int(run('node', '-e', """
        const z = require('node:zlib')
        console.log(z.brotliCompressSync(require('node:fs').readFileSync(process.argv[1]),
          {params:{[z.constants.BROTLI_PARAM_QUALITY]:6}}).length)""", wasm))
    result = dict(seconds=seconds, median=statistics.median(seconds), raw=raw, brotli6=size,
                  members=sorted(members), libraries=libs)
    print({k:v for k,v in result.items() if k != 'members'}, flush=True)
    (build / 'link.json').write_text(json.dumps(result, indent=2))
    return libs


def check(sdk, work, edits):
    config = sdk / 'lib/cmake/OcctWasm'
    inputs = json.loads((sdk / 'manifest.json').read_text())['inputs']
    verify(sdk, inputs)
    source = work / 'coverage source'
    build = work / 'coverage'
    shutil.copytree(ROOT / 'tests/coverage', source)
    controls = source / 'inputs'
    controls.mkdir()
    subprocess.run(['sh', 'tests/coverage/native.sh', work], check=True)
    shutil.copyfile(work / 'control.igs', controls / 'control.igs')
    run(sys.executable, source / 'controls.py', controls)
    start = time.monotonic()
    configure(source, build, config, inputs['profile'])
    print(run('ninja', '-C', build, '-j', '3', timeout=600), flush=True)
    cold = time.monotonic() - start
    shutil.copyfile(source / 'probe.mjs', build / 'probe.mjs')
    shutil.copyfile(ROOT / 'tests/worker.mjs', build / 'worker.mjs')
    test = ['node', ROOT / 'tests/run.mjs', build, 'coverage']
    print(run(*test), flush=True)
    for host in ('node', 'browser'):
        print(run(work / 'iges', 'read', build / host / 'result.igs'))
        print(run(sys.executable, source / 'inspect_mesh.py', build / host / 'result'))
    shutil.copyfile(build / 'occt.wasm', build / 'unmodified.wasm')
    model = source / 'model.cpp'
    original = model.read_text()
    times = []
    for i in range(edits):
        model.write_text(original.replace('radius = 2.0', 'radius = 1.5') if i % 2 == 0 else original)
        t = time.monotonic()
        log = run('ninja', '-C', build, '-v', timeout=600)
        times.append(time.monotonic() - t)
        actions = re.findall(r'^\[\d+/\d+\] (.*)$', log, re.M)
        assert len(actions) == 2 and 'model.cpp' in actions[0] and ' -c ' in actions[0]
        assert 'occt.mjs' in actions[1] and ' -c ' not in actions[1]
        run(*test)
    assert 'no work to do' in run('ninja', '-C', build)
    verify(sdk, inputs)
    added = set(inputs['lock']['toolkits'][7:])
    libs = report(build, build / 'unmodified.wasm', times)
    assert added <= set(libs), added - set(libs)
    print('Coverage cold seconds', cold)
    (build / 'cold.json').write_text(json.dumps({'seconds':cold}))
    if (work / 'incremental.json').exists():
        times = json.loads((work / 'incremental.json').read_text())['seconds']
        legacy = report(work / 'bin', work / 'runtime/occt.wasm', times)
        assert not added.intersection(legacy), added.intersection(legacy)


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]))
