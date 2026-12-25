"""Check the producer cache contract without compiling OCCT."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import kernel

inputs = kernel.identity('O2')
initial = kernel.key(inputs)
for path in (('lock', 'occt', 'commit'), ('lock', 'occt', 'sha256'),
             ('lock', 'rapidjson', 'commit'), ('lock', 'rapidjson', 'sha256'),
             ('lock', 'features', 'USE_RAPIDJSON'), ('lock', 'flags'), ('lock', 'toolkits'), ('compiler',), ('recipe',)):
    changed = deepcopy(inputs)
    parent = changed
    for part in path[:-1]:
        parent = parent[part]
    parent[path[-1]] = 'changed'
    assert kernel.key(changed) != initial, path
assert kernel.key(kernel.identity('Os')) != initial

with tempfile.TemporaryDirectory(dir=kernel.CACHE.parent) as tmp:
    patch = Path(tmp) / 'example.patch'
    old = kernel.PATCHES
    try:
        kernel.PATCHES = [patch]
        patch.write_text('a')
        before = kernel.key(kernel.identity('O2'))
        patch.write_text('b')
        assert kernel.key(kernel.identity('O2')) != before
    finally:
        kernel.PATCHES = old
print('Cache identity changes with source, patch bytes, flags, toolkits, compiler and profile')

import sdk
from unittest.mock import patch

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / 'rapidjson').mkdir()
    (root / 'rapidjson/document.h').touch()
    good = ['-DHAVE_RAPIDJSON', '-I' + str(root)]
    kernel.check_parser(root, good)
    for args in (good[1:], ['-I/usr/include', *good], [*good, '-DHAVE_DRACO']):
        try:
            kernel.check_parser(root, args)
        except RuntimeError as e:
            assert 'RapidJSON' in str(e)
        else:
            raise AssertionError('invalid parser settings accepted')
    with patch.object(sdk, 'CACHE', root):
        (root / (sdk.LOCK['rapidjson']['sha256'] + '.tar.gz')).write_bytes(b'corrupt')
        try:
            sdk.source_tree(root, 'rapidjson')
        except RuntimeError as e:
            assert 'invalid source archive' in str(e)
        else:
            raise AssertionError('corrupt RapidJSON accepted')
print('Rejected disabled, wrong and damaged parser inputs')
