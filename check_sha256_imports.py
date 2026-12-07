"""Check production SHA256 exports and engine in actual GCC/AArch64 code.

The real SDK PPCContext, mapped pointer translation and HostToGuestFunction
are used. Only static export registry insertion is omitted in the standalone
executable. Python hashlib supplies the independent digest oracle.
"""
from pathlib import Path
import ast,hashlib,json,random,struct,subprocess,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
import unicorn
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
out=root/'build/sha256-imports';out.mkdir(exist_ok=True)
sdk=root/'external/rexglue-win/win-amd64'
entries=root/'sdk-overlay-src/xboxkrnl_sha256_switch.cpp'
engine=root/'sdk-overlay-src/sha256_switch.cpp'
source=r'''
#include <rex/hook.h>
// Registry lifetime is separate from the export's PPC ABI and SHA operation.
#undef REX_EXPORT
#define REX_EXPORT(n,f) REX_HOOK(n,f)
#include "xboxkrnl_sha256_switch.cpp"
extern "C" void* memcpy(void* a,const void* b,size_t n) noexcept {
 auto* d=static_cast<volatile uint8_t*>(a);auto* s=static_cast<const volatile uint8_t*>(b);
 for(size_t i=0;i<n;++i)d[i]=s[i];return a;
}
extern "C" void* memset(void* a,int c,size_t n) noexcept {
 auto* d=static_cast<volatile uint8_t*>(a);for(size_t i=0;i<n;++i)d[i]=uint8_t(c);return a;
}
extern "C" int memcmp(const void* a,const void* b,size_t n) noexcept {
 auto* x=static_cast<const volatile uint8_t*>(a);auto* y=static_cast<const volatile uint8_t*>(b);
 for(size_t i=0;i<n;++i)if(x[i]!=y[i])return int(x[i])-int(y[i]);return 0;
}
extern "C" uint32_t exercise(uint8_t* base,uint32_t length,uint32_t capacity,uint32_t stride,uint64_t* report) {
 PPCContext ctx;memset(&ctx,0xA5,sizeof(ctx));ctx.r1.u64=0x4000;
 bool preserved=true,count_ok=true;uint32_t calls=0;
 auto invoke=[&](PPCFunc* function){
  PPCContext before;memcpy(&before,&ctx,sizeof(ctx));function(ctx,base);
  preserved=preserved&&!memcmp(&before,&ctx,sizeof(ctx));++calls;
 };
 ctx.r3.u64=0xFFFFFFFF00000040ull;invoke(__imp__XeCryptSha256Init);
 ctx.r3.u64=0xFFFFFFFF00000040ull;ctx.r4.u64=0;ctx.r5.u64=0;invoke(__imp__XeCryptSha256Update);
 uint32_t used=0;
 while(used<length){
  const uint32_t n=std::min(stride?stride:length,length-used);
  ctx.r3.u64=0xFFFFFFFF00000040ull;ctx.r4.u64=0xFFFFFFFF00000000ull+512+used;ctx.r5.u64=0xFFFFFFFF00000000ull+n;
  invoke(__imp__XeCryptSha256Update);used+=n;
  const uint32_t count=__builtin_bswap32(*reinterpret_cast<uint32_t*>(base+64));count_ok=count_ok&&count==used;
 }
 ctx.r3.u64=0xFFFFFFFF00000040ull;ctx.r4.u64=capacity?0xFFFFFFFF00000100ull:0;ctx.r5.u64=0xFFFFFFFF00000000ull+capacity;
 invoke(__imp__XeCryptSha256Final);
 report[0]=preserved;report[1]=count_ok;report[2]=calls;report[3]=sizeof(rex::kernel::xboxkrnl::XECRYPT_SHA256_STATE);
 return 1;
}
'''
cpp=out/'sha256_imports.cpp';cpp.write_text(source,encoding='utf-8');elf=out/'sha256_imports.elf'
flags=['C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe','-std=gnu++23','-O2',
 '-march=armv8-a+crc+crypto','-mtune=cortex-a57','-mtp=soft','-fPIE','-DNDEBUG','-D__SWITCH__',
 '-DSPDLOG_COMPILED_LIB','-DSPDLOG_FMT_EXTERNAL','-DFMT_HEADER_ONLY','-ffunction-sections','-fdata-sections',
 '-I'+str(root/'sdk-overlay'),'-I'+str(root/'include'),'-I'+str(root/'game/ports/switch'),
 '-I'+str(root/'sdk-overlay-src'),'-isystem',str(sdk/'include'),
 '-I'+str(root/'external/rexglue-source/rexglue-sdk-0.10.0/thirdparty'),
 '-isystem','C:/devkitPro/libnx/include','-isystem',str(root/'external/rex-deps/spdlog/include'),
 '-isystem',str(root/'external/rex-deps/cli11/include'),'-nostdlib',
 '-Wl,--gc-sections,-Ttext=0x10000,-e,exercise',str(cpp),str(engine),'-o',str(elf)]
build=subprocess.run(flags,capture_output=True,text=True)
if build.returncode:raise SystemExit(build.stdout+build.stderr)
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
base,output,stack,halt=0x1000000,0x300000,0x500000,0x600000
uc.mem_map(base,0x20000);uc.mem_map(output,4096);uc.mem_map(stack-0x10000,0x10000)
def run(args):
 for i,v in enumerate(args):uc.reg_write(UC_ARM64_REG_X0+i,v)
 uc.reg_write(UC_ARM64_REG_SP,stack);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(binary.symbols['exercise'][1],halt,count=500000000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==stack, (index,len(message),capacity,stride,hex(uc.reg_read(UC_ARM64_REG_PC)))
 assert uc.reg_read(UC_ARM64_REG_X0)==1
rng=random.Random(0x061)
fixtures=[b'abc' if n==3 else bytes((i*37+11)&255 for i in range(n))
 for n in (0,3,1,55,56,63,64,65,127,128,129,1024)]
jobs=[(b,cap,stride) for b in fixtures for cap in (0,1,16,31,32,40) for stride in (0,1,55,64)]
jobs += [(bytes(rng.getrandbits(8) for _ in range(n)),cap,stride)
 for n in (4096,65535,65536) for cap in (16,32,40) for stride in (0,63)]
jobs += [(bytes(rng.getrandbits(8) for _ in range(rng.randrange(4097))),rng.choice((0,1,16,31,32,40)),rng.randrange(1,129)) for _ in range(128)]
for index,(message,capacity,stride) in enumerate(jobs):
 extent=max(2048,512+len(message)+128);before=bytearray(b'\xA5'*extent);before[512:512+len(message)]=message
 uc.mem_write(base,bytes(before));uc.mem_write(output,b'\xA5'*64)
 run([base,len(message),capacity,stride,output])
 after=bytes(uc.mem_read(base,extent));digest=hashlib.sha256(message).digest();written=min(capacity,32)
 assert after[256:256+written]==digest[:written],(index,len(message),capacity,stride)
 assert after[100:132]==digest
 assert struct.unpack('>I',after[64:68])[0]==len(message)
 for a,b in ((0,64),(164,256),(256+written,extent)):
  assert after[a:b]==before[a:b],('canary',index,a,b)
 preserved,count_ok,calls,size=struct.unpack('<4Q',uc.mem_read(output,32))
 assert preserved==count_ok==1 and calls>=3 and size==100
 assert bytes(uc.mem_read(output+32,32))==b'\xA5'*32
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'version':'0.61.0','result':'PASS','architecture':'AArch64','emulator':'Unicorn '+unicorn.__version__,
 'cases':len(jobs),'device_fixture_combinations':len(fixtures)*6,'independent_oracle':'Python hashlib.sha256',
 'real_sdk_ppc_context_and_host_to_guest_wrapper':True,'production_entry_bodies_and_engine_unchanged':True,
 'big_endian_count_and_state_checked':True,'full_ppc_context_preserved':True,'complete_guest_buffer_canaries_checked':True,
 'empty_input_padding_block_boundaries_random_splits_and_truncated_output':True,
 'production_entries_sha256':sha(entries),'production_engine_sha256':sha(engine),
 'device_fixture_sha256':sha(root/'runtime/sha256_checks.inc'),
 'sdk_translator_sha256':sha(sdk/'include/rex/ppc/function.h'),'harness_sha256':sha(Path(__file__)),
 'elf':elf.relative_to(root).as_posix(),'elf_sha256':sha(elf),
 'scope':'Real production exports and SHA256 engine in actual GCC/AArch64 code with SDK ABI; registry construction and Horizon service runtime are outside standalone emulator. No title save or menu completion claimed.'}
(root/'reports/sha256-imports-emulator-verification-0.61.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
