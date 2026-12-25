"""Check a tarball in isolation. Preinstall all tools before disconnecting."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sdk import verify, sha  # noqa: E402


def run(*cmd, timeout=180, expect=None):
    process = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, timeout=timeout)
    if expect:
        if not process.returncode or expect not in process.stdout:
            raise RuntimeError(f'expected {expect} from {cmd}: {process.stdout}')
    elif process.returncode:
        raise RuntimeError(f'{cmd}: {process.stdout}')
    return process.stdout


def configure(source, build, config, profile, native=False, **kwargs):
    return run(*([] if native else ['emcmake']), 'cmake', '-G', 'Ninja',
               '-S', source, '-B', build, f'-DOcctWasm_DIR={config}',
               f'-DPROFILE={profile}', **kwargs)


def negative_checks(sdk, source, work, config, profile, inputs):
    configure(source, work / 'native', config, profile, native=True, expect='wasm32 Emscripten')
    package = config / 'OcctWasmConfig.cmake'
    original = package.read_text()
    version = inputs['lock']['emscripten']['version']
    try:
        package.write_text(original.replace(version, '0.0.0'))
        configure(source, work / 'version', config, profile, expect='compiler mismatch')
    finally:
        package.write_text(original)
    for tk in ['TKPrim', *inputs['lock']['toolkits'][7:]]:
        lib = sdk / f'lib/lib{tk}.a'
        backup = work / lib.name
        lib.rename(backup)
        try:
            for case in ('Missing OcctWasm archive', 'checksum mismatch for'):
                if case.startswith('checksum'):
                    lib.write_bytes(b'corrupt')
                configure(source, work / 'corrupt', config, profile, expect=f'{case} {lib.name}')
                try:
                    verify(sdk, inputs)
                except RuntimeError:
                    continue
                raise AssertionError('damaged SDK accepted as cache hit')
        finally:
            backup.replace(lib)
    print('Rejected native target, compiler mismatch and missing or damaged libraries', flush=True)


def check(archive, work, bench=False):
    os.environ['PATH'] = str(ROOT / 'node_modules/.bin') + os.pathsep + os.environ['PATH']
    if sha(archive) != Path(str(archive) + '.sha256').read_text().split()[0]:
        raise ValueError('Archive checksum mismatch')
    work.mkdir(parents=True, exist_ok=False)
    with tarfile.open(archive) as tar:
        tar.extractall(work / 'SDK relocated', filter='data')
    sdk, = (work / 'SDK relocated').iterdir()
    manifest = json.loads((sdk / 'manifest.json').read_text())
    inputs = manifest['inputs']
    profile = inputs['profile']
    verify(sdk, inputs)
    config = sdk / 'lib/cmake/OcctWasm'
    source = work / 'source'
    build = work / 'bin'
    shutil.copytree(ROOT / 'examples/consumer', source)
    negative_checks(sdk, source, work, config, profile, inputs)
    cold_start = time.monotonic()
    configure(source, build, config, profile)
    print(run('ninja', '-C', build, '-j', '3', timeout=600), flush=True)
    cold = time.monotonic() - cold_start
    (build / 'cold.json').write_text(json.dumps({'seconds':cold}))
    frozen = work / 'runtime'
    frozen.mkdir()
    for name in ('occt.mjs', 'occt.wasm', 'occt.d.ts'):
        shutil.copyfile(build / name, frozen / name)
    shutil.copyfile(frozen / 'occt.d.ts', frozen / 'occt.d.mts')
    shutil.copyfile(build / 'occt.d.ts', build / 'occt.d.mts')
    shutil.copyfile(source / 'probe.mts', build / 'probe.mts')
    shutil.copyfile(ROOT / 'tests/worker.mjs', build / 'worker.mjs')
    run(ROOT / 'node_modules/.bin/tsc', '--strict', '--target', 'ES2022', '--module',
        'nodenext', '--ignoreConfig', build / 'probe.mts')
    test = ['node', ROOT / 'tests/run.mjs', build]
    print(run(*test, timeout=240), flush=True)
    if bench:
        print(run(*test, 'bench', '2', work.parent / 'shared.step', timeout=420), flush=True)
    op = source / 'operations.cpp'
    text = op.read_text()
    if text.count('radius = 2.0') != 1:
        raise ValueError('expected a single radius constant')
    edits = []
    for i in range(5 if bench else 1):
        radius = 3 if i % 2 == 0 else 2
        op.write_text(text.replace('radius = 2.0', f'radius = {radius}.0'))
        start = time.monotonic()
        log = run('ninja', '-C', build, '-v', timeout=600)
        edits.append(time.monotonic() - start)
        (work / f'edit-{i}.log').write_text(log)
        actions = re.findall(r'^\[\d+/\d+\] (.*)$', log, re.M)
        if (len(actions) != 2 or 'operations.cpp' not in actions[0] or ' -c ' not in actions[0]
                or 'occt.mjs' not in actions[1] or ' -c ' in actions[1]):
            raise AssertionError(log)
        print(run(*test, 'edit', str(radius)), flush=True)
    if 'no work to do' not in run('ninja', '-C', build, '-v'):
        raise AssertionError('unexpected rebuild')
    verify(sdk, inputs)
    if json.loads((sdk / 'manifest.json').read_text()) != manifest:
        raise AssertionError('SDK manifest changed')
    report = dict(seconds=edits, median=statistics.median(edits), p95=max(edits))
    (work / 'incremental.json').write_text(json.dumps(report))
    print(f'{profile}: one compilation, one link, zero kernel builds, no-op verified', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('work', type=Path, help='fresh directory')
    parser.add_argument('--bench', action='store_true')
    args = parser.parse_args()
    check(args.archive.resolve(), args.work.resolve(), args.bench)
