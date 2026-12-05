# Contributing

Describe the problem, affected scene, expected behavior, and how the change was checked. For performance work, record the version, internal resolution, scaling filter, AA mode, queued frames, and CPU/GPU/memory clocks. Keep host and Switch results distinct and compare the same scene under the same conditions.

Preserve licenses and credits. Do not attach original game files, recompiled game code, extracted shaders, saves, console keys, private dumps, or captures containing personal information. Review the smallest relevant log excerpt before opening an issue. A passing host test does not establish that a console issue is fixed.

Run `python tools/check_public_tree.py --tracked` before submitting commits. For a source tree without Git metadata, run `python tools/check_public_tree.py` instead. These heuristic checks do not replace reviewing the changes.

The public build bootstrap is incomplete; contributions that make dependencies and private-output generation reproducible are welcome. Document remaining prerequisites instead of committing missing private outputs.
