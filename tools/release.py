"""Stage and verify release files without credentials or network access."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from kernel import LOCK, ROOT, sha
from sdk import inventory, verify, NOTICES

VERSION = LOCK['sdk']
OCCT = LOCK['occt']['version']
TAG = f'occt-{OCCT}-vulund-{VERSION}'
TITLE = f'OCCT {OCCT} — Vulund {VERSION}'
PROFILE = LOCK['defaultProfile']
INFO = dict(occt=OCCT, vulund=VERSION, emscripten=LOCK['emscripten']['version'],
            architecture='wasm32', simd='-msimd128' in LOCK['flags'], optimization=PROFILE)
EXPORTS = sorted('version initResources cut stats measure mesh exportFixture openStep release close live heapBytes'.split())
TAR, ZIP, RUNTIME = [TAG + suffix for suffix in ('-sdk.tar.gz', '-sdk.zip', '-runtime.zip')]
ARCHIVES = [TAR, ZIP, RUNTIME]
FILES = [*ARCHIVES, 'CHANGELOG.md', 'manifest.json', 'SHA256SUMS']
NOTES = [*NOTICES, 'RapidJSON-license.txt', 'NOTICE.md', 'LICENSE', 'dependencies.lock.json']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_tag(tag):
    triple = r'(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}'
    require(re.fullmatch(triple, VERSION) and re.fullmatch(triple, OCCT)
            and tuple(map(int, VERSION.split('.'))) >= (0, 2, 0)
            and tag == TAG, 'tag must match the two locked versions')
    require(f'## {TAG}' in (ROOT / 'CHANGELOG.md').read_text().splitlines(), 'missing changelog')


def archive_info(folder):
    return {name: dict(bytes=(folder / name).stat().st_size, sha256=sha(folder / name))
            for name in ARCHIVES}


def sums(folder):
    return ''.join(f'{sha(folder / name)}  {name}\n' for name in FILES[:-1])


def validate(folder, commit):
    check_tag(TAG)
    require(set(folder.iterdir()) == {folder / name for name in FILES}
            and all(p.is_file() and not p.is_symlink() and p.stat().st_size for p in folder.iterdir()),
            'unexpected or missing assets')
    require((folder / 'SHA256SUMS').read_text() == sums(folder), 'checksum mismatch')
    manifest = json.loads((folder / 'manifest.json').read_text())
    require(manifest['tag'] == TAG and manifest['commit'] == commit
            and manifest['version'] == INFO and manifest['lock'] == LOCK
            and manifest['exports'] == EXPORTS and manifest['archives'] == archive_info(folder)
            and manifest['run'].isdigit() and manifest['compiler']
            and sha(folder / 'CHANGELOG.md') == sha(ROOT / 'CHANGELOG.md'), 'manifest mismatch')
    return manifest


def pack(out, commit, run):
    check_tag(TAG)
    work = out / PROFILE
    sdk, = (work / 'SDK relocated').iterdir()
    inputs = json.loads((sdk / 'manifest.json').read_text())['inputs']
    require(inputs['lock'] == LOCK and inputs['profile'] == PROFILE, 'incorrect SDK')
    verify(sdk, inputs)
    release = out / 'release'
    release.mkdir()
    shutil.copyfile(out / (sdk.name + '.tar.gz'), release / TAR)
    with ZipFile(release / ZIP, 'x', ZIP_DEFLATED, compresslevel=4) as archive:
        for p in sorted(sdk.rglob('*')):
            archive.write(p, p.relative_to(sdk.parent))
    with ZipFile(release / RUNTIME, 'x', ZIP_DEFLATED) as archive:
        for name in ['occt.mjs', 'occt.wasm', 'occt.d.ts', 'occt.d.mts']:
            archive.write(work / 'runtime' / name, name)
        for name in NOTES:
            archive.write(sdk / name, name)
        archive.write(ROOT / 'RUNTIME.md', 'README.md')
        archive.writestr('SOURCE.txt', f'https://github.com/vulund-labs/occt-wasm/tree/{commit}\n'
                         'Follow README.md at this revision to rebuild examples/consumer.\n')
    shutil.copyfile(ROOT / 'CHANGELOG.md', release / 'CHANGELOG.md')
    manifest = dict(tag=TAG, commit=commit, run=run, version=INFO, compiler=inputs['compiler'],
                    lock=LOCK, exports=EXPORTS, archives=archive_info(release))
    (release / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (release / 'SHA256SUMS').write_text(sums(release))
    validate(release, commit)
    print((release / 'SHA256SUMS').read_text(), flush=True)


if __name__ == '__main__':
    pack(Path(sys.argv[1]), os.environ['RELEASE_COMMIT'], os.environ['RELEASE_RUN'])
