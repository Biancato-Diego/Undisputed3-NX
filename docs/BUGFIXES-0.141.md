# Snapshot 0.141: UI and selection regression repair

## Evidence from 0.140

The supplied archive contains seven full Switch screenshots, three capture traces and four final-frame diagnostic thumbnails. It shows the main menu, match options, fighter selection, venue selection, loading, presentation and a ground-fight frame. The text/background mismatch occurs across those UI paths.

In 202 main-view packed-text draws, shader 443 received an identity transform, while pixel sprites received the existing 4/3 transform with its matching offset. Removing the transform from packed text was incorrect: the shader's packed encoding does not change the original caller's 720p coordinate basis.

The previous standalone shader test supplied already-normalized inputs, so it did not reproduce the title's mixed text/sprite layout. The replacement test supplies the title's 720p coordinate basis at both viewport sizes. The production helper regression and the original-shader GPU test cover this distinction.

## Repair

The packed text path again uses the same low-resolution correction as pixel-coordinate UI. Native 720p, offscreen viewports and unrelated shaders retain their guards.

The 0.140 preview-camera fit only affected live 3D models, causing a size change relative to other preview phases. That partial fit is removed and the original camera is restored. This does not claim a complete lower-leg/foot clipping fix.

The vertex texture fetch correction is retained unchanged. The tester confirmed the raised mat artifact disappeared in 0.140. The 0.140 package has no ring-card character frame, so it supplies no new confirmation about green skin.

## Runtime observations

Ten stable ten-second combat windows after capture recording averaged 40.5 FPS, ranging from 38.8 to 41.2. GPU work ranged from 20.22 to 21.34 ms. This is not a whole-fight average, nor a matched before/after comparison. Capture recording caused a long stall which is excluded from these windows.

The emergency report recorded no new native fatal event. The only PCM missing-sample window was during startup; later logged combat windows reported no missing samples. This does not establish that all commentary sequencing or audio issues are fixed.

## Limits

The 0.141 visual result, full preview framing, submission UI and ring-card materials still need console validation. No 0.141 FPS, battery, 60 FPS or 5 W result is claimed. Clean public-checkout builds remain unverified.
