from pathlib import Path
import hashlib,json,subprocess,re
root=Path(__file__).resolve().parent;work=root/'build/packed-color-0.75';work.mkdir(exist_ok=True)
cpp=work/'check.cpp';exe=work/'check.exe';gpu=root/'game/ports/switch/graphics'
source=(gpu/'dibujos.cpp').read_text(encoding='utf-8');size=int(re.search(r'kUboBytesCompartidas = (\d+) \* 16',source).group(1))*16
assert size==768 and 'std::memcpy(s.cpu, compartidas, sizeof(compartidas));' in source
cpp.write_text('''#include "packed_color.inc"
#include <array>
#include <cstring>
#include <cstdlib>
#include <cstdio>
int main(){unsigned cases=0;
 for(unsigned format : {3,4,15})for(unsigned word=0;word<65536;++word){
  uint8_t input[2]={uint8_t(word),uint8_t(word>>8)},color[4];
  ufc3::gpu::packed::Expand(format,input,1,color);
  if(ufc3::gpu::packed::Pack(format,color)!=word)std::abort();
  unsigned widths[4]={5,format==4?6u:5u,5,format==4?0u:1u};
  if(format==15)for(auto& w:widths)w=4;
  unsigned shift=0;
  for(unsigned c=0;c<4;++c){
    if(!widths[c]){if(color[c]!=255)std::abort();continue;}
    unsigned mask=(1<<widths[c])-1,v=(word>>shift)&mask;shift+=widths[c];
    // Independent floating-point channel oracle.
    unsigned expected=unsigned(double(v)*255/mask+0.5);
    if(color[c]!=expected)std::abort();
  }
  ++cases;
 }
 std::array<uint8_t,800> target;std::array<uint32_t,192> shared{};
 for(unsigned i=0;i<192;++i)shared[i]=0x11220000+i;
 target.fill(0xA5);std::memcpy(target.data(),shared.data(),sizeof(shared));
 bool old_guard_changed=false;
 for(unsigned i=512;i<768;++i)old_guard_changed|=target[i]!=0xA5;
 if(!old_guard_changed)std::abort();++cases;
 target.fill(0xA5);std::memcpy(target.data(),shared.data(),sizeof(shared));
 for(unsigned i=768;i<800;++i)if(target[i]!=0xA5)std::abort();++cases;
 std::printf("%u\\n",cases);
}
''',encoding='utf-8')
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(gpu),str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],text=True));assert cases==196610
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(result='PASS',version='0.75.0',cases=cases,formats=[3,4,15],all_65536_words_per_format=True,
 production_helper_sha256=sha(gpu/'packed_color.inc'),harness_sha256=sha(cpp),shared_upload_bytes=size,
 old_shared_upload_guard_corruption_reproduced=True,new_shared_upload_guard_preserved=True,
 scope='Production packed conversion and independent channel oracle; shared upload sizing canaries; GPU rasterization untested')
(root/'reports/packed-color-host-verification-0.75.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
