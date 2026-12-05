"""Byte-for-byte comparison with the existing packet builder, not sampled caching."""
from pathlib import Path
import subprocess,json,hashlib
root=Path(__file__).resolve().parent;work=root/'build/packet-plan-099';work.mkdir(exist_ok=True)
cpp='''#include <array>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <chrono>
#include "manual_vfetch.inc"
#include "instanced_fetch.inc"
#include "instance_packet_plan.inc"
using namespace ufc3::gpu::instance;
void check(bool b){if(!b)std::abort();}
int main(){
 std::vector<uint8_t> memory(2u<<20);std::mt19937 rng(99);for(auto&v:memory)v=uint8_t(rng());
 unsigned cases=0;uint64_t compared=0;
 auto read=[&](uint32_t address){check(address<memory.size());return memory.data()+address;};
 for(unsigned trial=0;trial<6000;++trial){
  Packet reference;PlannedPacket candidate;
  unsigned n=rng()%36;
  for(unsigned i=0;i<n;++i){
   Stream stream{(rng()%20)*4096u,(rng()%33)*128u,rng()%4};
   if(trial%7==0)stream={0x20000000u,4,0};
   if(trial%11==0)stream={0,3,0};
   if(trial%13==0)stream={0,0,3};
   if(trial%17==0)stream={1024,16384,2};
   int a=reference.Add(stream,read),b=candidate.Plan(stream);check(a==b);++cases;
  }
  candidate.Build(read);check(reference.bytes==candidate.bytes);
  check(reference.streams.size()==candidate.count);
  compared+=candidate.bytes.size();
 }
 // No stale data: every Build reads the current guest bytes, even same address.
 PlannedPacket candidate;check(candidate.Plan({0,4096,2})==0);candidate.Build(read);auto previous=candidate.bytes;
 memory[16]^=255;candidate.Build(read);check(candidate.bytes!=previous);
 Packet reference;reference.Add({0,4096,2},read);check(reference.bytes==candidate.bytes);
 for(unsigned endian=0;endian<4;++endian){
  Packet a;PlannedPacket b;
  for(unsigned i=0;i<18;++i){Stream s{(i%3)*65536u,65536,endian};check(a.Add(s,read)==b.Plan(s));}
  b.Build(read);check(a.bytes==b.bytes);++cases;
 }
 // Hard cap and a failed plan must not change the existing packet.
 PlannedPacket capped;check(capped.Plan({0,2u<<20,2})==0);check(capped.Plan({4,2u<<20,2})==-1);capped.Build(read);
 Packet capped_ref;capped_ref.Add({0,2u<<20,2},read);check(capped_ref.bytes==capped.bytes);
 uint64_t checksum=0;
 auto start=std::chrono::steady_clock::now();
 for(unsigned it=0;it<256;++it){Packet p;for(unsigned i=0;i<18;++i)p.Add({i*8192,8192,2},read);checksum+=p.bytes[256];}
 auto middle=std::chrono::steady_clock::now();
 for(unsigned it=0;it<256;++it){PlannedPacket p;for(unsigned i=0;i<18;++i)p.Plan({i*8192,8192,2});p.Build(read);checksum+=p.bytes[256];}
 auto end=std::chrono::steady_clock::now();
 printf("%u %llu %.3f %.3f %llu\\n",cases,(unsigned long long)compared,std::chrono::duration<double,std::milli>(middle-start).count(),std::chrono::duration<double,std::milli>(end-middle).count(),(unsigned long long)checksum);
}
'''
(work/'test.cpp').write_text(cpp)
args=['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/EHsc','/O2','/I'+str(root/'game/ports/switch/graphics'),str(work/'test.cpp'),'/Fe:'+str(work/'test.exe')]
(work/'build.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(args)+'\n')
p=subprocess.run(['cmd.exe','/d','/c',str(work/'build.cmd')],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
fields=subprocess.check_output([str(work/'test.exe')],cwd=work,text=True).split()
r=dict(result='PASS',version='0.99.0',cases=int(fields[0]),compared_bytes=int(fields[1]),byte_identical_to_previous_packet=True,endian_modes_tested=[0,1,2,3],same_address_changed_data_reloaded=True,no_hash_or_sample_cache=True,stream_order_bounds_and_duplicates_preserved=True,host_benchmark_ms={'previous':float(fields[2]),'planned':float(fields[3])},benchmark_is_not_switch_fps=True,source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/instance_packet_plan.inc').read_bytes()).hexdigest(),switch_performance_verified=False)
(root/'reports/instance-packet-plan-host-0.99.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
