from pathlib import Path
import subprocess,json,hashlib,re
from check_manual_vfetch import entries
root=Path.cwd();work=root/'build/variants-087';work.mkdir(exist_ok=True)
lib=entries(root/'build/graphics/particle-0.83/ufc3_shaders.dslib');conv=root/'build/graphics/manual-vfetch-0.72/host/spirv-to-deko-glsl.exe'
pairs=set()
for filename in ['draws_c1 (6).txt','draws_c2 (5).txt','draws_c3 (4).txt','draws_c4 (4).txt']:
 t=(Path('private/captures')/filename).read_text();pairs.update((int(v),int(p)) for p,v in re.findall(r'PS n(\d+) VS n(201|508|528)\b',t) if int(p)<535)
base=json.loads((root/'reports/precompiled-instances-candidate.json').read_text());compiled=[];header=['#pragma once','#include "precompiled_instances.inc"','namespace ufc3::gpu::precompiled {'];cache={}
for vs,ps in sorted(pairs):
 if ps not in cache:
  spv=work/f'ps{ps}.spv';spv.write_bytes(lib[ps][2]);g=work/f'ps{ps}.glsl';o=subprocess.check_output([str(conv),str(spv),str(g),'0','0xFFFFFFFF'],text=True);cache[ps]=int(re.search(r'varyings=([0-9a-fA-F]+)',o)[1],16)
 mask=cache[ps]
 if any(r['vs']==vs and r['mask']==mask for r in compiled):continue
 row=next(r for r in base['shaders'] if r['index']==vs);spv=work/f'vs{vs}.spv';spv.write_bytes(lib[vs][2]);g=work/f'vs{vs}_{mask:08x}.glsl';blob=g.with_suffix('.dksh')
 subprocess.run([str(conv),str(spv),str(g),'0',hex(mask)],check=True,capture_output=True)
 subprocess.run(['C:/devkitPro/tools/bin/uam.exe','-s','vert','-o',str(blob),str(g)],check=True,capture_output=True)
 data=blob.read_bytes();assert data[:4]==b'DKSH';text=g.read_text();locations=set(map(int,re.findall(r'layout\(location = (\d+)\) out',text)));assert sum(1<<i for i in locations)==mask;assert 'gl_Position' in text
 name=f'kVariant{vs}_{mask:x}';header.append(f'alignas(256) inline constexpr uint8_t {name}[]={{');header.extend(','.join(map(str,data[i:i+32]))+',' for i in range(0,len(data),32));header.append('};')
 compiled.append(dict(vs=vs,ps=ps,mask=mask,fingerprint=row['fingerprint'],name=name,bytes=len(data),baseline_bytes=row['dksh_bytes'],outputs=len(locations),file=blob.relative_to(root).as_posix(),sha256=hashlib.sha256(data).hexdigest()))
header.append('inline bool HasVariant(uint64_t h,uint32_t outputs){')
for r in compiled:header.append(f'if(h==UINT64_C(0x{r["fingerprint"]}) && outputs=={r["mask"]}u)return true;')
header.extend(['return false;}','inline uint32_t SelectOutputs(uint64_t h,uint32_t outputs){return HasVariant(h,outputs)?outputs:0xFFFFFFFFu;}','inline std::span<const uint8_t> GetVariant(uint64_t h,uint32_t outputs){'])
for r in compiled:header.append(f'if(h==UINT64_C(0x{r["fingerprint"]}) && outputs=={r["mask"]}u)return {r["name"]};')
header.extend(['return Get(h);}','}']);p=root/'game/ports/switch/graphics/precompiled_variants.inc';p.write_text('\n'.join(header)+'\n')
r=dict(result='PASS',variants=compiled,pairs=sorted(pairs),header_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),gpu_performance_measured=False)
(root/'reports/vertex-variants-0.87.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
