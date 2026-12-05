"""Run the shared packet validator on the PC against a fixture from the local image."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess

ROOT = Path(__file__).resolve().parent
work = ROOT / 'build/graphics/me-init-host'
work.mkdir(parents=True, exist_ok=True)
image = (ROOT / 'game/local-image/ufc3-image.bin').read_bytes()
constants = struct.unpack_from('>8I', image, 0x12918)
fixture = [0xC0114800, 0x3FF, 0, 0, *constants, 0x10800, 7, 0, 0, 0, 0, 0]
assert len(fixture) == 19
header = ROOT / 'game/ports/switch/graphics/me_init_packet.inc'
program = work / 'check.cpp'
program.write_text('''#include "''' + header.as_posix() + '''"
#include <cstdio>
int main() {
  using namespace ufc3::gpu::detail;
  const std::array<uint32_t, 19> fixture{''' + ','.join(hex(v) for v in fixture) + '''};
  if (fixture != kMeInitPacket || !MatchesMeInit(fixture)) return 1;
  for (size_t i = 0; i < 19; ++i) for (unsigned bit = 0; bit < 32; ++bit) {
    auto changed = fixture; changed[i] ^= uint32_t(1) << bit;
    if (MatchesMeInit(changed)) return 2;
  }
  for (size_t n = 0; n < 19; ++n) if (MatchesMeInit(std::span(fixture).first(n))) return 3;
  std::array<uint32_t, 20> oversized{};
  if (MatchesMeInit(oversized)) return 4;
  std::puts("PASS: local-image fixture, 608 single-bit mutations, 20 invalid lengths");
}
''', encoding='utf-8')
clang = Path('C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe')
vcvars = Path('C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat')
batch = work / 'build.cmd'
batch.write_text('@echo off\ncd /d "%~dp0"\ncall "' + str(vcvars) + '" >nul\n' +
                 '"' + str(clang) + '" /nologo /std:c++20 /EHsc /O2 check.cpp /Fe:check.exe\n', encoding='utf-8')
with (work / 'build.log').open('w') as log:
    subprocess.run(['cmd.exe', '/d', '/c', str(batch)], stdout=log, stderr=subprocess.STDOUT, check=True)
result = subprocess.run([str(work / 'check.exe')], capture_output=True, text=True, check=True)
report = {'result': 'PASS', 'native_switch_execution': 'PENDING',
          'fixture_from_original_sub_823707E0': True, 'image_constant_address': '82012918',
          'packet_words': fixture, 'word_count': 19, 'single_bit_mutations_rejected': 608,
          'invalid_lengths_rejected': 20, 'shared_header_sha256': hashlib.sha256(header.read_bytes()).hexdigest(),
          'test_executable_sha256': hashlib.sha256((work / 'check.exe').read_bytes()).hexdigest(),
          'output': result.stdout.strip()}
(ROOT / 'reports/me-init-host-verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
