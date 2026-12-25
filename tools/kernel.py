"""Build only the locked OCCT toolkit closure. No downstream sources enter the key."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'dependencies.lock.json').read_text())
CACHE = ROOT / '.cache'
PATCHES = sorted((ROOT / 'patches').glob('*.patch'))


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def identity(profile):
    if profile not in LOCK['profiles']:
        raise ValueError(f'unknown profile {profile}')
    version = LOCK['emscripten']['version']
    compiler = output('em++', '--version').splitlines()[0]
    if version not in compiler.split() or 'wasm32' not in output('em++', '-dumpmachine'):
        raise RuntimeError(f'expected Emscripten {version} wasm32, got {compiler}')
    for var in ('EMCC_CFLAGS', 'CFLAGS', 'CXXFLAGS', 'CPPFLAGS', 'LDFLAGS'):
        if os.getenv(var):
            raise RuntimeError(f'unset {var} before building the SDK')
    files = [Path(__file__), ROOT / 'cmake/kernel.cmake', *PATCHES]
    return dict(lock=LOCK, profile=profile, compiler=compiler,
                cmake=output('cmake', '--version').splitlines()[0],
                ninja=output('ninja', '--version'),
                recipe={str(p.relative_to(ROOT)): sha(p) for p in files})


def key(inputs):
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def check_parser(include, args):
    if (LOCK['features'] != {'USE_RAPIDJSON': 'ON', 'USE_DRACO': 'OFF'}
            or '-DHAVE_RAPIDJSON' not in args or '-DHAVE_DRACO' in args
            or not (include / 'rapidjson/document.h').is_file()
            or next((a for a in args if a.startswith('-I')), '') != '-I' + str(include)):
        raise RuntimeError(f'glTF requires the locked RapidJSON include directory {include}')


def build(source, parser, folder, profile, jobs):
    modules = (source / 'adm/MODULES').read_text().splitlines()
    flags = ' '.join([f'-{profile}', '-DNDEBUG', *LOCK['flags']])
    options = {
        'CMAKE_EXPORT_NO_PACKAGE_REGISTRY': 'ON',
        'CMAKE_BUILD_TYPE': 'Release', 'BUILD_LIBRARY_TYPE': 'Static',
        'CMAKE_EXPORT_COMPILE_COMMANDS': 'ON', 'BUILD_USE_PCH': 'ON',
        'CMAKE_PROJECT_INCLUDE': ROOT / 'cmake/kernel.cmake',
        'CMAKE_INSTALL_PREFIX': folder / 'install', 'INSTALL_DIR_LIB': 'lib',
        'INSTALL_DIR_INCLUDE': 'include', 'BUILD_CPP_STANDARD': 'C++17',
        'CMAKE_CXX_FLAGS_RELEASE': flags, 'CMAKE_C_FLAGS_RELEASE': flags,
        **LOCK['features'],
        '3RDPARTY_RAPIDJSON_DIR': parser,
        '3RDPARTY_RAPIDJSON_INCLUDE_DIR': parser / 'include',
        'BUILD_ADDITIONAL_TOOLKITS': ' '.join(LOCK['toolkits']),
        **{'BUILD_MODULE_' + line.split()[0]: 'OFF' for line in modules if line.strip()},
        **{'USE_' + name: 'OFF' for name in ('FREETYPE', 'TCL', 'TK', 'TBB', 'FREEIMAGE')},
    }
    run = subprocess.check_call
    run(['emcmake', 'cmake', '-S', source, '-B', folder, '-G', 'Ninja',
         *[f'-D{k}={v}' for k, v in options.items()]])
    gltf = False
    for unit in json.loads((folder / 'compile_commands.json').read_text()):
        args = shlex.split(unit['command'])
        if '/TKDEGLTF/' in unit['file']:
            check_parser(parser / 'include', args)
            gltf = True
        forbidden = {'-DOCC_CONVERT_SIGNALS', '-ffast-math', '-flto', '-fexceptions',
                     '-mrelaxed-simd', '-pthread'}
        if (forbidden.intersection(args) or not set(LOCK['flags']).issubset(args)
                or [a for a in args if a.startswith('-O')] != ['-' + profile]):
            raise RuntimeError(unit['command'])
    if not gltf:
        raise RuntimeError('missing glTF compile commands')
    run(['cmake', '--build', folder, '-j', str(jobs)])
    run(['cmake', '--install', folder], stdout=subprocess.DEVNULL)
