from pathlib import Path
import hashlib,json,subprocess,shutil,re
from check_manual_vfetch import entries
root=Path(__file__).resolve().parent;work=root/'build/graphics/particle-0.83';work.mkdir(parents=True,exist_ok=True)
for n in ['containers','spirv','hlsl','checks']:(work/n).mkdir(exist_ok=True)
snapshot=root/'reports/graphics-shader-compilation-before-0.83.json'
if not snapshot.exists():shutil.copyfile(root/'reports/graphics-shader-compilation.json',snapshot)
report=json.loads(snapshot.read_text());base=report['library'];old=entries(root/base['file'])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,log):
 with log.open('w') as f:subprocess.run([str(a) for a in args],stdout=f,stderr=subprocess.STDOUT,check=True)
for i,(_,o,s) in enumerate(old):
 name=('vs_' if o[3]&1 else 'ps_')+hashlib.sha256(o).hexdigest();(work/'containers'/(name+'.bin')).write_bytes(o);(work/'spirv'/(name+'.spv')).write_bytes(s)
 if i!=528:continue
 text=(root/'build/graphics/shaders-f98b16b95c198162/hlsl'/(name+'.hlsl')).read_text()
 template=(root/'build/graphics/instance-0.81/hlsl/vs_ae8cb76cc49ca04756c548eb992b13d744c9f59b786fb1b215b90273c5bbe8b4.hlsl').read_text()
 a=template.index('struct DsBloqueLecturas');start=template.index('float4 dsVfetch(',a);end=template.index('{',start);depth=1;end+=1
 while depth:
  depth+=(template[end]=='{')-(template[end]=='}');end+=1
 helper=template[a:end]
 used=[]
 def sub(m):
  k={0:0,4:1}[int(m[2])];used.append(k);return f'remapInput(dsVfetch({k}, r0.x, false), g_UboLecturas.v[{k}].w)'
 text=re.sub(r'remapInput\(float4\(([^\n]*?)\), g_InputRemap\((\d+)\)\)',sub,text);assert used==[0,1]
 text=text.replace('void main(',helper+'\n\nvoid main(',1)
 target=work/'hlsl'/(name+'.hlsl');target.write_text(text);spv=work/'spirv'/(name+'.spv')
 run([report['dxc'],'-spirv','-T','vs_6_6','-E','main','-HV','2021','-fspv-target-env=vulkan1.2','-fvk-use-dx-layout','-Werror=parameter-usage','-Fo',spv,target],target.with_suffix('.dxc.log'))
 run([report['validator'],'--target-env','vulkan1.2','--scalar-block-layout',spv],target.with_suffix('.val.log'))
 glsl=work/'checks'/(name+'.glsl');dksh=glsl.with_suffix('.dksh')
 run([root/'build/graphics/manual-vfetch-0.72/host/spirv-to-deko-glsl.exe',spv,glsl,'0','0xFFFFFFFF'],glsl.with_suffix('.cross.log'));run(['C:/devkitPro/tools/bin/uam.exe','-s','vert','-o',dksh,glsl],glsl.with_suffix('.uam.log'))
 row=next(r for r in report['shaders'] if Path(r['container']).stem==name);row.update(file=spv.relative_to(root).as_posix(),spirv_sha256=sha(spv),spirv_bytes=spv.stat().st_size,hlsl_file=target.relative_to(root).as_posix(),hlsl_sha256=sha(target))
 corrected=dict(index=528,shader=name,spirv_sha256=sha(spv),hlsl_file=row['hlsl_file'],hlsl_sha256=sha(target),dksh_file=dksh.relative_to(root).as_posix(),dksh_sha256=sha(dksh))
lib=work/'ufc3_shaders.dslib';run([root/'build/graphics/host/pack-shaders.exe',work/'containers',work/'spirv',lib],work/'pack.log')
new=entries(lib);assert all(a[:2]==b[:2] for a,b in zip(old,new));assert [i for i,(a,b) in enumerate(zip(old,new)) if a[2]!=b[2]]==[528]
report['library']=dict(file=lib.relative_to(root).as_posix(),bytes=lib.stat().st_size,sha256=sha(lib));(root/'reports/graphics-shader-compilation.json').write_text(json.dumps(report,indent=2))
fingerprint=subprocess.check_output([str(root/'build/graphics/precompiled-0.82/hash.exe'),str(work/'spirv'/(corrected['shader']+'.spv'))],text=True).strip()
p=root/'game/ports/switch/graphics/precompiled_instances.inc';header=p.read_text();data=(root/corrected['dksh_file']).read_bytes();declaration='alignas(256) inline constexpr uint8_t kShader528[]={\n'+'\n'.join(','.join(str(v) for v in data[i:i+32])+',' for i in range(0,len(data),32))+'\n};\n'
header=header.replace('inline std::span<const uint8_t> Get(uint64_t fingerprint) {',declaration+'inline std::span<const uint8_t> Get(uint64_t fingerprint) {\n if(fingerprint==UINT64_C(0x'+fingerprint+'))return kShader528;');p.write_text(header)
proof=json.loads((root/'reports/precompiled-instances-candidate.json').read_text());proof.update(shader_library=report['library'],header_sha256=sha(p));proof['shaders'].append(dict(**corrected,fingerprint=fingerprint,specialization=0,outputs=0xFFFFFFFF,dksh_bytes=len(data)))
(root/'reports/precompiled-instances-candidate.json').write_text(json.dumps(proof,indent=2))
r=dict(result='PASS',base_library=base,library=report['library'],changed_library_indexes=[528],preserved_modules=534,shader=corrected,actual_switch_visual_fix_verified=False)
(root/'reports/particle-fetch-candidate.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
