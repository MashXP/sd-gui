# TODO

## GUI scale: 0.5x to 2x by quarters — done

Shipped as `QT_SCALE_FACTOR`. A GUI Scale combo in the Settings tab (opened by the gear in the Profiles header) offers `0.5x 0.75x 1x 1.25x 1.5x 1.75x 2x`, saves the factor as `ui_scale` in `settings.json`, and says the size applies at the next launch. `sd-gui.py` writes `QT_SCALE_FACTOR` from `saved_scale()` before Qt is built, because Qt reads the factor only when `QApplication` is built. `src/qtui/theme.py` keeps `SCALE_CHOICES`, `DEFAULT_SCALE`, `scale_label()` and `saved_scale()`, and the package never reads the environment. Fonts are in points, so Qt scales type, pixels, popups and the canvas by the same factor: 2x is exactly twice 1x. 3x was dropped as too large. The earlier `SCALE` global with `px()`/`pt()` helpers, a rebuild at the new scale, and per-widget zoom were all rejected. The `Reload App` pill beside the gear restarts the process, so a saved scale applies without a manual close.

`tests/test_qt.py` checks the labels carry the factors, the steps run by quarters from 0.5x to 2x with 3x absent, the saved size is selected, a pick persists to `settings.json`, `saved_scale()` reads it back, a new window selects the saved size, the gear opens the Settings tab instead of a menu, and the entry sets `QT_SCALE_FACTOR` from `saved_scale()`.

## UI overhaul: done

Structure, not just colour: the form pane is a `#sidebar` with a `#profileCard`; the Output tab is a `#locationCard`, `#commandCard`, status `#statusChip`, framed `#previewCard` and a primary/danger/secondary action row. Panel titles 14pt, mono command box, spacing 12/8/8, radii 12/8/16. Inline status/command/preview colours were removed; the single application sheet owns them. The Settings tab also offers live Violet/Teal/Amber accents, applied by rebuilding the sheet and repainting the pills. Violet accent, mint terminal text, 120ms hover easing and toast fade remain. No gradients, no new modes, no per-frame painting. The suite checks object names, roles, constants and geometry, not screenshots.

## Open items

- Popup geometry cannot be measured headless: offscreen a combo popup reports 100x30, so only `sizeHintForRow` and `sizeHint` are checkable. The popup look is confirmed by eye.
- `gui_preview.png` is the Tk app's screenshot. A Qt screenshot replaces it when one is taken.
