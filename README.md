# Undisputed3-NX

An experimental Nintendo Switch port of **UFC Undisputed 3**, developed by **Diego Biancato** using static recompilation, a native Switch runtime, and a deko3d graphics backend.

Fighter selection and rendered fights are working. Performance, audiovisual correctness, and stability are still under development; consistent full-speed 60 FPS combat has **not** been achieved.

**This repository is a source snapshot, not a ready-to-play game download.** It contains no original game files, recompiled game executables, extracted game shaders, NRO/NSP packages, console keys, saves, or captures. You must supply your own compatible game copy and generate the required private outputs locally. The public clean-checkout build process is not yet complete or verified.

## How the port works

- **CPU:** Xbox 360 PowerPC code is statically recompiled to native ARM64 through ReXGlue. Horizon/libnx integration supplies memory, threads, timing, input, storage, and audio services.
- **Graphics:** Xbox 360 GPU commands and state are interpreted and adapted to deko3d. Game shaders are translated and compiled locally. Native CPU code does not eliminate graphics translation overhead.
- **Upscaling:** AMD FSR 1 provides EASU reconstruction and RCAS sharpening for a 960 × 540 source and 1280 × 720 output. Native 720p bypasses upscaling. The original game interface remains part of the source image; the diagnostic overlay and FPS counter are drawn at output resolution.
- **Presentation:** An event-driven asynchronous presentation path uses GPU fences and bounded frame queues. This does not fully separate the original game's simulation and rendering.
- **Optimization:** Work includes ARM NEON/PMULL geometry hashing, native memory operations, vertex handling, cached shader metadata and texture bindings, coalesced constant uploads, and bounded reuse of GPU readbacks.
- **Controls:** An in-game configuration menu exposes resolution, scaling, antialiasing, crowd rendering, texture mip quality, queued frames, VSync, FPS display, and language selection.

The project builds on ReXGlue/Xenia, deko3d, and work shared by the Switch porting community. Specific sources, revisions, and licenses are recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [DEPENDENCIES.json](DEPENDENCIES.json).

## Performance and test conditions

The latest reported combat results were approximately **35–41 FPS** on the development builds preceding this snapshot. The tester used both native 720p and 540p with FSR 1; these observations are not a controlled, matched comparison of the two resolutions.

| Test context | CPU | GPU | Memory | Result / purpose |
| --- | ---: | ---: | ---: | --- |
| Latest higher-clock console test | 2300 MHz | 960 MHz | 1900 MHz | Approximately 35–41 FPS reported during combat |
| Earlier handheld development profile | 1785 MHz | 768 MHz | 1600 MHz | Used in earlier sessions; no directly comparable FPS benchmark claimed here |
| Requested performance target | 1785 MHz | 960 MHz | 1900 MHz | At least 50 FPS; not yet verified |

These are development test conditions, not guaranteed results or required overclock recommendations. Hardware, firmware, arena, fighters, settings, and shader-cache state affect results.

Recent heavy-scene samples put native GPU work around **21–23 ms**, with sampled FSR preparation, reconstruction, and output commonly taking roughly **3–4 ms**. These are profiling observations, not fixed costs for every frame. A complete frame must fit within **20 ms for 50 FPS** or **16.67 ms for 60 FPS**. CPU and GPU timings overlap and should not simply be added. Detailed per-draw GPU profiling also serializes work and distorts normal frame rate.

Earlier handheld sessions reported roughly **8–10 W** under different clocks and conditions. A 5 W gameplay target has not been demonstrated. Lower resolution alone has not delivered the required performance improvement.

## What changed in snapshot 0.136

This snapshot targets GPU material cost: 34 shaders with a uniform alpha-test operand can use an equivalent specialization when the comparison passes for the whole material. Depth/stencil state is preserved. Per-pixel transparency, failing tests, unknown shaders, and exceptional values retain the existing path.

The patched runtime compiler prepares eligible variants in the background while the original shader remains available. One candidate was excluded because host image comparisons were inconsistent. The local development build and 38 verification programs passed; this is **not** a clean public checkout build validation, and the performance gain on Switch is still unmeasured. See [current status](docs/STATUS.md).

## Known issues and testing gaps

- Combat remains below the intended 60 FPS rate and can feel slow. Walkouts, cutscenes, and victory sequences often run more smoothly.
- Commentary can stutter. Fighter introductions and judges' announcements have sometimes stopped progressing until the scene was skipped.
- One or more UFC ring-card character materials can show a green face and a dark or black body. This has been intermittent and is not conclusively fixed across all variants.
- A small raised/red object or spot can appear near the center of the mat before the first strike. Its cause is not confirmed.
- Lower-resolution modes have had incorrect scaling in menus, backgrounds, opening videos, and replay transitions. These paths need further regression testing.
- Earlier builds had fight-start/get-up crashes, CPU-versus-CPU crashes, and a post-fight black-screen stall. These remain regression-test cases; they have not all been reproduced on 0.136.
- Career, tournaments, character creation, tutorials, and extended sessions have not been comprehensively validated.

Earlier missing 3D rendering, crowd geometry corruption, and hair cutout problems have been addressed, but material-specific regressions remain possible. See [STATUS.md](docs/STATUS.md) before reporting a feature as fully supported.

## Installation and language

- [Install or update a locally prepared build](docs/INSTALLATION.md), including the SD card layout and launch requirements.
- [Change between Portuguese and English](docs/LANGUAGE.md).
- [Build dependencies, private inputs, and remaining bootstrap work](docs/BUILD.md).

**Quick language change:** hold **ZL + ZR + Minus (−)** for about one second, select **Idioma / Language**, choose **Português** or **English**, close the menu, fully close the software, and launch it again. This changes supported text and menus; it does not provide additional voice packs.

## Development and publication

Keep game inputs in the ignored `private/` directory. Recompiled game sources, game shader libraries, caches, and packaged executables remain local. Before contributing or publishing files, run:

```text
python tools/check_public_tree.py
```

For an initialized Git checkout, use `python tools/check_public_tree.py --tracked` to inspect tracked files. This is a heuristic check and does not replace review. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits and license

Switch adaptation and project development: **Diego Biancato**. Thanks to the ReXGlue/Xenia contributors, the deko3d/libnx community, AMD, and the open-source projects acknowledged in the third-party notices.

The GPL-covered integration is distributed under [GPL-3.0](LICENSE). BSD, MIT, Apache, and other components retain their respective notices in [LICENSES](LICENSES). Preserve the applicable component licenses when redistributing. This unofficial fan project is not affiliated with the original game's publishers or rights holders and grants no rights to their game, trademarks, or assets.
