"""Run the production storage thunks with real SDK PPCContext/ArgTranslator.

Compiles GCC ARM64 code and runs it in Unicorn; service entry functions only
record their received arguments. Does not emulate Horizon filesystem services.
"""
from pathlib import Path
import ast,hashlib,json,random,struct,subprocess,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'build/verification-python'))
import unicorn
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import *
out=root/'build/storage-abi';out.mkdir(exist_ok=True)
thunks=root/'game/ports/switch/storage_import_thunks.inc'
sdk=root/'external/rexglue-win/win-amd64'
source=r'''
#include <rex/hook.h>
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
uint64_t seen[12];
namespace rex::kernel::xam {
u32 XamShowDeviceSelectorUI_entry(u32 u,u32 t,u32 f,u64 size,mapped_u32 p,mapped_void ov) {
 seen[0]=u;seen[1]=t;seen[2]=f;seen[3]=size;seen[4]=p.guest_address();seen[5]=ov.guest_address();
 seen[6]=reinterpret_cast<uintptr_t>(p.as<void*>());seen[7]=reinterpret_cast<uintptr_t>(ov.as<void*>());
 return 0x81234567;
}
u32 XamContentCreateEx_entry(u32 u,mapped_string root,mapped_void d,u32 f,mapped_u32 disp,
 mapped_u32 license,u32 cache,u64 size,mapped_void ov) {
 seen[0]=u;seen[1]=root.guest_address();seen[2]=d.guest_address();seen[3]=f;
 seen[4]=disp.guest_address();seen[5]=license.guest_address();seen[6]=cache;seen[7]=size;
 seen[8]=ov.guest_address();seen[9]=reinterpret_cast<uintptr_t>(ov.as<void*>());return 0x76543210;
}
}
'''+thunks.read_text(encoding='utf-8')+r'''
extern "C" uint64_t old_argument(uint64_t value) {
 PPCContext ctx{};ctx.r6.u64=value;
 return rex::ppc::ArgTranslator::GetValue<uint64_t>(ctx,nullptr,3);
}
extern "C" uint32_t exercise(uint64_t value,uint32_t which,uint8_t* base,uint64_t* output) {
 PPCContext ctx;memset(&ctx,0xA5,sizeof(ctx));
 ctx.r1.u64=0x4000;ctx.r3.u64=0xABCDEF1200000000ull;
 ctx.r4.u64=0x1234567800000100ull;ctx.r5.u64=0xFEDCBA9800000200ull;
 ctx.r6.u64=which?0xAABBCCDD00000001ull:value;
 ctx.r7.u64=0x1020304000000300ull;ctx.r8.u64=0x5060708000000400ull;
 ctx.r9.u64=0x1122334400000500ull;ctx.r10.u64=which?value:0x8877665500000600ull;
 const uint32_t ninth=__builtin_bswap32(0x9000);memcpy(base+0x4054,&ninth,4);
 PPCContext before;memcpy(&before,&ctx,sizeof(ctx));memset(seen,0x5A,sizeof(seen));
 if(which)__imp__XamContentCreateEx(ctx,base);else __imp__XamShowDeviceSelectorUI(ctx,base);
 memcpy(output,seen,sizeof(seen));output[12]=ctx.r3.u64;
 before.r3.u64=ctx.r3.u64;output[13]=memcmp(&before,&ctx,sizeof(ctx))==0;
 return 1;
}
'''
cpp=out/'storage_abi.cpp';cpp.write_text(source,encoding='utf-8');elf=out/'storage_abi.elf'
flags=['C:/devkitPro/devkitA64/bin/aarch64-none-elf-g++.exe','-std=gnu++23','-O2',
 '-march=armv8-a+crc+crypto','-mtune=cortex-a57','-mtp=soft','-fPIE','-DNDEBUG','-D__SWITCH__',
 '-DSPDLOG_COMPILED_LIB','-DSPDLOG_FMT_EXTERNAL','-DFMT_HEADER_ONLY','-ffunction-sections','-fdata-sections',
 '-fno-strict-aliasing','-fwrapv','-ffp-contract=off',
 '-I'+str(root/'sdk-overlay'),'-I'+str(root/'include'),'-I'+str(root/'game/ports/switch'),
 '-isystem',str(sdk/'include'),'-I'+str(root/'external/rexglue-source/rexglue-sdk-0.10.0/thirdparty'),
 '-isystem','C:/devkitPro/libnx/include','-isystem',str(root/'external/rex-deps/spdlog/include'),
 '-isystem',str(root/'external/rex-deps/cli11/include'),'-nostdlib',
 '-Wl,--gc-sections,-Ttext=0x10000,-e,exercise,-u,old_argument',str(cpp),'-o',str(elf)]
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
uc.mem_map(base,0x10000);uc.mem_map(output,4096);uc.mem_map(stack-0x10000,0x10000)
def run(name,args):
 for i,v in enumerate(args):uc.reg_write(UC_ARM64_REG_X0+i,v)
 uc.reg_write(UC_ARM64_REG_SP,stack);uc.reg_write(UC_ARM64_REG_X30,halt)
 uc.emu_start(binary.symbols[name][1],halt,count=100000)
 assert uc.reg_read(UC_ARM64_REG_PC)==halt and uc.reg_read(UC_ARM64_REG_SP)==stack
 return uc.reg_read(UC_ARM64_REG_X0)
assert run('old_argument',[0xFFFFFFFFFFFFFFFF])==0xFFFFFFFF
rng=random.Random(0x060)
values=[0,1,0xFFFFFFFF,0x100000000,0xFFFFFFFF00000000,0xFFFFFFFFFFFFFFFF,
 29274144768,29274144769]+[rng.getrandbits(64) for _ in range(120)]
cases=0
for which in (0,1):
 for v in values:
  uc.mem_write(output,b'\xA5'*256)
  assert run('exercise',[v,which,base,output])==1
  actual=struct.unpack('<14Q',uc.mem_read(output,112))
  if which:
   expected=(0,0x100,0x200,1,0x300,0x400,0x500,v,0x9000,base+0x9000)
  else:expected=(0,0x100,0x200,v,0x300,0x400,base+0x300,base+0x400)
  assert actual[:len(expected)]==expected,(which,hex(v),actual)
  assert actual[12]==(0x76543210 if which else 0x81234567) and actual[13]==1
  assert bytes(uc.mem_read(output+112,144))==b'\xA5'*144
  assert bytes(uc.mem_read(base+0x4054,4))==b'\0\0\x90\0'
  cases+=1
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'version':'0.60.0','result':'PASS','architecture':'AArch64','emulator':'Unicorn '+unicorn.__version__,
 'sdk_generic_u64_truncation_reproduced':True,'production_thunks_executed_without_changes':True,
 'cases':cases,'values_per_export':len(values),'exports':['XamShowDeviceSelectorUI','XamContentCreateEx'],
 'full_u64_argument_preserved':True,'guest_pointer_translation_and_ninth_stack_argument_verified':True,
 'entire_ppc_context_except_return_preserved':True,'status_zero_extension_verified':True,
 'production_thunks_sha256':sha(thunks),'sdk_context_sha256':sha(sdk/'include/rex/ppc/context.h'),
 'sdk_translator_sha256':sha(sdk/'include/rex/ppc/function.h'),'harness_sha256':sha(Path(__file__)),
 'elf':elf.relative_to(root).as_posix(),'elf_sha256':sha(elf),
 'scope':'Actual production raw thunks, real SDK PPCContext and ArgTranslator; receiving service entries record arguments. Horizon filesystem services and title boot require physical Switch.'}
(root/'reports/storage-abi-emulator-verification-0.60.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
