# Installing or updating a compatible build

The GitHub source ZIP is **not a playable installation package**. [Releases](https://github.com/Biancato-Diego/Undisputed3-NX/releases) provide NRO updates for an **existing compatible installation**. The update does not include the original game data, a forwarder NSP, or the required game shader libraries. Keep those files from your existing installation. A complete clean-checkout build workflow is still being consolidated; see [BUILD.md](BUILD.md).

## Quick update to 0.136

1. Fully close the game and back up your existing `switch/ufc3/` directory.
2. Download `Undisputed3-NX-0.136-update.zip` from the 0.136 release and extract it.
3. Merge its `switch` directory into the root of the SD card, replacing only `switch/ufc3/ufc3-runtime.nro`.
4. Keep your existing game data, shader libraries, saves, caches, settings, and forwarder.
5. Launch the game again. No NSP reinstallation is needed if the existing forwarder already targets this NRO path.

Alternatively, download `ufc3-runtime.nro` directly and replace that same file. The accompanying ZIP includes the notices and instructions. This update cannot create a working installation from game data alone; the matching shader libraries and other prerequisites must already be present.

## Requirements

- A Nintendo Switch set up to run homebrew with full application memory.
- A compatible locally built `ufc3-runtime.nro` and matching shader libraries.
- The complete, extracted files from your own compatible Xbox 360 copy of UFC Undisputed 3. An ISO alone is not the expected runtime layout. Other platforms' game data are not interchangeable.
- Enough free space on the SD card for the game, runtime, and generated caches.

The executable revision used in development is identified by its SHA-256 in [BUILD.md](BUILD.md). Compatibility with other revisions is not established.

## 1. Copy the runtime and game data

With the game fully closed, copy the locally prepared runtime package to the SD card, merging its `switch` directory with the existing one. Keep matching runtime and shader-library versions together. Place the complete extracted game directory at `switch/ufc3/game/`.

The resulting layout should include:

```text
SD card/
└── switch/
    └── ufc3/
        ├── ufc3-runtime.nro
        ├── ufc3_shaders.dslib
        ├── ufc3_bootstrap_shaders.dslib
        └── game/
            ├── default.xex
            ├── DAT/
            │   └── ...complete game data...
            └── ...other files from the compatible game copy...
```

Do not accidentally create `switch/ufc3/switch/ufc3/`. Do not copy the public source tree in place of the runtime. Preserve filenames and the complete game directory structure.

## 2. Launch with full application memory

Use a homebrew launcher running in **application mode**, or a compatible forwarder prepared locally for this build. Launch `switch/ufc3/ufc3-runtime.nro`.

The Album's limited-memory applet mode is unsuitable for this port. When using an existing local NSP forwarder, its target must be the NRO path above. Development also uses a 39-bit address-space forwarder; a 39-bit setting is a launcher/process configuration, not a graphics quality option, and does not guarantee higher FPS. This repository does not distribute a forwarder NSP or console keys.

Keep the SD card accessible during play: the runtime reads game data and writes settings and caches. Initial shader preparation can make an early session less smooth than a later one.

## 3. Open the configuration menu

Hold **ZL + ZR + Minus (−)** together for about one second. Release the buttons when the menu opens.

- **Up / Down:** select an option.
- **Left / Right or A:** change the selected option.
- **B:** close the menu and save graphics settings.

For a first visual check, use native **720p**, **frameskip 0**, and enable the FPS counter. For a lower-resolution test, request **540p**, choose **FSR 1** as the scaling filter, and restart the game completely. The requested resolution takes effect on the next launch. The FSR diagnostic option alone does not enable FSR; the scaling filter must also select FSR 1.

540p mode renders a 960 × 540 source for 1280 × 720 output. Native 720p bypasses the upscaler. Lower-resolution menus and transitions remain experimental, and reducing resolution does not guarantee a higher frame rate.

To change text language, follow [LANGUAGE.md](LANGUAGE.md).

## Updating an existing installation

1. Fully close the game and back up `switch/ufc3/` before replacing files.
2. Copy the files from the matching locally prepared update. If its instructions specify an NRO-only update, replace only `ufc3-runtime.nro`; if shader libraries changed, update those as well.
3. Preserve your complete `game/` directory, `user/` and `profile/` data, and preference files such as `graphics_settings.cfg`, `render_resolution.cfg`, and `language.cfg`.
4. Relaunch the game. An existing forwarder can continue to target the same NRO path; it does not normally need to change for an NRO-only update.

Avoid mixing shader libraries or generated game outputs from unrelated builds. Do not delete saves or configuration files as a routine update step.

## Troubleshooting

- **Missing files / startup failure:** check the folder nesting, executable revision, complete game data, matching shader libraries, and full-memory launch mode.
- **Black screen after changing resolution:** return the requested mode to 720p using the configuration menu, then fully close and relaunch. If the menu is also unavailable, retain a backup before changing preferences and report the exact build and settings.
- **FSR appears inactive:** confirm that the applied internal resolution is 540p and the scaling filter is FSR 1. At native 720p there is no upscale pass.
- **Slow combat or broken announcements:** consult [known issues](STATUS.md). Overclocking is not an installation requirement and no clock combination guarantees 50/60 FPS or a specific battery draw.

For a useful bug report, record the build, scene, fighters, arena, internal resolution, scaling filter, AA, queued frames, and CPU/GPU/memory clocks. Review any log excerpt for personal data before posting. Do not upload game files, shader libraries, keys, or private dumps.
