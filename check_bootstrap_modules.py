"""Compile each bootstrap SPIR-V through the actual adapter GLSL and installed uam."""
from pathlib import Path
import hashlib,json,subprocess
ROOT=Path(__file__).resolve().parent
report=json.loads((ROOT/'reports/graphics-bootstrap-shaders.json').read_text())
work=(ROOT/report['library']).parent
rows=[]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for row in report['shaders']:
    spirv=work/'spirv'/(row['name']+'.spv')
    glsl=work/(row['name']+'.glsl');dksh=work/(row['name']+'.dksh')
    assert sha(spirv)==row['spirv_sha256']
    commands=[
        [str(ROOT/'build/graphics/host/spirv-to-deko-glsl.exe'),str(spirv),str(glsl)],
        ['C:/devkitPro/tools/bin/uam.exe','-s','vert' if row['stage']==0 else 'frag','-o',str(dksh),str(glsl)]]
    with (work/'logs'/(row['name']+'.module.log')).open('w') as log:
        for command in commands:
            subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
    assert dksh.read_bytes()[:4]==b'DKSH' and dksh.stat().st_size>=32
    rows.append({'name':row['name'],'spirv_sha256':sha(spirv),
                 'glsl':str(glsl.relative_to(ROOT)),'glsl_sha256':sha(glsl),
                 'dksh':str(dksh.relative_to(ROOT)),'dksh_sha256':sha(dksh),'bytes':dksh.stat().st_size})
result={'result':'PASS','entries':len(rows),
        'uam_variant':'installed devkitPro; offline check only; runtime uses SDK patched compiler',
        'runtime_cache_generated':False,'native_switch_execution':'PENDING','shaders':rows}
(ROOT/'reports/bootstrap-dksh-verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({'result':result['result'],'entries':len(rows),'module_bytes':[r['bytes'] for r in rows]}))
