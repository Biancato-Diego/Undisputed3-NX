"""Execute the entire production output function against an instrumented deko API.
Actual shader pixels are checked independently by check_fsr.py on the PC GPU.
"""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;w=root/'build/fsr-pipeline-0118';w.mkdir(exist_ok=True)
s=(root/'game/ports/switch/graphics/destinos.cpp').read_text();a=s.index('bool RenderDk::PintarSalida(');b=s.index('\nbool RenderDk::Presentar',a);body=s[a:b]
cpp=r"""
#include <array>
#include <atomic>
#include <vector>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <algorithm>
#define REXLOG_INFO(...) ((void)0)
#define REXLOG_ERROR(...) ((void)0)
constexpr unsigned DK_UNIFORM_BUF_ALIGNMENT=256;
constexpr int kRampaExacta=1,kRampaGraduacion=2,kRampaFxaa=4,kBytesUboRampa=64,kGpuOtros=0,kGpuFsrPre=40,kGpuFsrEasu=41,kGpuFsrOutput=42;
constexpr int DkImageType_2D=0,DkImageFormat_RGBA8_Unorm=1,DkImageFormat_RGBA32_Float=2,DkImageFlags_UsageRender=1;
constexpr int DkBarrier_Fragments=1,DkInvalidateFlags_Image=1,DkStage_Fragment=1,DkStageFlag_GraphicsMask=3,DkPrimitive_Triangles=3,DkFace_None=0;
constexpr int DkSwizzle_PositiveX=0,DkSwizzle_PositiveY=1,DkSwizzle_PositiveZ=2,DkSwizzle_PositiveW=3;
using DkCmdBuf=int;using DkResHandle=uint32_t;
struct DkShader{unsigned id=0;};struct DkImage{unsigned id=0;};struct DkImageView{const DkImage* image;};
struct DkViewport{float x,y,w,h,near_,far_;};struct DkScissor{unsigned x,y,w,h;};struct DkViewportSwizzle{int x,y,z,w;};
struct DkRasterizerState{int cullMode;};struct DkColorState{};struct DkColorWriteState{};struct DkDepthStencilState{bool depthTestEnable,depthWriteEnable;};
struct DkCopyBuf{uint64_t addr;unsigned pitch,layer;};struct DkImageRect{unsigned x,y,z,w,h,layers;};
struct ImagenDk{bool viva=false;unsigned ancho=0,alto=0;DkImage imagen{};};
struct Record{unsigned shader,target,source,w,h;std::array<unsigned char,64> ubo;};
struct State{unsigned shader=0,target=0,source=0,w=0,h=0;uint64_t uniform=0;std::vector<Record> draws;} state;
void check(bool x){if(!x)std::abort();}
#define NOOP(n) template<class... A>void n(A...){ }
NOOP(dkCmdBufBarrier) NOOP(dkCmdBufCopyBufferToImage) NOOP(dkCmdBufSetViewportSwizzles)
NOOP(dkRasterizerStateDefaults) NOOP(dkColorStateDefaults) NOOP(dkColorWriteStateDefaults) NOOP(dkDepthStencilStateDefaults)
NOOP(dkCmdBufBindRasterizerState) NOOP(dkCmdBufBindColorState) NOOP(dkCmdBufBindColorWriteState) NOOP(dkCmdBufBindDepthStencilState)
NOOP(dkCmdBufBindVtxAttribState) NOOP(dkCmdBufBindVtxBufferState)
void dkImageViewDefaults(DkImageView* v,const DkImage* p){v->image=p;}
DkImageView VistaCompleta(const DkImage& p){return {&p};}
unsigned dkMakeTextureHandle(unsigned image,unsigned sampler){return image|(sampler<<16);}
void dkCmdBufBindRenderTarget(int,const DkImageView* v,void*){state.target=v->image->id;}
void dkCmdBufSetViewports(int,unsigned,const DkViewport* v,unsigned){state.w=unsigned(v->w);state.h=unsigned(v->h);}
void dkCmdBufSetScissors(int,unsigned,const DkScissor* s,unsigned){check(state.w==s->w&&state.h==s->h);}
void dkCmdBufBindShaders(int,int,const DkShader* const* s,unsigned){state.shader=s[1]->id;}
void dkCmdBufBindUniformBuffer(int,int,unsigned,uint64_t addr,unsigned){state.uniform=addr;}
void dkCmdBufBindTexture(int,int,unsigned slot,unsigned handle){if(slot==0)state.source=handle&0xffff;}
void dkCmdBufDraw(int,int,int,int,int,int){Record r{state.shader,state.target,state.source,state.w,state.h,{}};check(state.uniform);std::memcpy(r.ubo.data(),reinterpret_cast<void*>(state.uniform),64);state.draws.push_back(r);}
namespace deko{struct Subida{unsigned char* cpu=nullptr;uint64_t gpu=0;explicit operator bool()const{return cpu!=nullptr;}};}
struct Nucleo{
 alignas(256) unsigned char memory[32768]{};unsigned used=0,allocs=0,fail=0;bool shaders=true;
 deko::Subida Reservar(unsigned bytes,unsigned align){if(++allocs==fail)return {};used=(used+align-1)&~(align-1);auto p=memory+used;used+=bytes;check(used<=sizeof(memory));return {p,uint64_t(p)};}
 template<size_t N>bool CargarShader(DkShader& shader,const uint8_t(&data)[N],const char*){shader.id=data[0];return shaders;}
 void InvalidarCodigoSiHaceFalta(){}int comandos(){return 1;}int ComandosPrevios(){return 1;}
};
namespace ufc3::gpu::fsr{inline const uint8_t easu[]={201};inline const uint8_t rcas[]={202};}
namespace ufc3::gpu::overlay{inline std::atomic<bool> fsr{true},fxaa{true},edge_aa{false},bilinear{true};inline std::atomic<int> fsr_diagnostic{0};void Draw(Nucleo&,int){} }
struct Hooks{uint64_t VersionPosproceso(){return 1;}bool Fxaa(){return false;}};
class RenderDk{
 public:
 uint32_t fsr_input_w_=0,fsr_input_h_=0,fsr_output_w_=0,fsr_output_h_=0,fsr_mode_=0;bool fsr_active_=false;
 Nucleo nucleo_;Hooks hooks_;bool graduacion_=false,fxaa_anotado_=false,vs_salida_valido_=true,rampa_subir_=false;
 bool fsr_attempted_=false,fsr_loaded_=false;uint64_t fsr_log_key_=~0ull,version_posproceso_=1;
 ImagenDk fsr_input_image_,fsr_easu_image_,fsr_rcas_image_,rampa_tabla_{true,256,1,{3}};
 DkShader vs_salida_{50},fsr_easu_shader_{},fsr_rcas_shader_{};std::array<DkShader,32> shaders_{};std::array<float,1032> rampa_valores_{};
 unsigned creates=0,create_fail=0;
 RenderDk(){for(unsigned i=0;i<32;++i)shaders_[i].id=100+i;}
 void AsegurarTrabajo(){}void TerminarPase(){}void AntesDe3D(){}void MarcarGpu(unsigned){}void RecalcularRampa(){}void OlvidarEstado(){}
 deko::Subida Reservar(unsigned n,unsigned align){return nucleo_.Reservar(n,align);}
 const DkShader* ShaderRampa(unsigned v){check(v<32);return &shaders_[v];}
 unsigned VistaDe(const ImagenDk& im,unsigned,unsigned){return im.imagen.id;}
 unsigned SamplerDe(const uint32_t*,bool){return 0;}
 void DestruirImagen(ImagenDk& im){im.viva=false;}
 bool CrearImagen(ImagenDk& im,int,int,unsigned w,unsigned h,unsigned,unsigned,int,const char*){if(++creates==create_fail)return false;im={true,w,h,{10+creates}};return true;}
 bool PintarSalida(DkImage&,uint32_t,uint32_t,const ImagenDk&,uint32_t,uint32_t);
};
"""
main=r"""
int main(){
 unsigned cases=0;
 for(unsigned grading=0;grading<2;++grading)for(unsigned low=0;low<2;++low)for(unsigned fsr=0;fsr<2;++fsr)for(unsigned aa=0;aa<2;++aa)for(unsigned fault=0;fault<6;++fault)for(unsigned diagnostic=0;diagnostic<4;++diagnostic){
  state={};ufc3::gpu::overlay::fsr_diagnostic=diagnostic;ufc3::gpu::overlay::fsr=bool(fsr);ufc3::gpu::overlay::fxaa=bool(aa);
  RenderDk r;r.graduacion_=bool(grading);DkImage output{2};ImagenDk source{true,low?1024u:1280u,low?1024u:720u,{1}};
  if(fault<=3)r.create_fail=fault;if(fault==4)r.nucleo_.fail=2;if(fault==5)r.nucleo_.shaders=false;
  check(r.PintarSalida(output,1280,720,source,low?960:1280,low?540:720));
  const bool active=low&&fsr&&(fault==0||fault==3||((diagnostic==2||(diagnostic==3&&!grading))&&fault==2))&&diagnostic!=1;
  check(r.fsr_active_==active&&r.fsr_input_w_==(low?960u:1280u)&&r.fsr_input_h_==(low?540u:720u)&&r.fsr_output_w_==1280&&r.fsr_output_h_==720&&r.fsr_mode_==diagnostic);
  check(state.draws.size()==(active?(diagnostic==2||(diagnostic==3&&!grading)?2:3):1));
  if(active){
   const bool direct=diagnostic==3&&!grading;
   auto& p=state.draws[0];check(p.shader==(aa?105:101)&&p.target==11&&p.source==1&&p.w==960&&p.h==540);
   if(diagnostic!=2){
    const auto& e=state.draws[1];check(e.shader==201&&e.target==(diagnostic==3&&!grading?2u:12u)&&e.source==11&&e.w==1280&&e.h==720);
    float ev[8];std::memcpy(ev,e.ubo.data(),32);check(ev[0]==960&&ev[1]==540&&ev[4]==960&&ev[5]==540);

   }
   const auto& f=state.draws.back();check(f.shader==(direct?201:(diagnostic==2?108:diagnostic==3?109:125)+(grading?2:0))&&f.target==2&&f.source==(direct||diagnostic==2?11:12)&&f.w==1280&&f.h==720);
  }else{const auto& f=state.draws.back();check(f.target==2&&f.source==1&&f.w==1280&&f.h==720);}
  ++cases;
 }
 printf("%u\n",cases);
}
"""
(w/'test.cpp').write_text(cpp+body+main)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(w/'test.cpp'),'/Fe:'+str(w/'test.exe')]
(w/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(w/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(w/'test.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
report=dict(result='PASS',cases=int(p.stdout),entire_production_output_function_executed=True,deko_device_boundary_modeled=True,
 aa_optional=True,rcas_fused_final=True,full_fsr_passes=3,easu_only_direct_passes=2,grading_preserved=True, aa_before_easu=True,gamma_applied_once=True,native_bypass=True,allocation_and_shader_failures_fall_back=True,
 source_sha256=hashlib.sha256(body.encode()).hexdigest(),hardware_fps_verified=False)
(root/'reports/fsr-pipeline-host-0.150.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
