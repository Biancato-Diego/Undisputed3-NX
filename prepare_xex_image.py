"""Prepare a local reference image and metadata from the user's known XEX."""
import hashlib
import json
import re
import struct
from pathlib import Path
from Crypto.Cipher import AES

root = Path(__file__).resolve().parent
xex = root / 'private/game/default.xex'
data = xex.read_bytes()
digest = hashlib.sha256(data).hexdigest()
if digest != '39fb34cb7c42526469e85e2a1068a34eeddcb82abcd85e0937fc35b8b363d8e8':
    raise SystemExit('XEX differs from the generated game code')
be = lambda offset: struct.unpack_from('>I', data, offset)[0]
options = dict(struct.unpack_from('>II', data, 24 + i * 8) for i in range(be(20)))
fmt = options[0x3ff]
encryption, compression = struct.unpack_from('>HH', data, fmt + 4)
if (encryption, compression) != (1, 1): raise SystemExit('Expected encrypted/basic XEX')
security = be(16)
image_size = be(security + 4)
base = options[0x10201]
entry = options[0x10100]
sdk_source = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/system/xex_module.cpp'
source_text = sdk_source.read_text()
declaration = re.search(r'static const uint8_t xe_xex2_retail_key\[16\]\s*=\s*\{[^}]+\};', source_text).group()
key = bytes(int(x, 16) for x in re.findall(r'0x([0-9A-Fa-f]{2})', declaration))
session = AES.new(key, AES.MODE_CBC, iv=bytes(16)).decrypt(data[security + 0x150:security + 0x160])
payload = AES.new(session, AES.MODE_CBC, iv=bytes(16)).decrypt(data[be(8):])
image = bytearray(image_size)
input_offset = output_offset = 0
blocks = []
for i in range((be(fmt) - 8) // 8):
    data_size, zero_size = struct.unpack_from('>II', data, fmt + 8 + i * 8)
    if input_offset + data_size > len(payload) or output_offset + data_size + zero_size > len(image):
        raise SystemExit('Invalid block range')
    image[output_offset:output_offset + data_size] = payload[input_offset:input_offset + data_size]
    input_offset += data_size
    output_offset += data_size + zero_size
    blocks.append({'data': data_size, 'zero': zero_size})
if input_offset != len(payload) or ((output_offset + 0xffff) & ~0xffff) != image_size:
    raise SystemExit('Block totals or 64 KiB image alignment mismatch')
if image[:2] != b'MZ': raise SystemExit('Decoded DOS header missing')
pe = struct.unpack_from('<I', image, 0x3c)[0]
if image[pe:pe + 4] != b'PE\0\0': raise SystemExit('Decoded PE header missing')
if image[0x82B4E130 - base:0x82B4E130 - base + 8] != bytes.fromhex('386000004e800020'):
    raise SystemExit('Decoded PPC instructions differ from the linked bootstrap function')
image_digest = hashlib.sha256(image).hexdigest()
private = root / 'game/local-image'
private.mkdir(parents=True, exist_ok=True)
(private / 'ufc3-image.bin').write_bytes(image)
header = root / 'sdk-overlay-src/xex_image_reference.h'
header.write_text('// Local XEX reference; retail key declaration retained from the BSD-licensed SDK.\n'
    '#pragma once\n#include <cstdint>\n' + declaration + '\n'
    f'inline constexpr const char kExpectedXexSha256[] = "{digest}";\n'
    f'inline constexpr const char kExpectedImageSha256[] = "{image_digest}";\n'
    f'inline constexpr uint32_t kExpectedImageBase = 0x{base:08X};\n'
    f'inline constexpr uint32_t kExpectedImageEntry = 0x{entry:08X};\n'
    f'inline constexpr uint32_t kExpectedImageSize = 0x{image_size:08X};\n', encoding='utf-8')
report = {'xex_sha256': digest, 'decoded_image_sha256': image_digest, 'image_size': image_size,
          'image_base': f'{base:08X}', 'entry': f'{entry:08X}', 'blocks': blocks,
          'pe_machine': f'{struct.unpack_from("<H", image, pe + 4)[0]:04X}',
          'trailing_zero_padding': image_size - output_offset,
          'bootstrap_ppc_instructions_match': True}
(root / 'reports/xex-image-reference.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
