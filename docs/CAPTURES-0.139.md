# Diagnostic captures in 0.139

## Recording

Use **ZL + ZR + Plus + X** while the problem is visible. The existing FPS HUD remains in the upper-left corner. The capture notice appears below it, even if the FPS display is disabled. It reports queued, recording, saved, or file error; wait for **SALVA / SAVED** before another capture or closing the software.

Manual captures no longer stop at four. A pending request waits for the prior image readbacks to finish. A held chord is latched and does not continuously capture frames. Automatic legacy captures remain bounded to four. Each launch creates `sdmc:/switch/ufc3/capturas-0.139/sessao-.../` so files from separate sessions are not mixed.

Capture the selection animation when lower legs disappear, the submission minigame while it is open, and the mat object while visible. Copy/zip the **complete session directory**, including the binary object archives. Capturing can briefly pause gameplay and must not be used as a normal FPS benchmark.

## Files and limits

- `draws_cN.txt`: draw IDs, shader/material data, requested and effective clipping, window offsets and surface information. Object records link to archive offsets.
- `objetos_cN.bin`: main-view depth-tested geometry data, including raw validated vertex/index ranges, vertex input declarations, patched vertex microcode, VS/PS constants, fetch constants, boolean/loop data, viewport, NDC transform and effective scissor. This is diagnostic game data; keep it private rather than committing it to the public source tree.
- `antes_interface_cN.ppm`, when available: the main 3D image before a known UI shader starts drawing. Existing intermediate/final PPM images are also saved.
- NPC-specific original texture inputs remain available when the existing capture conditions match.

An object archive is streamed to disk with no full-scene RAM copy. Its limit is **64 MiB per capture**, **8 MiB per record**, and **2,048 records**. Omitted records and file failures appear in the trace. The image staging pool retains its fixed capacity and original GPU-fence lifetime. Manual batches serialize until readbacks drain. Captured images are diagnostic thumbnails, not full-resolution screenshots.

The object IDs are renderer draw identifiers, not original asset names. They provide geometry/material evidence for tracing the mat artifact; they do not automatically label a particular draw as the bubble.

## Local analysis

Run `python analyze_captured_objects.py PATH_TO_SESSION` to create `indice-objetos.json`. The parser validates record/chunk lengths and indexes draw IDs, shader IDs, vertex ranges, stream physical addresses, viewport/scissor data and data hashes. It reads diagnostic data without executing it.

OBJ1 archives contain little-endian records: four u32 values (magic `0x314A424F`, record size, metadata word count, chunk count), metadata words, then chunks of u32 tag/u32 byte length/raw payload. Metadata words 0-14 identify the draw, shader IDs, primitive, element count, vertex range, index mode/endian/restart/offset, stream count and attribute count. Each stream adds eight words: slot, stride, endian, packed-17 flag, signed flag, integer flag, packed vertex count, and guest physical source address.

Chunk tags: 1 VS constants; 2 PS constants; 3 fetch constants; 4 boolean/loop data; 5 patched VS microcode; 6 GPU registers 0x2000-0x23FF; 7 native vertex attribute declarations; 8 original indices; 9 viewport (six floats); 10 NDC transform (four floats); 11 effective scissor (four u32); 0x100+n vertex stream n. Raw vertex and index byte order is described in metadata.

## Verification limits

The host regression exercises manual requests beyond four, busy-readback admission, archive round trips, size limits, errors and malformed input. It also checks capture-status placement and verifies that the existing FPS geometry function is unchanged. Native compilation is required for release. The actual Switch copy/render path and these visual defects still require device confirmation; this update does not claim to fix them.
