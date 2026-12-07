"""Check the actual 0.140 text/sprite mismatch and production routing repair."""
from pathlib import Path
import hashlib,json,re

root=Path(__file__).resolve().parent
folder=root/'reports/hardware-0.140'
captures=[];total=0
for capture in (1,2,3):
    text=sprites=0
    for line in (folder/f'draws_c{capture}.txt').read_text().splitlines():
        if not line.startswith('  d ') or 'vp 0,0 960x540 ' not in line:continue
        match=re.search(r'VS n(\d+).*?ndc=([^ ]+)',line)
        if not match:continue
        vs=int(match[1]);ndc=list(map(float,match[2].split(',')))
        if vs==443:
            assert ndc==[1,1,0,0]
            text+=1
        elif vs in (490,534) and abs(ndc[0]-4/3)<0.00001:
            assert abs(ndc[1]-4/3)<0.00001 and abs(ndc[2]-1/3)<0.00001 and abs(ndc[3]+1/3)<0.00001
            sprites+=1
    assert text and sprites,(capture,text,sprites)
    total+=text;captures.append(dict(id=capture,text_draws=text,pixel_sprite_draws=sprites))

draw=(root/'game/ports/switch/graphics/dibujos.cpp').read_text()
generator=(root/'prepare_switch_graphics.py').read_text()
ui=(root/'game/ports/switch/graphics/ui_canvas.inc').read_text()
assert 'ufc3::gpu::ui_canvas::Correct(p.vs->numero,r+kRegConstantesVs,viewport,ndc);' in draw
assert '}else if(vs!=443)return false;' in ui
assert 'portrait::Fit(' not in draw and 'import prepare_portrait_canvas' not in generator
assert 'vertex_texture_fetches.at(InfoDe(*p.vs).huella)[slot]' in draw
mapping=root/'game/ports/switch/graphics/vertex_texture_fetch.inc'
previous=json.loads((root/'reports/vertex-texture-fetch-host-0.140.json').read_text())
assert hashlib.sha256(mapping.read_bytes()).hexdigest()==previous['source_sha256']

result=dict(result='PASS',captured_text_draws=total,captures=captures,
    old_text_and_sprite_transform_mismatch_reproduced=True,text_and_sprite_basis_matches=True,
    partial_live_portrait_fit_removed=True,particle_mapping_retained=True,
    ui_source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/ui_canvas.inc').read_bytes()).hexdigest(),
    generated_draw_source_sha256=hashlib.sha256((root/'game/ports/switch/graphics/dibujos.cpp').read_bytes()).hexdigest(),
    switch_image_verified=False,full_preview_feet_fixed=False)
(root/'reports/ui-scale-regression-host-0.150.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
