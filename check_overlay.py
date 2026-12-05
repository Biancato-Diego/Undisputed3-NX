from pathlib import Path
import subprocess,json,hashlib,sys
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--version',default='0.112');version=parser.parse_args().version
root=Path.cwd();w=root/('build/overlay-host-'+version);w.mkdir(exist_ok=True)
cpp=r"""#include <cstdio>
#include <cstdlib>
#include <cmath>
#include "overlay_geometry.inc"
using namespace ufc3::gpu::overlay;
void check(bool x){if(!x)std::abort();}
int main(){ufc3::language::preference_path="language-test.cfg";std::remove(ufc3::language::preference_path);check(ufc3::language::Load()==9);check(profile.load()==0&&fxaa.load()&&!edge_aa.load()&&texture_quality.load()==1&&queued_frames.load()==2);Preset(1);Input in;auto chord=kMinus|kZL|kZR;
 check(!in.Poll(0,0));check(in.Poll(chord,100));check(!visible.load());
 check(in.Poll(chord,1099));check(!visible.load());check(in.Poll(chord,1100));check(visible.load());
 check(in.Poll(chord,9000));check(visible.load());check(in.Poll(0,9001));
 check(in.Poll(kRight,9002));check(profile.load()==2&&crowd.load());in.Poll(kRight,9003);check(profile.load()==2);in.Poll(0,9004);
 in.Poll(kLeft,9005);check(profile.load()==1&&!crowd.load());in.Poll(0,9006);in.Poll(kLeft,9007);check(profile.load()==0&&!edge_aa.load()&&queued_frames.load()==2);in.Poll(0,9008);
 in.Poll(kDown,9009);in.Poll(0,9010);in.Poll(kA,9011);check(crowd.load()&&profile.load()==3);in.Poll(0,9012);
 in.Poll(kDown,9013);in.Poll(0,9014);in.Poll(kRight,9015);check(edge_aa.load()&&!SkipEdges(367));in.Poll(0,9016);
 in.Poll(kDown,9017);in.Poll(0,9018);in.Poll(kA,9019);check(!fsr.load()&&!bilinear.load());in.Poll(0,9020);
 in.Poll(kDown,9021);in.Poll(0,9022);in.Poll(kDown,9023);in.Poll(0,90235);in.Poll(kDown,90236);in.Poll(0,9032);in.Poll(kA,9033);check(queued_frames.load()==1);in.Poll(0,9024);
 in.Poll(kDown,9025);in.Poll(0,9026);check(selection.load()==7);in.Poll(kA,9027);check(ufc3::language::requested.load()==1&&ufc3::language::active.load()==9&&ufc3::language::RestartNeeded());in.Poll(0,9028);in.Poll(kDown,9029);in.Poll(0,9030);check(selection.load()==8);selection.store(11);in.Poll(kA,9031);check(profile.load()==1&&!crowd.load()&&edge_aa.load()&&queued_frames.load()==1&&bilinear.load());in.Poll(0,9032);
 selection.store(4);in.Poll(0,10000);
 in.Poll(kA,10001);check(texture_quality.load()==2&&profile.load()==3);in.Poll(0,10002);
 in.Poll(kA,10003);check(texture_quality.load()==0);in.Poll(0,10004);
 in.Poll(kLeft,10005);check(texture_quality.load()==2);in.Poll(0,10006);
 Preset(1);check(texture_quality.load()==1&&edge_aa.load()&&fsr.load());selection.store(13);ufc3::language::requested=9;
 std::vector<Vertex> corners;Rect(corners,0,0,1280,720,{1,1,1,1});
 check(std::abs(corners[0].x+.85f)<.00001f&&std::abs(corners[0].y-.85f)<.00001f);
 check(std::abs(corners[1].x-.85f)<.00001f&&std::abs(corners[2].y+.85f)<.00001f);
 auto v=Geometry();check(v.size()%6==0&&!v.empty()&&v.size()*sizeof(Vertex)<4*1024*1024);
 for(auto&p:v)check(std::isfinite(p.x)&&std::isfinite(p.y)&&p.x>=-1&&p.x<=1&&p.y>=-1&&p.y<=1&&p.w==1);
 FILE*f=fopen("geometry.bin","wb");check(f!=nullptr);check(fwrite(v.data(),sizeof(Vertex),v.size(),f)==v.size());fclose(f);
 ufc3::language::active=1;auto en=Geometry();FILE*ef=fopen("geometry-en.bin","wb");check(ef!=nullptr);check(fwrite(en.data(),sizeof(Vertex),en.size(),ef)==en.size());fclose(ef);check(in.Poll(kB,9030));check(!visible.load());check(in.Poll(kB,9031));check(in.Poll(0,9032));check(!in.Poll(kA,9033));
 printf("%zu vertices PASS\n",v.size());}
"""
(w/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
s=subprocess.check_output([str(w/'test.exe')],cwd=w,text=True);print(s)
sys.path.insert(0,str(root/'build/ui-python'))
from PIL import Image,ImageDraw
import struct
im=Image.new('RGB',(1280,720),'#303840');d=ImageDraw.Draw(im)
b=(w/'geometry.bin').read_bytes();stride=32
for off in range(0,len(b),stride*6):
 p=[struct.unpack_from('<8f',b,off+j*stride) for j in range(3)]
 x0,y0=(p[0][0]+1)*640,(1-p[0][1])*360;x1=(p[1][0]+1)*640;y1=(1-p[2][1])*360
 d.rectangle((round(x0),round(y0),round(x1)-1,round(y1)-1),fill=tuple(round(c*255) for c in p[0][4:7]))
im.save(w/'preview.png')
# Render the English geometry with the same rectangle rasterizer.
b=(w/'geometry-en.bin').read_bytes();im=Image.new('RGB',(1280,720),'#303840');d=ImageDraw.Draw(im)
for off in range(0,len(b),stride*6):
 p=[struct.unpack_from('<8f',b,off+j*stride) for j in range(3)]
 x0,y0=(p[0][0]+1)*640,(1-p[0][1])*360;x1=(p[1][0]+1)*640;y1=(1-p[2][1])*360
 d.rectangle((round(x0),round(y0),round(x1)-1,round(y1)-1),fill=tuple(round(c*255) for c in p[0][4:7]))
im.save(w/'preview-en.png')
from check_manual_vfetch import entries
library=entries(root/'build/graphics/particle-0.83/ufc3_shaders.dslib')
assert {n for n,(_,b,_) in enumerate(library) if b'g_fEBAA_Level' in b}=={43,140,367,482}
r=dict(result='PASS',upper_left_coordinate_mapping_verified=True,panel_scale=0.85,input_blocking_verified=True,chord_hold_and_latch_verified=True,close_release_drain_verified=True,all_setting_routes_verified=True,restore_defaults_verified=True,geometry_in_bounds=True,geometry_bytes=len(b),native_shader_magic_verified=True,actual_switch_menu_verified=False)
for stage in ['vert','frag']:assert (root/'build/overlay-092'/(stage+'.dksh')).read_bytes()[:4]==b'DKSH'
(root/('reports/overlay-host-'+version+'.json')).write_text(json.dumps(r,indent=2))
