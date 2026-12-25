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
             ('lock', 'flags'), ('lock', 'toolkits'), ('compiler',), ('recipe',)):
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
