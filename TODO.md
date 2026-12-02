# TODO

## GUI scale: 0.5x to 2x by quarters — done

Shipped as `QT_SCALE_FACTOR`. A GUI Scale combo in the Output tab's run controls offers `0.5x 0.75x 1x 1.25x 1.5x 1.75x 2x`, saves the factor as `ui_scale` in `settings.json`, and its tooltip says the size applies at the next launch. `sd-gui.py` writes `QT_SCALE_FACTOR` from `saved_scale()` before Qt is built, because Qt reads the factor only when `QApplication` is built. `src/qtui/theme.py` keeps `SCALE_CHOICES`, `DEFAULT_SCALE`, `scale_label()` and `saved_scale()`, and the package never reads the environment. Fonts are in points, so Qt scales type, pixels, popups and the canvas by the same factor: 2x is exactly twice 1x. 3x was dropped as too large. The earlier `SCALE` global with `px()`/`pt()` helpers, a rebuild at the new scale, and per-widget zoom were all rejected.

`tests/test_qt.py` checks the labels carry the factors, the steps run by quarters from 0.5x to 2x with 3x absent, a pick persists to `settings.json`, `saved_scale()` reads it back, a new window opens at the saved size, the combo sits in the Output tab, and the entry sets `QT_SCALE_FACTOR` from `saved_scale()`.

## Open items

- Popup geometry cannot be measured headless: offscreen a combo popup reports 100x30, so only `sizeHintForRow` and `sizeHint` are checkable. The popup look is confirmed by eye.
- `gui_preview.png` is the Tk app's screenshot. A Qt screenshot replaces it when one is taken.
