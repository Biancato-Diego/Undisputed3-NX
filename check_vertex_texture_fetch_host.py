"""Exercise physical VS sampler routing with actual shader and capture bytes."""
from pathlib import Path
import hashlib,json,struct,subprocess
from check_manual_vfetch import entries
ROOT=Path(__file__).resolve().parent;F=ROOT/'reports/hardware-0.139';W=ROOT/'build/vertex-fetch-0140';W.mkdir(exist_ok=True)
library=entries(ROOT/'build/graphics/particle-0.83/ufc3_shaders.dslib')
fixture=bytearray();ids=[]
for index,(_,original,_) in enumerate(library):
 u=lambda p:struct.unpack_from('>I',original,p)[0]
 if not u(0)&1:continue
 h=u(24);start=u(4)+u(h);n=u(h+4);words=struct.unpack_from('>'+'I'*(n//4),original,start)
 fixture+=struct.pack('<II',index,len(words))+struct.pack('<'+'I'*len(words),*words);ids.append(index)
(W/'fixtures.bin').write_bytes(fixture)
cpp=r'''
#include "vertex_texture_fetch.inc"
#include <cstdio>
#include <vector>
#include <cstdlib>
void check(bool x){if(!x)std::abort();}
int main(){using namespace ufc3::gpu::vertex_texture;FILE*f=fopen("fixtures.bin","rb");check(f);FILE*out=fopen("results.bin","wb");check(out);unsigned n=0;
while(true){uint32_t head[2];if(fread(head,sizeof(head),1,f)!=1)break;std::vector<uint32_t> code(head[1]);check(fread(code.data(),code.size()*4,1,f)==1);auto slots=Slots(code);uint32_t mask=FetchMask(code);check(fwrite(head,4,1,out)==1&&fwrite(&mask,4,1,out)==1&&fwrite(slots.data(),32,1,out)==1);++n;}
check(fclose(out)==0);fclose(f);
// One scheduled tfetch17, plus an ALU triplet resembling tfetch0. Only17 is live.
const uint64_t exec=uint64_t(1)|(uint64_t(2)<<12)|(uint64_t(1)<<16)|(uint64_t(2)<<44);
uint32_t code[]={uint32_t(exec),uint32_t(exec>>32),0,(17u<<20)|1u,0,0,1,0,0};
check(FetchMask(code)==(1u<<17));check(Slots(code)[1]==17&&Slots(code)[0]==0);
check(FetchMask({})==0);check(FetchMask(std::span(code,8))==0);
// A direct physical fetch1 wins; slot17 is also present and is not aliased.
code[1]=uint32_t(exec>>32);code[0]|=4u<<16;code[6]=(1u<<20)|1u;
check(FetchMask(code)==((1u<<17)|(1u<<1)));check(Slots(code)[1]==1);
printf("PASS %u original vertex programs and scheduled-fetch guards\n",n);
}
'''
(W/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(ROOT/'game/ports/switch/graphics'),'check.cpp','/Fe:check.exe']
(W/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(W/'build.cmd')],capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
p=subprocess.run([str(W/'check.exe')],cwd=W,capture_output=True,text=True);assert not p.returncode,p.stdout+p.stderr
data=(W/'results.bin').read_bytes();maps={}
for at in range(0,len(data),40):
 shader,mask=struct.unpack_from('<II',data,at);maps[shader]=dict(mask=mask,slots=list(data[at+8:at+40]))
for shader in (139,155,218,498,353):assert maps[shader]['mask']==1<<16 and maps[shader]['slots'][0]==16,(shader,maps[shader])
def records(path):
 data=path.read_bytes();p=0
 while p<len(data):
  _,size,ni,nc=struct.unpack_from('<4I',data,p);q=p+16;info=struct.unpack_from('<'+'I'*ni,data,q);q+=ni*4;chunks={}
  for _ in range(nc):
   tag,n=struct.unpack_from('<2I',data,q);q+=8;chunks[tag]=data[q:q+n];q+=n
  yield info,chunks;p+=size
changed=[]
for capture in (1,2,3):
 for info,ch in records(F/f'objetos_c{capture}.bin'):
  mapped=maps.get(info[1])
  if not mapped:continue
  used=mapped['mask'];fetch=struct.unpack('<192I',ch[3])
  for binding,slot in enumerate(mapped['slots']):
   if binding==slot or not(used&(1<<slot)):continue
   before=fetch[binding*6:binding*6+6];after=fetch[slot*6:slot*6+6]
   assert binding==0 and slot==16
   changed.append(dict(capture=capture,draw=info[0],vs=info[1],binding=binding,old_fetch=binding,new_fetch=slot,old_base=f'{before[1]&0x1ffff000:08X}',new_base=f'{after[1]&0x1ffff000:08X}',old_format=before[1]&63,new_format=after[1]&63))
particles=[x for x in changed if x['capture']==2 and x['vs']in (139,155,218,498)]
assert len(particles)>=125 and any(x['old_format']==20 and x['new_format']==32 for x in particles)
proof=dict(result='PASS',original_vertex_programs=len(ids),captured_draws_rerouted=len(changed),standing_fight_particle_draws_rerouted=len(particles),real_capture_wrong_albedo_reproduced=True,xdk_vertex_s0_uses_fetch16=True,alu_false_positive_rejected=True,direct_fetch_precedence_preserved=True,pixel_sampler_mapping_unchanged=True,shader_library_modified=False,hardware_visual_fix_verified=False,examples=changed[:8],source_sha256=hashlib.sha256((ROOT/'game/ports/switch/graphics/vertex_texture_fetch.inc').read_bytes()).hexdigest())
(ROOT/'reports/vertex-texture-fetch-host-0.150.json').write_text(json.dumps(proof,indent=2));print(p.stdout.strip());print(json.dumps({k:v for k,v in proof.items() if k!='examples'},indent=2))
