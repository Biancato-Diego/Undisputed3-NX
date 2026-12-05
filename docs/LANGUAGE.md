# Switching between Portuguese and English

The port supports selecting **Português** or **English** for supported game text and menus. The selection applies on the **next launch**, not immediately, and does not install or translate voice packs. Your compatible game data must contain the required language assets.

1. Open the game.
2. Hold **ZL + ZR + Minus (−)** together for about one second to open the configuration menu.
3. Use **Up / Down** to select **Idioma / Language**.
4. Press **Left / Right or A** to choose **Português** or **English**.
5. Press **B** to close the menu.
6. Press **HOME**, select the running software, and use **X → Close** to close it completely. Returning to HOME without closing the software is not enough.
7. Launch the game again. The selected language will now be active.

The language preference is stored at `sdmc:/switch/ufc3/language.cfg`. Preserve this file when updating. If the menu reports a language-save failure, check that the SD card is writable and repeat the selection before restarting. With no valid preference file, the port defaults to Portuguese.

**Example:** to change from Portuguese to English, select **English**, close the menu, fully close the software, and reopen it. To change back, repeat the same steps and select **Português**.
