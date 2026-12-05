"""Exercise production fetch matching and compare old/new shader library entries."""
from pathlib import Path
import hashlib, json, re, struct, subprocess
ROOT = Path(__file__).resolve().parent
GPU = ROOT / 'game/ports/switch/graphics'
WORK = ROOT / 'build/graphics/manual-vfetch-0.72'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def entries(path):
    data = path.read_bytes(); assert data[:8] == b'DS2SPV\0\0'
    version, count = struct.unpack_from('<II', data, 8); assert version == 1
    offset = 24; result = []
    for _ in range(count):
        size, words, fingerprint = struct.unpack_from('<IIQ', data, offset); offset += 16
        original = data[offset:offset+size]; offset += size
        spv = data[offset:offset+words*4]; offset += words*4
        assert len(spv) == words * 4
        result.append((fingerprint, original, spv))
    assert offset == len(data)
    return result

def main():
    previous = json.loads((ROOT / 'reports/graphics-shader-compilation-0.71.json').read_text())
    current = json.loads((ROOT / 'reports/graphics-shader-compilation.json').read_text())
    old, new = entries(ROOT / previous['library']['file']), entries(ROOT / current['library']['file'])
    assert len(old) == len(new) == 535
    changed = []
    for index, (a, b) in enumerate(zip(old, new)):
        assert a[:2] == b[:2], 'Original shader or library index changed'
        if a[2] != b[2]: changed.append(index)
    assert len(changed) == 13
    text = (GPU / 'dibujos.cpp').read_text(encoding='utf-8')
    mapper = text[text.index('bool AtributoDe('):text.index('// Xenos blend factor')]
    header = Path('C:/devkitPro/libnx/include/deko3d.h').read_text()
    enums = '\n'.join(re.search(r'typedef enum '+n+r'\s*\{.*?\}\s*'+n+r';',header,re.S).group()
                      for n in ('DkVtxAttribSize','DkVtxAttribType'))
    cpp = WORK / 'fetch-host.cpp'
    cpp.write_text('''#include <array>
#include <vector>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include "manual_vfetch.inc"
''' + enums + '\n' + mapper + '''
struct Element { uint16_t instruccion; };
static unsigned cases = 0;
void check(bool valid) { ++cases; if(!valid) { std::fprintf(stderr,"case %u failed",cases); std::exit(1); } }
int main() {
  using namespace ufc3::gpu::manual;
  for (unsigned slot=0;slot<96;++slot) for (unsigned format : {6,7,16,17,25,26,31,32,33,34,35,36,37,38,57})
    for (unsigned flags=0;flags<4;++flags) {
      std::array<uint32_t,3> original={3u<<12,0x688,0};
      std::array<uint32_t,3> patched={3u<<12 | (slot/3)<<20 | (slot%3)<<25,
          format<<16 | (flags&1)<<12 | (flags>>1)<<13 | 0x688, 7 | 13<<8};
      std::array<Element,1> elements={Element{0}};
      Fetch fetch{};
      check(Resolve(original,patched,elements,0,fetch) && fetch.slot==slot && fetch.format==format &&
        fetch.stride==28 && fetch.offset==52 && fetch.sign==(flags&1) && fetch.integer==(flags>>1));
    }
  // Distinct fetches writing the same register are matched by written components.
  std::array<uint32_t,6> original={3u<<12,0xff8,0,3u<<12,0x63f,0};
  std::array<uint32_t,6> patched={3u<<12|1u<<20,36u<<16|0x63f,4,3u<<12|2u<<20,37u<<16|0xff8,8};
  std::array<Element,2> elements={Element{0},Element{1}}; Fetch f{};
  check(Resolve(original,patched,elements,0,f) && f.slot==6 && f.format==37);
  check(Resolve(original,patched,elements,1,f) && f.slot==3 && f.format==36);
  check(!Resolve(original,patched,elements,2,f));
  patched[2]=0x40000000u; check(!Resolve(original,patched,elements,1,f));
  patched[2]=4; patched[1]=63u<<16|0x63f; check(!Resolve(original,patched,elements,1,f));
  std::array<uint8_t,16> slots{};
  for(unsigned ordinal=0;ordinal<32;++ordinal) for(unsigned binding=0;binding<16;++binding) {
    slots.fill(0);slots[binding]=uint8_t(96+ordinal);
    check(Uses(1u<<binding,slots,ordinal) && !Uses(0,slots,ordinal) && !Uses(0xffff,slots,32));
  }
  // Late declaration ordinals (16,17) are valid even though binding count is <=16.
  std::vector<uint32_t> words(54); std::vector<Element> declarations;
  for(unsigned k=0;k<18;++k) {
    declarations.push_back({uint16_t(k)});words[k*3]=k<<12;
    words[k*3+1]=36u<<16|0x688;words[k*3+2]=4;
  }
  check(Resolve(words,words,declarations,16,f) && f.format==36);
  check(Resolve(words,words,declarations,17,f) && f.format==36);
  for(unsigned flags=0;flags<8;++flags) {
    DkVtxAttribSize size{};DkVtxAttribType type{};bool packed=true;
    const bool valid=AtributoDe(17,flags&4,flags&2,flags&1,size,type,packed);
    check((flags&4)?!valid:valid && size==DkVtxAttribSize_4x32 && type==DkVtxAttribType_Float && !packed);
  }
  uint32_t random=0x12345678;
  for(unsigned trial=0;trial<1024;++trial) {
    random=random*1664525u+1013904223u;
    for(unsigned flags=0;flags<4;++flags) {
      float values[4];Expand17(random,flags&1,flags&2,values);
      bool valid=values[3]==1.0f;
      for(unsigned i=0;i<3;++i) {
        const int width=i?11:10, shift=i==0?0:i==1?10:21;
        int number=int((random>>shift)&((1u<<width)-1));
        if((flags&1) && number>=(1<<(width-1)))number-=1<<width;
        double expected=number;
        if(!(flags&2))expected/=((flags&1)?(1<<(width-1))-1:(1<<width)-1);
        if((flags&1) && !(flags&2) && expected < -1)expected=-1;
        valid=valid && std::abs(values[i]-expected)<0.000001;
      }
      check(valid);
    }
    for(unsigned endian=0;endian<4;++endian) {
      uint8_t bytes[4];const unsigned mask=endian==1?1:endian==2?3:endian==3?2:0;
      for(unsigned i=0;i<4;++i)bytes[i^mask]=uint8_t(random>>(8*i));
      check(ReadWord(bytes,endian)==random);
    }
  }
  std::printf("%u\\n",cases);
}
''', encoding='utf-8')
    batch = WORK / 'fetch-host.cmd'; exe = WORK / 'fetch-host.exe'
    command = ['C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe','/nologo','/std:c++20','/O2','/EHsc',
               '/I'+str(GPU),str(cpp),'/Fe:'+str(exe)]
    batch.write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(command)+'\n')
    p = subprocess.run(['cmd.exe','/d','/c',str(batch)],capture_output=True,text=True)
    assert not p.returncode, p.stdout + p.stderr
    cases = int(subprocess.check_output([str(exe)],text=True).strip())
    assert cases == 14479
    report = dict(result='PASS',version='0.72.0',host_cases=cases,original_containers_byte_preserved=535,
        unchanged_spirv=522,changed_spirv=13,changed_library_indexes=changed,
        helper_sha256=sha(GPU/'manual_vfetch.inc'),mapper_sha256=hashlib.sha256(mapper.encode()).hexdigest(),
        harness_sha256=sha(cpp),executable_sha256=sha(exe),library=current['library'],
        bounds_and_signed_offsets_and_duplicate_registers_checked=True,
        hardware_render_verified=False,scope='Production CPU descriptor matching and mapper, library bytes; no GPU rasterization')
    (ROOT/'reports/manual-vfetch-host-verification-0.72.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__ == '__main__': main()
