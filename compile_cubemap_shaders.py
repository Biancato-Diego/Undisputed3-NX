"""Fix the two real title shaders with three cube operations in a two-entry array."""
from pathlib import Path
import concurrent.futures,hashlib,json,re,shutil,subprocess
from check_manual_vfetch import entries
ROOT=Path(__file__).resolve().parent
WORK=ROOT/'build/graphics/cubemap-0.73'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,log,expected=0):
    with log.open('w',encoding='utf-8') as out:p=subprocess.run(list(map(str,args)),stdout=out,stderr=subprocess.STDOUT)
    assert p.returncode==expected,(args,log,p.returncode)

def size_cube_array(text):
    count=len(re.findall(r'= cube\(',text))
    assert count<=32
    return text.replace('float3 cubeMapDirections[2];',f'float3 cubeMapDirections[{max(2,count)}];'),count

def main():
    WORK.mkdir(parents=True,exist_ok=True)
    for d in ['containers','spirv','hlsl','checks']:(WORK/d).mkdir(exist_ok=True)
    snapshot=ROOT/'reports/graphics-shader-compilation-0.72.json'
    if not snapshot.exists():shutil.copyfile(ROOT/'reports/graphics-shader-compilation.json',snapshot)
    report=json.loads(snapshot.read_text());old=entries(ROOT/report['library']['file'])
    assert sha(ROOT/report['library']['file'])==report['library']['sha256']
    exe=ROOT/'build/graphics/manual-vfetch-0.72/host/spirv-to-deko-glsl.exe'
    dxc=Path(report['dxc']);validator=Path(report['validator']);uam=Path('C:/devkitPro/tools/bin/uam.exe')
    eligible=[r for r in report['shaders'] if r['status']=='validated_spirv'];changes=[]
    for row in eligible:
        original=ROOT/row['file'];target=WORK/'spirv'/original.name
        assert sha(original)==row['spirv_sha256']
        shutil.copyfile(ROOT/row['container'],WORK/'containers'/Path(row['container']).name)
        hlsl=ROOT/'build/graphics/shaders-cb48fb72849eb3d3/hlsl'/(original.stem+'.hlsl')
        text,count=size_cube_array(hlsl.read_text(encoding='utf-8'))
        if count>2:changes.append((row,original,target,text,count))
        else:shutil.copyfile(original,target)
        row['file']=target.relative_to(ROOT).as_posix()
    assert len(changes)==2 and all(x[4]==3 for x in changes)
    def compile_one(item):
        row,original,target,text,count=item;name=target.stem
        before=WORK/'checks'/(name+'.before.glsl')
        run([exe,original,before],before.with_suffix('.cross.log'))
        run([uam,'-s','frag','-o',before.with_suffix('.dksh'),before],before.with_suffix('.uam.log'),expected=1)
        assert 'array index must be < 2' in before.with_suffix('.uam.log').read_text()
        hlsl=WORK/'hlsl'/(name+'.hlsl');hlsl.write_text(text,encoding='utf-8')
        run([dxc,'-spirv','-T','ps_6_6','-E','main','-HV','2021','-fspv-target-env=vulkan1.2',
             '-fvk-use-dx-layout','-Werror=parameter-usage','-Fo',target,hlsl],hlsl.with_suffix('.dxc.log'))
        run([validator,'--target-env','vulkan1.2','--scalar-block-layout',target],hlsl.with_suffix('.val.log'))
        after=WORK/'checks'/(name+'.after.glsl');dksh=after.with_suffix('.dksh')
        run([exe,target,after],after.with_suffix('.cross.log'))
        run([uam,'-s','frag','-o',dksh,after],after.with_suffix('.uam.log'))
        assert dksh.read_bytes()[:4]==b'DKSH'
        row.update(spirv_sha256=sha(target),spirv_bytes=target.stat().st_size,hlsl_sha256=sha(hlsl),cube_capacity=count)
        return dict(shader=name,cube_operations=count,before_array_overflow_reproduced=True,
                    after_spirv_glsl_dksh_passed=True,spirv_sha256=sha(target),dksh_sha256=sha(dksh))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:compiled=list(pool.map(compile_one,changes))
    pending=WORK/'ufc3_shaders.pending.dslib';library=WORK/'ufc3_shaders.dslib'
    if pending.exists():pending.unlink()
    run([ROOT/'build/graphics/host/pack-shaders.exe',WORK/'containers',WORK/'spirv',pending],WORK/'pack.log')
    pending.replace(library);new=entries(library)
    assert len(new)==len(old)==535 and all(a[:2]==b[:2] for a,b in zip(old,new))
    indexes=[i for i,(a,b) in enumerate(zip(old,new)) if a[2]!=b[2]];assert indexes==[136,334]
    report['library']=dict(file=library.relative_to(ROOT).as_posix(),bytes=library.stat().st_size,sha256=sha(library))
    report['work']=WORK.relative_to(ROOT).as_posix();report['cube_array_fix']=dict(version='0.73.0',shaders=compiled)
    (ROOT/'reports/graphics-shader-compilation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    result=dict(result='PASS',version='0.73.0',shaders=compiled,library=report['library'],
                changed_library_indexes=indexes,unchanged_spirv_from_0_72=533,
                original_containers_byte_preserved=535,hardware_render_verified=False)
    (ROOT/'reports/cubemap-shader-verification-0.73.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
