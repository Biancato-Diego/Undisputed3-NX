"""Recover original original audio-interface forwarding methods; retain the proven CPU archive."""
from pathlib import Path
import argparse,hashlib,json,re,struct,subprocess,tomllib
parser=argparse.ArgumentParser()
parser.add_argument("--reuse-analysis",action="store_true",help="revalidate completed local codegen after adjusting analysis checks")
args=parser.parse_args()
ROOT=Path(__file__).resolve().parent
baseline=ROOT/'game/generated/default'
output=ROOT/'game/generated/startup-callbacks'
work=ROOT/'game/media-codegen-0.54'
candidate=ROOT/'game/generated/media-analysis-0.54'
source_path=output/'ufc3_media_callbacks.cpp'
table_path=output/'ufc3_media_callback_table.h'
report_path=ROOT/'reports/media-callback-codegen.json'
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
# Earlier verified supplements are already registered before this group.
for previous_name in ('startup','audio','font'):
    previous=json.loads((ROOT/'reports'/(previous_name+'-callback-codegen.json')).read_text(encoding='utf-8'))
    for row in previous['callbacks']:mapped[row['address']]=row['name']
ranges=[(0x8217E040,0x8217E0B4),(0x8217E0B8,0x8217E104),
        (0x8217E14C,0x8217E1C8),(0x8217E1F8,0x8217E25C),
        (0x8217E2A8,0x8217E3D4),(0x8217E3D8,0x8217E44C)]
slots=[{'slot':a,'target':struct.unpack_from('>I',image,a-0x82000000)[0]} for begin,end in ranges for a in range(begin,end,4)]
assert struct.unpack_from('>I',image,0x17E1B4)[0]==0x8300F720
assert any(row=={'slot':0x8217E1B4,'target':0x8300F720} for row in slots)
assert all(t['target']%4==0 and 0x82220000<=t['target']<0x8325CDB0 for t in slots)
missing={r['target'] for r in slots if r['target'] not in mapped}
assert missing=={0x8300EF98,0x8300EFD0,0x8300F720,0x830102F0,0x83010FF0,0x83010FF8,0x83013D68}
work.mkdir(parents=True,exist_ok=True);output.mkdir(parents=True,exist_ok=True)
seeds=(ROOT/'game/ufc3_functions.toml').read_text(encoding='utf-8')
seeds+='\n# Original audio-interface table missing forwarding methods, hardware 0.53.\n'
seeds+=''.join(f'0x{address:08X} = {{}}\n' for address in sorted(missing))
(work/'functions.toml').write_text(seeds,encoding='utf-8')
manifest=work/'ufc3_manifest.toml'
manifest.write_text('[project]\nname = "ufc3"\nsdk_version = "0.10.0"\n'
    +'game_root = '+json.dumps(xex.parent.as_posix())+'\n\n[entrypoint]\n'
    +'file_path = '+json.dumps(xex.as_posix())+'\n'
    +'out_directory_path = "../generated/media-analysis-0.54"\nincludes = ["functions.toml"]\n',encoding='utf-8')
digest=hashlib.sha256(manifest.read_bytes()+seeds.encode()+bytes.fromhex(sha(xex))+generator.read_bytes())
digest.update(Path(__file__).read_bytes())
for path in sorted(baseline.iterdir()):
    if path.suffix in ('.h','.cpp'):digest.update(path.name.encode());digest.update(path.read_bytes())
fingerprint=digest.hexdigest()
if report_path.exists() and source_path.exists() and table_path.exists():
    previous=json.loads(report_path.read_text(encoding='utf-8'))
    if previous.get('input_sha256')==fingerprint and previous.get('source_sha256')==sha(source_path) and previous.get('table_sha256')==sha(table_path):
        print('Verified original audio-interface methods reused: 7 recovered, 208 slots covered',flush=True)
        raise SystemExit(0)
log=report_path.with_suffix('.log')
if not args.reuse_analysis:
    with log.open('w',encoding='utf-8') as stream:
        result=subprocess.run([str(generator),'codegen',str(manifest)],stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode or 'Failed:' in log.read_text(encoding='utf-8') or 'Analysis failed' in log.read_text(encoding='utf-8'):
        raise SystemExit('Media codegen failed; inspect '+str(log))
else:
    # Used only to revalidate the completed, same-XEX/seed analysis in this
    # workspace. All candidate bodies and the ABI are still checked below.
    assert candidate.is_dir() and 'Done in ' in log.read_text(encoding='utf-8')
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
changed=[n for n,h in baseline_hashes.items() if n in candidate_hashes and candidate_hashes[n]!=h]
merged=[n for n in baseline_hashes if n not in candidate_hashes]
assert not changed,changed[:10]
assert merged==['sub_83013D94'],merged
# ReXGlue merges this two-instruction return block into the new 83013D68
# method. Keep its original separately callable entry in the immutable CPU
# archive; none of the candidate's baseline bodies is linked or substituted.
assert image[0x1013D94:0x1013D9C].hex()=='386000004e800020'
expected_leaf='DEFINE_REX_FUNC(sub_83013D94){REX_FUNC_PROLOGUE();//lir3,0ctx.r3.s64=0;//blrreturn;}'
assert baseline_hashes['sub_83013D94']==hashlib.sha256(expected_leaf.encode()).hexdigest()
assert 'loc_83013D94:' in new['sub_83013D68']
assert '// li r3,0' in new['sub_83013D68'].split('loc_83013D94:')[1]
assert new['sub_83013D68'].split('loc_83013D94:')[1].strip().endswith('return;\n}')
assert set(new)=={f'sub_{a:08X}' for a in missing}
body='\n\n'.join(new[name] for name in sorted(new))
calls=set(re.findall(r'\b(\w+)\(ctx, base\);',body))
assert not calls-(set(mapped.values())|set(new))
source_path.write_text('// Exact original PPC body recovered by ReXGlue; see media-callback-codegen.json.\n'
    +'#include "ufc3_pch.h"\n\n'+''.join(f'DECLARE_REX_FUNC({n});\n' for n in sorted(calls))+'\n'+body+'\n',encoding='utf-8')
callbacks=[{'address':a,'name':f'sub_{a:08X}'} for a in sorted(missing)]
table_path.write_text('// Original audio-interface table and recovered method.\n#pragma once\n#include "ufc3_pch.h"\n'
    +''.join(f'DECLARE_REX_FUNC({r["name"]});\n' for r in callbacks)
    +'namespace ufc3::nx {\ninline constexpr struct {uint32_t target; PPCFunc* body;} kRecoveredMediaCallbacks[]={\n'
    +''.join(f'{{0x{r["address"]:08X},&__imp__{r["name"]}}},\n' for r in callbacks)
    +'};\ninline constexpr struct {uint32_t slot; uint32_t target;} kMediaVtable[]={\n'
    +''.join(f'{{0x{r["slot"]:08X},0x{r["target"]:08X}}},\n' for r in slots)+'};\n}\n',encoding='utf-8')
report={'input_sha256':fingerprint,'xex_sha256':sha(xex),'image_sha256':hashlib.sha256(image).hexdigest(),
    'source':source_path.relative_to(ROOT).as_posix(),'source_sha256':sha(source_path),
    'table':table_path.relative_to(ROOT).as_posix(),'table_sha256':sha(table_path),
    'callbacks':callbacks,'baseline_functions':len(baseline_hashes),'candidate_functions':len(candidate_hashes),
    'new_functions':len(new),'changed_baseline_bodies':changed,
    'candidate_merged_baseline_entries':merged, 'merged_entry_original_words':'386000004e800020',
    'merged_entry_retained_in_unchanged_cpu_archive':True,'ppc_abi_header_unchanged':True,
    'baseline_table_mappings':len(mapped),'active_callback_slots':len(slots),'callback_slots':slots,
    'vtable_base':ranges[0][0],'vtable_end':ranges[-1][1],
    'vtable_ranges':[{'begin':a,'end':b} for a,b in ranges],'observed_target':0x8300F720,'observed_lr':0x83004768,
    'direct_calls':sorted(calls),'hardware_tested':False}
report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
print('Recovered original audio-interface methods; 208 slots covered; no baseline bodies changed',flush=True)
