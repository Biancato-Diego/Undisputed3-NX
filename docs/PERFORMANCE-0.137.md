# Performance work in 0.137

## Observed 0.136 result

The new console log contains a ten-second interval at **46.4 FPS**, with **19.94 ms of GPU work per frame**. The screenshot overlay shows approximately **2248 MHz CPU, 960 MHz GPU, and 1900 MHz memory**. This interval is not a whole-fight average, and the logs also contain menus, loading, and scenes capped at the original 30 FPS rate.

Sampled FSR stage medians in the final session were approximately:

| Stage | Sampled GPU time |
| --- | ---: |
| Preparation / optional FXAA / gamma | 0.605 ms |
| EASU | 2.427 ms |
| RCAS / final output | 0.668 ms |

These stages are **already included** in the renderer's total GPU time. Do not add them to 19.94 ms again. Detailed per-draw timestamps serialize work and are useful for ranking costs, not for reporting normal gameplay FPS.

The session logged `AA-before-EASU=true`. To compare without FXAA, explicitly select **Anti-aliasing → Off / Suavização → Não**; changing only the FSR diagnostic stage does not turn AA off.

## Changes

### Exact EASU shortcut

AMD EASU clamps its result to the RGB minimum and maximum of the four central texels. When all four central RGB values are identical, that clamp already fixes the result to their common color. The specialized path returns that color before fetching the six outer channel gathers or evaluating the remaining filter arithmetic. Every nonconstant central footprint retains the full AMD algorithm.

The production prepass uses finite RGBA8 UNORM input. The vendor header remains unchanged; `fsr_exact_fast.py` applies a checked transformation when generating the utility shader. PC GPU comparisons include central constant regions with contrasting outer samples. The six additional differential fixtures matched with zero observed error on the test GPU. The native compiler produced 62 registers and no scratch allocation for the new EASU shader; these compiler statistics do not establish a Switch speedup.

### Optional two-pass EASU output

With **FSR diagnostic → EASU**, sharpening is disabled. If there is no final color grading, EASU now writes directly to the output image. This avoids allocating the intermediate 720p EASU image and avoids the subsequent output copy. Preparation still applies the selected AA and game gamma exactly once.

**EASU+RCAS** retains the three-pass sharpening pipeline. Final color grading retains the original final-output path. Native 720p bypass, failure fallbacks, and the native-resolution diagnostic overlay remain available. This is a cheaper existing mode, not a claim that RCAS is free or that all FSR configurations use two passes.

### Minimum texture option

**3D Textures → Minimum / Texturas 3D → Mínima** requests minimum mip 3 for eligible depth-tested BC color materials. It is bounded by the mip levels actually provided by the game. Guest descriptors are not modified. UI, vertex sampling, unsupported formats, base-only images, and images without suitable resident mips retain their existing handling. This reduces texture detail; it does not reduce geometry or simulation work, and no FPS improvement is guaranteed.

## Comparison procedure

1. Use the same fighters, arena, scene, and CPU/GPU/memory clocks.
2. Request 540p and restart completely; choose FSR 1 as the scaling filter.
3. Compare EASU+RCAS with EASU. The latter intentionally omits sharpening and can use direct output.
4. Test AA off, texture quality Minimum, one queued frame, and frameskip 0 separately so their effects are distinguishable.
5. Keep detailed GPU profiling off for a normal FPS comparison. Profiling changes execution timing.

**The 0.137 hardware gain has not been measured.** No 50/60 FPS, power-consumption target, or fix for the visual issues below is claimed.

## Open visual issues

- A raised/red/white mat object is still visible in the supplied screenshots.
- The affected materials belong to **ring-card women**, not the male reference textures from older internal captures. Some show green/orange faces or dark bodies. No recoloring workaround is applied.
- Submission UI scaling and the reported presentation/background scaling remain unverified. The three fully green Switch screenshots contain no visible UI from which to measure its placement or size.
- The emergency crash file says no native exception was recorded for the supplied session; it is not evidence of a new crash by itself.

To identify the affected draw, press **ZL + ZR + Plus + X** while the woman or mat object is visible, and retain `capturas-0.137` with its `draws_c*.txt` and associated data. This internal renderer capture is different from the Switch's screenshot button. Keep captures private; do not add extracted textures or shaders to the public repository.

## Reference review

The review revisited the public descriptions of GTA V, MW3, WWE SVR 2011, Final Fantasy XIII/XIII-2, GTA IV, Max Payne 3, Mass Effect, and The Witcher 2 ports, plus previously saved source revisions. GitHub's unauthenticated tree API was rate-limited during the fresh source enumeration; this is not represented as a complete review of every current source tree.

- [AMD FSR 1 source](https://github.com/GPUOpen-Effects/FidelityFX-FSR/blob/a21ffb8f6c13233ba336352bdff293894c706575/ffx-fsr/ffx_fsr1.h): basis for the exact deringing-clamp shortcut. Its MIT notice is preserved.
- [Final Fantasy XIII FSR integration](https://github.com/recomp-nx/fnxf_xiii/blob/a0efb616348cce63e837622204758936c88fa2b0/app/src/renut_engine/gpu/render/fsr1.cpp): applies reconstruction and sharpening around a game-specific upscale draw before UI. Adapting that arrangement to UFC requires identifying UFC's own composition and UI boundaries; replacing the renderer wholesale is not an equivalent change.
- [MW3](https://github.com/BanhMi93P/mw3-nx) and [GTA V](https://github.com/LoLrD/gtav-nx): useful references for native data handling, compiler scheduling, and renderer costs. The existing PMULL work is already credited in this project's notices.
- [GTA IV configuration](https://github.com/kabba536/Grand-Theft-Auto-IV-Native-Port-Nintendo-Switch/blob/main/native.toml): shows game-specific reductions to shadows, reflections, visibility, and other effects. Its pass identities and engine settings cannot be applied to UFC without validating their equivalents.

The new shortcut and direct-output boundary are implemented in this port's own FSR pipeline. No performance result from another game is used as a benchmark for UFC.
