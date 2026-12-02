"""Cross-platform application state for the Qt UI.

Plain Python values instead of Tk StringVars: widgets read and write these
attributes directly, so the command builder and profile code stay testable
without a GUI.
"""

import os
import random

SEED_MAX = 2 ** 32 - 1
WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROFILES_DIR = os.path.join(WORKSPACE_DIR, "profiles")
OUTPUT_DIR = os.path.join(WORKSPACE_DIR, "output")
DB_PATH = os.path.join(WORKSPACE_DIR, "data.db")
SETTINGS_PATH = os.path.join(WORKSPACE_DIR, "settings.json")
CLI_PATH = os.path.expanduser("~/App/stable-diffusion.cpp/build/bin/sd-cli")
SERVER_PATH = os.path.expanduser("~/App/stable-diffusion.cpp/build/bin/sd-server")

# Paths used by the models directory scanner.
MODEL_EXTS = (".safetensors", ".gguf", ".ckpt", ".bin")


class AppState:
    """All user-editable settings plus the two row lists."""

    def __init__(self):
        self.binary = "sd-cli"
        self.mode = "img_gen"
        self.backend = "llm=cpu"
        self.model = ""
        self.t5xxl = ""
        self.llm = ""
        self.vae = ""
        self.audio_vae = ""
        self.llm_vision = ""
        self.art_style = "None"
        self.prompt = ""
        self.neg_prompt = ""

        self.width = "768"
        self.height = "768"
        self.aspect_ratio = "Custom"
        self.megapixels = "1.0"
        self.res_multiple = "8"
        self.steps = "20"
        self.cfg = "6.0"
        self.guidance = ""
        self.seed = str(random.randint(0, SEED_MAX))
        self.random_seed = True
        self.batch_count = "1"
        self.output_begin_idx = ""
        self.max_vram = "-0.1"
        self.sampler = "euler"
        self.scheduler = "discrete"
        self.flow_shift = ""
        self.video_frames = ""
        self.video_seconds = ""
        self.fps = ""
        self.output = "output_%03d.png"
        self.extra_flags = ""
        self.cache = "none"
        self.cache_option = ""

        self.init_img = ""
        self.end_img = ""
        self.strength = ""
        self.hires = False
        self.hires_scale = ""
        self.hires_denoise = ""
        self.hires_steps = ""
        self.hires_upscaler = ""
        self.hires_width = ""
        self.hires_height = ""
        self.hires_upscalers_dir = ""
        self.hires_upscale_tile_size = ""
        self.hires_sigmas = ""

        self.control_net = ""
        self.control_image = ""
        self.control_strength = "0.9"
        self.control_video = ""

        self.upscale_model = ""
        self.upscale_repeats = ""
        self.upscale_tile_size = ""

        self.slg_scale = ""
        self.skip_layers = ""
        self.vae_tile_size = ""

        self.lora_dir = "lora"
        self.lora_apply_mode = ""
        self.lora_enabled = False
        self.lora_strength = "1.0"
        self.lora_rows = []  # [{"path", "strength", "enabled"}]

        self.vae_tiling = True
        self.vae_conv_direct = False
        self.offload = True
        self.fa = True
        self.circular = False
        self.disable_metadata = False

        self.mask = ""
        self.mask_enabled = False
        self.brush_size = "30"

        # keys: image, video, audio, video_audio
        self.ref_rows = {kind: [] for kind in ("image", "video", "audio", "video_audio")}

        self.listen_ip = "0.0.0.0"
        self.listen_port = "1234"
        self.record_history = True
        self.profile_name = ""
        self.profile_list = []
        self.scanned_models = []
        self.scanned_loras = []

        # keys: attribute -> callbacks, run after that attribute is written by a widget
        self.watchers = {}

    def watch(self, attr, callback):
        self.watchers.setdefault(attr, []).append(callback)

    def notify(self, attr):
        """Runs the watchers of an attribute, e.g. the inpaint tab watching init_img."""
        for callback in self.watchers.get(attr, []):
            callback()

    def scan_models(self):
        """Collects model paths relative to the workspace, for editable combos."""
        found = []
        for folder in ("models", "lora"):
            root = os.path.join(WORKSPACE_DIR, folder)
            if not os.path.isdir(root):
                continue
            for dirpath, _, names in os.walk(root):
                for name in names:
                    if name.lower().endswith(MODEL_EXTS):
                        found.append(os.path.relpath(os.path.join(dirpath, name), WORKSPACE_DIR))
        self.scanned_models = sorted(found)
        self.scanned_loras = [p for p in self.scanned_models if p.startswith("lora/")]

    def add_lora_row(self, path="", strength="1.0", enabled=True):
        row = {"path": path, "strength": strength, "enabled": enabled}
        self.lora_rows.append(row)
        return row

    def ref_paths(self, kind):
        return [p.strip() for p in self.ref_rows[kind] if p.strip()]

    def full_path(self, path):
        return path if os.path.isabs(path) else os.path.join(WORKSPACE_DIR, path)

    def relative_path(self, path):
        if path.startswith(WORKSPACE_DIR):
            return os.path.relpath(path, WORKSPACE_DIR)
        return path
