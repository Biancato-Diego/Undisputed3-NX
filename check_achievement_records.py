"""Check the unchanged SDK serializer against the title's actual XDBF.

Windows host execution uses small BE/XEnumerator/string-copy adapters.
The native provider and full XUID ABI are tested separately on-device.
"""
from pathlib import Path
import hashlib,json,struct,subprocess
root=Path(__file__).resolve().parent
out=root/'build/achievement-records';out.mkdir(exist_ok=True)
image=root/'game/local-image/ufc3-image.bin';data=image.read_bytes();at=data.index(b'XDBF')
header=struct.unpack_from('>6I',data,at);base=at+24+header[2]*18+header[4]*8
blocks={}
for i in range(header[3]):
 section,identity,offset,size=struct.unpack_from('>HQII',data,at+24+i*18)
 assert base+offset+size<=len(data)
 blocks[section,identity]=data[base+offset:base+offset+size]
ach=blocks[1,0x58414348];n=struct.unpack_from('>H',ach,12)[0]
rows=[struct.unpack_from('>4HI2H5I',ach,14+i*36) for i in range(n)]
assert n==39 and sum(x[5] for x in rows)==1000
languages={}
for (section,language),blob in blocks.items():
 if section!=3:continue
 strings={};p=14
 for i in range(struct.unpack_from('>H',blob,12)[0]):
  identity,length=struct.unpack_from('>HH',blob,p);p+=4
  strings[identity]=blob[p:p+length].decode('utf-8');p+=length
 languages[language]=strings
fixture=out/'metadata.bin'
with fixture.open('wb') as f:
 def w(v):f.write(struct.pack('<I',v))
 w(len(languages))
 for language,strings in languages.items():
  w(language);w(n)
  for row in rows:
   for v in (row[0],row[4],row[5],row[7]&~0x30000,0,0):w(v)
   for identity in row[1:4]:
    b=strings.get(identity,'').encode('utf-16-le');w(len(b)//2);f.write(b)
source=(root/'sdk-overlay-src/xam_achievements_switch.cpp').read_text(encoding='utf-8')
start=source.index('// TODO(gibbed): probably a FILETIME');end=source.index('\n}\n#include "achievement_provider.inc"')
serializer=source[start:end]
prefix=r'''
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>
#define static_assert_size(T,n) static_assert(sizeof(T)==n)
#define assert_always() throw std::runtime_error("SDK string budget exceeded")
constexpr uint32_t X_ERROR_SUCCESS=0,X_ERROR_NO_MORE_FILES=18;
namespace rex {
template<class T>struct be {
 uint8_t bytes[sizeof(T)];
 be& operator=(T v){for(size_t i=0;i<sizeof(T);++i)bytes[i]=uint8_t(v>>((sizeof(T)-1-i)*8));return *this;}
 operator T()const{T v=0;for(auto b:bytes)v=T((v<<8)|b);return v;}
};
namespace string {
void copy_and_swap_truncating(char16_t* dst,std::u16string_view text,size_t count){
 auto* p=reinterpret_cast<uint8_t*>(dst);
 for(size_t i=0;i<count;++i){uint16_t c=i<text.size()?text[i]:0;p[2*i]=uint8_t(c>>8);p[2*i+1]=uint8_t(c);}
}
}}
struct KernelState{};
class XEnumerator {
 size_t count_,size_;
public:
 XEnumerator(KernelState*,size_t c,size_t s):count_(c),size_(s){}
 virtual ~XEnumerator()=default;
 size_t items_per_enumerate()const{return count_;} size_t item_size()const{return size_;}
 virtual uint32_t WriteItems(uint32_t,uint8_t*,uint32_t*)=0;
};
'''
main=r'''
uint32_t read(std::ifstream& f){uint32_t v;f.read(reinterpret_cast<char*>(&v),4);if(!f)throw std::runtime_error("fixture EOF");return v;}
std::u16string text(std::ifstream& f){std::u16string s(read(f),u'\0');f.read(reinterpret_cast<char*>(s.data()),s.size()*2);return s;}
void write(std::ofstream& f,uint32_t v){f.write(reinterpret_cast<char*>(&v),4);}
int main(int argc,char** argv){
 if(argc!=3)return 2;std::ifstream in(argv[1],std::ios::binary);std::ofstream out(argv[2],std::ios::binary);
 uint32_t langs=read(in);
 for(uint32_t l=0;l<langs;++l){
  uint32_t lang=read(in),total=read(in);std::vector<XStaticAchievementEnumerator::AchievementDetails> records;
  for(uint32_t i=0;i<total;++i){
   XStaticAchievementEnumerator::AchievementDetails r{};
   r.id=read(in);r.image_id=read(in);r.gamerscore=read(in);r.flags=read(in);
   r.unlock_time.unk_0=read(in);r.unlock_time.unk_4=read(in);
   r.label=text(in);r.description=text(in);r.unachieved=text(in);records.push_back(std::move(r));
  }
  for(uint32_t flags:{0u,1u,2u,3u,4u,5u,6u,7u,0xFFFFFFFFu})
   for(uint32_t offset:{0u,1u,2u,38u,39u})for(uint32_t count:{1u,2u,64u}){
    XStaticAchievementEnumerator e(nullptr,count,flags);
    for(size_t i=offset;i<records.size();++i)e.AppendItem(records[i]);
    uint32_t size=uint32_t(e.item_size()*count),pages=(total-offset+count-1)/count+1;
    for(uint32_t x:{lang,flags,offset,count,size,pages})write(out,x);
    for(uint32_t page=0;page<pages;++page){
     std::vector<uint8_t> buffer(size+32,0xA5);uint32_t written=0;
     uint32_t result=e.WriteItems(0x1000000,buffer.data()+16,&written);
     write(out,result);write(out,written);out.write(reinterpret_cast<char*>(buffer.data()),buffer.size());
    }
   }
 }
 return out?0:3;
}
'''
cpp=out/'records.cpp';cpp.write_text(prefix+serializer+main,encoding='utf-8')
cmd=out/'build.cmd';cmd.write_text('@echo off\ncd /d "%~dp0"\ncall "C:\\BuildTools\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n"C:\\BuildTools\\VC\\Tools\\Llvm\\x64\\bin\\clang-cl.exe" /nologo /std:c++20 /EHsc /O2 records.cpp /Fe:records.exe\n',encoding='utf-8')
result=subprocess.run(['cmd','/c',str(cmd)],capture_output=True,text=True)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
dump=out/'records.bin';subprocess.run([str(out/'records.exe'),str(fixture),str(dump)],check=True)
packet=dump.read_bytes();p=0;jobs=pages_verified=0
while p<len(packet):
 language,flags,offset,count,size,pages=struct.unpack_from('<6I',packet,p);p+=24
 assert size==count*(500 if flags&7 else 36)
 available=rows[offset:];used=0;strings=languages[language]
 for page in range(pages):
  result,written=struct.unpack_from('<2I',packet,p);p+=8
  actual=packet[p:p+size+32];p+=size+32
  current=available[used:used+count];assert written==len(current)
  assert result==(0 if current else 18)
  expected=bytearray(b'\xA5'*(size+32));string_offset=count*36
  for i,row in enumerate(current):
   pointers=[]
   for bit,identity in enumerate(row[1:4]):
    if flags&(1<<bit):
     pointers.append(0x1000000+string_offset)
     b=strings.get(identity,'').encode('utf-16-be')+b'\0\0'
     assert string_offset+len(b)<=size
     expected[16+string_offset:16+string_offset+len(b)]=b;string_offset+=len(b)
    else:pointers.append(0)
   struct.pack_into('>9I',expected,16+i*36,row[0],*pointers,row[4],row[5],0,0,row[7]&~0x30000)
  assert actual==expected,(language,hex(flags),offset,count,page)
  used+=written;pages_verified+=1
 assert used==len(available);jobs+=1
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report={'version':'0.62.0','result':'PASS','host_jobs':jobs,'pages_and_exhaustion_cases':pages_verified,
 'original_achievement_count':n,'original_gamerscore':1000,'original_languages':sorted(languages),
 'observed_flags_FFFFFFFF_and_count64_tested':True,'all_string_masks_offsets_and_partial_pages_tested':True,
 'entire_buffer_and_front_back_canaries_compared':True,'sdk_serializer_extracted_without_changes':True,
 'max_original_strings_bytes':max(sum(len(strings.get(row[j],'').encode('utf-16-be'))+2 for j in (1,2,3)) for strings in languages.values() for row in rows),
 'serializer_sha256':hashlib.sha256(serializer.encode()).hexdigest(),'production_unit_sha256':sha(root/'sdk-overlay-src/xam_achievements_switch.cpp'),
 'original_image_sha256':sha(image),'fixture_sha256':sha(fixture),'harness_sha256':sha(Path(__file__)),
 'host_executable_sha256':sha(out/'records.exe'),'native_provider_sha256':sha(root/'game/ports/switch/achievement_provider.inc'),
 'scope':'Exact SDK serializer on Windows host with minimal BE/enumerator/string adapters, original XDBF metadata and independent Python byte oracle. Native handle creation, SDK ABI, profile filters and async enumeration require separate Switch preflight.'}
(root/'reports/achievement-records-host-verification-0.62.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
