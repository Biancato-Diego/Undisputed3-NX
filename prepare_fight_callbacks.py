"""Recover the original arena and resource comparator callbacks seen on0.68."""
from pathlib import Path
import argparse,hashlib,json,re,struct,subprocess,tomllib
parser=argparse.ArgumentParser();parser.add_argument('--reuse-analysis',action='store_true');args=parser.parse_args()
ROOT=Path(__file__).resolve().parent;baseline=ROOT/'game/generated/default'
output=ROOT/'game/generated/startup-callbacks';work=ROOT/'game/fight-codegen-0.70'
candidate=ROOT/'game/generated/fight-analysis-0.70'
source_path=output/'ufc3_fight_callbacks.cpp';table_path=output/'ufc3_fight_callback_table.inc'
report_path=ROOT/'reports/fight-callback-codegen.json'
generator=ROOT/'external/rexglue-win/win-amd64/bin/rexglue.exe'
config_path=ROOT/'game/ufc3_manifest.toml';config=tomllib.loads(config_path.read_text(encoding='utf-8'))
xex=(config_path.parent/config['entrypoint']['file_path']).resolve()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(xex)=='39fb34cb7c42526469e85e2a1068a34eeddcb82abcd85e0937fc35b8b363d8e8'
image=(ROOT/'game/local-image/ufc3-image.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='fedb383041aaeedd6c7c1a251375c19a5e0e3263b0dc295230b66b4acdeb5296'
mapping=(baseline/'ufc3_init.cpp').read_text(encoding='utf-8')
mapped={int(m[1],16):m[2] for m in re.finditer(r'\{\s*0x([\dA-Fa-f]+),\s*(\w+)\s*\}',mapping)}
for group in ['startup','audio','font','media','scene']:
    previous=json.loads((ROOT/'reports'/f'{group}-callback-codegen.json').read_text(encoding='utf-8'))
    for row in previous['callbacks']:mapped[row['address']]=row['name']
# Verify all contiguous original pointer runs containing either observed
# method. These are pointer runs, not asserted class-boundary annotations.
read=lambda a:struct.unpack_from('>I',image,a-0x82000000)[0]
valid=lambda value:0x82220000<=value<0x8325CDB0 and value%4==0
ranges=set()
for target in [0x82D23878,0x82E38B50]:
    offset=0
    while True:
        offset=image.find(struct.pack('>I',target),offset)
        if offset<0:break
        if offset%4==0 and offset<0x220000:
            begin=offset+0x82000000;end=begin+4
            while begin>0x82000000 and valid(read(begin-4)):begin-=4
            while end<0x82220000 and valid(read(end)):end+=4
            ranges.add((begin,end))
        offset+=1
slots=[{'slot':a,'target':read(a)} for begin,end in sorted(ranges) for a in range(begin,end,4)]
assert len(ranges)==25 and len(slots)==3748
missing={r['target'] for r in slots if r['target'] not in mapped}
assert missing=={0x82D23878,0x82E38B50}
assert image[0xD23878:0xD23880].hex()=='386000544e800020'
assert image[0xE38B50:0xE38B5C].hex()=='7c8323783c8000d84bf39ba0'
work.mkdir(parents=True,exist_ok=True);output.mkdir(parents=True,exist_ok=True)
seeds=(ROOT/'game/ufc3_functions.toml').read_text(encoding='utf-8')
seeds+='\n# Original fight callbacks observed on hardware0.69.\n'
seeds+=''.join(f'0x{address:08X} = {{}}\n' for address in sorted(missing))
(work/'functions.toml').write_text(seeds,encoding='utf-8')
manifest=work/'ufc3_manifest.toml'
manifest.write_text('[project]\nname = "ufc3"\nsdk_version = "0.10.0"\n'
    +'game_root = '+json.dumps(xex.parent.as_posix())+'\n\n[entrypoint]\n'
    +'file_path = '+json.dumps(xex.as_posix())+'\n'
    +'out_directory_path = "../generated/fight-analysis-0.70"\nincludes = ["functions.toml"]\n',encoding='utf-8')
digest=hashlib.sha256(manifest.read_bytes()+seeds.encode()+bytes.fromhex(sha(xex))+generator.read_bytes())
digest.update(Path(__file__).read_bytes())
for path in sorted(baseline.iterdir()):
    if path.suffix in ('.h','.cpp'):digest.update(path.name.encode());digest.update(path.read_bytes())
fingerprint=digest.hexdigest()
if report_path.exists() and source_path.exists() and table_path.exists():
    previous=json.loads(report_path.read_text(encoding='utf-8'))
    if previous.get('input_sha256')==fingerprint and previous.get('source_sha256')==sha(source_path) and previous.get('table_sha256')==sha(table_path):
        print('Verified original scene/resource callbacks reused',flush=True);raise SystemExit(0)
log=report_path.with_suffix('.log')
if not args.reuse_analysis:
    with log.open('w',encoding='utf-8') as stream:
        result=subprocess.run([str(generator),'codegen',str(manifest)],stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode or 'Failed:' in log.read_text(encoding='utf-8') or 'Analysis failed' in log.read_text(encoding='utf-8'):
        raise SystemExit('Scene codegen failed; inspect '+str(log))
else:assert candidate.is_dir() and 'Done in ' in log.read_text(encoding='utf-8')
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
baseline_hashes,_=functions(baseline);candidate_hashes,new=functions(candidate,baseline_hashes)
changed=[n for n,h in baseline_hashes.items() if candidate_hashes.get(n)!=h]
assert not changed,changed[:20]
assert set(new)=={f'sub_{a:08X}' for a in missing},sorted(new)
body='\n\n'.join(new[name] for name in sorted(new))
calls=set(re.findall(r'\b(\w+)\(ctx, base\);',body));assert not calls-(set(mapped.values())|set(new))
source_path.write_text('// Exact original PPC bodies recovered by ReXGlue; see fight-callback-codegen.json.\n'
    +'#include "ufc3_pch.h"\n\n'+''.join(f'DECLARE_REX_FUNC({n});\n' for n in sorted(calls))+'\n'+body+'\n',encoding='utf-8')
callbacks=[{'address':a,'name':f'sub_{a:08X}'} for a in sorted(missing)]
table_path.write_text('// Original fight pointer runs and recovered methods.\n#include "ufc3_pch.h"\n'
    +''.join(f'DECLARE_REX_FUNC({r["name"]});\n' for r in callbacks)
    +'namespace ufc3::nx {\ninline constexpr struct {uint32_t target; PPCFunc* body;} kRecoveredFightCallbacks[]={\n'
    +''.join(f'{{0x{r["address"]:08X},&__imp__{r["name"]}}},\n' for r in callbacks)
    +'};\ninline constexpr struct {uint32_t slot; uint32_t target;} kFightVtable[]={\n'
    +''.join(f'{{0x{r["slot"]:08X},0x{r["target"]:08X}}},\n' for r in slots)+'};\n}\n',encoding='utf-8')
report={'input_sha256':fingerprint,'xex_sha256':sha(xex),'image_sha256':hashlib.sha256(image).hexdigest(),
 'source':source_path.relative_to(ROOT).as_posix(),'source_sha256':sha(source_path),
 'table':table_path.relative_to(ROOT).as_posix(),'table_sha256':sha(table_path),
 'callbacks':callbacks,'baseline_functions':len(baseline_hashes),'candidate_functions':len(candidate_hashes),
 'new_functions':len(new),'changed_baseline_bodies':changed,'ppc_abi_header_unchanged':True,
 'baseline_table_mappings':len(mapped),'active_callback_slots':len(slots),'callback_slots':slots,
 'pointer_runs':[{'begin':b,'end':e} for b,e in sorted(ranges)],
 'observed_targets':[0x82D23878,0x82E38B50],'observed_lrs':[0x8296A808,0x82E3A840],
 'direct_calls':sorted(calls),'hardware_tested':False}
report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Recovered two original fight callbacks; 3748 pointer slots covered; no baseline bodies changed',flush=True)
