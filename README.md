<p align="center">
  <img src="./icon.png" width="128" height="128" alt="SD-GUI Icon">
</p>

# SD-GUI: Qt Desktop Manager for stable-diffusion.cpp

A standalone Qt (PySide6) desktop interface to manage, configure, and execute `stable-diffusion.cpp` processes — supporting text-to-image, image-to-image, video generation, inpainting, and model conversion.

![GUI Preview](./gui_preview.png)

## Features

- **Modular tabbed UI**: Generator, Gallery, Execution History, Prompt Helper, and Inpaint tabs
- **Resizable prompt boxes**: Drag the grip to resize; double-click to reset; heights persist in `settings.json`
- **Multi-LoRA selector**: One row per model with its own strength, plus a global multiplier
- **Reference conditioning rows**: Repeatable image/video/audio/video-audio rows with thumbnails and click-to-preview
- **Native file picker**: the OS's own file dialog with extension filters and a typed path
- **Multiple generation modes**: txt2img, img2img, video generation (vid_gen), upscale, model conversion
- **T5XXL & LLM text encoder support**: Select separate model paths for text encoders
- **VAE control**: Choose custom VAE decoders, toggle VAE tiling and direct convolution
- **Video generation**: Flow shift and frame count settings for vid_gen mode
- **Collapsible parameter groups**: Organized accordion sections for img2img/hires-fix, upscale, ControlNet, sampler/scheduler settings, and advanced performance options
- **Inpaint tab**: Brush or erase a mask on the input image, tint it for visibility, and emit `--mask` on an img2img run
- **Output preview**: Live preview of the last generated image with Open File / Open Folder buttons
- **Prompt Tag Helper**: Categorized chip tags (art styles, lighting, camera, quality) that append to your prompt
- **Execution History**: SQLite-backed persistent history with double-click to reload any past run's parameters
- **Gallery**: Thumbnail grid of all generated outputs with file opening support
- **Profile system**: Save and load `.env` configuration presets
- **Live command preview**: See the full CLI command before running
- **Settings tab**: the gear in the Profiles header opens a tab with GUI Scale (0.5x to 2x by quarters) and a live theme picker (Violet / Teal / Amber); scale takes effect at the next launch, theme immediately
- **Reload App**: restarts the whole app from disk, replacing the old model-only Reload button
- **Modern card-based UI**: a form pane and profile card, a structured Output panel with command card, status chip and framed preview, a primary/danger/secondary action hierarchy, 14pt panel titles, a mono command box, and roomier spacing — all styled in one application stylesheet with no gradients or per-frame effects
- **Clipboard**: Qt's clipboard on every platform, with no display-server branch
- **Desktop integration**: `.desktop` file for Linux launcher support

## Requirements

1. **Python 3** with `PySide6`.
2. **stable-diffusion.cpp** built binaries in one of:
   - `~/App/stable-diffusion.cpp/build/bin/sd-cli`
   - `~/App/stable-diffusion.cpp/build/bin/sd-server`
3. **PySide6 is in the official Arch repository** (`python-pyside6`), so on Omarchy the install is:
   ```bash
   sudo pacman -S python-pyside6
   ```

## Directory Structure

- `src/` — Core Python files
  - `qtui/` — The PySide6 UI package
    - `main_window.py` — Main window, tab management, run controls, and process wiring
    - `tab_generator.py` — Generator tab (parameters, command preview, logs)
    - `tab_gallery.py` — Output gallery grid
    - `tab_history.py` — Execution history table
    - `tab_prompt_helper.py` — Prompt tag chip selector
    - `tab_inpaint.py` — Inpaint mask canvas, compare view, and controls
    - `widgets.py` — Reusable UI components (collapsible section, Form, ResizableText, pill buttons, combo box)
    - `theme.py` — Theme, colours, the app stylesheet, and every layout constant the app draws with
    - `command.py` — Command builder for `sd-cli`/`sd-server` flags
    - `runner.py` — `QProcess` management for `sd-cli`/`sd-server`
    - `profiles.py` — Profile (`.env`) loading, saving, renaming, and deleting
    - `state.py` — `AppState` with watched fields
  - `history_db.py` — SQLite execution history database
  - `profile_manager.py` — Profile (`.env`) parsing
  - `art_styles.py` — Art style presets and tag mapping
  - `resolution.py` — Aspect ratio and size helpers
  - `settings_store.py` — `settings.json` read and write
  - `cli_capabilities.py` — Capability scan of the `sd-cli` binary
- `docs/` — `qtui.md` (how the app is built) and `tests.md` (how the headless suite checks it); the code carries a one-line crumb naming the section it is about
- `profiles/` — Environment configuration files (`*.env`) storing preset options
- `models/` — Folder containing model weights (`.safetensors`, `.gguf`, `.ckpt`)
- `output/` — Folder where generated images and videos are saved

## Getting Started

1. **Place models** in the `models/` directory (or symlink to existing models).
2. **Configure profiles** as `.env` files in the `profiles/` directory.
3. **Launch the interface**:
   ```bash
   python sd-gui.py
   ```

## Network Utility (`ip`)

The repository includes a helper script `ip` to quickly detect your machine's primary local network IP and generate a shareable URL for accessing a running `sd-server` instance.

```bash
./ip [port]
```

- **`port`**: Optional port number (defaults to `1234`).
- **`-h`, `--help`**: Show usage information.

## Optimal Size Configs Reference

### 16:9 / 9:16 (Widescreen)
- 704 x 384 (or 384 x 704)
- 896 x 512 (or 512 x 896)
- 1024 x 576 (or 576 x 1024)

### 2:3 / 3:2 (Portrait / Landscape)
- 448 x 640 (or 640 x 448)
- 512 x 768 (or 768 x 512)
- 640 x 960 (or 960 x 640)

### 1:1 (Square)
- 448 x 448
- 512 x 512
- 768 x 768

## Credits & References

- **stable-diffusion.cpp**: A lightweight, pure C/C++ inference implementation for Stable Diffusion, developed by [leejet/stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp).
- **Anima Model**: A 2-billion-parameter text-to-image model optimized for anime illustrations, developed by [CircleStone Labs & Comfy Org](https://huggingface.co/circlestone-labs/Anima). Community GGUF format quantizations are hosted by [n-Arno/Anima-P3-Turbo-AIO-Q4_K](https://huggingface.co/n-Arno/Anima-P3-Turbo-AIO-Q4_K).

![Anima Demo Output](./output/output_anima_demo.png)
