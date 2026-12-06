# Current update: 0.141

This candidate repairs the 0.140 text/sprite coordinate mismatch and removes the partial preview-camera fit. The raised mat artifact was confirmed absent by the tester in 0.140; its vertex-texture correction is retained. See [BUGFIXES-0.141.md](BUGFIXES-0.141.md). Console validation of the interface repair is pending. Complete fighter-foot framing remains open.

# Current diagnostic update: 0.139

Manual capture admission, session isolation, status feedback, object geometry archives and pre-UI snapshots have been added. The existing FPS counter is preserved. No confirmed fix for selection leg clipping, the submission minigame or the mat object is claimed. See [CAPTURES-0.139.md](CAPTURES-0.139.md).

Selection animation update: lower-leg/foot clipping is visible in the supplied C1/C2 frames and remains unresolved. Its cause is not verified; see [BUGFIXES-0.138.md](BUGFIXES-0.138.md).

# 0.138 update

The 0.138 runtime adds guest-mirrored resolve retirement and storage-format checks for texture address reuse. The reported fatal allocation and captured ring-card albedo collision have corresponding host regressions. Console confirmation is pending; submission UI scaling and the mat object remain unresolved. See [BUGFIXES-0.138.md](BUGFIXES-0.138.md).

# Snapshot 0.137 status

## Architecture

The title's CPU code is recompiled locally to ARM64. Xbox 360 GPU operations are still interpreted/adapted by the deko3d renderer. Static recompilation does not remove that cost. Asynchronous presentation uses fences and bounded queues; it is not a complete decoupling of original simulation and rendering.

FSR 1 upscales a smaller source to 720p output. Native-resolution rendering bypasses the upscaler. The original game HUD remains in the upscaled source, while the diagnostic menu and FPS counter are drawn at output resolution.

## Latest material optimization

Snapshot 0.136 allows equivalent specializations for 34 shaders whose alpha-test operand is uniform. The specialization is selected only when the comparison passes for the entire material. Original depth/stencil state, per-pixel transparency, failing comparisons, unknown shaders, and exceptional values are preserved.

The patched runtime compiler prepares eligible variants in the background and retains the original shader until a variant is ready. Shader 527 was excluded because host pixel comparisons were inconsistent. No new stock-UAM offline material payloads are shipped in this snapshot.

## Validation boundaries

In the original local development workspace, the 0.136 build and 38 verification programs passed, including:

- 426,532 material-predicate checks.
- 3,305 asynchronous-selection checks.
- 36 host pixel comparisons covering three skin shaders.

These checks do not measure Switch performance and do not validate a build from a clean public clone. Private build reports and game-derived inputs are not included. Console performance gains from 0.136 remain unmeasured.

Recent preceding tests reported approximately 35–41 FPS in combat. The latest higher-clock session used CPU 2300 MHz, GPU 960 MHz, and memory 1900 MHz, with both 540p and 720p tested. Recent heavy-scene GPU samples were generally around 21–23 ms; sampled FSR preparation and output commonly added roughly 3–4 ms. Profiling changes execution behavior, especially when individual draws are serialized, so these figures are observations rather than a universal frame-time breakdown.

## Open issues

- Combat performance and handheld power consumption remain above the desired frame-time/power budgets.
- Intermittent green-face/dark-body materials on a UFC ring-card character remain unresolved across all variants.
- A small raised/red mat artifact can appear before any strike; its origin is unconfirmed.
- Low-resolution menus, video backgrounds, and replay transitions need regression testing.
- Commentary stutter and presentation/judges' announcement stalls have been reported.
- Historical fight-start, get-up, CPU-versus-CPU, and post-fight failures remain regression-test cases; not all have been reproduced on this snapshot.
- Career, tournaments, character creation, tutorials, and extended sessions are not comprehensively validated.

Do not mark these issues or modes as fixed or fully supported without a corresponding console test. FPS display reports produced frames, not a direct count of simulation ticks or display refreshes.

## Update0.137

See [PERFORMANCE-0.137.md](PERFORMANCE-0.137.md) for the exact EASU shortcut, optional two-pass EASU output, minimum texture mip option, and the new0.136 observations. No new console FPS result or fix for the mat object, ring-card woman, submission UI, or background scaling is claimed.
