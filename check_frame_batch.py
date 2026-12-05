"""Check immutable-layout plans, exact descriptor reuse and command-state invalidation."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/frame-batch-105';work.mkdir(exist_ok=True)
cpp=r'''#include "frame_batch.inc"
#include <vector>
#include <random>
#include <cstdio>
#include <cstdlib>
struct Element{uint32_t instruccion;};
void check(bool x){if(!x)std::abort();}
int main(){using namespace ufc3::gpu;std::mt19937 rng(105);unsigned cases=0;
 for(unsigned trial=0;trial<4000;++trial){
  std::vector<uint32_t> original(96),patched(96);std::vector<Element> elements;
  for(unsigned i=0;i<32;++i){
   const uint32_t reg=i%16,format=std::array<uint32_t,6>{6,7,16,17,32,255}[rng()%6];
   const uint32_t swizzle=rng()&4095,slot=rng()%96;
   original[i*3]=(reg<<12)|1;original[i*3+1]=swizzle;original[i*3+2]=16;
   patched[i*3]=(reg<<12)|((slot/3)<<20)|((slot%3)<<25)|1;
   patched[i*3+1]=swizzle|(format<<16)|((rng()&3)<<12);patched[i*3+2]=(rng()%32)|((rng()%128)<<8);
   elements.push_back({i});
  }
  if(trial%7==0)patched.resize(93);
  batch::ManualPlan plan;plan.Build(original,patched,elements);check(plan.ready);
  for(unsigned i=0;i<34;++i){manual::Fetch a{},b{};bool x=manual::Resolve(original,patched,elements,i,a),y=plan.Get(i,b);check(x==y);if(x)check(std::memcmp(&a,&b,sizeof(a))==0);++cases;}
  // Rebuild after a relocated/modified instruction, even with the same shader.
  if(patched.size()==96){std::swap_ranges(patched.begin(),patched.begin()+3,patched.begin()+15);plan.Build(original,patched,elements);
   for(unsigned i=0;i<32;++i){manual::Fetch a{},b{};bool x=manual::Resolve(original,patched,elements,i,a),y=plan.Get(i,b);check(x==y);if(x)check(std::memcmp(&a,&b,sizeof(a))==0);++cases;}}
 }
 batch::Bindings<16> bindings;std::array<uint64_t,16> addr{},size{};uint32_t valid=0;
 for(unsigned i=0;i<100000;++i){
  if(i%73==0){bindings.Clear();valid=0;}
  unsigned slot=rng()%18;uint64_t a=rng()%8,n=rng()%5;
  bool expected=true;if(slot<16){expected=!(valid&(1u<<slot))||addr[slot]!=a||size[slot]!=n;valid|=1u<<slot;addr[slot]=a;size[slot]=n;}
  check(bindings.Changed(slot,a,n)==expected);++cases;
 }
 batch::DescriptorUpload upload;std::array<uint32_t,128> words{};
 for(unsigned work=0;work<1000;++work){
  check(!upload.Matches(work,words.data()));upload.Store(work,0x100000+work*512,words.data());check(upload.Matches(work,words.data()));
  for(unsigned i=0;i<128;++i){words[i]^=1;check(!upload.Matches(work,words.data()));words[i]^=1;++cases;}
 }
 batch::Family family;for(unsigned i=0;i<1000;++i)family.Add(i%11,i%7,i);
 uint64_t total=0;unsigned draws=0;for(unsigned i=0;i<family.used;++i){total+=family.rows[i].ns;draws+=family.rows[i].draws;}
 check(total==999*1000/2&&draws==1000);
 printf("%u cases PASS\n",cases);
}'''
(work/'test.cpp').write_text(cpp)
cmd=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(cmd)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
result=subprocess.check_output([str(work/'test.exe')],text=True);cases=int(result.split()[0]);assert cases>300000
r=dict(result='PASS',cases=cases,production_helper_executed=True,manual_fetch_outputs_exact=True,patched_instruction_relocation_tested=True,all_descriptor_word_mutations_rejected=True,new_work_invalidates_upload=True,buffer_address_size_and_state_resets_checked=True,sampled_family_totals_exact=True,helper_sha256=hashlib.sha256((root/'game/ports/switch/graphics/frame_batch.inc').read_bytes()).hexdigest(),hardware_fps_measured=False)
(root/'reports/frame-batch-host-0.105.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
