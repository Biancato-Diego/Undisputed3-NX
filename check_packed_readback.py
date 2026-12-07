"""Exercise exact new guest writeback body including tile mapping and byte order."""
from pathlib import Path
import hashlib,json,re,subprocess
root=Path(__file__).resolve().parent;work=root/'build/resolve-0.75';work.mkdir(exist_ok=True)
source=(root/'game/ports/switch/graphics/destinos.cpp').read_text(encoding='utf-8')
start=source.index('    const uint32_t guest_format = (p.info >> 7) & 63;')
body=source[start:source.index('    if (p.bytes_texel == 8) {',start)]
sdk=root/'external/rex-deps/rexglue-sdk-nx-678f3ff20ef4229b2653410da7e8328973b2f081/include/rex/x360/xenos.h'
t=sdk.read_text();tile=t[t.index('inline int32_t DesplazamientoMosaico2D('):t.index('// Fast untiling.')]
cpp=work/'check.cpp';exe=work/'check.exe'
cpp.write_text('''#include "packed_color.inc"
#include <cstdint>
#include <vector>
#include <array>
#include <cstdio>
#include <cstdlib>
''' + tile + '''
constexpr uint32_t kMemoriaFisica=0x40000;
struct Copy {uint32_t info,base,x0,y0,pitch,alto_destino,ancho,alto;};
void production(Copy p,const uint8_t* datos,uint8_t* fisica,uint32_t orden){
  uint32_t lecturas_escritas_=0;const bool intercambio=(p.info>>24)&1;
  for(unsigned invocation=0;invocation<1;++invocation){
''' + body + '''
  }
}
int main(){
  unsigned cases=0;
  for(unsigned format : {2,3,4,15,25}) for(unsigned endian=0;endian<4;++endian) for(unsigned swap=0;swap<2;++swap)
    for(unsigned x0 : {0,1,7,31,32,63}) for(unsigned y0 : {0,1,8,15,31,32}) {
      const bool packed=ufc3::gpu::packed::Format(format);const unsigned bytes=format==2?1:packed?2:4,log2=format==2?0:packed?1:2;const unsigned input_bytes=packed?4:bytes;
      Copy p{format<<7|endian|(swap<<24),0x1000,x0,y0,96,64,35,33};
      std::vector<uint8_t> input(p.ancho*p.alto*input_bytes),actual(kMemoriaFisica,0xA5),expected=actual;
      for(size_t i=0;i<input.size();++i)input[i]=uint8_t(i*73+17);
      production(p,input.data(),actual.data(),endian);
      // Invert the SDK tiled address for each written texel, then independently
      // select the byte's position within a dword for the four endian modes.
      for(unsigned y=0;y<p.alto;++y)for(unsigned x=0;x<p.ancho;++x){
        if(x+x0>=p.pitch || y+y0>=p.alto_destino)continue;
        const unsigned address=p.base+DesplazamientoMosaico2D(x+x0,y+y0,p.pitch,log2);
        for(unsigned b=0;b<bytes;++b){
          const unsigned a=address+b,word=a&~3u,component=a&3;
          unsigned swapped=component;
          if(endian==1)swapped=(component/2)*2+1-component%2;
          if(endian==2)swapped=3-component;
          if(endian==3)swapped=(component+2)%4;
          uint16_t packed_value=0;
          if(packed){unsigned shift=0;for(unsigned c=0;c<4;++c){
            const unsigned width=format==15?4:format==3?(c==3?1:5):c==3?0:c==1?6:5;
            if(!width)continue;
            const unsigned source_c=swap && c==0?2:swap && c==2?0:c;
            const unsigned component=input[(y*p.ancho+x)*4+source_c];
            packed_value|=uint16_t(unsigned(double(component)*((1u<<width)-1)/255+0.5)<<shift);shift+=width;
          }}
          expected[word+swapped]=packed?uint8_t(packed_value>>(b*8)):input[(y*p.ancho+x)*bytes+b];
        }
      }
      if(actual!=expected)std::abort();++cases;
    }
  std::printf("%u\\n",cases);
}
''',encoding='utf-8')
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc','/I'+str(root/'game/ports/switch/graphics'),str(cpp),'/Fe:'+str(exe)]
batch=work/'build.cmd';batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
cases=int(subprocess.check_output([str(exe)],text=True));assert cases==1440
result=dict(result='PASS',version='0.75.0',cases=cases,formats=[2,3,4,15,25],
 production_writeback_sha256=hashlib.sha256(body.encode()).hexdigest(),harness_sha256=hashlib.sha256(cpp.read_bytes()).hexdigest(),
 scope='Extracted production writeback, all endian modes, unaligned x/y and edge clipping with full-buffer canaries; GPU conversion not tested')
(root/'reports/resolve-readback-host-verification-0.75.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
