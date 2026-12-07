"""Test exact bootstrap lookup against local XEX words and all single-bit mutations."""
from pathlib import Path
import hashlib,json,struct,subprocess
ROOT=Path(__file__).resolve().parent
work=ROOT/'build/bootstrap-host';work.mkdir(parents=True,exist_ok=True)
header=ROOT/'game/ports/switch/graphics/bootstrap_packets.inc'
report=json.loads((ROOT/'reports/graphics-bootstrap-shaders.json').read_text())
image=(ROOT/'game/local-image/ufc3-image.bin').read_bytes()
fixtures=[]
for row in report['shaders']:
 if row['image_packet_addresses']:
  address=int(row['image_packet_addresses'][0],16)
  words=struct.unpack_from('>'+str(len(row['words']))+'I',image,address-0x82000000+12)
 else:
  capture=(ROOT/row['capture_file']).read_bytes()
  assert hashlib.sha256(capture).hexdigest()==row['capture_sha256']
  words=struct.unpack('>'+str(len(capture)//4)+'I',capture)
 assert list(words)==row['words']
 fixtures.append((row['stage']==0,words))
program=work/'check.cpp'
code='#include "'+header.as_posix()+'"\n#include <cstdio>\nint main(){using namespace ufc3::shaders::bootstrap;\n'
for index,(vertex,words) in enumerate(fixtures):
 code+=' { const bool vertex='+str(vertex).lower()+'; std::array<uint32_t,'+str(len(words))+'> words{'+','.join(hex(w) for w in words)+'};\n'
 code+='if(Find(vertex,words)!='+str(index)+' || Find(!vertex,words)!=6)return 1;\n'
 code+='for(size_t i=0;i<words.size();++i)for(unsigned bit=0;bit<32;++bit){auto changed=words; changed[i]^=uint32_t(1)<<bit; if(Find(vertex,changed)!=6)return 2;}\n'
 code+='for(size_t n=0;n<words.size();++n)if(Find(vertex,std::span(words).first(n))!=6)return 3; }\n'
code+='std::puts("PASS: four local-XEX + two hardware fixtures, 3552 bit mutations, wrong stages and truncated inputs");}\n'
program.write_text(code,encoding='utf-8')
clang = Path('C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe')
vcvars = Path('C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat')
batch = work / 'build.cmd'
batch.write_text('@echo off\ncd /d "%~dp0"\ncall "' + str(vcvars) + '" >nul\n' +
                 '"' + str(clang) + '" /nologo /std:c++20 /EHsc /O2 check.cpp /Fe:check.exe\n', encoding='utf-8')
with (work / 'build.log').open('w') as log:
    subprocess.run(['cmd.exe', '/d', '/c', str(batch)], stdout=log, stderr=subprocess.STDOUT, check=True)
result = subprocess.run([str(work / 'check.exe')], capture_output=True, text=True, check=True)
result_report={'result':'PASS','programs':6,'single_bit_mutations_rejected':3552,
 'wrong_stages_rejected':6,'truncated_lengths_rejected':sum(len(w) for _,w in fixtures),
 'header_sha256':hashlib.sha256(header.read_bytes()).hexdigest(),
 'executable_sha256':hashlib.sha256((work/'check.exe').read_bytes()).hexdigest(),
 'native_switch_execution':'PENDING','output':result.stdout.strip()}
(ROOT/'reports/bootstrap-host-verification.json').write_text(json.dumps(result_report,indent=2),encoding='utf-8')
print(json.dumps(result_report,indent=2))
