"""Reproduce 0.148's stale-camera UI corruption, then execute the production fix."""
from pathlib import Path
import json,re,struct,subprocess,hashlib
R=Path(__file__).resolve().parent;W=R/'build/selection-regression-0150';W.mkdir(exist_ok=True)
old=(R/'build/startup-symbols-0.148/preview_clip.inc').read_text().replace('namespace ufc3::gpu::preview_clip {','namespace ufc3::gpu::preview_clip_0148 {')
(W/'old_preview.inc').write_text(old)
bank={};fixture=bytearray();rows=0;observed=0
for line in (R/'reports/hardware-0.148-received/draws_c1.txt').read_text().splitlines():
 if line.startswith('  m '):
  key=tuple(map(int,re.search(r'PS n(\d+) VS n(\d+)',line).groups()))
  bank[key]=b''.join(int(x,16).to_bytes(4,'little') for x in re.search(r' vs-constants=([^ ]+)',line)[1].rstrip(',').split(','))
 if not line.startswith('  d '):continue
 ps,vs=map(int,re.search(r'PS n(\d+) VS n(\d+)',line).groups())
 if vs not in (211,443,490,534):continue
 vp=list(map(float,re.search(r'vp ([^ ]+ [^ ]+)',line)[1].replace(',',' ').replace('x',' ').split()))
 if vp[:3]!=[0,0,960] or vp[3] not in (540,720):continue
 clip=list(map(int,re.search(r' clip=([^ ]+)',line)[1].replace(',',' ').replace('x',' ').split()))
 wrong=int(vp[3]==720);observed+=wrong
 if wrong:clip[3]=540
 fixture+=struct.pack('<2I',vs,int(' z0=' in line))+bank[(ps,vs)]+struct.pack('<4I',*clip);rows+=1
(W/'ui.bin').write_bytes(fixture)
cpp=r'''
#include "preview_clip.inc"
#include "ui_canvas.inc"
#include "old_preview.inc"
#include <array>
#include <cstdio>
#include <cstdlib>
unsigned checks=0;void check(bool b){++checks;if(!b)std::abort();}
uint32_t bits(float x){uint32_t u;memcpy(&u,&x,4);return u;}
int main(){FILE* f=fopen("ui.bin","rb");check(f);unsigned poisoned=0,rows=0;
while(true){uint32_t id[2];if(fread(id,8,1,f)!=1)break;std::array<uint32_t,1024> c;uint32_t sc[4],oldsc[4];
check(fread(c.data(),4096,1,f)==1&&fread(sc,16,1,f)==1);memcpy(oldsc,sc,16);
float vp[6]={0,0,960,540,0,1},ovp[6]={0,0,960,540,0,1},n[4]={1,1,0,0},on[4]={1,1,0,0};
poisoned+=ufc3::gpu::preview_clip_0148::Extend(id[0],id[1],960,960,c.data(),ovp,on,oldsc);
check(!ufc3::gpu::preview_clip::Extend(id[0],id[1],960,960,c.data(),vp,n,sc));
check(vp[3]==540&&n[1]==1&&n[3]==0);
// Compare the COMPLETE model-then-UI pipeline to the previous intact UI path.
ufc3::gpu::ui_canvas::Correct(id[0],c.data(),vp,n);
float baseline[4]={1,1,0,0};ufc3::gpu::ui_canvas::Correct(id[0],c.data(),vp,baseline);
check(memcmp(n,baseline,16)==0);rows++;
}fclose(f);check(poisoned>=150);
uint32_t c[1024]{};c[0]=bits(2.f/1280);c[1]=bits(2.f/720);
unsigned portrait=0,arena=0;
for(unsigned width:{64u,128u,256u,512u,1024u})for(unsigned height:{64u,128u,256u,512u,1024u}){
 uint32_t fetch[192]{};
 for(unsigned slot=0;slot<4;slot++){
  unsigned w=(slot==0||slot==3)?width:width/2,h=(slot==0||slot==3)?height:height/2;
  fetch[slot*6]=2;fetch[slot*6+1]=0x12345002;fetch[slot*6+2]=(w-1)|((h-1)<<13);fetch[slot*6+5]=0x200;
 }
 float vp[6]={0,0,960,540,0,1},n[4]={1,1,0,0};
 check(!ufc3::gpu::ui_canvas::CorrectBackground(211,199,0,false,c,vp,n));
 bool hit=ufc3::gpu::ui_canvas::CorrectPortraitVideo(211,199,0,false,fetch,c,vp,n);
 check(hit==(width==256&&height==512));if(hit)portrait++;else{arena++;check(n[0]==1&&n[1]==1&&n[2]==0&&n[3]==0);}
 for(unsigned mode=0;mode<6;mode++){
  auto copy=std::to_array(fetch);float v[6]={0,0,960,540,0,1},a[4]={1,1,0,0};
  if(mode==0)copy[1]=4;
  if(mode==1)copy[8]^=1;
  if(mode==2)v[2]=1280,v[3]=720;
  check(!ufc3::gpu::ui_canvas::CorrectPortraitVideo(mode==3?443:211,mode==4?385:199,0,mode==5,copy.data(),c,v,a));
 }
}
check(portrait==1&&arena==24);printf("%u %u %u %u\n",checks,rows,poisoned,arena);
}
'''
(W/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(R/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(W/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(W/'build.cmd')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
p=subprocess.run([str(W/'test.exe')],cwd=W,capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
checks,tested,reproduced,arena=map(int,p.stdout.split());assert tested==rows and reproduced==observed==152
result=dict(result='PASS',checks=checks,captured_ui_draws=rows,old_ui_corruptions_reproduced=reproduced,new_ui_corruptions=0,full_preview_then_ui_pipeline_executed=True,stale_actor_projection_rejected_on_ui=True,referee_portrait_plane_layout_only=True,non_referee_video_layouts_unchanged=arena,switch_image_verified=False,sources={n:hashlib.sha256((R/n).read_bytes()).hexdigest() for n in ['game/ports/switch/graphics/preview_clip.inc','game/ports/switch/graphics/ui_canvas.inc','prepare_preview_clip.py','prepare_gpu_detail.py','game/ports/switch/graphics/dibujos.cpp']})
(R/'reports/selection-regression-host-0.150.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
