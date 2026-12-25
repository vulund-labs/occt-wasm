"""Original synthetic 2 x 3 x 4 mm box, Z up. No external fixture files."""
import json
from pathlib import Path
import struct
import sys


def glb(doc, data):
    buf = json.dumps(doc).encode()
    buf += b' ' * (-len(buf) % 4)
    return (struct.pack('<4sIII4s', b'glTF', 2, 28 + len(buf) + len(data), len(buf), b'JSON')
            + buf + struct.pack('<I4s', len(data), b'BIN\0') + data)


def controls(root):
    points = [(x, y, z) for z in (0, 4) for y in (0, 3) for x in (0, 2)]
    faces = [(0, 2, 3), (3, 1, 0), (4, 5, 7), (7, 6, 4), (0, 1, 5), (5, 4, 0),
             (1, 3, 7), (7, 5, 1), (3, 2, 6), (6, 7, 3), (2, 0, 4), (4, 6, 2)]
    (root / 'control.obj').write_text(''.join('v %d %d %d\n' % p for p in points)
                                      + ''.join('f %d %d %d\n' % tuple(i+1 for i in f) for f in faces))
    stl = bytes([255]) + bytes(79) + struct.pack('<I', 12)
    for face in faces:
        stl += bytes(12) + b''.join(struct.pack('<3f', *points[i]) for i in face) + bytes(2)
    (root / 'control.stl').write_bytes(stl)
    data = b''.join(struct.pack('<fff', x/1000, z/1000, -y/1000) for x, y, z in points)
    data += b''.join(struct.pack('<3H', *f) for f in faces)
    doc = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0), indices=1)])],
               accessors=[dict(bufferView=0, componentType=5126, type='VEC3', count=8,
                               min=[0, 0, -.003], max=[.002, .004, 0]),
                          dict(bufferView=1, componentType=5123, type='SCALAR', count=36)],
               bufferViews=[dict(buffer=0, byteLength=96, target=34962),
                            dict(buffer=0, byteOffset=96, byteLength=72, target=34963)],
               buffers=[dict(byteLength=len(data))])
    (root / 'control.glb').write_bytes(glb(doc, data))
    (root / 'control.bin').write_bytes(data)
    doc['buffers'][0]['uri'] = 'control.bin'
    (root / 'control.gltf').write_text(json.dumps(doc))
    doc['buffers'][0]['uri'] = 'missing.bin'
    (root / 'bad.gltf').write_text(json.dumps(doc))
    (root / 'bad.obj').write_bytes(b'')  # total truncation, junk may be accepted as empty
    for ext in ('igs', 'stl', 'glb'):
        (root / ('bad.' + ext)).write_bytes(b'broken\n')


if __name__ == '__main__':
    controls(Path(sys.argv[1]))
