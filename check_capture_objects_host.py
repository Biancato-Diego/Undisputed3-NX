"""Exercise actual manual admission and object archive writer/reader."""
from pathlib import Path
import subprocess,json,hashlib,argparse
from analyze_captured_objects import read_archive
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.150');version=parser.parse_args().version
r=Path(__file__).resolve().parent;w=r/('build/capture-objects-'+version);w.mkdir(exist_ok=True)
cpp=r'''
#include "render_capture.inc"
#include "capture_mesh.inc"
#include "overlay_geometry.inc"
#include <array>
#include <cstdlib>
#include <filesystem>
void check(bool b){if(!b)std::abort();}
int main(){using namespace ufc3::gpu::capture;unsigned checks=0;
 enabled=false;requested=0;
 for(unsigned n=1;n<=20;++n){RequestManual();check(Poll(false)==0&&manual_requested.load());check(Poll(true)==n&&in_progress.load());Saved(n);check(saved_capture==n&&!in_progress.load());checks+=3;}
 check(Poll()==0);++checks;
 failed_capture=0;Failed(20);check(failed_capture==20&&Notice());++checks;
 for(unsigned mode=0;mode<3;++mode){
  manual_requested=mode==0;in_progress=mode==1;notice_until=Milliseconds()+1000;
  auto geometry=ufc3::gpu::overlay::CaptureGeometry();check(!geometry.empty());++checks;
  for(const auto& v:geometry){const float x=(v.x+1)*640,y=(1-v.y)*360;check(x>=11.99f&&x<=513&&y>=35.99f&&y<=59);}
 }
 manual_requested=false;in_progress=false;notice_until=0;check(ufc3::gpu::overlay::CaptureGeometry().empty());++checks;
 const auto session=SessionFolder();check(session.find("capturas-0.139/sessao-")==0&&session==SessionFolder());++checks;
 requested=0;enabled=true;armed=true;
 for(unsigned n=1;n<=4;++n){previous=std::chrono::steady_clock::now()-std::chrono::seconds(31);check(Poll()==n);++checks;}
 previous=std::chrono::steady_clock::now()-std::chrono::seconds(31);check(Poll()==0);++checks;
 MeshArchive a;std::array<uint32_t,23> info{};info[0]=7;info[1]=295;info[2]=238;info[3]=5;info[4]=3;info[13]=1;info[15]=95;info[16]=36;
 const uint8_t raw[]={1,2,3,4,5,6};const Chunk chunk{0x100,raw,sizeof(raw)};uint64_t at=99;
 for(unsigned n=0;n<3;++n){info[0]=n+1;check(a.Save(".",6,info,std::span(&chunk,1),at));check(at==n*(16+sizeof(info)+8+sizeof(raw)));checks+=2;}
 check(a.Finish()&&a.records==3);++checks;
 a.Begin(".",7);check(a.records==0&&a.bytes==0&&!a.failed);++checks;
 const Chunk huge{0x100,raw,uint32_t(MeshArchive::kRecordLimit)};check(!a.Save(".",7,info,std::span(&huge,1),at)&&a.omitted==1&&!a.failed);++checks;
 a.bytes=MeshArchive::kLimit-1;check(!a.Save(".",7,info,std::span(&chunk,1),at)&&a.omitted==2);++checks;
 MeshArchive invalid;const Chunk null{0x100,nullptr,1};check(!invalid.Save(".",8,info,std::span(&null,1),at)&&invalid.failed);++checks;
 MeshArchive missing;check(!missing.Save("missing-directory",9,info,std::span(&chunk,1),at)&&missing.failed);++checks;
 std::printf("%u\n",checks);
}
'''
cpp=cpp.replace('capturas-0.139/sessao-',f'capturas-{version}/sessao-')
(w/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(r/'game/ports/switch/graphics'),str(w/'check.cpp'),'/Fe:'+str(w/'check.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases=int(subprocess.check_output([str(w/'check.exe')],cwd=w,text=True));rows=read_archive(w/'objetos_c6.bin');assert [x['draw'] for x in rows]==[1,2,3]
assert all(x['vs']==295 and x['streams'][0]['stride']==36 and x['chunks'][0]['bytes']==6 for x in rows)
malformed=w/'malformed.bin';data=(w/'objetos_c6.bin').read_bytes()
for cut in [1,15,len(data)-1]:
 malformed.write_bytes(data[:cut])
 try:read_archive(malformed)
 except ValueError:cases+=1
 else:raise AssertionError('Truncated object accepted')
s=(r/'game/ports/switch/graphics/dibujos.cpp').read_text();d=(r/'game/ports/switch/graphics/destinos.cpp').read_text()
assert 'raw_scissor=' in s and 'object_archive=objetos_c' in s and 'stage PRE_UI' in s
assert 'Poll(!volcando_captura_ && pasos_.empty())' in d and 'capture::SessionFolder()' in d
def function(text,name):
 a=text.index(name);start=text.index('{',a);depth=1;i=start+1
 while depth:
  depth+=(text[i]=='{')-(text[i]=='}');i+=1
 return text[a:i]
old=(r/'build/startup-symbols-0.138/overlay_geometry.inc').read_text();new=(r/'game/ports/switch/graphics/overlay_geometry.inc').read_text()
assert function(old,'inline const std::vector<Vertex>& FpsGeometry()')==function(new,'inline const std::vector<Vertex>& FpsGeometry()')
result=dict(result='PASS',cases=cases,manual_captures_tested=20,request_retained_while_readback_busy=True,automatic_limit_still_four=True,session_folder=True,object_writer_and_reader_roundtrip=True,bounded_archive_mib=64,oversize_null_and_missing_directory_rejected=True,truncated_records_rejected=True,pre_ui_source_hook_present=True,raw_and_effective_scissor_recorded=True,hardware_capture_verified=False)
(r/f'reports/capture-objects-host-{version}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
