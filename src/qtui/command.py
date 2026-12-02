"""CLI command construction, shared by the live preview and the runner.

Port of DesktopManager.build_command_list to plain state, so it can be tested
without any Qt widgets.
"""

import os
import shlex

from art_styles import apply_art_style_to_prompt
from .state import CLI_PATH, SERVER_PATH, WORKSPACE_DIR


def parse_float(value, default):
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def format_weight(weight):
    return f"{weight:g}"


def build_command(state):
    cmd = [SERVER_PATH if state.binary == "sd-server" else CLI_PATH]

    mode = state.mode.strip()
    if mode and state.binary == "sd-cli":
        cmd += ["-M", mode]

    model, vae, t5xxl, llm = state.model.strip(), state.vae.strip(), state.t5xxl.strip(), state.llm.strip()
    if model:
        if not vae and not llm and not t5xxl:
            cmd += ["-m", model]
        else:
            cmd += ["--diffusion-model", model]
    for flag, value in (("--vae", vae), ("--t5xxl", t5xxl), ("--llm", llm),
                        ("--audio-vae", state.audio_vae.strip()),
                        ("--llm_vision", state.llm_vision.strip())):
        if value:
            cmd += [flag, value]
    if state.backend:
        cmd += ["--backend", state.backend]

    prompt = state.prompt.strip()
    if state.art_style.strip() and state.art_style.strip() != "None":
        prompt = apply_art_style_to_prompt(state.art_style.strip(), prompt)

    rows = [row for row in state.lora_rows if row["path"] and row["enabled"]]
    if state.lora_enabled:
        multiplier = parse_float(state.lora_strength, 1.0)
        for row in rows:
            path = row["path"]
            full = path if os.path.isabs(path) else os.path.join(WORKSPACE_DIR, path)
            if not os.path.isfile(full):
                continue
            stem = os.path.splitext(os.path.basename(path))[0]
            weight = format_weight(multiplier * parse_float(row["strength"], 1.0))
            tag = f"<lora:{stem}:{weight}>"
            if tag.lower() not in prompt.lower():
                prompt = f"{prompt} {tag}".strip()
    if prompt:
        cmd += ["-p", prompt]

    if state.binary == "sd-cli" and state.neg_prompt.strip():
        cmd += ["-n", state.neg_prompt.strip()]

    for flag, value in (("--steps", state.steps), ("--sampling-method", state.sampler),
                        ("--scheduler", state.scheduler), ("--cfg-scale", state.cfg),
                        ("--guidance", state.guidance), ("--seed", state.seed)):
        if str(value).strip():
            cmd += [flag, str(value).strip()]

    if state.binary == "sd-cli":
        if state.batch_count.strip() and state.batch_count.strip() != "1":
            cmd += ["-b", state.batch_count.strip()]
        if state.output_begin_idx.strip():
            cmd += ["--output-begin-idx", state.output_begin_idx.strip()]

    for flag, value in (("-W", state.width), ("-H", state.height),
                        ("--max-vram", state.max_vram.strip()),
                        ("--flow-shift", state.flow_shift.strip()),
                        ("--video-frames", state.video_frames.strip()),
                        ("--fps", state.fps.strip()), ("-i", state.init_img.strip()),
                        ("--end-img", state.end_img.strip())):
        if str(value).strip():
            cmd += [flag, str(value).strip()]

    mask = state.mask.strip()
    if mask:
        full_mask = mask if os.path.isabs(mask) else os.path.join(WORKSPACE_DIR, mask)
        if os.path.isfile(full_mask):
            cmd += ["--mask", mask]

    for flag, kind in (("-r", "image"), ("--ref-video", "video"),
                       ("--ref-audio", "audio"), ("--ref-video-audio", "video_audio")):
        for path in state.ref_paths(kind):
            cmd += [flag, path]

    if state.cache != "none":
        cmd += ["--cache-mode", state.cache]
    if state.cache_option.strip():
        cmd += ["--cache-option", state.cache_option.strip()]
    if state.strength.strip():
        cmd += ["--strength", state.strength.strip()]

    if state.hires:
        cmd += ["--hires", "--hires-scale", state.hires_scale.strip() or "2.0",
                "--hires-denoising-strength", state.hires_denoise.strip() or "0.7"]
        if state.hires_steps.strip():
            cmd += ["--hires-steps", state.hires_steps.strip()]
        for flag, value in (("--hires-upscaler", state.hires_upscaler),
                            ("--hires-width", state.hires_width),
                            ("--hires-height", state.hires_height),
                            ("--hires-upscalers-dir", state.hires_upscalers_dir),
                            ("--hires-upscale-tile-size", state.hires_upscale_tile_size),
                            ("--hires-sigmas", state.hires_sigmas)):
            if str(value).strip():
                cmd += [flag, str(value).strip()]

    if mode == "upscale":
        for flag, value in (("--upscale-model", state.upscale_model),
                            ("--upscale-repeats", state.upscale_repeats),
                            ("--upscale-tile-size", state.upscale_tile_size)):
            if str(value).strip():
                cmd += [flag, str(value).strip()]

    if state.control_net.strip() or state.control_image.strip() or state.control_video.strip():
        for flag, value in (("--control-net", state.control_net),
                            ("--control-image", state.control_image),
                            ("--control-video", state.control_video)):
            if str(value).strip():
                cmd += [flag, str(value).strip()]
        cmd += ["--control-strength", state.control_strength.strip() or "0.9"]

    for flag, value in (("--slg-scale", state.slg_scale), ("--skip-layers", state.skip_layers),
                        ("--vae-tile-size", state.vae_tile_size)):
        if str(value).strip():
            cmd += [flag, str(value).strip()]

    if state.lora_enabled:
        if rows:
            lora_dir = os.path.dirname(rows[0]["path"]) or "."
            cmd += ["--lora-model-dir", lora_dir]
        if state.lora_apply_mode.strip():
            cmd += ["--lora-apply-mode", state.lora_apply_mode.strip()]

    for enabled, flag in ((state.vae_tiling, "--vae-tiling"),
                          (state.vae_conv_direct, "--vae-conv-direct"),
                          (state.offload, "--offload-to-cpu"),
                          (state.fa, "--flash-attn"),
                          (state.circular, "--circular"),
                          (state.disable_metadata, "--disable-image-metadata")):
        if enabled:
            cmd += [flag]
            if flag == "--flash-attn":
                cmd[-1:] = ["--flash-attn", "off,diffusion=on"]

    if state.extra_flags.strip():
        cmd += shlex.split(state.extra_flags.strip())

    if state.binary == "sd-cli":
        out = state.output.strip()
        if out:
            if not out.startswith("output/"):
                out = f"output/{out}"
            cmd += ["-o", out]
    else:
        if state.listen_ip.strip():
            cmd += ["--listen-ip", state.listen_ip.strip()]
        if state.listen_port.strip():
            cmd += ["--listen-port", state.listen_port.strip()]
    return cmd
