"""Reproduce the expired FILETIME overflow with real GCC/SDK clock code.

Runs old chrono_steady_cast and the production checked converter in AArch64
Unicorn, with fixed clock readings and a Python arbitrary-precision oracle.
"""
from pathlib import Path
import ast,datetime,hashlib,json,random,struct,subprocess,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
import unicorn
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
out=root/'build/timer-deadlines';out.mkdir(exist_ok=True)
helper=root/'game/ports/switch/timer_deadline.inc'
source=r'''
#include <rex/chrono/chrono_steady_cast.h>
uint64_t test_wall;int64_t test_steady;
namespace rex::chrono {uint64_t Clock::QueryHostSystemTime(){return test_wall;}}
namespace std::chrono {steady_clock::time_point steady_clock::now() noexcept {
 return time_point(nanoseconds(test_steady));
}}
'''+helper.read_text(encoding='utf-8')+r'''
extern "C" int64_t legacy(int64_t due,uint64_t wall,int64_t steady) {
 test_wall=wall;test_steady=steady;
 return std::chrono::clock_cast<std::chrono::steady_clock>(rex::chrono::WinSystemClock::from_file_time(uint64_t(due))).time_since_epoch().count();
}
extern "C" int64_t checked(int64_t due,uint64_t wall,int64_t steady) {
 test_wall=wall;test_steady=steady;
 return ufc3::nx::TimerQueueDeadline<std::chrono::steady_clock,rex::chrono::WinSystemClock>(rex::chrono::WinSystemClock::from_file_time(uint64_t(due))).time_since_epoch().count();
}
'''
cpp=out/'deadlines.cpp';cpp.write_text(source,encoding='utf-8');elf=out/'deadlines.elf'
sdk=root/'external/rexglue-win/win-amd64'
flags=['C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe','-std=gnu++23','-O2',
 '-march=armv8-a+crc+crypto','-mtune=cortex-a57','-mtp=soft','-fPIE','-DNDEBUG','-D__SWITCH__',
 '-ffunction-sections','-fdata-sections','-I'+str(root/'sdk-overlay'),'-isystem',str(sdk/'include'),
 '-isystem','C:/devkitPro/libnx/include','-nostdlib','-Wl,--gc-sections,-Ttext=0x10000,-e,checked,-u,legacy',str(cpp),'-o',str(elf)]
result=subprocess.run(flags,capture_output=True,text=True)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
tree=ast.parse((root/'verify_linked_memory.py').read_text(encoding='utf-8'))
node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Elf')
ns={'struct':struct};exec(compile(ast.Module(body=[node],type_ignores=[]),'elf','exec'),ns)
binary=ns['Elf'](elf);data=binary.data
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM);uc.mem_map(0,0x100000)
phoff=struct.unpack_from('<Q',data,32)[0];entsize,count=struct.unpack_from('<HH',data,54)
for i in range(count):
 kind,permission,offset,address,physical,filesz,memsz,align=struct.unpack_from('<IIQQQQQQ',data,phoff+i*entsize)
 if kind==1:uc.mem_write(address,data[offset:offset+filesz])
uc.reg_write(UC_ARM64_REG_CPACR_EL1,3<<20)
stack,halt=0x500000,0x600000;uc.mem_map(stack-0x10000,0x10000)
def signed(v):return v-(1<<64) if v>>63 else v
def run(name,due,wall,steady):
 for i,v in enumerate((due,wall,steady)):uc.reg_write(UC_ARM64_REG_X0+i,v&((1<<64)-1))
 uc.reg_write(UC_ARM64_REG_SP,stack);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(binary.symbols[name][1],halt,count=10000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==stack
 return signed(uc.reg_read(UC_ARM64_REG_X0))
epoch=datetime.datetime(1601,1,1,tzinfo=datetime.timezone.utc)
now=datetime.datetime(2026,11,27,18,12,22,tzinfo=datetime.timezone.utc)
wall=int((now-epoch).total_seconds())*10000000;steady=123456789000000
old=run('legacy',1,wall,steady);assert old>steady,(old,steady)
assert run('checked',1,wall,steady)==steady
rng=random.Random(0x065);maximum=(1<<63)-1;minimum=-(1<<63)
jobs=[]
for s in (0,1,steady,maximum-1,maximum-100,maximum,minimum,minimum+1,-1):
 room=maximum-s
 for due in (minimum,-1,0,1,wall-864000000000,wall-1,wall,wall+1,wall+200000,wall+room//100,wall+room//100+1,maximum):
  if minimum<=due<=maximum:jobs.append((due,wall,s))
for _ in range(2000):
 w=rng.randrange(1,200000000000000000);s=rng.randrange(minimum,maximum+1);d=rng.randrange(minimum,maximum+1);jobs.append((d,w,s))
for due,w,s in jobs:
 expected=s if due<=0 or due<=w else min(maximum,s+(due-w)*100)
 assert run('checked',due,w,s)==expected,(due,w,s,expected)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'version':'0.65.0','result':'PASS','architecture':'AArch64','emulator':'Unicorn '+unicorn.__version__,
 'legacy_sdk_expired_filetime_reproduced_as_future':True,'expired_filetime':1,
 'fixed_wall_now_filetime':wall,'fixed_steady_now_ns':steady,'legacy_wrong_future_deadline_ns':old,
 'checked_expired_deadline_ns':steady,'checked_cases':len(jobs),'oracle':'Python unbounded integer arithmetic',
 'past_dates_no_delta_ns_conversion':True,'future_deadlines_saturate_without_overflow':True,
 'exact_production_template_and_sdk_clock_types_executed':True,
 'production_helper_sha256':sha(helper),'harness_sha256':sha(Path(__file__)),
 'legacy_sdk_clock_header_sha256':sha(sdk/'include/rex/chrono/chrono_steady_cast.h'),
 'elf':elf.relative_to(root).as_posix(),'elf_sha256':sha(elf),
 'scope':'Actual GCC AArch64 code using real SDK FILETIME/steady conversion and production replacement; fixed clock readings. Full Horizon timers and APCs remain separate device preflight.'}
(root/'reports/timer-deadline-emulator-verification-0.65.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
