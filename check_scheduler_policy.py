"""Exercise the actual shared native scheduling policy and captured-shader matcher."""
from pathlib import Path
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parent
work = ROOT / 'build/scheduler-host'
work.mkdir(parents=True, exist_ok=True)
policy = ROOT / 'game/ports/switch/scheduler_policy.inc'
initializer = ROOT / 'game/ports/switch/graphics/driver_initializer.inc'
program = work / 'check.cpp'
program.write_text('#include "' + policy.as_posix() + '"\n#include "' + initializer.as_posix() + '''"
#include <cstdio>
#include <bit>
int main() {
  using namespace ufc3::nx::scheduler;
  if (WorkerPriority(0)!=-1 || WorkerPriority(~uint64_t(0))!=59) return 1;
  for (unsigned bit=0;bit<64;++bit)
    if (WorkerPriority(uint64_t(1)<<bit)!=(bit==59?59:-1)) return 2;
  for (uint64_t allowed=1;allowed<4096;++allowed) {
    const unsigned count=std::popcount(allowed);
    for (unsigned guest=0;guest<6;++guest) {
      const auto chosen=GuestCore(allowed,guest);
      if (!chosen || (chosen & ~allowed) || std::popcount(chosen)!=1) return 3;
      unsigned wanted=count>=6?guest:(guest/2)%count;
      auto independent=allowed;
      while (wanted--) independent &= independent-1;
      independent &= (~independent+1);
      if (chosen!=independent) return 4;
    }
    if (GuestCore(allowed,6)) return 5;
  }
  for (unsigned guest=0;guest<6;++guest) {
    if (GuestCore(7,guest)!=(uint64_t(1)<<(guest/2))) return 6;
    if (GuestCore((uint64_t(1)<<63)|1,guest)!=(uint64_t(1)<<((guest/2)%2?63:0))) return 7;
    if (GuestCore(0,guest)) return 8;
  }
  unsigned audio_cases=0;
  for (bool decoder:{false,true}) {
    const int desired=decoder?47:59;
    if (AudioServicePriority(~uint64_t(0),decoder)!=desired) return 13;
    if (AudioServicePriority(uint64_t(1)<<desired,decoder)!=desired) return 14;
    if (AudioServicePriority(uint64_t(1)<<59,decoder)!=59) return 15;
    if (AudioServicePriority(0,decoder)!=-1) return 16;
    audio_cases+=4;
  }
  if (audio_cases!=8) return 17;
  using namespace ufc3::shaders::driver_init;
  if (!Matches(kWords)) return 9;
  for (unsigned word=0;word<24;++word) for (unsigned bit=0;bit<32;++bit) {
    auto changed=kWords; changed[word]^=uint32_t(1)<<bit;
    if (Matches(changed)) return 10;
  }
  for (unsigned size=0;size<24;++size) if (Matches(std::span(kWords).first(size))) return 11;
  std::array<uint32_t,25> oversized{};
  if (Matches(oversized)) return 12;
  std::puts("PASS: 24570 core selections, 64 priority masks, 768 shader bit mutations, 25 invalid lengths");
}
''', encoding='utf-8')
clang = Path('C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe')
vcvars = Path('C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat')
batch = work / 'build.cmd'
batch.write_text('@echo off\ncd /d "%~dp0"\ncall "' + str(vcvars) + '" >nul\n"' +
                 str(clang) + '" /nologo /std:c++20 /EHsc /O2 check.cpp /Fe:check.exe\n', encoding='utf-8')
with (work/'build.log').open('w') as log:
    subprocess.run(['cmd.exe','/d','/c',str(batch)],stdout=log,stderr=subprocess.STDOUT,check=True)
result=subprocess.run([str(work/'check.exe')],capture_output=True,text=True,check=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'result':'PASS','native_switch_execution':'PENDING','core_selections':24570,
        'priority_masks':64,'audio_service_priority_cases':8,'initializer_bit_mutations_rejected':768,'initializer_invalid_lengths_rejected':25,
        'policy_sha256':sha(policy),'initializer_sha256':sha(initializer),
        'test_executable_sha256':sha(work/'check.exe'),'output':result.stdout.strip()}
(ROOT/'reports/scheduler-host-verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
