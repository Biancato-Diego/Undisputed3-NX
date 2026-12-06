# Crash and material work in 0.138

The 0.137 Atmosphere report records a User Break with result 2359-0003. Symbolizing against the matching archived ELF places the caller in deko3d memory-block creation, reached from `RenderDk::ObtenerResuelta`. The runtime's final normal report counted 1,394 MB of images, including 263 MB in ordinary textures; the next allocation requested another 32 MB image chunk. This identifies an allocation failure and excessive intermediate-image retention. It does not establish an overclock fault or a simulation exception.

## Resolve lifetime

RGBA4 resolves are retained under a 192 MiB trigger and a 128 MiB collection target. An image is eligible only if every numbered write has a corresponding guest readback, its readback work completed, it was unused for over 120 frames, and no pending presentation or render target depends on it. A missing readback version keeps the image ineligible. The collector runs after completed readbacks have been applied to guest memory. Descriptor and memory reuse use the existing slot fences; no extra GPU wait is introduced by collection. CPU texture checks are invalidated so the next lookup observes the preserved guest bytes.

This is a conservative cache reduction, not a blanket memory cap: GPU-only data remains retained. The 2,182-case host regression exercises the production collector and version/fence/recent-use/dependency guards. A long two-fight console test remains necessary.

## Ring-card material

The new internal capture contains the affected woman's original BC3 albedo and normal map. The albedo decodes to normal skin colors. Its physical base was also present in an earlier 64 × 64 RGBA8 cube-face resolve. The old address-first lookup could return that unrelated image for a 1024 × 1024 BC3 fetch.

Fetch lookup now requires compatible storage formats, including the supported uncompressed aliases. Block-compressed formats cannot be resolve destinations in this renderer and bypass that cache. A 4,100-case host regression reproduces the old collision, tests format combinations and preserves the existing compatible 540p canvas adaptation. No skin tint replacement or character removal is applied. The console's final shaded result still needs verification.

## Remaining problems

**Fighter selection:** the tester identified missing lower legs/feet during the selection animation in captures C1/C2. C1 shows both models ending at a horizontal boundary above the footer; the models extend farther down in C2. The cause is not yet verified, and 0.138 does not contain a targeted fix for this defect. It is tracked separately from submission UI scaling.

The submission minigame's scale, raised/red/white mat object, and reported presentation/background scaling remain unresolved. Captures c1/c2 show fighter selection and c3/c4 show the ring-card woman. They do not show the submission minigame open. Capture it while visible with **ZL + ZR + Plus + X**, and preserve the complete `capturas-0.138` directory. An ordinary screenshot alone cannot identify its draw/material state.

The latest pre-crash normal ten-second report was 37.1 FPS with 22.15 ms of GPU work per frame. This is an interval, not a whole-fight average or a matched comparison to earlier clocks/settings. No 0.138 FPS, battery target or complete visual fix is claimed.
