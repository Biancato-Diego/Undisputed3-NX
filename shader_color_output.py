"""Match the renderer's color exponent ABI without changing title instructions.

This is an unreleased shader-library candidate. Compilation is not a claim that
the Switch's red skin or missing scene has been visually fixed.
"""
import re

MARKER = '// UFC3 color output ABI: scale after the title shader and alpha test.'


def patch(text):
    if MARKER in text:
        return text
    # The renderer uploads exponent factors at bytes 496..508. The old common
    # block ended at byte 496, before all four factors.
    shared = re.search(r'struct NfsmwBloqueCompartidas \{ float4 v\[(31|32|48)\]; \};', text)
    assert shared
    if int(shared[1]) < 32:
        text = text[:shared.start()] + 'struct NfsmwBloqueCompartidas { float4 v[32]; };' + text[shared.end():]
    start = re.search(r'\bvoid main\s*\(', text)
    assert start
    signature_end = text.index(')\n{', start.start())
    signature = text[start.start():signature_end + 1]
    parameters = signature[signature.index('(') + 1:-1]
    names = []
    outputs = []
    for parameter in parameters.split(','):
        m = re.fullmatch(r'\s*(?:(in|out|inout)\s+)?(float[1-4]?|bool|uint)\s+(\w+)\s*:\s*(\w+)\s*', parameter)
        assert m, parameter
        direction, kind, name, semantic = m.groups()
        names.append(name)
        target = re.fullmatch(r'SV_Target([0-3])', semantic)
        if target:
            assert direction == 'out' and kind == 'float4'
            outputs.append((name, int(target[1])))
    assert outputs, 'color patch must only be applied to pixel shaders with color exports'
    text = text[:start.start()] + text[start.start():].replace('void main', 'void ufc3_title_main', 1)
    wrapper = '\n' + MARKER + '\n' + signature + '\n{\n'
    wrapper += '\tufc3_title_main(' + ', '.join(names) + ');\n'
    for name, target in outputs:
        wrapper += f'\t{name} *= g_UboCompartidas.v[31].{"xyzw"[target]};\n'
    return text + wrapper + '}\n'
