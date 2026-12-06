#pragma once
#include "overlay_state.inc"
#include <vector>
#include <array>
#include <cstdio>
#include "fps_counter.inc"
namespace ufc3::gpu::overlay {
inline constexpr uint16_t font[128][16]={
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{8,8,8,8,8,8,0,24,24,0,0,0,0,0,0,0},
{54,54,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{36,36,127,36,18,127,18,18,18,0,0,0,0,0,0,0},
{60,18,10,14,56,104,72,72,62,8,8,0,0,0,0,0},
{41,57,22,8,8,100,150,146,97,0,0,0,0,0,0,0},
{18,18,30,12,46,41,49,49,110,0,0,0,0,0,0,0},
{24,24,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{16,8,8,4,4,4,4,4,8,8,16,32,0,0,0,0},
{4,8,8,16,16,16,16,16,8,8,4,2,0,0,0,0},
{84,56,56,84,16,0,0,0,0,0,0,0,0,0,0,0},
{0,0,8,8,8,127,8,8,8,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,24,24,16,12,0,0,0,0,0},
{0,0,0,0,0,60,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,24,24,0,0,0,0,0,0,0},
{32,32,48,16,24,8,8,4,4,2,0,0,0,0,0,0},
{60,36,66,98,90,70,66,36,60,0,0,0,0,0,0,0},
{16,24,20,16,16,16,16,16,124,0,0,0,0,0,0,0},
{60,66,64,64,32,48,24,12,126,0,0,0,0,0,0,0},
{30,32,32,32,28,32,32,32,30,0,0,0,0,0,0,0},
{24,24,20,22,18,17,127,16,16,0,0,0,0,0,0,0},
{62,2,2,2,30,32,32,48,30,0,0,0,0,0,0,0},
{56,4,2,58,70,66,66,102,60,0,0,0,0,0,0,0},
{126,64,32,32,16,16,8,8,12,0,0,0,0,0,0,0},
{60,66,66,102,24,102,66,66,60,0,0,0,0,0,0,0},
{60,102,66,66,98,92,64,32,28,0,0,0,0,0,0,0},
{0,0,24,24,0,0,0,24,24,0,0,0,0,0,0,0},
{0,0,24,24,0,0,0,24,24,16,12,0,0,0,0,0},
{0,32,16,8,4,6,8,16,32,0,0,0,0,0,0,0},
{0,0,0,0,126,0,126,0,0,0,0,0,0,0,0,0},
{0,2,4,8,16,48,8,4,2,0,0,0,0,0,0,0},
{16,32,32,32,28,4,0,12,12,0,0,0,0,0,0,0},
{68,130,130,185,173,165,165,165,125,1,34,28,0,0,0,0},
{24,20,20,54,34,34,127,65,65,0,0,0,0,0,0,0},
{62,66,66,98,62,66,66,66,62,0,0,0,0,0,0,0},
{56,68,2,2,2,2,2,68,56,0,0,0,0,0,0,0},
{30,34,66,66,66,66,66,34,30,0,0,0,0,0,0,0},
{62,2,2,2,62,2,2,2,62,0,0,0,0,0,0,0},
{62,2,2,2,62,2,2,2,2,0,0,0,0,0,0,0},
{28,34,1,1,57,33,33,34,60,0,0,0,0,0,0,0},
{66,66,66,66,126,66,66,66,66,0,0,0,0,0,0,0},
{62,8,8,8,8,8,8,8,62,0,0,0,0,0,0,0},
{62,32,32,32,32,32,32,34,28,0,0,0,0,0,0,0},
{66,34,18,10,6,10,18,34,66,0,0,0,0,0,0,0},
{4,4,4,4,4,4,4,4,124,0,0,0,0,0,0,0},
{100,102,90,90,90,74,66,66,66,0,0,0,0,0,0,0},
{70,70,74,74,74,82,82,98,98,0,0,0,0,0,0,0},
{28,34,65,65,65,65,65,34,28,0,0,0,0,0,0,0},
{62,98,66,66,98,30,2,2,2,0,0,0,0,0,0,0},
{28,34,65,65,65,65,65,34,30,8,112,0,0,0,0,0},
{30,34,34,34,30,18,50,34,98,0,0,0,0,0,0,0},
{60,2,2,6,56,96,64,64,62,0,0,0,0,0,0,0},
{127,8,8,8,8,8,8,8,8,0,0,0,0,0,0,0},
{66,66,66,66,66,66,66,98,60,0,0,0,0,0,0,0},
{130,130,198,68,68,108,40,40,24,0,0,0,0,0,0,0},
{130,130,130,150,214,84,92,108,108,0,0,0,0,0,0,0},
{99,38,20,24,24,28,36,98,195,0,0,0,0,0,0,0},
{65,34,34,20,20,8,8,8,8,0,0,0,0,0,0,0},
{126,32,32,16,24,8,4,4,126,0,0,0,0,0,0,0},
{8,8,8,8,8,8,8,8,8,8,8,56,0,0,0,0},
{4,4,8,8,24,16,48,32,32,64,0,0,0,0,0,0},
{16,16,16,16,16,16,16,16,16,16,16,28,0,0,0,0},
{8,20,34,34,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,0,0,0,0,0,0,0,0,0,255,0,0,0,0},
{12,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0},
{0,0,24,36,32,60,34,50,60,0,0,0,0,0,0,0},
{2,2,58,102,66,66,66,34,30,0,0,0,0,0,0,0},
{0,0,60,4,2,2,2,6,60,0,0,0,0,0,0,0},
{64,64,120,68,66,66,66,102,92,0,0,0,0,0,0,0},
{0,0,60,102,66,126,2,6,124,0,0,0,0,0,0,0},
{8,8,8,62,8,8,8,8,8,0,0,0,0,0,0,0},
{0,0,124,34,34,34,30,2,62,66,66,60,0,0,0,0},
{2,2,26,38,34,34,34,34,34,0,0,0,0,0,0,0},
{12,0,14,8,8,8,8,8,126,0,0,0,0,0,0,0},
{48,0,62,32,32,32,32,32,32,32,48,30,0,0,0,0},
{2,2,34,18,10,6,10,18,34,0,0,0,0,0,0,0},
{8,8,8,8,8,8,8,8,126,0,0,0,0,0,0,0},
{0,0,127,91,73,73,73,73,73,0,0,0,0,0,0,0},
{0,0,26,38,34,34,34,34,34,0,0,0,0,0,0,0},
{0,0,60,102,66,66,66,102,60,0,0,0,0,0,0,0},
{0,0,58,102,66,66,66,34,30,2,2,2,0,0,0,0},
{0,0,120,68,66,66,66,102,92,64,64,64,0,0,0,0},
{0,0,26,38,34,2,2,2,2,0,0,0,0,0,0,0},
{0,0,60,2,2,28,32,32,30,0,0,0,0,0,0,0},
{4,4,63,4,4,4,4,4,56,0,0,0,0,0,0,0},
{0,0,34,34,34,34,34,50,44,0,0,0,0,0,0,0},
{0,0,68,68,76,40,40,40,16,0,0,0,0,0,0,0},
{0,0,65,65,73,85,85,85,34,0,0,0,0,0,0,0},
{0,0,102,36,24,24,36,102,195,0,0,0,0,0,0,0},
{0,0,68,68,108,40,40,40,16,16,8,14,0,0,0,0},
{0,0,62,16,16,8,4,4,62,0,0,0,0,0,0,0},
{8,8,8,8,8,6,8,8,8,8,8,48,0,0,0,0},
{8,8,8,8,8,8,8,8,8,8,8,8,0,0,0,0},
{16,16,16,16,16,96,16,16,16,16,16,12,0,0,0,0},
{0,0,0,0,35,36,24,0,0,0,0,0,0,0,0,0},
{254,130,154,162,186,130,138,130,254,0,0,0,0,0,0,0},
};
struct Vertex{float x,y,z,w,r,g,b,a;};
inline void Rect(std::vector<Vertex>& v,float x,float y,float width,float height,std::array<float,4> c){
 const auto add=[&](float px,float py){v.push_back({0.85f*(px/640.f-1.f),-0.85f*(py/360.f-1.f),0,1,c[0],c[1],c[2],c[3]});};
 add(x,y);add(x+width,y);add(x,y+height);add(x,y+height);add(x+width,y);add(x+width,y+height);
}
inline void Text(std::vector<Vertex>& v,float x,float y,const char* s,std::array<float,4> color){
 for(;*s;++s,x+=18)for(int row=0;row<16;++row)for(int bit=0;bit<9;++bit)
  if(font[uint8_t(*s)&127][row]&(1u<<bit))Rect(v,x+bit*2,y+row*2,2,2,color);
}
inline const std::vector<Vertex>& FpsGeometry(){
 static int previous=-2;static std::vector<Vertex> cached;
 const int value=ufc3::gpu::fps::counter.Tenths();
 if(value==previous)return cached;
 previous=value;cached.clear();cached.reserve(2500);
 char label[24];if(value<0)std::snprintf(label,sizeof(label),"FPS --");
 else std::snprintf(label,sizeof(label),"FPS %.1f",double(value)/10.0);
 Rect(cached,0,0,220,44,{.015f,.02f,.025f,1});
 Text(cached,6,5,label,{.3f,1,.75f,1});
 // The settings panel has an85% centered scale. The FPS HUD instead uses
 // true720p pixel coordinates,12px from the top and left, with16px text.
 for(auto& p:cached){
  const float x=(p.x/.85f+1.f)*640.f,y=(1.f-p.y/.85f)*360.f;
  p.x=(12.f+x*.5f)/640.f-1.f;p.y=1.f-(12.f+y*.5f)/360.f;
 }
 return cached;
}
inline std::vector<Vertex> CaptureGeometry(){
 std::vector<Vertex> v;
 if(!ufc3::gpu::capture::Notice())return v;
 const bool en=ufc3::language::English();const auto id=ufc3::gpu::capture::started_capture.load();
 char label[80];
 const char* state=ufc3::gpu::capture::manual_requested.load()?(en?"QUEUED":"NA FILA"):
   ufc3::gpu::capture::failed_capture.load()==id?(en?"FILE ERROR":"ERRO DE ARQUIVO"):
   ufc3::gpu::capture::saved_capture.load()==id?(en?"SAVED":"SALVA"):(en?"RECORDING":"GRAVANDO");
 std::snprintf(label,sizeof(label),"CAPTURA C%u: %s",id,state);
 Rect(v,0,48,1000,44,{.015f,.02f,.025f,1});Text(v,6,53,label,{1,.85f,.25f,1});
 for(auto& p:v){const float x=(p.x/.85f+1.f)*640.f,y=(1.f-p.y/.85f)*360.f;
  p.x=(12.f+x*.5f)/640.f-1.f;p.y=1.f-(12.f+y*.5f)/360.f;}
 return v;
}
inline std::vector<Vertex> Geometry(){
 std::vector<Vertex> v;v.reserve(60000);
 Rect(v,195,60,890,600,{.025f,.035f,.06f,1});
 Rect(v,195,60,890,5,{.1f,.8f,.6f,1});
 const bool en=ufc3::language::English();
 Text(v,235,85,en?"UFC3 - SETTINGS":"UFC3 - CONFIGURACOES",{1,1,1,1});
 Text(v,235,132,en?"PAUSE THE FIGHT BEFORE OPENING":"PAUSE A LUTA ANTES DE ABRIR",{1,.75f,.25f,1});
 const char* pt[]={"PERFIL GRAFICO","PLATEIA 3D","SUAVIZACAO DE CONTORNOS","FILTRO DE ESCALA","TEXTURAS 3D","MODO SOLICITADO","QUADROS EM FILA","IDIOMA DO JOGO","MOSTRAR FPS","VSYNC","FRAMESKIP DE SAIDA","RESTAURAR GRAFICOS","FSR DIAGNOSTICO","LIMITE DE FPS"};
 const char* english[]={"GRAPHICS PRESET","3D CROWD","ANTI-ALIASING","SCALING FILTER","3D TEXTURES","REQUESTED MODE","QUEUED FRAMES","GAME LANGUAGE","SHOW FPS","VSYNC","OUTPUT FRAMESKIP","RESET GRAPHICS","FSR DIAGNOSTIC","FPS LIMIT"};
 const char* presets[]={"CPU",en?"MEDIUM":"MEDIO",en?"HIGH":"ALTO",en?"CUSTOM":"PESSOAL"};
 const int first=FirstVisibleRow();
 for(int i=first;i<first+kVisibleRows && i<kMenuRows;++i){
  const int line=i-first;
  if(selection.load()==i)Rect(v,220,199+line*32,840,30,{.06f,.25f,.27f,1});
  Text(v,235,205+line*32,en?english[i]:pt[i],{1,1,1,1});
  const char* value=i==0?presets[profile.load()]:i==1?(crowd.load()?(en?"YES":"SIM"):(en?"NO":"NAO")):i==2?(edge_aa.load()?(en?"GAME":"JOGO"):fxaa.load()?"FXAA":(en?"OFF":"NAO")):i==3?(fsr.load()?(video::Startup540()?"FSR 1":"FSR 1 (720P NATIVO)"):bilinear.load()?"BILINEAR":"NEAREST"):i==4?(texture_quality.load()==0?(en?"HIGH":"ALTA"):texture_quality.load()==1?(en?"MEDIUM":"MEDIA"):texture_quality.load()==2?(en?"LOW":"BAIXA"):(en?"MINIMUM":"MINIMA")):i==5?(video::Requested540()?"540P":"720P"):i==6?(queued_frames.load()==1?"1":"2"):i==7?(ufc3::language::requested.load()==1?"ENGLISH":"PORTUGUES"):i==8?(show_fps.load()?(en?"ON":"SIM"):(en?"OFF":"NAO")):i==9?(vsync.load()?(en?"ON":"SIM"):(en?"OFF":"NAO")):i==10?(output_frameskip.load()?"1":"0"):i==12?(fsr_diagnostic.load()==1?"FONTE":fsr_diagnostic.load()==2?"PRE AA":fsr_diagnostic.load()==3?"EASU":"EASU+RCAS"):i==13?(auto_fps.load()?"AUTO":"60"):"";
  Text(v,890,205+line*32,value,{.3f,1,.75f,1});
 }
 Text(v,235,505,video::Startup540()?(en?"INTERNAL: 540P   OUTPUT: 720P":"INTERNA: 540P   SAIDA: 720P"):(en?"INTERNAL: 720P   OUTPUT: 720P":"INTERNA: 720P   SAIDA: 720P"),{.7f,.75f,.85f,1});
 Text(v,235,549,en?"D-PAD: CHANGE   B: SAVE AND CLOSE":"DIRECIONAL: MUDAR   B: SALVAR E FECHAR",{.8f,.85f,.9f,1});
 const int row=selection.load();
 const char* hint=settings_save_failed.load()?(en?"GRAPHICS SAVE FAILED":"FALHA AO SALVAR GRAFICOS"):ufc3::language::save_failed.load()?(en?"LANGUAGE SAVE FAILED":"FALHA AO SALVAR IDIOMA"):ufc3::language::RestartNeeded()?(en?"RESTART THE GAME TO APPLY LANGUAGE":"REINICIE O JOGO PARA APLICAR IDIOMA"):row==13?(en?"AUTO: FOLLOWS ORIGINAL GAME RATE":"AUTO: SEGUE A TAXA ORIGINAL DO JOGO"):row==12?(en?"TEST ONLY; ENABLE FSR IN SCALING FILTER":"TESTE; ATIVE FSR NO FILTRO DE ESCALA"):row==10?(en?"OUTPUT ONLY; SCENE AND SIMULATION RUN":"SO SAIDA; CENA E SIMULACAO CONTINUAM"):row==9?(en?"DISPLAY INTERVAL 0/1; NO 30FPS CAP":"INTERVALO 0/1; SEM LIMITE DE30FPS"):row==8?(en?"PRODUCER FPS; NOT DISPLAY OR SIM TICKS":"FPS PRODUZIDOS; NAO TICKS DO MOTOR"):row==2?(en?"AA AND FSR ARE INDEPENDENT":"AA E FSR SAO INDEPENDENTES"):row==7?(en?"TEXT AND MENUS; APPLIES NEXT LAUNCH":"TEXTOS E MENUS; APLICA AO REINICIAR"):row==0&&profile.load()==0?(en?"CPU: MEDIUM TEXTURES / FXAA / QUEUE2":"CPU: TEXTURAS MEDIAS / FXAA / FILA2"):row==3?(en?"FSR NEEDS A SOURCE SMALLER THAN720P":"FSR EXIGE FONTE MENOR QUE720P"):row==4?(en?"3D TEXTURE MIPS; UI PRESERVED":"TEXTURAS 3D COM MIPS; UI PRESERVADA"):row==5?(en?"EXPERIMENTAL540P; RESTART TO APPLY":"540P EXPERIMENTAL; APLICA AO REINICIAR"):row==6?(en?"2 FRAMES: MORE INPUT LATENCY":"2 QUADROS: MAIS ATRASO NO CONTROLE"):(en?"SETTINGS SAVED WHEN MENU CLOSES":"OPCOES SALVAS AO FECHAR O MENU");
 Text(v,235,600,hint,{.7f,.75f,.85f,1});
 return v;
}
}
