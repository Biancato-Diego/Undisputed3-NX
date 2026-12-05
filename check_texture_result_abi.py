"""Check the exact generated CPU fetch descriptor against an independent oracle."""
from pathlib import Path
import hashlib,json,subprocess
ROOT=Path(__file__).resolve().parent
work=ROOT/'build/texture-result-0.76';work.mkdir(exist_ok=True)
text=(ROOT/'game/ports/switch/graphics/dibujos.cpp').read_text()
function=text[text.index('uint32_t PalabraSignos('):text.index('constexpr uint32_t kMaxVerticesPorDibujo')]
source='''#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
'''+function+'''
int main(){unsigned cases=0;
for(unsigned format:{6u,25u,27u,49u,54u})for(unsigned signs=0;signs<256;++signs)
for(int exponent=-32;exponent<32;++exponent)for(unsigned swizzle:{0x688u,0x053u,0x124u,0xFFFu,0u}){
 uint32_t f[6]={signs<<2,format,0,swizzle<<1|(unsigned(exponent)&63)<<13,0,0};
 const auto got=PalabraSignos(f);
 if((int32_t(got<<10)>>26)!=exponent)std::abort();
 unsigned expected_modes=0;
 for(unsigned channel=0;channel<4;++channel){unsigned source=(swizzle>>(3*channel))&7;
  unsigned mode=source<4?(signs>>(2*source))&3:0;
  if(mode==1||mode==2)expected_modes|=mode<<(2*channel);
 }
 if((got&255)!=expected_modes)std::abort();
 if((got&0xff000000u)!=0)std::abort();
 if(!expected_modes && (got&0xffffu))std::abort();
 ++cases;
}
std::printf("%u\\n",cases);}
'''
cpp=work/'check.cpp';exe=work/'check.exe';cpp.write_text(source)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc',str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],text=True));assert cases==409600
result=dict(result='PASS',version='0.76.0',cases=cases,all_signed_exponents=True,
 production_function_sha256=hashlib.sha256(function.encode()).hexdigest(),
 modes_after_fetch_swizzle_verified=True,constant_zero_one_swizzles_unbiased=True,
 signed_reinterpretation_mode_1_still_unsupported=True)
(ROOT/'reports/texture-result-abi-0.76.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
