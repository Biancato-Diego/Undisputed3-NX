"""Apply fetch exponent and unsigned-biased modes after sampling.

Signed reinterpretation mode 1 remains unsupported: it must happen before
filtering. Gamma remains handled by the existing host texture view.
"""
import re

MARKER = '// UFC3 texture result ABI (biased channels and signed exponent).'


def patch(text):
    if MARKER in text:
        return text
    slots = {m[1]: int(m[2]) for m in re.finditer(
        r'#define (\w+)_InvTamano float2\(DS_COMPARTIDA_FLOAT\((\d+)\)', text)}
    slots = {name: (offset - 360) // 8 for name, offset in slots.items()}
    assert all(0 <= slot < 32 for slot in slots.values())
    pattern = re.compile(r'\b(tfetch2D|tfetch3D|tfetchCube|tfetch2DSombra|tfetch2DSombraMin)\((\w+)_Texture(?:2D|3D|Cube)DescriptorIndex,')
    calls = list(pattern.finditer(text))
    used = set()
    for match in reversed(calls):
        name = match[2]
        assert name in slots, name
        slot = slots[name]
        used.add(slot)
        level = 1
        cursor = text.index('(', match.start()) + 1
        while level:
            if text[cursor] == '(':
                level += 1
            elif text[cursor] == ')':
                level -= 1
            cursor += 1
        text = text[:match.start()] + f'ufc3FetchResult{slot}(' + text[match.start():cursor] + ')' + text[cursor:]
    if not used:
        return text
    text = re.sub(r'struct NfsmwBloqueCompartidas \{ float4 v\[(?:31|32)\]; \};',
                  'struct NfsmwBloqueCompartidas { float4 v[48]; };', text)
    assert 'struct NfsmwBloqueCompartidas { float4 v[48]; };' in text
    helpers = MARKER + '\n'
    for slot in sorted(used):
        helpers += f'float4 ufc3FetchResult{slot}(float4 value) {{\n'
        helpers += f'    uint modes = asuint(g_UboCompartidas.v[{(128+slot)//4}].{"xyzw"[slot%4]});\n'
        for channel, letter in enumerate('xyzw'):
            helpers += f'    value.{letter} = ((modes >> {channel*2}) & 3u) == 2u ? value.{letter} * 2.0 - 1.0 : value.{letter};\n'
        helpers += '    int exponent = int(modes << 10) >> 26;\n'
        helpers += '    return value * exp2(float(exponent));\n}\n'
    at = text.index('void main(')
    return text[:at] + helpers + text[at:]
