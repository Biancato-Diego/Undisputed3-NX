"""Repair r0.x computed indices in the two shaders identified on real hardware."""
from pathlib import Path
import json,hashlib,subprocess,sys,re,shutil
from check_manual_vfetch import entries
root=Path(__file__).resolve().parent;work=root/'build/graphics/instance-0.81';work.mkdir(parents=True,exist_ok=True)
for name in ['containers','spirv','hlsl','checks']:(work/name).mkdir(exist_ok=True)
base_report=root/'reports/graphics-shader-compilation-before-0.81.json'
if not base_report.exists():shutil.copyfile(root/'reports/graphics-shader-compilation.json',base_report)
report=json.loads(base_report.read_text());base=report['library'];old=entries(root/base['file']);assert len(old)==535
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(root/base['file'])==base['sha256']
def run(args,log):
 with log.open('w') as f:subprocess.run([str(a) for a in args],stdout=f,stderr=subprocess.STDOUT,check=True)
repaired=[]
for index,(_,original,spv) in enumerate(old):
 name=('vs_' if original[3]&1 else 'ps_')+hashlib.sha256(original).hexdigest()
 (work/'containers'/(name+'.bin')).write_bytes(original)
 destination=work/'spirv'/(name+'.spv');destination.write_bytes(spv)
 if index not in [201,508]:continue
 source=root/'build/graphics/manual-vfetch-0.72/hlsl'/(name+'.hlsl');text=source.read_text()
 mappings={201:{0:0,1:1,2:2,3:3,4:4,8:17},508:{5:5,6:6,7:7}}[index]
 pattern=r'remapInput\(float4\(([^\n]*?)\), g_InputRemap\((\d+)\)\)'
 counts=[]
 def replace(m):
  order=int(m[2]);assert order in mappings,(index,order)
  ordinal=mappings[order];counts.append(ordinal)
  return f'remapInput(dsVfetch({ordinal}, r0.x, false), g_UboLecturas.v[{ordinal}].w)'
 text=re.sub(pattern,replace,text);assert sorted(counts)==sorted(mappings.values())
 assert 'remapInput(float4(' not in text
 a=text.index('[[vk::binding(0, 5)]] ByteAddressBuffer');b=text.index('// Kept small on purpose:',a)
 text=text[:a]+'''[[vk::binding(0, 5)]] ByteAddressBuffer g_vf96;
uint4 dsReadInstance(uint stream, uint address) {
    uint total; g_vf96.GetDimensions(total);
    if (stream >= 32 || total < 256) return uint4(0,0,0,0);
    uint base=g_vf96.Load(stream*8), size=g_vf96.Load(stream*8+4);
    if (base > total || size > total-base || size < 4 || address > size-4) return uint4(0,0,0,0);
    return uint4(g_vf96.Load(base+address),
       size-address>=8 ? g_vf96.Load(base+address+4) : 0,
       size-address>=12 ? g_vf96.Load(base+address+8) : 0,
       size-address>=16 ? g_vf96.Load(base+address+12) : 0);
}
'''+text[b:]
 a=text.index('    uint4 w = uint4(0,0,0,0);',text.index('float4 dsVfetch('));b=text.index('    // 32-bit floats',a)
 text=text[:a]+'    uint4 w = dsReadInstance(d.x & 255u, direccion);\n'+text[b:]
 target=work/'hlsl'/(name+'.hlsl');target.write_text(text)
 run([report['dxc'],'-spirv','-T','vs_6_6','-E','main','-HV','2021','-fspv-target-env=vulkan1.2','-fvk-use-dx-layout','-Werror=parameter-usage','-Fo',destination,target],target.with_suffix('.dxc.log'))
 run([report['validator'],'--target-env','vulkan1.2','--scalar-block-layout',destination],target.with_suffix('.validation.log'))
 exe=root/'build/graphics/manual-vfetch-0.72/host/spirv-to-deko-glsl.exe';glsl=work/'checks'/(name+'.glsl');dksh=glsl.with_suffix('.dksh')
 run([exe,destination,glsl],glsl.with_suffix('.cross.log'));run(['C:/devkitPro/tools/bin/uam.exe','-s','vert','-o',dksh,glsl],glsl.with_suffix('.uam.log'))
 assert dksh.read_bytes()[:4]==b'DKSH'
 row=next(r for r in report['shaders'] if Path(r['container']).stem==name)
 row.update(file=destination.relative_to(root).as_posix(),spirv_sha256=sha(destination),spirv_bytes=destination.stat().st_size,hlsl_file=target.relative_to(root).as_posix(),hlsl_sha256=sha(target))
 repaired.append(dict(index=index,shader=name,computed_r0x_fetches=counts,hlsl_file=target.relative_to(root).as_posix(),hlsl_sha256=sha(target),spirv_sha256=sha(destination),dksh_sha256=sha(dksh),storage_bindings=1,logical_descriptors=18))
library=work/'ufc3_shaders.dslib'
run([root/'build/graphics/host/pack-shaders.exe',work/'containers',work/'spirv',library],work/'pack.log')
new=entries(library);assert all(a[:2]==b[:2] for a,b in zip(old,new));changed=[i for i,(a,b) in enumerate(zip(old,new)) if a[2]!=b[2]];assert changed==[201,508]
report['library']=dict(file=library.relative_to(root).as_posix(),bytes=library.stat().st_size,sha256=sha(library))
report['instance_fetch_fix']=repaired
(root/'reports/graphics-shader-compilation.json').write_text(json.dumps(report,indent=2))
proof=dict(result='PASS',version='0.81.0',base_library=base,library=report['library'],changed_library_indexes=changed,unchanged_modules=533,original_containers_preserved=535,compiled=repaired,actual_switch_glitches_verified=False)
(root/'reports/instanced-fetch-shader-candidate.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof,indent=2))
