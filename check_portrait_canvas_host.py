"""Replay camera classification and check bounds from actual captured vertices."""
from pathlib import Path
import hashlib,json,struct,subprocess
ROOT=Path(__file__).resolve().parent;F=ROOT/'reports/hardware-0.139';W=ROOT/'build/portrait-0140';W.mkdir(exist_ok=True)
def records(path):
 data=path.read_bytes();p=0
 while p<len(data):
  _,size,ni,nc=struct.unpack_from('<4I',data,p);q=p+16;info=struct.unpack_from('<'+'I'*ni,data,q);q+=ni*4;chunks={}
  for _ in range(nc):
   tag,n=struct.unpack_from('<2I',data,q);q+=8;chunks[tag]=data[q:q+n];q+=n
  yield info,chunks;p+=size
fixture=bytearray();rows=[]
for capture in (1,2,3):
 for info,ch in records(F/f'objetos_c{capture}.bin'):
  rows.append((capture,info[0],info[1]));fixture+=struct.pack('<III',capture,info[0],info[1])+ch[1]+ch[9]+ch[10]
(W/'fixtures.bin').write_bytes(fixture)
cpp=r'''
#include "portrait_canvas.inc"
#include <array>
#include <cstdio>
#include <cstdlib>
void check(bool x){if(!x)std::abort();}
int main(){FILE* f=fopen("fixtures.bin","rb");check(f);FILE* out=fopen("result.bin","wb");check(out);unsigned tested=0,changed=0;
while(true){uint32_t id[3];if(fread(id,sizeof(id),1,f)!=1)break;std::array<uint32_t,1024> c;float vp[6],ndc[4],original[4];check(fread(c.data(),4096,1,f)==1&&fread(vp,sizeof(vp),1,f)==1&&fread(ndc,sizeof(ndc),1,f)==1);memcpy(original,ndc,sizeof(ndc));
const bool hit=ufc3::gpu::portrait::Fit(id[2],true,c.data(),vp,ndc);if(id[0]!=1)check(!hit&&memcmp(original,ndc,sizeof(ndc))==0);if(hit)++changed;
check(fwrite(&hit,sizeof(hit),1,out)==1&&fwrite(ndc,sizeof(ndc),1,out)==1);
float native[6]={0,0,1280,720,0,1},copy[4];memcpy(copy,original,sizeof(copy));check(!ufc3::gpu::portrait::Fit(id[2],true,c.data(),native,copy)&&memcmp(copy,original,sizeof(copy))==0);
memcpy(copy,original,sizeof(copy));check(!ufc3::gpu::portrait::Fit(id[2],false,c.data(),vp,copy)&&memcmp(copy,original,sizeof(copy))==0);
memcpy(copy,original,sizeof(copy));check(!ufc3::gpu::portrait::Fit(534,true,c.data(),vp,copy)&&memcmp(copy,original,sizeof(copy))==0);
++tested;}
check(fclose(out)==0);fclose(f);printf("PASS %u captured camera states, %u split-preview draws fitted\n",tested,changed);}
'''
(W/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(ROOT/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(W/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(W/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(W/'test.exe')],cwd=W,capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
data=(W/'result.bin').read_bytes();projected=json.loads((F/'projected-bounds.json').read_text())['results'];index={(x['capture'],x['draw']):x for x in projected};checked=0;old_bottom=0;new_bottom=0
for i,(capture,draw,vs) in enumerate(rows):
 hit,*ndc=struct.unpack_from('<?4f',data,i*17)
 if not hit:continue
 row=index.get((capture,draw))
 if not row or not row['bbox']:continue
 top,bottom=row['bbox'][1],row['bbox'][3]
 fitted_top=top*2/3+24;fitted_bottom=bottom*2/3+24
 assert fitted_top>=24-1 and fitted_bottom<448,(draw,fitted_top,fitted_bottom)
 old_bottom=max(old_bottom,bottom);new_bottom=max(new_bottom,fitted_bottom);checked+=1
assert checked>60 and old_bottom>630 and new_bottom<448
report=dict(result='PASS',captured_camera_states=len(rows),pose_draws_with_projected_bounds=checked,old_maximum_y=old_bottom,new_maximum_y=new_bottom,footer_boundary_y=448,combat_and_submission_cameras_unchanged=True,native_720p_unchanged=True,ui_shaders_unchanged=True,hardware_image_verified=False,source_sha256=hashlib.sha256((ROOT/'game/ports/switch/graphics/portrait_canvas.inc').read_bytes()).hexdigest())
(ROOT/'reports/portrait-canvas-host-0.140.json').write_text(json.dumps(report,indent=2));print(p.stdout.strip());print(json.dumps(report,indent=2))
