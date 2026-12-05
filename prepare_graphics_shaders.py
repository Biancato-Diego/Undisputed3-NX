"""Extract bounded Xenos shader containers from the user's decoded image and assets."""
import argparse
import hashlib
import json
import mmap
import struct
from pathlib import Path

root = Path(__file__).resolve().parent
image = root / 'game/local-image/ufc3-image.bin'
image_sha256 = 'fedb383041aaeedd6c7c1a251375c19a5e0e3263b0dc295230b66b4acdeb5296'
signature = b'\x10\x2A\x11'


def scan(source):
    """Yield complete 2008-format containers with valid virtual/physical bounds."""
    with source.open('rb') as stream:
        if source.stat().st_size < 36:
            return
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as contents:
            position = 0
            while (offset := contents.find(signature, position)) >= 0:
                position = offset + 4
                if offset + 36 > len(contents) or contents[offset + 3] not in (0, 1):
                    continue
                vertices = contents[offset + 3] == 1
                virtual, physical = struct.unpack_from('>II', contents, offset + 4)
                total = virtual + physical
                if total < 36 or total > 4 * 1024 * 1024 or offset + total > len(contents):
                    continue
                header = struct.unpack_from('>I', contents, offset + 24)[0]
                if header < 28 or header + (36 if vertices else 32) > virtual:
                    continue
                microcode_offset, microcode_bytes = struct.unpack_from('>II', contents, offset + header)
                if not microcode_bytes or microcode_bytes % 4 or microcode_offset + microcode_bytes > physical:
                    continue
                container = contents[offset:offset + total]
                yield offset, vertices, virtual, physical, microcode_bytes, container


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, help='also scan an extracted game folder')
    args = parser.parse_args()
    if hashlib.sha256(image.read_bytes()).hexdigest() != image_sha256:
        raise SystemExit('Unexpected decoded UFC3 image')
    destination = root / 'game/graphics-shaders/containers'
    destination.mkdir(parents=True, exist_ok=True)
    sources = [image]
    if args.assets:
        sources.extend(sorted(path for path in args.assets.rglob('*')
                              if path.is_file() and path.suffix.lower() != '.xex'))
    shaders = {}
    occurrences = 0
    for source in sources:
        for offset, vertices, virtual, physical, microcode_bytes, container in scan(source):
            occurrences += 1
            checksum = hashlib.sha256(container).hexdigest()
            if checksum not in shaders:
                name = ('vs_' if vertices else 'ps_') + checksum + '.bin'
                target = destination / name
                if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != checksum:
                    target.write_bytes(container)
                shaders[checksum] = {'stage': 'vertex' if vertices else 'pixel', 'sha256': checksum,
                                     'file': target.relative_to(root).as_posix(),
                                     'virtual_bytes': virtual, 'physical_bytes': physical,
                                     'microcode_bytes': microcode_bytes, 'locations': []}
            shaders[checksum]['locations'].append({'source': str(source.resolve()), 'offset': offset})
    report = {'image_sha256': image_sha256, 'files_scanned': len(sources), 'occurrences': occurrences,
              'unique_containers': len(shaders),
              'vertex_containers': sum(row['stage'] == 'vertex' for row in shaders.values()),
              'pixel_containers': sum(row['stage'] == 'pixel' for row in shaders.values()),
              'container_bounds_checked': True, 'translated_to_switch': False,
              'coverage_complete': False, 'hardware_frame_rendered': False,
              'containers': list(shaders.values())}
    (root / 'reports/graphics-shader-inventory.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f'Extracted {len(shaders)} unique shader containers from {len(sources)} local files', flush=True)


if __name__ == '__main__':
    main()
