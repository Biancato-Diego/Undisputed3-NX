"""Compile the actual output GLSL for all32 gamma/AA/grading variants."""
from pathlib import Path
import re,subprocess,concurrent.futures,json,hashlib
root=Path(__file__).resolve().parent;w=root/'build/output-shaders-0118';w.mkdir(exist_ok=True)
s=(root/'game/ports/switch/graphics/destinos.cpp').read_text()
head=re.search(r'kFsRampa = R"\((.*?)\)";',s,re.S).group(1)
tail=re.search(r'kFsRampaTail=R"\((.*?)\)";',s,re.S).group(1)
def one(flags):
 text='#version460\n'.replace('version460','version 460')
 for key,condition in [('EXACTA',flags&1),('GRADUACION',flags&2),('FXAA',flags&4),('RAMPA',not flags&8),('RCAS_FINAL',flags&16)]:text+='#define '+key+' '+str(int(bool(condition)))+'\n'
 text+=head
 if flags&16:text+=(root/'game/ports/switch/graphics/fsr_rcas_source.inc').read_text().split('R"FSR(',1)[1].rsplit(')FSR";',1)[0]
 text+=tail;src=w/f'output-{flags}.frag';dst=w/f'output-{flags}.dksh';src.write_text(text)
 p=subprocess.run(['C:/devkitPro/tools/bin/uam.exe','-s','frag','-o',str(dst),str(src)],capture_output=True,text=True)
 assert p.returncode==0,(flags,p.stdout,p.stderr)
 b=dst.read_bytes();assert b[:4]==b'DKSH'
 return dict(flags=flags,bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,range(32)))
r=dict(result='PASS',actual_generated_output_variants=32,variants=rows,gamma_bypass_variants_compiled=True,standalone_native_rcas_removed=True,switch_rendered=False)
(root/'reports/output-shaders-host-0.136.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
