"""Prove uniform alpha operands for exact no-alpha runtime variants.

Only a passing, draw-uniform comparison may be omitted. Pixel-dependent alpha,
intrinsic kills, unknown SPIR-V and failing comparisons keep the original path.
"""
from pathlib import Path
import hashlib,json,re,struct,subprocess
from check_manual_vfetch import entries
ROOT=Path(__file__).resolve().parent
WORK=ROOT/'build/uniform-alpha-0136';WORK.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
library=ROOT/'build/graphics/particle-0.83/ufc3_shaders.dslib'
conv=ROOT/'build/graphics/manual-vfetch-0.72/host/spirv-to-deko-glsl.exe'
clang='C:/BuildTools/VC/Tools/Llvm/x64/bin/clang-cl.exe'
hash_source=WORK/'hash.cpp'
hash_source.write_text('''#define XXH_INLINE_ALL
#include "xxhash.h"
#include <fstream>
#include <vector>
#include <cstdio>
int main(int n,char**a){for(int i=1;i<n;++i){std::ifstream f(a[i],std::ios::binary|std::ios::ate);auto z=f.tellg();std::vector<char>b((size_t)z);f.seekg(0);f.read(b.data(),z);printf("%016llX\\n",(unsigned long long)XXH3_64bits(b.data(),b.size()));}}
''')
command=[clang,'/nologo','/std:c++20','/O2','/EHsc','/I'+str(ROOT/'external/rexglue-win/win-amd64/include'),str(hash_source),'/Fe:'+str(WORK/'hash.exe')]
(WORK/'hash.cmd').write_text('@echo off\ncd /d "%~dp0"\ncall "C:/BuildTools/VC/Auxiliary/Build/vcvars64.bat" >nul\n'+subprocess.list2cmdline(command)+'\n')
subprocess.run(['cmd.exe','/d','/c',str(WORK/'hash.cmd')],check=True,capture_output=True)
rows=[];rejected=[]
# The current PC GPU equivalence fixture did not validate527 consistently.
# Preserve its original path; do not infer a console fix from that experiment.
excluded={527:'PC GPU comparison unresolved; original shader retained'}
header=['#pragma once','#include <cstdint>','namespace ufc3::gpu::uniform_alpha {',
        'struct Material {uint32_t id;uint64_t hash;uint32_t word;};']
for index,(_,original,spv) in enumerate(entries(library)):
    if original[3]&1:continue
    if index in excluded:continue
    words=struct.unpack('<'+'I'*(len(spv)//4),spv)
    at=5;kills=0
    while at<len(words):
        wc,op=words[at]>>16,words[at]&65535
        assert wc and at+wc<=len(words)
        kills+=op in (252,4416,5380);at+=wc
    if kills!=1:continue
    source=WORK/f'ps{index}.spv';source.write_bytes(spv)
    glsl=source.with_suffix('.glsl')
    p=subprocess.run([str(conv),str(source),str(glsl),'0x40002','0xffffffff'],capture_output=True,text=True)
    if p.returncode:continue
    text=glsl.read_text()
    operands=re.findall(r'(_\d+) = (g_UboPixel\.v\[(\d+)\]\.([xyzw])) ([<>=!]+) g_UboCompartidas\.v\[17\]\.x;',text)
    if len(operands)!=6 or len({x[1] for x in operands})!=1 or {x[4]for x in operands}!={'<','==','<=','>','!=','>='} or text.count('discard;')!=1:
        rejected.append(index);continue
    # Guard the complete canonical switch, not merely an expression occurring
    # elsewhere in the shader. This switch is the sole kill's condition.
    alpha_var=operands[0][0]
    assert all(x[0]==alpha_var for x in operands)
    assert re.search(r'if \(!'+re.escape(alpha_var)+r'\)\s*\{\s*discard;\s*\}',text)
    reg,component=int(operands[0][2]),'xyzw'.index(operands[0][3])
    assert reg<256
    native_glsl=WORK/f'ps{index}-opaque.glsl'
    subprocess.run([str(conv),str(source),str(native_glsl),'0','0xffffffff'],check=True,capture_output=True)
    assert re.sub(r'(#define SPIRV_CROSS_CONSTANT_ID_0) \d+u',r'\1 0u',text)==native_glsl.read_text()
    fingerprint=int(subprocess.check_output([str(WORK/'hash.exe'),str(source)],text=True).strip(),16)
    rows.append(dict(index=index,hash=f'{fingerprint:016X}',alpha_word=reg*4+component,alpha_expression=operands[0][1],spirv_sha256=sha(source),source=str(native_glsl.relative_to(ROOT)),source_sha256=sha(native_glsl),kills=kills))
header.append('inline const Material* Find(uint32_t id,uint64_t hash){static const Material rows[]={')
for row in rows:header.append('{'+f'{row["index"]},UINT64_C(0x{row["hash"]}),{row["alpha_word"]}'+'},')
header.extend(['};for(const auto& r:rows)if(r.id==id&&r.hash==hash)return &r;return nullptr;}','}'])
target=ROOT/'game/ports/switch/graphics/uniform_alpha_programs.inc';target.write_text('\n'.join(header)+'\n')
assert {105,334,382}.issubset({r['index']for r in rows}) and 527 not in {r['index']for r in rows}
expected={105:'E3CFD695CFB1704E',334:'05FE4C5A3C093597',382:'ECD0496E999340C8',527:'7BF81E0D4A3DAB51'}
assert all(expected[r['index']]==r['hash'] for r in rows if r['index']in expected)
proof=dict(result='PASS',library_sha256=sha(library),converter_sha256=sha(conv),header_sha256=sha(target),materials=rows,rejected_nonuniform=rejected,excluded=excluded,only_specialization_define_differs=True,pixel_dependent_alpha_preserved=True,only_passing_comparisons_optimized=True,patched_runtime_compiler_required=True,offline_dksh_shipped=False,hardware_gain_verified=False)
(ROOT/'reports/uniform-alpha-compiler-0.136.json').write_text(json.dumps(proof,indent=2))
print(json.dumps(dict(result='PASS',uniform_materials=len(rows),indexes=[r['index']for r in rows],offline_dksh_shipped=False),indent=2))
