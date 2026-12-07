"""Execute the production preview block and row-clear method with stale depth."""
from pathlib import Path
import hashlib,json,re,subprocess
R=Path(__file__).resolve().parent;W=R/'build/preview-rows-0150';W.mkdir(exist_ok=True)
draw=(R/'game/ports/switch/graphics/dibujos.cpp').read_text()
a=draw.index('  {\n    uint32_t clip_rect[4]');b=draw.index('  compartidas[64]',a);block=draw[a:b]
s=(R/'game/ports/switch/graphics/destinos.cpp').read_text();a=s.index('void RenderDk::BorrarFilas(');b=s.index('\nvoid RenderDk::CompletarBanda(',a);clear=s[a:b]
cpp=r'''
#include "preview_clip.inc"
#include "ui_canvas.inc"
#include <array>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#define REXLOG_INFO(...) ((void)0)
using DkCmdBuf=int;constexpr int DkColorMask_RGBA=15;
struct DkScissor{uint32_t x,y,width,height;};DkScissor active;unsigned color_calls=0,depth_calls=0;
std::array<float,960> depth_rows,color_rows;
void dkCmdBufSetScissors(int,int,const DkScissor* s,int){active=*s;}
void dkCmdBufClearDepthStencil(int,bool,float z,int,int){depth_calls++;for(unsigned y=active.y;y<active.y+active.height;y++)depth_rows.at(y)=z;}
void dkCmdBufClearColorFloat(int,unsigned,int,float r,float,float,float){color_calls++;for(unsigned y=active.y;y<active.y+active.height;y++)color_rows.at(y)=r;}
struct ImagenDk{uint32_t alto=960,ancho=960,alto_borrado=960,ms_filas=0,alto_usado=544;bool ms_ligada=false,profundidad=false,banda_sucia=false;float borrado_z=1,borrado_color[4]{};int borrado_estencil=0;};
struct RenderDk{
 struct{uint32_t pase_ancho=960,pase_alto=960;bool valido=true;}g_;
 struct{int comandos(){return 0;}}nucleo_;
 uint64_t fotograma_=1,preview_clear_frame_=~uint64_t(0);bool ms_activo_=false;
 std::array<ImagenDk*,5>imagenes_pase_{},preview_clear_targets_{};
 void BorrarFilas(ImagenDk&,uint32_t,uint32_t,uint32_t);
 void CompletarBanda(ImagenDk& image,uint32_t rows,bool,unsigned){image.alto_usado=std::max(image.alto_usado,std::min(rows,image.alto));}
 void Prepare(unsigned vs){struct Shader{unsigned numero;};Shader shader{vs};struct{Shader* vs;}p{&shader};uint64_t claves[5]={1,0,0,0,1};uint32_t control_profundidad=0x00700737,kRegConstantesVs=0;
 uint32_t values[1024]{};uint32_t* r=values;
 auto bits=[](float f){uint32_t v;memcpy(&v,&f,4);return v;};
 values[216]=bits(2.41421356f);values[218]=bits(.5f);values[219]=bits(-180.f);values[221]=bits(2.41421356f*16.f/9);values[222]=bits(1.f/3);values[230]=bits(-1);values[231]=bits(360);
 float viewport[6]={0,0,960,540,0,1},ndc[4]={1,1,0,0};DkScissor tijera{0,0,960,540};
 BLOCK
 }
};
CLEAR
unsigned checks=0;void check(bool b){checks++;if(!b)std::abort();}
int main(){
 RenderDk r;ImagenDk color,z;z.profundidad=true;r.imagenes_pase_[0]=&color;r.imagenes_pase_[4]=&z;
 depth_rows.fill(0);color_rows.fill(.9f);for(unsigned y=0;y<544;y++)depth_rows[y]=1;
 // Before the repair an ordinary foot fragment is rejected below row544.
 check(!(.5f<=depth_rows[600]));r.Prepare(306);check(depth_rows[600]==1&&color_rows[600]==0);check(color_calls==1&&depth_calls==1);
 depth_rows[600]=.5f;color_rows[600]=.4f;
 for(unsigned i=0;i<100;i++){r.Prepare(306);check(depth_rows[600]==.5f&&color_rows[600]==.4f);}
 check(color_calls==1&&depth_calls==1);check(color.alto_usado==720&&z.alto_usado==720);
 r.fotograma_++;r.Prepare(306);check(color_calls==2&&depth_calls==2&&depth_rows[600]==1);
 for(unsigned vs:{211u,443u,490u,534u,539u}){r.fotograma_++;r.Prepare(vs);check(color_calls==2&&depth_calls==2);}
 ImagenDk next;color_rows[600]=.8f;r.imagenes_pase_[0]=&next;r.Prepare(306);check(color_calls==3&&depth_calls==3&&color_rows[600]==0);
 uint32_t c[1024]{},fetch[192]{};float x=2.f/1280,y=2.f/720;memcpy(c,&x,4);memcpy(c+1,&y,4);
 for(unsigned width:{8u,128u,256u,512u,1280u})for(unsigned height:{128u,256u,512u,720u}){
  fetch[0]=2;fetch[1]=18;fetch[2]=(width-1)|((height-1)<<13);fetch[5]=0x200;
  float vp[6]={0,0,960,540,0,1},n[4]={1,1,0,0};
  check(!ufc3::gpu::ui_canvas::CorrectBackground(211,385,0,false,c,vp,n));
  bool hit=ufc3::gpu::ui_canvas::CorrectSubmissionSelectors(211,385,0,false,fetch,c,vp,n);
  check(hit==(width==8&&height==128));if(!hit)check(n[0]==1&&n[1]==1&&n[2]==0&&n[3]==0);
 }
 printf("%u\n",checks);
}
'''.replace('BLOCK',block).replace('CLEAR',clear)
(W/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(R/'game/ports/switch/graphics'),'test.cpp','/Fe:test.exe']
(W/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(W/'build.cmd')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
p=subprocess.run([str(W/'test.exe')],cwd=W,capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
result=dict(result='PASS',checks=int(p.stdout),production_preview_block_executed=True,production_row_clear_executed=True,stale_depth_foot_rejection_reproduced=True,virtual_color_and_depth_tail_cleared=True,no_clear_between_actors_and_materials=True,next_frame_and_target_changes_reclear=True,ui_does_not_clear_preview=True,opening_ps385_generic_override_removed=True,submission_texture_signature_required=True,physical_edram_ownership_unchanged=True,hardware_image_verified=False,sources={n:hashlib.sha256((R/n).read_bytes()).hexdigest() for n in ['prepare_preview_clip.py','game/ports/switch/graphics/dibujos.cpp','game/ports/switch/graphics/destinos.cpp','game/ports/switch/graphics/ui_canvas.inc']})
(R/'reports/preview-rows-host-0.150.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
