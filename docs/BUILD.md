# Building and local dependencies

## Source snapshot limitations

The original development environment uses Windows tools, default paths such as `C:/devkitPro` and `C:/BuildTools`, locally generated artifacts, and historical verification reports. This snapshot preserves source and scripts, but a complete build from a clean public checkout has **not** been verified. Do not upload private artifacts to work around missing prerequisites.

For installing an already prepared local build, see [INSTALLATION.md](INSTALLATION.md).

## Tools and dependencies

- Python 3.12; some scripts use PyCryptodome, Pillow, and Unicorn.
- Compatible devkitA64, libnx, deko3d, and devkitPro tools.
- Clang/MSVC Build Tools for host checks.
- ReXGlue SDK/codegen 0.10.0, SPIRV-Cross, DXC, and SPIRV-Tools.
- UAM with the SwitchWakerHD fixes used by this project. Do not silently replace it with an unpatched compiler for new material variants.
- FFmpeg/SDL audio dependencies and other libraries referenced by the preparation scripts.

Consult [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) and [DEPENDENCIES.json](../DEPENDENCIES.json) for sources, revisions, and licenses. Automatic fetching of the complete dependency set is not implemented.

## Private inputs

The executable revision analyzed during development has this SHA-256:

`39fb34cb7c42526469e85e2a1068a34eeddcb82abcd85e0937fc35b8b363d8e8`

Prepare your own compatible game files locally:

```text
private/game/default.xex
private/game/DAT/...
private/captures/...
```

These inputs are absent from this repository. Codegen configuration is in `game/ufc3_manifest.toml`; keep `private/` out of version control. Compatibility with other executable revisions is not established.

## Existing development workflow

`regenerate.py` runs codegen against the local game copy. `prepare_xex_image.py` generates the reference image, while `prepare_*` scripts generate or adapt sources and metadata. `prepare_graphics_shaders.py` identifies shader containers in local game files. `build_fsr.py` generates AMD FSR 1 utility shaders only. `build_runtime.py`, `build_switch_graphics.py`, and `build_kernel_runtime.py` compile the different components.

This describes the historical scripts, **not a complete, publicly reproduced bootstrap sequence**. The following outputs were deliberately omitted:

- `game/generated/` and auxiliary codegen directories.
- `game/local-image/`, `game/graphics-shaders/`, and their libraries.
- `precompiled_instances.inc`, `precompiled_variants.inc`, `bootstrap_packets.inc`, `driver_initializer.inc`, and `me_init_packet.inc`.
- `sdk-overlay-src/xex_image_reference.h`.
- Caches, binary tools, reports, game data, icons, and game artwork.

Existing generation scripts still reference some of these local outputs. For example, `build_bootstrap_shaders.py` expects two historical microcode captures; `compile_vertex_variants.py` reads `private/captures/`; and `compile_uniform_alpha.py` uses a locally generated library and converter. Report paths and revisions need consolidation into a public bootstrap that regenerates the required outputs from the user's own inputs. A locally supplied icon is also required to generate a forwarder.

## Remaining reproducibility work

1. Automate fetching and verification of the open-source dependency revisions.
2. Replace historical-report dependencies with regenerable metadata.
3. Consolidate generation of all required private headers and shaders.
4. Run a clean build and record its results without publishing private inputs.

Keep generated game sources, game-derived `.dslib` libraries, and game shader caches out of the Git source tree. Public runtime updates are packaged separately in Releases for existing compatible installations; they omit the original game data and game shader libraries. `package_runtime.py` is a historical local packaging tool whose complete development output is different from the public NRO-only update. Generate a forwarder locally when needed, and never add console keys to the repository.
