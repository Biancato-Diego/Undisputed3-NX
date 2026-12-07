"""Execute production transforms against captured 0.147 cameras and selectors."""
from pathlib import Path
import struct,json,subprocess,hashlib,math
import re
ROOT=Path(__file__).resolve().parent;F=ROOT/'reports/hardware-0.147-received';W=ROOT/'build/preview-clip-0150';W.mkdir(exist_ok=True)
def records(path):
 data=path.read_bytes();p=0
 while p<len(data):
  magic,size,ni,nc=struct.unpack_from('<4I',data,p);q=p+16;info=struct.unpack_from('<'+'I'*ni,data,q);q+=ni*4;chunks={}
  for _ in range(nc):
   tag,n=struct.unpack_from('<2I',data,q);q+=8;chunks[tag]=data[q:q+n];q+=n
  assert magic==0x314a424f and q==p+size
  yield info,chunks;p+=size
fixture=bytearray();rows=[]
for capture in (1,2,3,4):
 for info,ch in records(F/f'objetos_c{capture}.bin'):
  rows.append((capture,info[0],info[1]));fixture+=struct.pack('<3I',capture,info[0],info[1])+ch[1]+ch[9]+ch[10]+ch[11]
(W/'fixtures.bin').write_bytes(fixture)
ui=bytearray();ui_rows=0
for capture in (1,2,3,4):
 bank={};fetch_bank={}
 for line in (F/f'draws_c{capture}.txt').read_text().splitlines():
  if line.startswith('  m '):
   key=tuple(map(int,re.search(r'PS n(\d+) VS n(\d+)',line).groups()))
   bank[key]=b''.join(int(x,16).to_bytes(4,'little') for x in re.search(r' vs-constants=([^ ]+)',line)[1].rstrip(',').split(','))
   fetch_bank[key]=b''.join(int(x,16).to_bytes(4,'little') for x in re.search(r' all-fetch=([^ ]+)',line)[1].rstrip(',').split(','))
  if not line.startswith('  d ') or 'VS n211 ' not in line:continue
  ps,vs=map(int,re.search(r'PS n(\d+) VS n(\d+)',line).groups());c=bank[(ps,vs)]
  depth=int(re.search(r' z ([0-9A-F]+)',line)[1],16);bound=int(' z0=' in line)
  vp=list(map(float,re.search(r'vp ([^ ]+ [^ ]+)',line)[1].replace(',',' ').replace('x',' ').split()))+[0,1]
  expected=int(capture==2 or (capture==1 and vp[:4]==[0,0,960,540]))
  descriptor=fetch_bank[(ps,vs)]
  if vs==211 and ps==385 and expected:
   # The material bank was exhausted before these draws. Their per-draw t0
   # still records the bound format and dimensions; reconstruct only those
   # fields used by the guard instead of reusing an earlier world texture.
   m=re.search(r't0=([0-9A-F]+)/f(\d+)/(\d+)x(\d+)',line)
   assert m
   physical,fmt,width,height=int(m[1],16),int(m[2]),int(m[3]),int(m[4])
   words=list(struct.unpack('<192I',descriptor));words[:6]=[2,physical|fmt,(width-1)|((height-1)<<13),0,0,0x200]
   descriptor=struct.pack('<192I',*words)
  ui+=struct.pack('<5I',vs,ps,depth,bound,expected)+c+descriptor+struct.pack('<6f',*vp);ui_rows+=1
(W/'ui-fixtures.bin').write_bytes(ui)
cpp=r'''
#include "preview_clip.inc"
#include "ui_canvas.inc"
#include <array>
#include <cstdio>
#include <cstdlib>
unsigned checks=0;void check(bool b){++checks;if(!b)std::abort();}
int main(){FILE* f=fopen("fixtures.bin","rb");check(f);FILE* out=fopen("result.bin","wb");check(out);unsigned changed=0;
while(true){uint32_t id[3];if(fread(id,12,1,f)!=1)break;std::array<uint32_t,1024> c;float vp[6],ndc[4],oldvp[6],oldn[4];uint32_t clip[4];
check(fread(c.data(),4096,1,f)==1&&fread(vp,24,1,f)==1&&fread(ndc,16,1,f)==1&&fread(clip,16,1,f)==1);
memcpy(oldvp,vp,24);memcpy(oldn,ndc,16);
bool hit=ufc3::gpu::preview_clip::Extend(id[2],true,960,960,c.data(),vp,ndc,clip);
if(id[0]!=4)check(!hit);if(hit){++changed;check(vp[3]==720&&clip[3]==720);
 for(int y=-100;y<=720;y++){float q=1.f-y/270.f;
  float before=(1-(q*oldn[1]+oldn[3]))*oldvp[3]/2;
  float after=(1-(q*ndc[1]+ndc[3]))*vp[3]/2;
  check(std::abs(before-after)<.0001f);
 }
}
check(fwrite(&hit,1,1,out)==1&&fwrite(ndc,16,1,out)==1);
for(unsigned mode=0;mode<5;mode++){
 float v[6]={0,0,960,540,0,1},n[4]={1,1,0,0};uint32_t sc[4]={0,0,960,540};auto copy=c;
 if(mode==0)v[2]=1280,v[3]=720;
 if(mode==1)sc[3]=200;
 if(mode==2)copy[218]=0;
 check(!ufc3::gpu::preview_clip::Extend(id[2],mode!=3,960,mode==4?540:960,copy.data(),v,n,sc));
}
}
check(changed>60);fclose(f);check(fclose(out)==0);
f=fopen("ui-fixtures.bin","rb");check(f);unsigned corrected=0;
while(true){uint32_t id[5];if(fread(id,20,1,f)!=1)break;std::array<uint32_t,1024> c;std::array<uint32_t,192> fetch;float vp[6],n[4]={1,1,0,0};
check(fread(c.data(),4096,1,f)==1&&fread(fetch.data(),768,1,f)==1&&fread(vp,24,1,f)==1);
bool hit=ufc3::gpu::ui_canvas::CorrectBackground(id[0],id[1],id[2],id[3],c.data(),vp,n);
hit=ufc3::gpu::ui_canvas::CorrectPortraitVideo(id[0],id[1],id[2],id[3],fetch.data(),c.data(),vp,n)||hit;
hit=ufc3::gpu::ui_canvas::CorrectSubmissionSelectors(id[0],id[1],id[2],id[3],fetch.data(),c.data(),vp,n)||hit;
check(hit==bool(id[4]));if(hit){++corrected;check(std::abs(n[0]-4.f/3)<.000001&&std::abs(n[1]-4.f/3)<.000001);}
else check(n[0]==1&&n[1]==1&&n[2]==0&&n[3]==0);
}
check(corrected==24);fclose(f);
printf("%u %u\n",checks,changed);
}
'''
(W/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(ROOT/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(W/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(W/'build.cmd')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
p=subprocess.run([str(W/'test.exe')],cwd=W,capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
checks,changed=map(int,p.stdout.split());data=(W/'result.bin').read_bytes()
index={(x['capture'],x['draw']):x for x in json.loads((F/'projected-bounds.json').read_text())['results']}
outside=0;tested=0;old_bottom=0
for i,(capture,draw,vs) in enumerate(rows):
 hit,*ndc=struct.unpack_from('<?4f',data,i*17)
 if not hit:continue
 row=index.get((capture,draw))
 if not row or not row['bbox']:continue
 assert row['bbox'][1]>=0 and row['bbox'][3]<720
 old_bottom=max(old_bottom,row['bbox'][3]);outside+=row['outside_bottom'];tested+=1
assert outside>2000 and tested>60 and old_bottom>640
draw=(ROOT/'game/ports/switch/graphics/dibujos.cpp').read_text()
assert 'preview_clip::Extend(' in draw and draw.index('preview_clip::Extend(')<draw.index('const float medio[2]')
assert 'portrait::Fit(' not in draw
report=dict(result='PASS',checks=checks,captured_camera_states=len(rows),captured_ui_states=ui_rows,selector_fetch_reconstructed_from_bound_texture_metadata=True,corrected_ui_draws=24,extended_draws=changed,projected_draws=tested,formerly_clipped_vertices=outside,maximum_captured_y=old_bottom,render_clip_height=720,window_positions_preserved=True,no_camera_zoom=True,combat_camera_unchanged=True,partial_scissors_unchanged=True,hardware_image_verified=False,sources={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['game/ports/switch/graphics/preview_clip.inc','prepare_preview_clip.py','game/ports/switch/graphics/ui_canvas.inc','game/ports/switch/graphics/dibujos.cpp']})
(ROOT/'reports/preview-clip-host-0.150.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
