"""Reject stale allocator code in the final ELF, before emitting an NRO.

Compare function bytes with the current compiled object, masking only ELF
relocation sites whose instruction operands the linker is allowed to change.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--elf', type=Path, default=root / 'build/kernel-core/kernel-probe.elf')
parser.add_argument('--report', type=Path, default=root / 'reports/linked-memory-verification.json')
args = parser.parse_args()

class Elf:
    def __init__(self, path):
        self.data = path.read_bytes()
        if self.data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', self.data, 18)[0] != 183:
            raise SystemExit('Expected ELF64 AArch64 input: ' + str(path))
        self.kind = struct.unpack_from('<H', self.data, 16)[0]
        shoff = struct.unpack_from('<Q', self.data, 40)[0]
        entsize, count = struct.unpack_from('<HH', self.data, 58)
        self.sections = [struct.unpack_from('<IIQQQQIIQQ', self.data, shoff + i * entsize) for i in range(count)]
        self.symbols = {}
        for index, section in enumerate(self.sections):
            if section[1] != 2: continue
            strings = self.sections[section[6]]
            names = self.data[strings[4]:strings[4]+strings[5]]
            for pos in range(section[4], section[4] + section[5], section[9]):
                name, info, other, target, value, size = struct.unpack_from('<IBBHQQ', self.data, pos)
                if (info & 15) != 2 or not target or target >= len(self.sections) or not size: continue
                name = names[name:names.find(b'\0', name)].decode('utf-8')
                self.symbols[name] = (target, value, size)

    def function(self, name):
        section_index, value, size = self.symbols[name]
        section = self.sections[section_index]
        offset = value if self.kind == 1 else value - section[3]
        begin = section[4] + offset
        return self.data[begin:begin+size]

    def relocation_mask(self, name):
        target, value, size = self.symbols[name]
        mask = bytearray(size)
        for section in self.sections:
            if section[1] != 4 or section[7] != target: continue
            for pos in range(section[4], section[4] + section[5], section[9]):
                address, info, addend = struct.unpack_from('<QQq', self.data, pos)
                if value <= address < value + size:
                    # AArch64 text relocation operands occupy one 32-bit
                    # instruction; ABS64/PREL64 literals occupy eight bytes.
                    width = 8 if (info & 0xFFFFFFFF) in (257, 260) else 4
                    for i in range(address-value, min(address-value+width, size)): mask[i] = 1
        return mask

source = root / 'sdk-overlay-src/xmemory_switch.cpp'
object_path = root / 'build/kernel-core/xmemory_switch.o'
rows = json.loads((root / 'reports/kernel-core-compile.json').read_text())
providers = [r for r in rows if Path(r['source']).stem == 'xmemory_switch']
if len(providers) != 1 or providers[0]['returncode']:
    raise SystemExit('Current memory source not present in successful kernel compile inputs')
obj, linked = Elf(object_path), Elf(args.elf)
items = []
for fragment in ('BaseHeap10AllocRangeE', 'PhysicalHeap10AllocRangeE'):
    names = [name for name in obj.symbols if fragment in name and not name.endswith('.cold')]
    if len(names) != 1: raise SystemExit('Unexpected allocator symbol inventory: ' + fragment)
    name = names[0]
    original = obj.function(name)
    actual = linked.function(name) if name in linked.symbols else b''
    mask = obj.relocation_mask(name)
    checked = sum(not x for x in mask)
    matches = len(original) == len(actual) and checked >= len(original) // 2 and all(
        mask[i] or a == b for i, (a, b) in enumerate(zip(original, actual)))
    items.append({'symbol': name, 'object_bytes': len(original), 'linked_bytes': len(actual),
                  'nonrelocated_bytes_checked': checked, 'matches_current_object': matches})
result = {'result': 'PASS' if all(x['matches_current_object'] for x in items) else 'FAIL',
          'source': str(source.relative_to(root)), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
          'object': str(object_path.relative_to(root)), 'object_sha256': hashlib.sha256(object_path.read_bytes()).hexdigest(),
          'elf': str(args.elf), 'functions': items,
          'purpose': 'Final allocator code must come from current source, never the 0.5 baseline object'}
args.report.write_text(json.dumps(result, indent=2), encoding='utf-8')
print('Linked memory provider verification: ' + result['result'])
if result['result'] != 'PASS': raise SystemExit('Final ELF contains a stale or different allocator implementation')
