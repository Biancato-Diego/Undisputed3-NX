"""Build AMD FSR1 EASU and RCAS as native deko3d fragment programs."""
from pathlib import Path
import subprocess,hashlib,json
from fsr_exact_fast import constant_footprint_fast_path
ROOT=Path(__file__).resolve().parent
vendor=ROOT/'external/fidelityfx-fsr';out=ROOT/'build/fsr-093';out.mkdir(exist_ok=True)
common='#version 450\n#define A_GPU 1\n#define A_GLSL 1\n'+(vendor/'ffx_a.h').read_text()
layout='''
layout(binding=0) uniform sampler2D inputImage;
layout(std140,binding=0) uniform Params {vec4 viewportSize;vec4 allocation;} params;
layout(location=0) out vec4 color;
'''
easu_padded='''
#define FSR_EASU_F 1
// The guest image may be padded beyond its visible viewport.
vec4 GatherEdge(vec2 p,int channel){
 ivec2 q=ivec2(floor(p*params.allocation.xy-0.5));
 ivec2 hi=ivec2(params.viewportSize.xy)-1;
 return vec4(texelFetch(inputImage,clamp(q+ivec2(0,1),ivec2(0),hi),0)[channel],
 texelFetch(inputImage,clamp(q+ivec2(1,1),ivec2(0),hi),0)[channel],
 texelFetch(inputImage,clamp(q+ivec2(1,0),ivec2(0),hi),0)[channel],
 texelFetch(inputImage,clamp(q,ivec2(0),hi),0)[channel]);
}
bool Edge(vec2 p){vec2 q=floor(p*params.allocation.xy-0.5);return any(lessThan(q,vec2(0)))||any(greaterThanEqual(q+1,params.viewportSize.xy));}
vec4 FsrEasuRF(vec2 p){return Edge(p)?GatherEdge(p,0):textureGather(inputImage,p,0);}
vec4 FsrEasuGF(vec2 p){return Edge(p)?GatherEdge(p,1):textureGather(inputImage,p,1);}
vec4 FsrEasuBF(vec2 p){return Edge(p)?GatherEdge(p,2):textureGather(inputImage,p,2);}
'''
# Dedicated shader for the exact-size prepass image used by the renderer.
easu=easu_padded
for channel,name in enumerate('RGB'):
 old=f'vec4 FsrEasu{name}F(vec2 p){{return Edge(p)?GatherEdge(p,{channel}):textureGather(inputImage,p,{channel});}}'
 easu=easu.replace(old,f'vec4 FsrEasu{name}F(vec2 p){{return textureGather(inputImage,p,{channel});}}')
rcas='''
#define FSR_RCAS_F 1
vec4 FsrRcasLoadF(ivec2 p){return texelFetch(inputImage,clamp(p,ivec2(0),ivec2(params.viewportSize.xy)-1),0);}
void FsrRcasInputF(inout float r,inout float g,inout float b){}
'''
main={
'easu':'''void main(){uvec4 a,b,c,d;
// Uniform decision: the common540p->720p case folds dimension arithmetic
// into shader constants, while all other sizes keep the general AMD path.
if(all(equal(params.viewportSize,vec4(960.0,540.0,1280.0,720.0)))&&all(equal(params.allocation.xy,vec2(960.0,540.0))))
 FsrEasuCon(a,b,c,d,960.0,540.0,960.0,540.0,1280.0,720.0);
else FsrEasuCon(a,b,c,d,params.viewportSize.x,params.viewportSize.y,params.allocation.x,params.allocation.y,params.viewportSize.z,params.viewportSize.w);
vec3 rgb;FsrEasuF(rgb,uvec2(gl_FragCoord.xy),a,b,c,d);color=vec4(rgb,1);}\n''',
'rcas':'''void main(){uvec4 con;FsrRcasCon(con,params.allocation.z);vec3 rgb;FsrRcasF(rgb.r,rgb.g,rgb.b,uvec2(gl_FragCoord.xy),con);color=vec4(clamp(rgb,0,1),1);}\n'''}
rows=[];header='#pragma once\n#include <cstdint>\nnamespace ufc3::gpu::fsr {\n'
for name,callbacks in [('easu',easu),('easu_padded',easu_padded),('rcas',rcas)]:
 upstream=(vendor/'ffx_fsr1.h').read_text()
 if name in ('easu','easu_padded'):
  upstream=constant_footprint_fast_path(upstream)
 text=common+layout+callbacks+upstream+main['easu' if name=='easu_padded' else name]
 source=out/(name+'.frag');source.write_text(text)
 blob=out/(name+'.dksh')
 p=subprocess.run(['C:/devkitPro/tools/bin/uam.exe','-s','frag','-o',str(blob),str(source)],capture_output=True,text=True)
 (out/(name+'.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,p.stdout+p.stderr
 data=blob.read_bytes();assert data[:4]==b'DKSH'
 header+='alignas(256) inline constexpr uint8_t '+name+'[]={'+','.join(map(str,data))+'};\n'
 rows.append(dict(stage=name,source=source.relative_to(ROOT).as_posix(),binary=blob.relative_to(ROOT).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
(ROOT/'game/ports/switch/graphics/fsr_shaders.inc').write_text(header+'}\n')
# Embed the same official FP32 RCAS functions for the final output pass.
import re
runtime_callbacks="""#define FSR_RCAS_F 1
vec4 FsrRcasLoadF(ivec2 p){return texelFetch(origen,clamp(p,ivec2(0),ivec2(rampa.desplazamiento.zw)-1),0);}
void FsrRcasInputF(inout float r,inout float g,inout float b){}
"""
raw='#define A_GPU 1\n#define A_GLSL 1\n'+(vendor/'ffx_a.h').read_text()+runtime_callbacks+(vendor/'ffx_fsr1.h').read_text()
expanded=subprocess.run(['C:/devkitPro/devkitA64/bin/aarch64-none-elf-cpp.exe','-P','-x','c','-'],input=raw,capture_output=True,text=True)
assert expanded.returncode==0,expanded.stderr
native='inline constexpr const char* kFsrRcasSource=R"FSR('+expanded.stdout+')FSR";\n'
(ROOT/'game/ports/switch/graphics/fsr_rcas_source.inc').write_text(native)
report=dict(result='PASS',upstream=json.loads((vendor/'SOURCE.json').read_text()),programs=rows,precision='FP32',switch_execution_verified=False)
(ROOT/'reports/fsr-shaders-0.93.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
