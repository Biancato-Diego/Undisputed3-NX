# Snapshot 0.140: renderer input corrections

## Vertex texture data

Vertex and pixel shaders have separate sampler bindings. The XDK shader convention maps vertex sampler sN to physical texture fetch 16+N, unless a directly matching binding is present. The renderer previously used N as the physical fetch address for both stages.

The fix derives a mapping once from scheduled Xenos texture-fetch instructions and caches it with shader metadata. It ignores ALU words that happen to resemble texture instructions. Pixel sampler routing is unchanged. No replacement game shader library is required.

In capture C2, 150 particle draws were receiving a 128 x 128 BC3 color texture from fetch 0 instead of a 64 x 24 floating-point particle map from fetch 16. The offline regression reproduced that mismatch and verified the corrected source for 172 draws across the supplied captures. This is a concrete input error, but the raised object on the mat has not yet been confirmed absent on Switch. No unrecognized draw is hidden.

## Fighter-selection preview

The captured 540p split preview projected the lowest model vertices to approximately y=634, below the 540-pixel viewport. A narrowly matched preview-camera adjustment fits those vertices above y=448, leaving room for the footer. The host test covered 1,287 captured camera states and checked 90 projected pose draws. This adjustment does not change combat cameras, UI shaders or native 720p.

## Packed vector UI

Shader 443 directly decodes packed clip-space positions and has no pixel-projection constant buffer. Applying the pixel-coordinate 540p correction to this path scaled it twice. The extra correction is removed only for that shader; the separate pixel-coordinate and backdrop guards remain.

An offline GPU test ran the original vertex shader over 475 grid vertices at 540p and 720p. Maximum position error was below 0.001 pixel. The submission minigame and other Flash/vector displays still require console image comparison.

## Validation limits

These are local development checks, not confirmation that a clean public checkout builds. The Switch appearance, long-session stability, FPS and battery consumption of this update remain unmeasured. Ring-card material variants and the mat artifact remain regression cases. The existing FSR 1 pipeline and FPS HUD are retained.

## Publication policy

The README's “What changed in snapshot” section covers only the newest snapshot. Keep only the latest published release and its immediately preceding release on GitHub; preserve Git tags and source history. Complete and verify the replacement release before retiring older release entries. Local packages and game files are not part of this cleanup.
