"""Profile (.env) compatibility with the Tk app: the same keys and formats."""

import os

import profile_manager

from .state import PROFILES_DIR

SIMPLE = {
    "binary": "BINARY", "mode": "MODE", "model": "MODEL", "vae": "VAE",
    "t5xxl": "T5XXL", "llm": "LLM", "audio_vae": "AUDIO_VAE",
    "llm_vision": "LLM_VISION", "backend": "BACKEND",
    "width": "WIDTH", "height": "HEIGHT", "aspect_ratio": "ASPECT_RATIO",
    "megapixels": "MEGAPIXELS", "res_multiple": "RES_MULTIPLE",
    "steps": "STEPS", "cfg": "CFG_SCALE", "guidance": "GUIDANCE", "seed": "SEED",
    "batch_count": "BATCH_COUNT", "output_begin_idx": "OUTPUT_BEGIN_IDX",
    "max_vram": "MAX_VRAM", "sampler": "SAMPLING_METHOD", "scheduler": "SCHEDULER",
    "flow_shift": "FLOW_SHIFT", "video_frames": "VIDEO_FRAMES",
    "video_seconds": "VIDEO_SECONDS", "fps": "FPS", "cache": "CACHE_MODE",
    "cache_option": "CACHE_OPTION", "init_img": "INIT_IMG", "end_img": "END_IMG",
    "mask": "MASK", "brush_size": "BRUSH_SIZE", "strength": "STRENGTH",
    "hires_scale": "HIRES_SCALE", "hires_denoise": "HIRES_DENOISING_STRENGTH",
    "hires_steps": "HIRES_STEPS", "hires_upscaler": "HIRES_UPSCALER",
    "hires_width": "HIRES_WIDTH", "hires_height": "HIRES_HEIGHT",
    "hires_upscalers_dir": "HIRES_UPSCALERS_DIR",
    "hires_upscale_tile_size": "HIRES_UPSCALE_TILE_SIZE", "hires_sigmas": "HIRES_SIGMAS",
    "control_net": "CONTROL_NET", "control_image": "CONTROL_IMAGE",
    "control_strength": "CONTROL_STRENGTH", "control_video": "CONTROL_VIDEO",
    "upscale_model": "UPSCALE_MODEL", "upscale_repeats": "UPSCALE_REPEATS",
    "upscale_tile_size": "UPSCALE_TILE_SIZE", "slg_scale": "SLG_SCALE",
    "skip_layers": "SKIP_LAYERS", "vae_tile_size": "VAE_TILE_SIZE",
    "lora_dir": "LORA_MODEL_DIR", "lora_apply_mode": "LORA_APPLY_MODE",
    "lora_strength": "LORA_STRENGTH", "extra_flags": "EXTRA_FLAGS",
    "listen_ip": "LISTEN_IP", "listen_port": "LISTEN_PORT",
}
BOOLS = {
    "hires": "HIRES", "mask_enabled": "MASK_ENABLED", "lora_enabled": "LORA_ENABLED",
    "vae_tiling": "VAE_TILING", "vae_conv_direct": "VAE_CONV_DIRECT",
    "offload": "OFFLOAD_TO_CPU", "fa": "DIFFUSION_FA", "circular": "CIRCULAR",
    "disable_metadata": "DISABLE_IMAGE_METADATA", "random_seed": "RANDOM_SEED",
    "record_history": "RECORD_HISTORY",
}
REFS = {
    "image": "REF_IMAGE", "video": "REF_VIDEO",
    "audio": "REF_AUDIO", "video_audio": "REF_VIDEO_AUDIO",
}


def profile_names():
    if not os.path.isdir(PROFILES_DIR):
        return []
    return sorted(f[:-4] for f in os.listdir(PROFILES_DIR) if f.endswith(".env"))


def load(state, name):
    config = profile_manager.parse_env_file(os.path.join(PROFILES_DIR, f"{name}.env"))
    for attr, key in SIMPLE.items():
        if key in config:
            setattr(state, attr, config[key])
    for attr, key in BOOLS.items():
        if key in config:
            setattr(state, attr, config[key].strip().lower() == "true")
    if "PROMPT" in config:
        state.prompt = config["PROMPT"]
    if "NEGATIVE_PROMPT" in config:
        state.neg_prompt = config["NEGATIVE_PROMPT"]
    if "OUTPUT" in config:
        out = config["OUTPUT"]
        state.output = out[7:] if out.startswith("output/") else out
    if "LORA_MULTIPLIER" in config:
        state.lora_strength = config["LORA_MULTIPLIER"]
    state.lora_rows = []
    if "LORA_LIST" in config and config["LORA_LIST"].strip():
        for part in config["LORA_LIST"].split(";"):
            fields = part.split("|")
            if not fields or not fields[0].strip():
                continue
            state.add_lora_row(fields[0].strip(),
                               fields[1].strip() if len(fields) > 1 else "1.0",
                               (fields[2].strip() if len(fields) > 2 else "1") in ("1", "true", "True"))
    elif config.get("LORA_MODEL_DIR", "").strip():
        state.add_lora_row(config["LORA_MODEL_DIR"].strip(), state.lora_strength, state.lora_enabled)
    for kind, key in REFS.items():
        state.ref_rows[kind] = [p.strip() for p in config.get(key, "").split(",") if p.strip()]
    # A profile saved without VIDEO_SECONDS still gets a Seconds value: it is derived
    # from Frames / FPS, as the Tk app does, so the box is not left blank.
    if "VIDEO_SECONDS" not in config:
        try:
            frames = float(state.video_frames.strip())
            fps = float(state.fps.strip()) if state.fps.strip() else 24.0
            if frames > 0 and fps > 0:
                state.video_seconds = str(round(frames / fps, 2))
        except ValueError:
            pass
    state.profile_name = name
    return config


def save(state, name):
    if not name.strip():
        return False
    out = state.output.strip()
    if out and not out.startswith("output/"):
        out = f"output/{out}"
    config = {key: getattr(state, attr) for attr, key in SIMPLE.items()}
    config.update({key: str(getattr(state, attr)).lower() for attr, key in BOOLS.items()})
    config.update({
        "PROMPT": state.prompt.strip(), "NEGATIVE_PROMPT": state.neg_prompt.strip(),
        "OUTPUT": out, "LORA_MULTIPLIER": state.lora_strength.strip(),
        "LORA_MODEL_DIR": (state.lora_rows[0]["path"] if state.lora_rows else ""),
        "LORA_LIST": ";".join(
            f"{r['path']}|{r['strength']}|{'1' if r['enabled'] else '0'}" for r in state.lora_rows),
    })
    for kind, key in REFS.items():
        config[key] = ", ".join(state.ref_paths(kind))
    profile_manager.write_env_file(os.path.join(PROFILES_DIR, f"{name.strip()}.env"), config)
    state.profile_name = name.strip()
    return True
