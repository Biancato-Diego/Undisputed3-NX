"""Recover original standard-font virtual methods; retain the proven CPU archive."""
from pathlib import Path
import hashlib,json,re,struct,subprocess,tomllib
ROOT=Path(__file__).resolve().parent
baseline=ROOT/'game/generated/default'
output=ROOT/'game/generated/startup-callbacks'
work=ROOT/'game/font-codegen-0.51'
candidate=ROOT/'game/generated/font-analysis-0.51'
source_path=output/'ufc3_font_callbacks.cpp'
table_path=output/'ufc3_font_callback_table.h'
report_path=ROOT/'reports/font-callback-codegen.json'
generator=ROOT/'external/rexglue-win/win-amd64/bin/rexglue.exe'
config_path=ROOT/'game/ufc3_manifest.toml'
config=tomllib.loads(config_path.read_text(encoding='utf-8'))
xex=(config_path.parent/config['entrypoint']['file_path']).resolve()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(xex)=='39fb34cb7c42526469e85e2a1068a34eeddcb82abcd85e0937fc35b8b363d8e8'
image=(ROOT/'game/local-image/ufc3-image.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='fedb383041aaeedd6c7c1a251375c19a5e0e3263b0dc295230b66b4acdeb5296'
mapping=(baseline/'ufc3_init.cpp').read_text(encoding='utf-8')
mapped={int(m[1],16):m[2] for m in re.finditer(r'\{\s*0x([\dA-Fa-f]+),\s*(\w+)\s*\}',mapping)}
begin,end=0x820E8140,0x820E816C
slots=[{'slot':a,'target':struct.unpack_from('>I',image,a-0x82000000)[0]} for a in range(begin,end,4)]
assert image[0xE8124:0xE812C]==b'T_StdFon'
assert slots[3]=={'slot':0x820E814C,'target':0x827446B8}
assert all(t['target']%4==0 and 0x82220000<=t['target']<0x8325CDB0 for t in slots)
missing={r['target'] for r in slots if r['target'] not in mapped}
assert missing=={0x827446B8}
work.mkdir(parents=True,exist_ok=True);output.mkdir(parents=True,exist_ok=True)
seeds=(ROOT/'game/ufc3_functions.toml').read_text(encoding='utf-8')
seeds+='\n# Original T_StdFont vtable missing method reached in hardware 0.50.\n'
seeds+=''.join(f'0x{address:08X} = {{}}\n' for address in sorted(missing))
(work/'functions.toml').write_text(seeds,encoding='utf-8')
manifest=work/'ufc3_manifest.toml'
manifest.write_text('[project]\nname = "ufc3"\nsdk_version = "0.10.0"\n'
    +'game_root = '+json.dumps(xex.parent.as_posix())+'\n\n[entrypoint]\n'
    +'file_path = '+json.dumps(xex.as_posix())+'\n'
    +'out_directory_path = "../generated/font-analysis-0.51"\nincludes = ["functions.toml"]\n',encoding='utf-8')
digest=hashlib.sha256(manifest.read_bytes()+seeds.encode()+bytes.fromhex(sha(xex))+generator.read_bytes())
digest.update(Path(__file__).read_bytes())
for path in sorted(baseline.iterdir()):
    if path.suffix in ('.h','.cpp'):digest.update(path.name.encode());digest.update(path.read_bytes())
fingerprint=digest.hexdigest()
if report_path.exists() and source_path.exists() and table_path.exists():
    previous=json.loads(report_path.read_text(encoding='utf-8'))
    if previous.get('input_sha256')==fingerprint and previous.get('source_sha256')==sha(source_path) and previous.get('table_sha256')==sha(table_path):
        print('Verified original font methods reused: 1 recovered, 11 slots covered',flush=True)
        raise SystemExit(0)
log=report_path.with_suffix('.log')
with log.open('w',encoding='utf-8') as stream:
    result=subprocess.run([str(generator),'codegen',str(manifest)],stdout=stream,stderr=subprocess.STDOUT)
if result.returncode or 'Failed:' in log.read_text(encoding='utf-8') or 'Analysis failed' in log.read_text(encoding='utf-8'):
    raise SystemExit('Font codegen failed; inspect '+str(log))
assert (candidate/'ufc3_pch.h').read_bytes()==(baseline/'ufc3_pch.h').read_bytes()
def functions(folder,known=None):
    hashes={};bodies={}
    for path in folder.glob('ufc3_recomp.*.cpp'):
        text=path.read_text(encoding='utf-8')
        assert '// ERROR:' not in text and 'Unresolved branch from' not in text,str(path)
        matches=list(re.finditer(r'DEFINE_REX_FUNC\((\w+)\) \{',text))
        for i,m in enumerate(matches):
            body=text[m.start():matches[i+1].start() if i+1<len(matches) else len(text)].strip()
            assert m[1] not in hashes
            hashes[m[1]]=hashlib.sha256(re.sub(r'\s+','',body).encode()).hexdigest()
            if known is not None and m[1] not in known:bodies[m[1]]=body
    return hashes,bodies
baseline_hashes,_=functions(baseline)
candidate_hashes,new=functions(candidate,baseline_hashes)
changed=[n for n,h in baseline_hashes.items() if candidate_hashes.get(n)!=h]
assert not changed,changed[:10]
assert set(new)=={'sub_827446B8'}
body=new['sub_827446B8']
calls=set(re.findall(r'\b(\w+)\(ctx, base\);',body))
assert not calls-(set(mapped.values())|set(new))
source_path.write_text('// Exact original PPC body recovered by ReXGlue; see font-callback-codegen.json.\n'
    +'#include "ufc3_pch.h"\n\n'+''.join(f'DECLARE_REX_FUNC({n});\n' for n in sorted(calls))+'\n'+body+'\n',encoding='utf-8')
callbacks=[{'address':a,'name':f'sub_{a:08X}'} for a in sorted(missing)]
table_path.write_text('// Original T_StdFont table and recovered method.\n#pragma once\n#include "ufc3_pch.h"\n'
    +''.join(f'DECLARE_REX_FUNC({r["name"]});\n' for r in callbacks)
    +'namespace ufc3::nx {\ninline constexpr struct {uint32_t target; PPCFunc* body;} kRecoveredFontCallbacks[]={\n'
    +''.join(f'{{0x{r["address"]:08X},&__imp__{r["name"]}}},\n' for r in callbacks)
    +'};\ninline constexpr struct {uint32_t slot; uint32_t target;} kFontVtable[]={\n'
    +''.join(f'{{0x{r["slot"]:08X},0x{r["target"]:08X}}},\n' for r in slots)+'};\n}\n',encoding='utf-8')
report={'input_sha256':fingerprint,'xex_sha256':sha(xex),'image_sha256':hashlib.sha256(image).hexdigest(),
    'source':source_path.relative_to(ROOT).as_posix(),'source_sha256':sha(source_path),
    'table':table_path.relative_to(ROOT).as_posix(),'table_sha256':sha(table_path),
    'callbacks':callbacks,'baseline_functions':len(baseline_hashes),'candidate_functions':len(candidate_hashes),
    'new_functions':len(new),'changed_baseline_bodies':changed,'ppc_abi_header_unchanged':True,
    'baseline_table_mappings':len(mapped),'active_callback_slots':len(slots),'callback_slots':slots,
    'vtable_base':begin,'vtable_end':end,'observed_target':0x827446B8,'observed_lr':0x82315A08,
    'direct_calls':sorted(calls),'hardware_tested':False}
report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Recovered original font method; 11 slots covered; no baseline bodies changed',flush=True)
