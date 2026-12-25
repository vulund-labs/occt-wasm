"""Independent binary and text checks for the known untransformed box."""
import json
import math
from pathlib import Path
import struct
import sys


def check(triangles):
    assert len(triangles) == 12
    axes = zip(*(v for tri in triangles for v in tri))
    for values, upper in zip(axes, (2, 3, 4), strict=True):
        assert all(math.isfinite(x) for x in values)
        assert abs(min(values)) < 1e-4 and abs(max(values) - upper) < 1e-4
    total = 0
    for a, b, c in triangles:
        sides = [math.dist(a, b), math.dist(b, c), math.dist(c, a)]
        half = sum(sides) / 2
        area = math.sqrt(half * math.prod(half-x for x in sides))
        assert area > 1e-9
        total += area
    assert abs(total-52) < 1e-4


def gltf(path):
    data = path.read_bytes()
    if path.suffix == '.glb':
        magic, version, size, length, kind = struct.unpack_from('<4sIII4s', data)
        assert (magic, version, size, kind) == (b'glTF', 2, len(data), b'JSON')
        doc = json.loads(data[20:20+length])
        n, kind = struct.unpack_from('<I4s', data, 20+length)
        buf = data[28+length:]
        assert kind == b'BIN\0' and n == len(buf) and n % 4 == length % 4 == 0
    else:
        doc = json.loads(data)
        assert doc['buffers'][0]['uri'] == path.stem + '.bin'
        buf = path.with_suffix('.bin').read_bytes()
    buffer, = doc['buffers']
    assert 0 <= len(buf) - buffer['byteLength'] <= 3

    def read(index, pos=False):
        a = doc['accessors'][index]
        assert a['type'] == ('VEC3' if pos else 'SCALAR')
        view = doc['bufferViews'][a['bufferView']]
        offset = view.get('byteOffset', 0)
        end = offset + view['byteLength']
        assert view['buffer'] == 0 and 0 <= offset < end <= buffer['byteLength']
        fmt = ({5126: '<3f'} if pos else {5121: '<B', 5123: '<H', 5125: '<I'})[a['componentType']]
        size = struct.calcsize(fmt)
        step = view.get('byteStride', size)
        begin = offset + a.get('byteOffset', 0)
        assert step >= size and begin >= offset and begin + (a['count']-1)*step + size <= end
        for i in range(a['count']):
            yield struct.unpack_from(fmt, buf, begin + i*step)

    triangles = []
    # The fixture is at the origin. Any transform other than identity is an export error.
    def visit(index):
        node = doc['nodes'][index]
        assert node.get('translation', [0]*3) == [0]*3 and node.get('scale', [1]*3) == [1]*3
        assert node.get('rotation', [0, 0, 0, 1]) == [0, 0, 0, 1]
        identity = [int(i % 5 == 0) for i in range(16)]
        assert node.get('matrix', identity) == identity
        for child in node.get('children', []):
            visit(child)
        if 'mesh' not in node:
            return
        for p in doc['meshes'][node['mesh']]['primitives']:
            assert p.get('mode', 4) == 4 and 'extensions' not in p
            vertices = [(1000*x, -1000*z, 1000*y) for x, y, z in read(p['attributes']['POSITION'], True)]
            points = [vertices[i] for i, in read(p['indices'])]
            triangles.extend(points[i:i+3] for i in range(0, len(points), 3))
    for root in doc['scenes'][doc.get('scene', 0)]['nodes']:
        visit(root)
    check(triangles)


def inspect(path):
    data = path.with_suffix('.stl').read_bytes()
    assert struct.unpack_from('<I', data, 80) == (12,) and len(data) == 84+12*50
    check([[struct.unpack_from('<3f', data, start + i*12) for i in range(3)]
           for start in range(96, len(data), 50)])
    vertices, triangles = [], []
    for line in path.with_suffix('.obj').read_text().splitlines():
        items = line.split()
        if items[:1] == ['v']:
            vertices.append(tuple(map(float, items[1:])))
        elif items[:1] == ['f']:
            ids = [int(x.split('/')[0]) for x in items[1:]]
            assert all(1 <= i <= len(vertices) for i in ids)
            triangles.append([vertices[i-1] for i in ids])
    check(triangles)
    for suffix in ('.gltf', '.glb'):
        gltf(path.with_suffix(suffix))
    print('Independent STL, OBJ, glTF and GLB checks passed:', path)


if __name__ == '__main__':
    inspect(Path(sys.argv[1]))
