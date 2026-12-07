"""Exercise one-shot opt-in, bounded identities and raw automatic snapshot writer."""
from pathlib import Path
import subprocess,json,hashlib
r=Path(__file__).resolve().parent;w=r/'build/npc-auto-0132';w.mkdir(exist_ok=True)
cpp=r'''
#include "npc_auto_capture.inc"
#include <vector>
#include <fstream>
#include <cstdlib>
unsigned checks=0;void Check(bool x){++checks;if(!x)std::abort();}
int main(int argc,char**argv){using namespace ufc3::gpu;
 npc_auto::flag_path="npc_profile.flag";std::remove(npc_auto::flag_path);
 bool enabled=argc>1&&argv[1][0]=='1';
 if(enabled){FILE*f=fopen(npc_auto::flag_path,"wb");Check(f);fclose(f);}
 for(unsigned i=0;i<1000;++i)Check(npc_auto::Enabled()==enabled);
 Check(!std::ifstream(npc_auto::flag_path).good());
 npc_auto::Gate gate;uint32_t fetch[192]{};
 for(unsigned i=0;i<10000;++i)Check(gate.Admit(109,156,nullptr)==0);
 Check(gate.Admit(238,295,nullptr)==0);Check(gate.Admit(238,295,fetch)==0);
 fetch[0]=(1<<22)|2;fetch[1]=0x1054;fetch[2]=31|(31<<13);fetch[5]=1<<9;
 std::vector<uint8_t> memory(65536);for(unsigned i=0;i<memory.size();++i)memory[i]=uint8_t(i*17);
 uint32_t microcode[]={0x11223344};
 for(unsigned i=0;i<4;++i){
  fetch[1]=((i+1)<<12)|0x54;
  auto id=gate.Admit(238,295,fetch);Check(id==5+i);
  Check(gate.Admit(238,295,fetch)==0);
  if(enabled){
   Check(npc_capture::Dump(id,238,295,fetch,microcode,{},memory.data(),"."));
   Check(!npc_capture::Dump(id,238,295,fetch,microcode,{},memory.data(),"."));
   const auto prefix=std::string("npc_c")+std::to_string(id);
   std::ifstream f(prefix+"_t0.bc3",std::ios::binary);std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(f)),{});f.close();
   Check(bytes.size()==1024);for(unsigned j=0;j<bytes.size();++j)Check(bytes[j]==memory[((i+1)<<12)+j]);
   for(const auto&suffix:{"_inputs.txt","_vs.bin","_t0.bc3"})Check(std::remove((prefix+suffix).c_str())==0);
  }
 }
 for(unsigned i=0;i<10000;++i){fetch[1]=0x5054;Check(gate.Admit(238,999,fetch)==0);}
 Check(gate.used==4);Check(!npc_capture::Dump(9,238,295,nullptr,{}, {},nullptr,"."));
 Check(!npc_capture::Dump(9,238,295,fetch,{}, {},nullptr,"."));
 if(enabled){
  Check(npc_capture::Dump(9,238,295,fetch,microcode,{},memory.data(),"."));
  Check(!npc_capture::Dump(9,238,295,fetch,microcode,{},memory.data(),"."));
  for(const auto&suffix:{"_inputs.txt","_vs.bin","_t0.bc3"})Check(std::remove((std::string("npc_c9")+suffix).c_str())==0);
 }
 printf("PASS %u checks;mode=%u;one-shot flag;four variants;manual IDs reserved;exact raw texture bytes\n",checks,unsigned(enabled));
}
'''
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(r/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
outputs=[]
for mode in ['0','1']:
 p=subprocess.run([str(w/'test.exe'),mode],cwd=w,capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
 outputs.append(p.stdout.strip())
src=(r/'game/ports/switch/graphics/dibujos.cpp').read_text()
assert 'if(!volcando_captura_ && ps && ps->numero==238 && ufc3::gpu::npc_auto::Enabled())' in src
assert src.index('npc_gate.Admit(')<src.index('npc_capture::Dump(')<src.index('  cortar_etapa(0);')
report=dict(result='PASS',version='0.150.0',outputs=outputs,one_shot_file_consumed=True,max_automatic_variants=4,manual_ids_reserved=True,raw_texture_bytes_preserved=True,flag_required=True,normal_gameplay_gpu_commands_unchanged=True,skin_fixed=False,sources={name:hashlib.sha256((r/name).read_bytes()).hexdigest() for name in ['game/ports/switch/graphics/npc_auto_capture.inc','game/ports/switch/graphics/npc_inputs.inc','prepare_npc_inputs.py','game/ports/switch/graphics/dibujos.cpp']})
(r/'reports/npc-auto-host-0.150.json').write_text(json.dumps(report,indent=2));print('\n'.join(outputs))
