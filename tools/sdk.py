"""Produce a movable SDK from locked upstream inputs or a verified local cache."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request

from kernel import CACHE, LOCK, PATCHES, ROOT, build, identity, key, sha

CONFIG = ROOT / 'cmake/OcctWasmConfig.cmake.in'
NOTICES = ['LICENSE_LGPL_21.txt', 'OCCT_LGPL_EXCEPTION.txt']


def source_tree(work, name):
    spec = LOCK[name]
    repo = spec['repository'].removeprefix('https://github.com/').removesuffix('.git')
    url = f"https://codeload.github.com/{repo}/tar.gz/{spec['commit']}"
    archive = CACHE / (spec['sha256'] + '.tar.gz')
    if not archive.exists():
        download = work / 'download.tar.gz'
        urllib.request.urlretrieve(url, download)
        if sha(download) != spec['sha256']:
            raise RuntimeError(f'checksum mismatch for {url}')
        download.replace(archive)
    if sha(archive) != spec['sha256']:
        raise RuntimeError(f'invalid source archive {archive}')
    with tarfile.open(archive) as tar:
        tar.extractall(work, filter='data')
    source = work / (repo.split('/')[-1] + '-' + spec['commit'])
    if name != 'occt':
        return source
    for patch in PATCHES:
        subprocess.check_call(['patch', '-p1', '-i', patch], cwd=source)
    return source


def inventory(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p != root / 'manifest.json'}


def verify(root, inputs):
    manifest = json.loads((root / 'manifest.json').read_text())
    if (inputs != manifest['inputs'] or key(inputs) != manifest['key']
            or manifest['files'] != inventory(root)
            or not all((root / 'lib' / f'lib{tk}.a').is_file() for tk in LOCK['toolkits'])):
        raise RuntimeError(f'incompatible or damaged SDK at {root}')


def package(source, parser, install, root, inputs):
    root.mkdir()
    shutil.copytree(install / 'include', root / 'include')
    shutil.copytree(parser / 'include/rapidjson', root / 'include/rapidjson')
    shutil.copyfile(parser / LOCK['rapidjson']['notice'], root / 'RapidJSON-license.txt')
    cmake = root / 'lib/cmake/OcctWasm'
    cmake.mkdir(parents=True)
    commands = []
    for lib in sorted((install / 'lib').glob('libTK*.a')):
        shutil.copyfile(lib, root / 'lib' / lib.name)
        commands.append(f'_occt_archive({lib.name} {sha(lib)})')
    if len(commands) != 33:
        raise RuntimeError(f'unexpected OCCT toolkit count {len(commands)}')
    for name in ('XSTEPResource', 'XSMessage', 'SHMessage', 'UnitsAPI', 'BOPAlgo'):
        shutil.copytree(source / 'resources' / name, root / 'resources' / name)
    for name in NOTICES:
        shutil.copyfile(source / name, root / name)
    for name in ('LICENSE', 'NOTICE.md', 'dependencies.lock.json'):
        shutil.copyfile(ROOT / name, root / name)
    shutil.copyfile(ROOT / 'SDK.md', root / 'README.md')
    for patch in PATCHES:
        (root / 'patches').mkdir(exist_ok=True)
        shutil.copyfile(patch, root / 'patches' / patch.name)
    config = CONFIG.read_text().replace('@VERSION@', LOCK['emscripten']['version'])
    config = config.replace('@OCCT@', LOCK['occt']['version']).replace('@SDK@', LOCK['sdk'])
    config = config.replace('@PROFILE@', inputs['profile'])
    config = config.replace('@FLAGS@', ' '.join(LOCK['flags']))
    (cmake / 'OcctWasmConfig.cmake').write_text(config.replace('@ARCHIVES@', '\n'.join(commands)))
    manifest = dict(inputs=inputs, key=key(inputs), files=inventory(root))
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    verify(root, inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=LOCK['profiles'], default=LOCK['defaultProfile'])
    parser.add_argument('-j', type=int, default=min(8, os.cpu_count() or 2))
    args = parser.parse_args()
    start = time.monotonic()
    inputs = identity(args.profile)
    inputs['packager'] = [sha(Path(__file__)), sha(CONFIG), sha(ROOT / 'NOTICE.md'), sha(ROOT / 'LICENSE'), sha(ROOT / 'SDK.md')]
    CACHE.mkdir(exist_ok=True)
    name = f"occt-wasm-{LOCK['sdk']}-{args.profile}"
    entry = CACHE / key(inputs)
    out = ROOT / 'out'
    out.mkdir(exist_ok=True)
    archive = out / (name + '.tar.gz')
    if entry.exists():
        verify(entry, inputs)
        print(f'Using verified SDK {entry}')
    else:
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            work = Path(tmp)
            source = source_tree(work, 'occt')
            parser = source_tree(work, 'rapidjson')
            build(source, parser, work / 'build', args.profile, args.j)
            package(source, parser, work / 'build/install', work / 'sdk', inputs)
            (work / 'sdk').rename(entry)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        path = Path(tmp) / archive.name
        with tarfile.open(path, 'w:gz', compresslevel=4) as tar:
            tar.add(entry, arcname=name)
        path.replace(archive)
    digest = sha(archive)
    Path(str(archive) + '.sha256').write_text(f'{digest}  {archive.name}\n')
    result = dict(archive=archive.name, sha256=digest, size=archive.stat().st_size,
                  seconds=time.monotonic() - start, jobs=args.j, key=key(inputs))
    (out / (name + '.json')).write_text(json.dumps(result, indent=2) + '\n')
    print(result)


if __name__ == '__main__':
    main()
