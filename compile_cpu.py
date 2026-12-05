"""Cross-compile real generated game code. Object files alone are not a game."""
import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--devkit', type=Path, default=Path('C:/devkitPro'))
parser.add_argument('--all', action='store_true', help='compile all generated translation units')
parser.add_argument('--core', action='store_true', help='also compile portable SDK core units')
parser.add_argument('--hooks', action='store_true', help='compile the upstream UFC3 adaptive timing hook')
parser.add_argument('--native-only', action='store_true', help='compile only the Horizon adapters')
parser.add_argument('--memory-core', action='store_true', help='also compile the SDK memory manager and MMIO units')
parser.add_argument('--jobs', type=int, default=2)
parser.add_argument('--opt', choices=['0', '1', '2'], default='2')
args = parser.parse_args()
subprocess.run([sys.executable, str(root / 'prepare_sdk.py')], check=True)
sdk = root / 'external/rexglue-win/win-amd64'
out = root / ('build/cpu-O' + args.opt)
out.mkdir(parents=True, exist_ok=True)
generated = root / 'game/generated/default'
compiler = args.devkit / 'devkitA64/bin/aarch64-none-elf-g++.exe'
common = [str(compiler), '-std=gnu++23', '-O' + args.opt, '-march=armv8-a+crc+crypto',
          '-mtune=cortex-a57', '-mtp=soft', '-fPIE', '-ffunction-sections',
          '-fdata-sections', '-D__SWITCH__', '-DNDEBUG', '-DSPDLOG_FMT_EXTERNAL',
          '-DFMT_HEADER_ONLY', '-DSPDLOG_COMPILED_LIB', '-Wall', '-Werror=attributes',
          '-include', str(root / 'game/ports/switch/recomp_support.h'),
          '-I' + str(root / 'sdk-overlay'), '-isystem', str(sdk / 'include'),
          '-I' + str(root / 'game/ports/switch'),
          '-I' + str(root / 'sdk-overlay-src'),
          '-I' + str(root / 'external/rexglue-source/rexglue-sdk-0.10.0/thirdparty'),
          '-isystem', str(sdk / 'include/utf8cpp'),
          '-isystem', str(args.devkit / 'libnx/include'), '-I' + str(generated)]
common += ['-isystem', str(args.devkit / 'portlibs/switch/include')]
sources = sorted((root / 'game/ports/switch').glob('*.cpp'))
recomp = sorted(generated.glob('*_recomp.*.cpp'))
if args.all and args.native_only:
    raise SystemExit('--all cannot be combined with --native-only')
if args.all and not recomp:
    raise SystemExit('Generate game sources first with regenerate.py')
if args.all:
    subprocess.run([sys.executable, str(root / 'audit_codegen.py')], check=True)
if args.all:
    sources += sorted(generated.glob('*.cpp'))
elif recomp and not args.native_only:
    sources += recomp[:1]
if args.hooks:
    sources += [root.parent / 'source/UFC3MONS-main/app/common/ufc_adaptive_rate.cpp']
if args.core:
    core = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/core'
    sources += [core / (name + '.cpp') for name in (
        'arena', 'bit_map', 'bit_stream', 'byte_stream', 'clock', 'exception_handler',
        'filesystem_wildcard', 'hash', 'memory', 'mutex', 'ring_buffer',
        'string_buffer', 'threading', 'utf8', 'vec128', 'math_gcc')]
if args.memory_core:
    system = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system'
    sources += [root / 'sdk-overlay-src/xmemory_switch.cpp', system / 'mmio_handler.cpp']

pch = None
if args.all:
    pch = out / 'ufc3_cached.h'
    pch.write_text('#include "' + (generated / 'ufc3_pch.h').as_posix() + '"\n', encoding='utf-8')
    with (out / 'pch.log').open('w', encoding='utf-8') as stream:
        result = subprocess.run(common + ['-x', 'c++-header', str(pch), '-o', str(pch) + '.gch'],
                                stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise SystemExit((out / 'pch.log').read_text(encoding='utf-8', errors='replace'))
    print('Generated PPC support precompiled for AArch64', flush=True)

def compile_one(src):
    obj = out / (src.stem + '.o')
    log = out / (src.stem + '.log')
    start = time.monotonic()
    command = common + (['-include', str(pch)] if pch and src.parent == generated else [])
    command += ['-c', str(src), '-o', str(obj)]
    with log.open('w', encoding='utf-8') as stream:
        result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
    info = {'source': str(src.relative_to(root, walk_up=True)), 'returncode': result.returncode,
            'seconds': round(time.monotonic() - start, 2),
            'object_bytes': obj.stat().st_size if obj.exists() and not result.returncode else 0}
    print(json.dumps(info), flush=True)
    if result.returncode:
        print(log.read_text(encoding='utf-8', errors='replace')[-8000:], flush=True)
    return info

with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
    results = list(pool.map(compile_one, sources))
report = ('cpu-full-O' + args.opt + '.json') if args.all else ('memory-core-compile.json' if args.memory_core else ('native-compile.json' if args.native_only else ('core-compile.json' if args.core else ('hooks-compile.json' if args.hooks else 'cpu-compile.json'))))
(root / 'reports' / report).write_text(json.dumps(results, indent=2), encoding='utf-8')
if args.all and not any(r['returncode'] for r in results):
    archive = out / 'libufc3-ppc.a'
    ar = args.devkit / 'devkitA64/bin/aarch64-none-elf-ar.exe'
    # An MRI script avoids Windows command-line limits for hundreds of objects.
    commands = 'CREATE ' + archive.as_posix() + '\n'
    commands += ''.join('ADDMOD ' + (out / (s.stem + '.o')).as_posix() + '\n' for s in sources)
    commands += 'SAVE\nEND\n'
    subprocess.run([str(ar), '-M'], input=commands, text=True, check=True)
    print('Local PPC archive (runtime/GPU not yet linked):', archive, flush=True)
raise SystemExit(1 if any(r['returncode'] for r in results) else 0)
