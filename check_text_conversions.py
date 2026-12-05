"""Execute the exact selected SDK conversion bodies against the device fixtures.

Host mapped-pointer adapters model BE storage; Horizon and the PPC import ABI
are covered separately by the linked on-device preflight, not by this harness.
"""
from pathlib import Path
import hashlib,json,re,subprocess
root=Path(__file__).resolve().parent
rtl=(root/'sdk-overlay-src/xboxkrnl_rtl_switch.cpp').read_text(encoding='utf-8')
fixture=(root/'runtime/text_conversion_checks.inc').read_text(encoding='utf-8')
body=rtl[rtl.index('u32 RtlMultiByteToUnicodeN_entry('):rtl.index('// https://undocumented.ntinternals.net/UserMode/Undocumented%20Functions/Executable%20Images/RtlImageNtHeader.html')]
cases=fixture[fixture.index('    struct Case {'):fixture.index('    bool okay=true;')]
prefix=r'''
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <vector>
using u32=uint32_t;
constexpr u32 X_STATUS_SUCCESS=0,X_STATUS_INVALID_PARAMETER=0xC000000Du;
std::array<uint8_t,1024> memory;
template<class T> struct BigEndian {
 uint8_t bytes[sizeof(T)];
 BigEndian& operator=(T value) {for(size_t i=0;i<sizeof(T);++i)bytes[i]=uint8_t(value>>((sizeof(T)-1-i)*8));return *this;}
 operator T() const {T value=0;for(uint8_t byte:bytes)value=T((value<<8)|byte);return value;}
};
template<class T> struct GuestPointer {
 u32 address;
 u32 guest_address() const {return address;}
 T& operator[](size_t index) const {return *reinterpret_cast<T*>(memory.data()+address+index*sizeof(T));}
 T& operator*() const {return (*this)[0];}
};
template<class T> using ppc_ptr_t=GuestPointer<T>;
using mapped_u16=GuestPointer<BigEndian<uint16_t>>;
using mapped_u32=GuestPointer<BigEndian<uint32_t>>;
'''
main=r'''
 size_t passed=0;
 for(const auto& item:cases) {
  memory.fill(0xA5);
  if(item.to_unicode)std::copy(item.narrow.begin(),item.narrow.end(),memory.begin()+128);
  else for(size_t i=0;i<item.wide.size();++i){memory[128+i*2]=uint8_t(item.wide[i]>>8);memory[129+i*2]=uint8_t(item.wide[i]);}
  auto expected=memory;
  if(item.status==X_STATUS_SUCCESS) {
   for(size_t i=0;i<item.expected_wide.size();++i){expected[512+i*2]=uint8_t(item.expected_wide[i]>>8);expected[513+i*2]=uint8_t(item.expected_wide[i]);}
   std::copy(item.expected_narrow.begin(),item.expected_narrow.end(),expected.begin()+512);
   if(item.count)for(size_t i=0;i<4;++i)expected[16+i]=uint8_t(item.written>>((3-i)*8));
  }
  const u32 dst=item.null_destination?0:512,src=item.null_source?0:128,count=item.count?16:0;
  const u32 status=item.to_unicode?
   RtlMultiByteToUnicodeN_entry({dst},item.capacity,{count},{src},item.source_bytes):
   RtlUnicodeToMultiByteN_entry({dst},item.capacity,{count},{src},item.source_bytes);
  if(status!=item.status||expected!=memory){std::cerr<<"FAIL case "<<passed<<" status "<<std::hex<<status<<" expected "<<item.status<<"\n";return 1;}
  ++passed;
 }
 std::cout<<"PASS: "<<passed<<" exact device fixtures; selected production SDK bodies; BE storage, ASCII, raw byte profile, truncation, odd lengths, null buffers, optional counts and all1024 memory bytes\n";
}
'''
cpp=root/'build/text_conversion_host.cpp'
cpp.write_text(prefix+body+'\nint main(){\n'+cases+main,encoding='utf-8')
cmd=root/'build/build-text-conversion-host.cmd'
cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:\\BuildTools\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n"C:\\BuildTools\\VC\\Tools\\Llvm\\x64\\bin\\clang-cl.exe" /nologo /std:c++20 /EHsc /O2 text_conversion_host.cpp /Fe:text_conversion_host.exe\n',encoding='utf-8')
result=subprocess.run(['cmd','/c',str(cmd)],capture_output=True,text=True)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
run=subprocess.run([str(root/'build/text_conversion_host.exe')],capture_output=True,text=True)
if run.returncode:raise SystemExit(run.stdout+run.stderr)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'result':'PASS','cases':17,'production_bodies_extracted_without_changes':True,
 'production_bodies_sha256':hashlib.sha256(body.encode()).hexdigest(),
 'device_fixture_source_sha256':sha(root/'runtime/text_conversion_checks.inc'),
 'harness_sha256':sha(cpp),'executable_sha256':sha(root/'build/text_conversion_host.exe'),
 'output':run.stdout.strip(),
 'scope':'Exact SDK bodies on host BE mapped-pointer adapters; not a Horizon or PPC ABI execution. Native import ABI and worker state are separate device preflight.'}
(root/'reports/text-conversion-host-verification-0.57.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
