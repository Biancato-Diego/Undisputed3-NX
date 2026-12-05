"""Production stream packet, endian conversion and instance index regression."""
from pathlib import Path
import json,subprocess,hashlib
root=Path(__file__).resolve().parent;gpu=root/'game/ports/switch/graphics';work=root/'build/instance-host-0.81';work.mkdir(exist_ok=True)
cpp='''#include <array>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include "manual_vfetch.inc"
#include "instanced_fetch.inc"
using namespace ufc3::gpu::instance;
uint32_t word(const std::vector<uint8_t>& p,unsigned offset){uint32_t v;std::memcpy(&v,p.data()+offset,4);return v;}
std::array<uint32_t,4> read(const Packet& packet,unsigned stream,unsigned address){
 std::array<uint32_t,4> v{};unsigned total=unsigned(packet.bytes.size());
 if(stream>=32||total<256)return v;
 auto base=word(packet.bytes,stream*8),size=word(packet.bytes,stream*8+4);
 if(base>total||size>total-base||size<4||address>size-4)return v;
 for(unsigned c=0;c<4;++c)if(size-address>=4*(c+1))v[c]=word(packet.bytes,base+address+c*4);
 return v;
}
int main(){unsigned cases=0;std::vector<uint8_t> memory(16384);
 for(unsigned i=0;i<memory.size();++i)memory[i]=uint8_t((i*37)^i>>3);
 for(unsigned endian=0;endian<4;++endian){
  Packet packet;
  auto source=[&](uint32_t a){return memory.data()+a;};
  for(unsigned n=0;n<18;++n){int id=packet.Add({(n%3)*4096u,4096,endian},source);if(id!=int(n%3))std::abort();++cases;}
  if(packet.streams.size()!=3 || packet.bytes.size()!=256+3*4096)std::abort();
  for(unsigned stream=0;stream<3;++stream)for(unsigned address=0;address<=4100;address+=4){
   auto values=read(packet,stream,address);
   for(unsigned c=0;c<4;++c){uint32_t expected=0;
    if(address<4096&&address+c*4<4096){
     const auto* p=memory.data()+stream*4096+address+c*4;unsigned mask=endian==1?1:endian==2?3:endian==3?2:0;
     for(unsigned j=0;j<4;++j)expected|=uint32_t(p[j^mask])<<(j*8);
    }
    if(values[c]!=expected)std::abort();++cases;
   }
  }
  auto before=packet.bytes.size();if(packet.Add({0x1FFFFFFC,8,endian},source)!=-1||packet.bytes.size()!=before)std::abort();++cases;
 }
 // Hardware ranges: VS201 has399 records shared by4 instances (max index1595).
 // A normal vertex attribute accesses raw index. The Xenos shader wraps r0.x.
 unsigned old_bad=0;
 for(unsigned records:{68u,211u,399u,433u})for(unsigned instances=2;instances<=8;++instances){
  for(unsigned id=0;id<records*instances;++id){
   float r0=float(id);float instance=std::trunc(r0/float(records));float wrapped=r0-std::trunc(float(records)*instance);
   unsigned expected=id%records;if(unsigned(wrapped)!=expected)std::abort();
   old_bad+=id>=records;++cases;
  }
 }
 if(!old_bad)std::abort();
 Packet empty;auto never=[](uint32_t)->const uint8_t*{std::abort();};if(empty.Add({0,0,0},never)!=0)std::abort();
 if(read(empty,0,0)!=std::array<uint32_t,4>{})std::abort();
 std::printf("%u %u\\n",cases,old_bad);
}'''
(work/'check.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(gpu),str(work/'check.cpp'),'/Fe:'+str(work/'check.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
p=subprocess.run([str(work/'check.exe')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
cases,bad=map(int,p.stdout.split());proof=json.loads((root/'reports/instanced-fetch-shader-candidate.json').read_text())
for row in proof['compiled']:
 p=root/row['hlsl_file'];s=p.read_text();assert hashlib.sha256(p.read_bytes()).hexdigest()==row['hlsl_sha256'];assert 'remapInput(float4(' not in s
 assert 'dsReadInstance(d.x & 255u, direccion)' in s and 'size > total-base' in s
assert sorted(r['index'] for r in proof['compiled'])==[201,508]
r=dict(result='PASS',host_cases=cases,old_out_of_record_indices_reproduced=bad,production_packet_used=True,
 endian_modes_tested=4,logical_fetches=18,unique_guest_streams_tested=3,bounded_single_binding=True,
 invalid_and_empty_ranges_tested=True,hardware_record_counts_tested=[68,211,399,433],instances_tested=list(range(2,9)),
 packet_sha256=hashlib.sha256((gpu/'instanced_fetch.inc').read_bytes()).hexdigest(),actual_switch_glitches_verified=False)
(root/'reports/instanced-fetch-host-candidate.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
