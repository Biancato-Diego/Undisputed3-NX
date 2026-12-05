"""Keep the engine's default cameras and viewport records at its selected canvas.
Only literal dimensions change; retain the original control flow and every call.
The immutable generated CPU sources/archive are never edited.
"""
from pathlib import Path
import re,json,hashlib
root=Path(__file__).resolve().parent
rows=[];parts=['// Generated local overrides: only default 1280/720 literals change.']
for unit,address,expected in [(202,'82CD3328',2),(259,'82E828F0',2),(279,'82CC4658',2)]:
 source=root/f'game/generated/default/ufc3_recomp.{unit}.cpp';text=source.read_text()
 a=text.index(f'DEFINE_REX_FUNC(sub_{address})');b=text.find('\nDEFINE_REX_FUNC(',a+1)
 body=text[a:b if b>=0 else len(text)].rstrip()
 pattern=r'ctx\.(r\d+)\.s64 = (1280|720);'
 matches=re.findall(pattern,body);assert len(matches)==expected,(address,matches)
 changed=re.sub(pattern,lambda m:f'ctx.{m[1]}.u64 = ufc3::gpu::video::{"Width" if m[2]=="1280" else "Height"}();',body)
 changed=changed.replace(f'DEFINE_REX_FUNC(sub_{address})',f'extern "C" REX_FUNC(sub_{address})',1)
 # The constructor overwrites its default rectangles with dimensions supplied
 # by its caller. Correct this exact full-screen pair before those writes.
 adjustment='\n\tif (ctx.r30.u32 == 1280 && ctx.r27.u32 == 720) { ctx.r30.u64 = ufc3::gpu::video::Width(); ctx.r27.u64 = ufc3::gpu::video::Height(); }'
 anchor='\tsub_82F02D70(ctx, base);'
 if address=='82CC4658':
  assert changed.count(anchor)==1
  changed=changed.replace(anchor,anchor+adjustment)
 # Reversal must reconstruct the original function byte for byte.
 reverse=changed.replace(f'extern "C" REX_FUNC(sub_{address})',f'DEFINE_REX_FUNC(sub_{address})',1)
 if address=='82CC4658':reverse=reverse.replace(adjustment,'')
 reverse=re.sub(r'ctx\.(r\d+)\.u64 = ufc3::gpu::video::(Width|Height)\(\);',lambda m:f'ctx.{m[1]}.s64 = {1280 if m[2]=="Width" else 720};',reverse)
 assert reverse==body
 rows.append(dict(address=address,source=source.relative_to(root).as_posix(),original_function_sha256=hashlib.sha256(body.encode()).hexdigest(),dimension_literals_changed=expected,caller_fullscreen_pair_normalized=address=='82CC4658',non_dimension_instructions_unchanged=True))
 parts.append(changed)
declarations=sorted(set(re.findall(r'\b((?:sub_[0-9A-F]{8}|__(?:save|rest)gprlr_\d+))\(ctx, base\)', '\n'.join(parts))))
parts.insert(1,'\n'.join('REX_EXTERN('+name+');' for name in declarations))
p=root/'game/ports/switch/graphics/canvas_rectangles.inc';new='\n\n'.join(parts)+'\n'
if not p.exists() or p.read_text()!=new:p.write_text(new)
(root/'reports/canvas-rectangles-codegen.json').write_text(json.dumps(dict(result='PASS',overrides=rows,source_sha256=hashlib.sha256(p.read_bytes()).hexdigest()),indent=2))
