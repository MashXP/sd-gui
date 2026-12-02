import os
import sys
import re
import time
import shlex
import random
import subprocess
import queue
import tkinter as tk
from tkinter import ttk, messagebox

import styles
import profile_manager
import cli_capabilities
import settings_store
from runner import ProcessRunner
from history_db import HistoryDB

from ui.tab_generator import GeneratorTab
from ui.tab_gallery import GalleryTab
from ui.tab_prompt_helper import PromptHelperTab
from ui.tab_history import HistoryTab
from art_styles import ART_STYLES, apply_art_style_to_prompt

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_DIR = os.path.join(WORKSPACE_DIR, "profiles")
OUTPUT_DIR = os.path.join(WORKSPACE_DIR, "output")
DB_PATH = os.path.join(WORKSPACE_DIR, "data.db")

# Path to the build binaries
CLI_PATH = os.path.expanduser("~/App/stable-diffusion.cpp/build/bin/sd-cli")
SERVER_PATH = os.path.expanduser("~/App/stable-diffusion.cpp/build/bin/sd-server")

# Seeds are rolled in the unsigned 32-bit range so they round-trip cleanly
# through the CLI, the history database and the profile .env files.
SEED_MAX = 2 ** 32 - 1

class DesktopManager:
    """Master application coordinator for SD-GUI Desktop."""
    def __init__(self, root):
        self.root = root
        self.root.title("SD-CLI Desktop Manager")
        self.root.geometry("1280x820")
        self.root.configure(bg=styles.BG_MAIN)
        self.root.resizable(True, True)
        
        try:
            self.root.attributes('-type', 'normal')
        except Exception:
            pass

        # Configure local directories
        os.makedirs(PROFILES_DIR, exist_ok=True)
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        os.makedirs(os.path.join(WORKSPACE_DIR, "models"), exist_ok=True)
        os.makedirs(os.path.join(WORKSPACE_DIR, "lora"), exist_ok=True)
        
        self.WORKSPACE_DIR = WORKSPACE_DIR
        self.PROFILES_DIR = PROFILES_DIR
        self.OUTPUT_DIR = OUTPUT_DIR
        
        # Initialize Database and Process Runner
        self.db = HistoryDB(DB_PATH)
        self.log_queue = queue.Queue()
        self.runner = ProcessRunner(self.log_queue)

        # Seed of the most recent recorded run, for the "Reuse" button
        self.last_seed = self._load_last_seed()
        
        # Styling Setup
        self.bg_main = styles.BG_MAIN
        self.bg_card = styles.BG_CARD
        self.bg_input = styles.BG_INPUT
        self.border_color = styles.BORDER_COLOR
        self.accent_blue = styles.ACCENT_BLUE
        self.text_primary = styles.TEXT_PRIMARY
        self.text_secondary = styles.TEXT_SECONDARY
        
        style = ttk.Style()
        styles.apply_styles(self.root, style)
        
        self.start_time = None
        self.timer_running = False
        
        # History recording toggle (persisted so it survives restarts)
        settings = settings_store.read_settings()
        self.var_record_history = tk.BooleanVar(
            value=bool(settings.get("record_history", True))
        )

        # Form field variables
        self.var_binary = tk.StringVar(value="sd-cli")
        self.var_mode = tk.StringVar(value="img_gen")
        self.var_backend = tk.StringVar(value="llm=cpu")
        self.var_model = tk.StringVar()
        self.var_t5xxl = tk.StringVar()
        self.var_llm = tk.StringVar()
        self.var_vae = tk.StringVar()
        self.var_width = tk.StringVar(value="768")
        self.var_height = tk.StringVar(value="768")
        # Resolution picker: aspect ratio drives width/height from a pixel budget
        self.var_aspect_ratio = tk.StringVar(value="Custom")
        self.var_megapixels = tk.StringVar(value="1.0")
        self.var_res_multiple = tk.StringVar(value="8")
        self.var_steps = tk.StringVar(value="20")
        self.var_cfg = tk.StringVar(value="6.0")
        self.var_guidance = tk.StringVar(value="")
        self.var_seed = tk.StringVar(value=str(random.randint(0, SEED_MAX)))
        self.var_random_seed = tk.BooleanVar(value=True)
        self.var_batch_count = tk.StringVar(value="1")
        self.var_output_begin_idx = tk.StringVar(value="")
        self.var_max_vram = tk.StringVar(value="-0.1")
        self.var_sampler = tk.StringVar(value="euler")
        self.var_scheduler = tk.StringVar(value="discrete")
        self.var_flow_shift = tk.StringVar(value="")
        self.var_video_frames = tk.StringVar(value="")
        self.var_video_seconds = tk.StringVar(value="")
        self.var_cache = tk.StringVar(value="none")
        self.var_cache_option = tk.StringVar(value="")
        self.var_output = tk.StringVar(value="output_%03d.png")
        self.var_extra_flags = tk.StringVar(value="")
        
        # Server specific variables
        self.var_listen_ip = tk.StringVar(value="0.0.0.0")
        self.var_listen_port = tk.StringVar(value="1234")
        
        # Highres fix & Img2Img variables
        self.var_init_img = tk.StringVar(value="")
        self.var_strength = tk.StringVar(value="")
        self.var_hires = tk.BooleanVar(value=False)
        self.var_hires_scale = tk.StringVar(value="")
        self.var_hires_denoise = tk.StringVar(value="")
        self.var_hires_steps = tk.StringVar(value="")
        self.var_hires_upscaler = tk.StringVar(value="")
        self.var_hires_width = tk.StringVar(value="")
        self.var_hires_height = tk.StringVar(value="")
        self.var_hires_upscalers_dir = tk.StringVar(value="")
        self.var_hires_upscale_tile_size = tk.StringVar(value="")
        self.var_hires_sigmas = tk.StringVar(value="")

        # ControlNet variables
        self.var_control_net = tk.StringVar(value="")
        self.var_control_image = tk.StringVar(value="")
        self.var_control_strength = tk.StringVar(value="0.9")
        self.var_control_video = tk.StringVar(value="")

        # Upscale mode variables
        self.var_upscale_model = tk.StringVar(value="")
        self.var_upscale_repeats = tk.StringVar(value="")
        self.var_upscale_tile_size = tk.StringVar(value="")
        
        # Advanced SLG & Tiling & LoRA variables
        self.var_slg_scale = tk.StringVar(value="")
        self.var_skip_layers = tk.StringVar(value="")
        self.var_vae_tile_size = tk.StringVar(value="")
        self.var_lora_dir = tk.StringVar(value="lora")
        self.var_lora_apply_mode = tk.StringVar(value="")
        self.var_lora_enabled = tk.BooleanVar(value=False)
        self.var_lora_strength = tk.StringVar(value="1.0")
        
        # Boolean advanced flags
        self.var_vae_tiling = tk.BooleanVar(value=True)
        self.var_vae_conv_direct = tk.BooleanVar(value=False)
        self.var_offload = tk.BooleanVar(value=True)
        self.var_fa = tk.BooleanVar(value=True)
        self.var_circular = tk.BooleanVar(value=False)
        self.var_disable_metadata = tk.BooleanVar(value=False)
        
        # Art Style variable ("None" means disabled)
        self.var_art_style = tk.StringVar(value="None")
        
        # MiniMax-H3 & Ref2VA variables
        self.var_audio_vae = tk.StringVar(value="")
        self.var_llm_vision = tk.StringVar(value="")
        self.var_fps = tk.StringVar(value="")
        self.var_end_img = tk.StringVar(value="")

        # Inpaint mask, drawn in the Inpaint tab
        self.var_mask = tk.StringVar(value="")
        self.var_mask_enabled = tk.BooleanVar(value=False)
        self.var_brush_size = tk.StringVar(value="30")

        self.profile_list = []
        self.scanned_models = []
        self.scanned_loras = []
        
        # Ask the binary which samplers and schedulers it supports, so the
        # dropdowns track the installed build instead of a hardcoded list that
        # can omit required values such as "flux" for Flux and Qwen-Image-2.1.
        self.cli_options = cli_capabilities.discover(CLI_PATH)
        self.sampling_method_options = self.cli_options["sampling_methods"]
        self.scheduler_options = self.cli_options["schedulers"]
        self.cache_mode_options = self.cli_options["cache_modes"]
        
        self.build_ui()
        
        # Scan and load profile selections
        self.scan_workspace()
        self.load_profiles_list()
        
        # Setup polling logs queue
        self.root.after(100, self.poll_log_queue)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def scan_workspace(self):
        self.scanned_models = []
        models_dir = os.path.join(WORKSPACE_DIR, "models")
        if os.path.exists(models_dir):
            for root, dirs, files in os.walk(models_dir, followlinks=True):
                for file in files:
                    if file.endswith(('.safetensors', '.gguf', '.ckpt')):
                        full_path = os.path.join(root, file)
                        rel_path = os.path.relpath(full_path, WORKSPACE_DIR)
                        self.scanned_models.append(rel_path)
        self.scanned_models.sort()
        
        self.scanned_loras = []
        lora_dir = os.path.join(WORKSPACE_DIR, "lora")
        if os.path.exists(lora_dir):
            for root, dirs, files in os.walk(lora_dir, followlinks=True):
                for file in files:
                    if file.endswith(('.safetensors', '.gguf', '.ckpt', '.pt')) and not file.startswith("put_"):
                        full_path = os.path.join(root, file)
                        rel_path = os.path.relpath(full_path, WORKSPACE_DIR)
                        self.scanned_loras.append(rel_path)
        self.scanned_loras.sort()
        
        combo_list = [self.generator_tab.combo_model, self.generator_tab.combo_t5xxl, self.generator_tab.combo_llm, self.generator_tab.combo_vae]
        if hasattr(self.generator_tab, 'combo_llm_vision'):
            combo_list.append(self.generator_tab.combo_llm_vision)
        if hasattr(self.generator_tab, 'combo_audio_vae'):
            combo_list.append(self.generator_tab.combo_audio_vae)
        for combo in combo_list:
            combo['values'] = [""] + self.scanned_models
            
        self.generator_tab.refresh_lora_combos()

    def refresh_cli_options(self):
        """Re-reads the binary's supported samplers and schedulers.

        Keeps the dropdowns current if the sd-cli build is replaced, and
        updates the value lists in place so the current selection is kept.
        """
        self.cli_options = cli_capabilities.discover(CLI_PATH)
        self.sampling_method_options = self.cli_options["sampling_methods"]
        self.scheduler_options = self.cli_options["schedulers"]
        self.cache_mode_options = self.cli_options["cache_modes"]

        tab = getattr(self, "generator_tab", None)
        if tab is None:
            return self.cli_options
        tab.sampling_method_options = self.sampling_method_options
        tab.scheduler_options = self.scheduler_options
        tab.cache_mode_options = self.cache_mode_options
        if hasattr(tab, "combo_sampler"):
            tab.combo_sampler['values'] = self.sampling_method_options
        if hasattr(tab, "combo_sched"):
            tab.combo_sched['values'] = [""] + self.scheduler_options
        if hasattr(tab, "combo_cache"):
            tab.combo_cache['values'] = ["none"] + self.cache_mode_options
        return self.cli_options

    def reload_workspace(self):
        """Rescans models, LoRAs and profiles so newly added files show up.

        scan_workspace() rewrites the combobox values but does not touch their
        textvariables, so the currently selected model, encoder and LoRA are
        all preserved across a reload.
        """
        self.scan_workspace()
        self.load_profiles_list()
        # Also re-read the binary, so a newly installed build gets its
        # samplers and schedulers without restarting the app.
        self.refresh_cli_options()
        self.generator_tab.update_cmd_preview()
        self.show_toast(
            f"Reloaded: {len(self.scanned_models)} models, {len(self.scanned_loras)} LoRAs"
        )

    def load_profiles_list(self):
        self.profile_list = [f[:-4] for f in os.listdir(PROFILES_DIR) if f.endswith(".env")]
        self.profile_list.sort()
        self.generator_tab.combo_profile['values'] = self.profile_list

    def build_ui(self):
        # Main Application Container
        self.main_container = tk.Frame(self.root, bg=self.bg_main)
        self.main_container.pack(fill=tk.BOTH, expand=True)
        
        self.generator_tab = GeneratorTab(self.main_container, self)
        
        # Expose sub-tabs and right notebook for application-level access
        self.gallery_tab = self.generator_tab.gallery_tab
        self.prompt_helper_tab = self.generator_tab.prompt_helper_tab
        self.history_tab = self.generator_tab.history_tab
        self.notebook = self.generator_tab.right_notebook

    def build_command_list(self, generator_tab=None):
        if generator_tab is None:
            generator_tab = getattr(self, 'generator_tab', None)
        if generator_tab is None:
            return []

        binary = self.var_binary.get()
        binary_path = SERVER_PATH if binary == "sd-server" else CLI_PATH
        
        cmd = [binary_path]
        
        mode = self.var_mode.get().strip()
        if mode and binary == "sd-cli":
            cmd += ["-M", mode]
            
        model = self.var_model.get().strip()
        vae = self.var_vae.get().strip()
        t5xxl = self.var_t5xxl.get().strip()
        llm = self.var_llm.get().strip()
        
        if model:
            if not vae and not llm and not t5xxl:
                cmd += ["-m", model]
            else:
                cmd += ["--diffusion-model", model]
                
        if vae:
            cmd += ["--vae", vae]
        if t5xxl:
            cmd += ["--t5xxl", t5xxl]
        if llm:
            cmd += ["--llm", llm]
        audio_vae = self.var_audio_vae.get().strip()
        if audio_vae:
            cmd += ["--audio-vae", audio_vae]
        llm_vision = self.var_llm_vision.get().strip()
        if llm_vision:
            cmd += ["--llm_vision", llm_vision]
            
        backend = self.var_backend.get()
        if backend:
            cmd += ["--backend", backend]
            
        prompt = generator_tab.entry_prompt.get("1.0", "end-1c").strip()
        art_style = self.var_art_style.get().strip()
        if art_style and art_style != "None":
            prompt = apply_art_style_to_prompt(art_style, prompt)

        lora_rows = generator_tab.get_lora_rows()
        if self.var_lora_enabled.get():
            multiplier = self._parse_float(self.var_lora_strength.get(), 1.0)
            for path, strength, enabled in lora_rows:
                if not (path and enabled):
                    continue
                full_lora = os.path.join(WORKSPACE_DIR, path) if not os.path.isabs(path) else path
                if not os.path.isfile(full_lora):
                    continue
                lora_stem = os.path.splitext(os.path.basename(path))[0]
                # The row strength and the global multiplier combine into the
                # weight the CLI reads out of the prompt tag.
                tag = f"<lora:{lora_stem}:{self._format_weight(multiplier * self._parse_float(strength, 1.0))}>"
                if tag.lower() not in prompt.lower():
                    prompt = f"{prompt} {tag}".strip()
                    
        if prompt:
            cmd += ["-p", prompt]
            
        if binary == "sd-cli":
            neg_prompt = generator_tab.entry_neg_prompt.get("1.0", "end-1c").strip()
            if neg_prompt:
                cmd += ["-n", neg_prompt]
            
        steps = self.var_steps.get().strip()
        if steps:
            cmd += ["--steps", steps]
            
        sampler = self.var_sampler.get().strip()
        if sampler:
            cmd += ["--sampling-method", sampler]
            
        # Left empty by default so sd.cpp applies its model-specific default,
        # which is what Flux and Qwen-Image-2.1 need (the "flux" scheduler).
        scheduler = self.var_scheduler.get().strip()
        if scheduler:
            cmd += ["--scheduler", scheduler]
            
        cfg = self.var_cfg.get().strip()
        if cfg:
            cmd += ["--cfg-scale", cfg]
            
        guidance = self.var_guidance.get().strip()
        if guidance:
            cmd += ["--guidance", guidance]
            
        seed = self.var_seed.get().strip()
        if seed:
            cmd += ["--seed", seed]
            
        if binary == "sd-cli":
            batch_count = self.var_batch_count.get().strip()
            if batch_count and batch_count != "1":
                cmd += ["-b", batch_count]
                
            begin_idx = self.var_output_begin_idx.get().strip()
            if begin_idx:
                cmd += ["--output-begin-idx", begin_idx]
            
        w = self.var_width.get()
        if w:
            cmd += ["-W", w]
            
        h = self.var_height.get()
        if h:
            cmd += ["-H", h]
            
        vram = self.var_max_vram.get().strip()
        if vram:
            cmd += ["--max-vram", vram]
            
        flow_shift = self.var_flow_shift.get().strip()
        if flow_shift:
            cmd += ["--flow-shift", flow_shift]

        video_frames = self.var_video_frames.get().strip()
        if video_frames:
            cmd += ["--video-frames", video_frames]
            
        fps = self.var_fps.get().strip()
        if fps:
            cmd += ["--fps", fps]

        init_img = self.var_init_img.get().strip()
        if init_img:
            cmd += ["-i", init_img]

        end_img = self.var_end_img.get().strip()
        if end_img:
            cmd += ["--end-img", end_img]

        # The mask is written by the Inpaint tab; a stale profile path with no
        # file behind it must not be sent to the CLI.
        mask = self.var_mask.get().strip()
        if mask:
            full_mask = mask if os.path.isabs(mask) else os.path.join(WORKSPACE_DIR, mask)
            if os.path.isfile(full_mask):
                cmd += ["--mask", mask]

        # Reference rows are the source of truth: one flag per row, in row order.
        # --ref-video-audio pairs with --ref-video by index, so the video row list
        # and the audio row list must keep the same order.
        for flag, kind in [("-r", "image"), ("--ref-video", "video"), ("--ref-audio", "audio"), ("--ref-video-audio", "video_audio")]:
            for path in generator_tab.get_ref_paths(kind):
                cmd += [flag, path]

        cache = self.var_cache.get()
        if cache != "none":
            cmd += ["--cache-mode", cache]
            
        cache_opt = self.var_cache_option.get().strip()
        if cache_opt:
            cmd += ["--cache-option", cache_opt]
            
        strength = self.var_strength.get().strip()
        if strength:
            cmd += ["--strength", strength]
            
        if self.var_hires.get():
            cmd += ["--hires"]
            
            hscale = self.var_hires_scale.get().strip() or "2.0"
            cmd += ["--hires-scale", hscale]
            
            hdenoise = self.var_hires_denoise.get().strip() or "0.7"
            cmd += ["--hires-denoising-strength", hdenoise]
            
            hsteps = self.var_hires_steps.get().strip()
            if hsteps:
                cmd += ["--hires-steps", hsteps]

            for flag, var in [
                ("--hires-upscaler", self.var_hires_upscaler),
                ("--hires-width", self.var_hires_width),
                ("--hires-height", self.var_hires_height),
                ("--hires-upscalers-dir", self.var_hires_upscalers_dir),
                ("--hires-upscale-tile-size", self.var_hires_upscale_tile_size),
                ("--hires-sigmas", self.var_hires_sigmas),
            ]:
                value = var.get().strip()
                if value:
                    cmd += [flag, value]

        # Upscale mode only: the flags are accepted everywhere but select the
        # ESRGAN pass only when the run mode is upscale.
        if mode == "upscale":
            for flag, var in [
                ("--upscale-model", self.var_upscale_model),
                ("--upscale-repeats", self.var_upscale_repeats),
                ("--upscale-tile-size", self.var_upscale_tile_size),
            ]:
                value = var.get().strip()
                if value:
                    cmd += [flag, value]
            
        # ControlNet: a model, image, or video directory selects the pass. The
        # strength uses the CLI default of 0.9 when the field is left empty.
        if (self.var_control_net.get().strip() or self.var_control_image.get().strip()
                or self.var_control_video.get().strip()):
            for flag, var in [
                ("--control-net", self.var_control_net),
                ("--control-image", self.var_control_image),
                ("--control-video", self.var_control_video),
            ]:
                value = var.get().strip()
                if value:
                    cmd += [flag, value]
            control_strength = self.var_control_strength.get().strip() or "0.9"
            cmd += ["--control-strength", control_strength]
            
        slg = self.var_slg_scale.get().strip()
        if slg:
            cmd += ["--slg-scale", slg]
            
        skip = self.var_skip_layers.get().strip()
        if skip:
            cmd += ["--skip-layers", skip]
            
        vsize = self.var_vae_tile_size.get().strip()
        if vsize:
            cmd += ["--vae-tile-size", vsize]
            
        if self.var_lora_enabled.get():
            lora_paths = [path for path, _, enabled in lora_rows if path and enabled]
            if lora_paths:
                # One directory for the CLI to load the tags from: the directory
                # of the first enabled LoRA.
                lora_dir = os.path.dirname(lora_paths[0]) or "."
                cmd += ["--lora-model-dir", lora_dir]
            lora_mode = self.var_lora_apply_mode.get().strip()
            if lora_mode:
                cmd += ["--lora-apply-mode", lora_mode]
            
        if self.var_vae_tiling.get():
            cmd += ["--vae-tiling"]
        if self.var_vae_conv_direct.get():
            cmd += ["--vae-conv-direct"]
        if self.var_offload.get():
            cmd += ["--offload-to-cpu"]
        if self.var_fa.get():
            # --diffusion-fa is deprecated; use the flash-attn flag instead
            cmd += ["--flash-attn", "off,diffusion=on"]
        if self.var_circular.get():
            cmd += ["--circular"]
        if self.var_disable_metadata.get():
            cmd += ["--disable-image-metadata"]
            
        extra = self.var_extra_flags.get().strip()
        if extra:
            cmd += extra.split()
            
        if binary == "sd-cli":
            out_val = self.var_output.get().strip()
            if out_val:
                if not out_val.startswith("output/"):
                    out_val = f"output/{out_val}"
                cmd += ["-o", out_val]
        else:
            ip = self.var_listen_ip.get().strip()
            if ip:
                cmd += ["--listen-ip", ip]
            port = self.var_listen_port.get().strip()
            if port:
                cmd += ["--listen-port", port]
                
        return cmd

    @staticmethod
    def _parse_float(value, default):
        """Reads a float field, falling back to the default on junk."""
        try:
            return float(str(value).strip())
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _format_weight(weight):
        """Writes a LoRA weight without trailing zeros, e.g. 1.0 -> 1."""
        return f"{weight:g}"

    def copy_command(self):
        cmd = self.build_command_list()
        self.copy_to_clipboard(shlex.join(cmd))
        self.show_toast("Command copied to clipboard!")

    def on_profile_selected(self, event):
        name = self.generator_tab.combo_profile.get()
        if not name:
            return
            
        profile_path = os.path.join(PROFILES_DIR, f"{name}.env")
        config = profile_manager.parse_env_file(profile_path)
        
        if "BINARY" in config: self.var_binary.set(config["BINARY"])
        if "MODE" in config: self.var_mode.set(config["MODE"])
        if "MODEL" in config: self.var_model.set(config["MODEL"])
        if "VAE" in config: self.var_vae.set(config["VAE"])
        if "T5XXL" in config: self.var_t5xxl.set(config["T5XXL"])
        if "LLM" in config: self.var_llm.set(config["LLM"])
        if "AUDIO_VAE" in config: self.var_audio_vae.set(config["AUDIO_VAE"])
        if "LLM_VISION" in config: self.var_llm_vision.set(config["LLM_VISION"])
        if "BACKEND" in config: self.var_backend.set(config["BACKEND"])
        
        self.generator_tab.entry_prompt.delete("1.0", tk.END)
        if "PROMPT" in config: self.generator_tab.entry_prompt.insert("1.0", config["PROMPT"])
        
        self.generator_tab.entry_neg_prompt.delete("1.0", tk.END)
        if "NEGATIVE_PROMPT" in config: self.generator_tab.entry_neg_prompt.insert("1.0", config["NEGATIVE_PROMPT"])
        
        if "WIDTH" in config: self.var_width.set(config["WIDTH"])
        if "HEIGHT" in config: self.var_height.set(config["HEIGHT"])
        if "ASPECT_RATIO" in config: self.var_aspect_ratio.set(config["ASPECT_RATIO"])
        if "MEGAPIXELS" in config: self.var_megapixels.set(config["MEGAPIXELS"])
        if "RES_MULTIPLE" in config: self.var_res_multiple.set(config["RES_MULTIPLE"])
        if "STEPS" in config: self.var_steps.set(config["STEPS"])
        if "CFG_SCALE" in config: self.var_cfg.set(config["CFG_SCALE"])
        if "GUIDANCE" in config: self.var_guidance.set(config["GUIDANCE"])
        if "SEED" in config: self.var_seed.set(config["SEED"])
        if "BATCH_COUNT" in config: self.var_batch_count.set(config["BATCH_COUNT"])
        if "OUTPUT_BEGIN_IDX" in config: self.var_output_begin_idx.set(config["OUTPUT_BEGIN_IDX"])
        if "MAX_VRAM" in config: self.var_max_vram.set(config["MAX_VRAM"])
        
        if "SAMPLING_METHOD" in config: self.var_sampler.set(config["SAMPLING_METHOD"])
        if "SCHEDULER" in config: self.var_scheduler.set(config["SCHEDULER"])
        if "FLOW_SHIFT" in config: self.var_flow_shift.set(config["FLOW_SHIFT"])
        if "VIDEO_FRAMES" in config: self.var_video_frames.set(config["VIDEO_FRAMES"])
        if "FPS" in config: self.var_fps.set(config["FPS"])
        if "VIDEO_SECONDS" in config:
            self.var_video_seconds.set(config["VIDEO_SECONDS"])
        else:
            try:
                vf = float(self.var_video_frames.get().strip())
                fps_val = float(self.var_fps.get().strip()) if self.var_fps.get().strip() else 24.0
                if vf > 0 and fps_val > 0:
                    self.var_video_seconds.set(str(round(vf / fps_val, 2)))
            except Exception:
                pass
        if "CACHE_MODE" in config: self.var_cache.set(config["CACHE_MODE"])
        if "CACHE_OPTION" in config: self.var_cache_option.set(config["CACHE_OPTION"])
        if "EXTRA_FLAGS" in config: self.var_extra_flags.set(config["EXTRA_FLAGS"])
        
        if "INIT_IMG" in config: self.var_init_img.set(config["INIT_IMG"])
        if "END_IMG" in config: self.var_end_img.set(config["END_IMG"])
        if "MASK" in config: self.var_mask.set(config["MASK"])
        if "MASK_ENABLED" in config: self.var_mask_enabled.set(config["MASK_ENABLED"].lower() == "true")
        if "BRUSH_SIZE" in config: self.var_brush_size.set(config["BRUSH_SIZE"])
        if "REF_IMAGE" in config: self.generator_tab.set_ref_rows("image", config["REF_IMAGE"])
        if "REF_VIDEO" in config: self.generator_tab.set_ref_rows("video", config["REF_VIDEO"])
        if "REF_AUDIO" in config: self.generator_tab.set_ref_rows("audio", config["REF_AUDIO"])
        if "REF_VIDEO_AUDIO" in config: self.generator_tab.set_ref_rows("video_audio", config["REF_VIDEO_AUDIO"])
        if "STRENGTH" in config: self.var_strength.set(config["STRENGTH"])
        if "HIRES" in config: self.var_hires.set(config["HIRES"].lower() == "true")
        if "HIRES_SCALE" in config: self.var_hires_scale.set(config["HIRES_SCALE"])
        if "HIRES_DENOISING_STRENGTH" in config: self.var_hires_denoise.set(config["HIRES_DENOISING_STRENGTH"])
        if "HIRES_STEPS" in config: self.var_hires_steps.set(config["HIRES_STEPS"])
        if "HIRES_UPSCALER" in config: self.var_hires_upscaler.set(config["HIRES_UPSCALER"])
        if "HIRES_WIDTH" in config: self.var_hires_width.set(config["HIRES_WIDTH"])
        if "HIRES_HEIGHT" in config: self.var_hires_height.set(config["HIRES_HEIGHT"])
        if "HIRES_UPSCALERS_DIR" in config: self.var_hires_upscalers_dir.set(config["HIRES_UPSCALERS_DIR"])
        if "HIRES_UPSCALE_TILE_SIZE" in config: self.var_hires_upscale_tile_size.set(config["HIRES_UPSCALE_TILE_SIZE"])
        if "HIRES_SIGMAS" in config: self.var_hires_sigmas.set(config["HIRES_SIGMAS"])
        if "CONTROL_NET" in config: self.var_control_net.set(config["CONTROL_NET"])
        if "CONTROL_IMAGE" in config: self.var_control_image.set(config["CONTROL_IMAGE"])
        if "CONTROL_STRENGTH" in config: self.var_control_strength.set(config["CONTROL_STRENGTH"])
        if "CONTROL_VIDEO" in config: self.var_control_video.set(config["CONTROL_VIDEO"])
        if "UPSCALE_MODEL" in config: self.var_upscale_model.set(config["UPSCALE_MODEL"])
        if "UPSCALE_REPEATS" in config: self.var_upscale_repeats.set(config["UPSCALE_REPEATS"])
        if "UPSCALE_TILE_SIZE" in config: self.var_upscale_tile_size.set(config["UPSCALE_TILE_SIZE"])
        
        if "SLG_SCALE" in config: self.var_slg_scale.set(config["SLG_SCALE"])
        if "SKIP_LAYERS" in config: self.var_skip_layers.set(config["SKIP_LAYERS"])
        if "VAE_TILE_SIZE" in config: self.var_vae_tile_size.set(config["VAE_TILE_SIZE"])
        if "LORA_MODEL_DIR" in config: self.var_lora_dir.set(config["LORA_MODEL_DIR"])
        if "LORA_APPLY_MODE" in config: self.var_lora_apply_mode.set(config["LORA_APPLY_MODE"])
        if "LORA_ENABLED" in config: self.var_lora_enabled.set(config["LORA_ENABLED"].lower() == "true")
        if "LORA_STRENGTH" in config: self.var_lora_strength.set(config["LORA_STRENGTH"])
        if "LORA_MULTIPLIER" in config: self.var_lora_strength.set(config["LORA_MULTIPLIER"])
        if "LORA_LIST" in config:
            self.generator_tab.set_lora_list(config["LORA_LIST"])
        elif config.get("LORA_MODEL_DIR", "").strip():
            # Older profiles store one LoRA as a single path: show it as one row.
            enabled = "1" if self.var_lora_enabled.get() else "0"
            self.generator_tab.set_lora_list(f"{config['LORA_MODEL_DIR'].strip()}|{self.var_lora_strength.get()}|{enabled}")
        
        if "CIRCULAR" in config: self.var_circular.set(config["CIRCULAR"].lower() == "true")
        if "DISABLE_IMAGE_METADATA" in config: self.var_disable_metadata.set(config["DISABLE_IMAGE_METADATA"].lower() == "true")
        
        if "OUTPUT" in config: 
            out = config["OUTPUT"]
            if out.startswith("output/"):
                out = out[7:]
            self.var_output.set(out)
        
        if "VAE_TILING" in config: self.var_vae_tiling.set(config["VAE_TILING"].lower() == "true")
        if "VAE_CONV_DIRECT" in config: self.var_vae_conv_direct.set(config["VAE_CONV_DIRECT"].lower() == "true")
        if "OFFLOAD_TO_CPU" in config: self.var_offload.set(config["OFFLOAD_TO_CPU"].lower() == "true")
        if "DIFFUSION_FA" in config: self.var_fa.set(config["DIFFUSION_FA"].lower() == "true")
        
        if "LISTEN_IP" in config: self.var_listen_ip.set(config["LISTEN_IP"])
        if "LISTEN_PORT" in config: self.var_listen_port.set(config["LISTEN_PORT"])
        
        self.generator_tab.entry_save_name.delete(0, tk.END)
        self.generator_tab.entry_save_name.insert(0, name)
        
        self.generator_tab.update_layout_for_binary_mode()

    def save_profile(self):
        name = self.generator_tab.entry_save_name.get().strip()
        if not name:
            messagebox.showwarning("Name Required", "Please enter a profile name first.")
            return
            
        out_val = self.var_output.get().strip()
        if out_val and not out_val.startswith("output/"):
            out_val = f"output/{out_val}"

        # LoRA rows are the source of truth; LORA_MODEL_DIR is kept as the
        # directory of the first row so older profile readers still find it.
        lora_rows = self.generator_tab.get_lora_rows()
        lora_dir = os.path.dirname(lora_rows[0][0]) if lora_rows and lora_rows[0][0] else ""

        config = {
            "BINARY": self.var_binary.get(),
            "MODE": self.var_mode.get().strip(),
            "MODEL": self.var_model.get(),
            "VAE": self.var_vae.get(),
            "T5XXL": self.var_t5xxl.get(),
            "LLM": self.var_llm.get(),
            "AUDIO_VAE": self.var_audio_vae.get().strip(),
            "LLM_VISION": self.var_llm_vision.get().strip(),
            "BACKEND": self.var_backend.get(),
            "PROMPT": self.generator_tab.entry_prompt.get("1.0", "end-1c").strip(),
            "NEGATIVE_PROMPT": self.generator_tab.entry_neg_prompt.get("1.0", "end-1c").strip(),
            "WIDTH": self.var_width.get(),
            "HEIGHT": self.var_height.get(),
            "ASPECT_RATIO": self.var_aspect_ratio.get(),
            "MEGAPIXELS": self.var_megapixels.get(),
            "RES_MULTIPLE": self.var_res_multiple.get(),
            "STEPS": self.var_steps.get(),
            "CFG_SCALE": self.var_cfg.get(),
            "GUIDANCE": self.var_guidance.get(),
            "SEED": self.var_seed.get(),
            "BATCH_COUNT": self.var_batch_count.get().strip(),
            "OUTPUT_BEGIN_IDX": self.var_output_begin_idx.get().strip(),
            "MAX_VRAM": self.var_max_vram.get(),
            "SAMPLING_METHOD": self.var_sampler.get(),
            "SCHEDULER": self.var_scheduler.get(),
            "FLOW_SHIFT": self.var_flow_shift.get().strip(),
            "VIDEO_FRAMES": self.var_video_frames.get().strip(),
            "VIDEO_SECONDS": self.var_video_seconds.get().strip(),
            "FPS": self.var_fps.get().strip(),
            "CACHE_MODE": self.var_cache.get(),
            "CACHE_OPTION": self.var_cache_option.get().strip(),
            "INIT_IMG": self.var_init_img.get().strip(),
            "END_IMG": self.var_end_img.get().strip(),
            "MASK": self.var_mask.get().strip(),
            "MASK_ENABLED": str(self.var_mask_enabled.get()).lower(),
            "BRUSH_SIZE": self.var_brush_size.get().strip(),
            "REF_IMAGE": self.generator_tab.get_ref_string("image"),
            "REF_VIDEO": self.generator_tab.get_ref_string("video"),
            "REF_AUDIO": self.generator_tab.get_ref_string("audio"),
            "REF_VIDEO_AUDIO": self.generator_tab.get_ref_string("video_audio"),
            "STRENGTH": self.var_strength.get().strip(),
            "HIRES": str(self.var_hires.get()).lower(),
            "HIRES_SCALE": self.var_hires_scale.get().strip(),
            "HIRES_DENOISING_STRENGTH": self.var_hires_denoise.get().strip(),
            "HIRES_STEPS": self.var_hires_steps.get().strip(),
            "HIRES_UPSCALER": self.var_hires_upscaler.get().strip(),
            "HIRES_WIDTH": self.var_hires_width.get().strip(),
            "HIRES_HEIGHT": self.var_hires_height.get().strip(),
            "HIRES_UPSCALERS_DIR": self.var_hires_upscalers_dir.get().strip(),
            "HIRES_UPSCALE_TILE_SIZE": self.var_hires_upscale_tile_size.get().strip(),
            "HIRES_SIGMAS": self.var_hires_sigmas.get().strip(),
            "CONTROL_NET": self.var_control_net.get().strip(),
            "CONTROL_IMAGE": self.var_control_image.get().strip(),
            "CONTROL_STRENGTH": self.var_control_strength.get().strip(),
            "CONTROL_VIDEO": self.var_control_video.get().strip(),
            "UPSCALE_MODEL": self.var_upscale_model.get().strip(),
            "UPSCALE_REPEATS": self.var_upscale_repeats.get().strip(),
            "UPSCALE_TILE_SIZE": self.var_upscale_tile_size.get().strip(),
            "SLG_SCALE": self.var_slg_scale.get().strip(),
            "SKIP_LAYERS": self.var_skip_layers.get().strip(),
            "VAE_TILE_SIZE": self.var_vae_tile_size.get().strip(),
            "LORA_MODEL_DIR": lora_dir,
            "LORA_APPLY_MODE": self.var_lora_apply_mode.get().strip(),
            "LORA_ENABLED": str(self.var_lora_enabled.get()).lower(),
            "LORA_STRENGTH": self.var_lora_strength.get().strip(),
            "LORA_MULTIPLIER": self.var_lora_strength.get().strip(),
            "LORA_LIST": self.generator_tab.get_lora_list_string(),
            "CIRCULAR": str(self.var_circular.get()).lower(),
            "DISABLE_IMAGE_METADATA": str(self.var_disable_metadata.get()).lower(),
            "OUTPUT": out_val,
            "VAE_TILING": str(self.var_vae_tiling.get()).lower(),
            "VAE_CONV_DIRECT": str(self.var_vae_conv_direct.get()).lower(),
            "OFFLOAD_TO_CPU": str(self.var_offload.get()).lower(),
            "DIFFUSION_FA": str(self.var_fa.get()).lower(),
            "EXTRA_FLAGS": self.var_extra_flags.get().strip(),
            "LISTEN_IP": self.var_listen_ip.get().strip(),
            "LISTEN_PORT": self.var_listen_port.get().strip(),
        }
        
        profile_path = os.path.join(PROFILES_DIR, f"{name}.env")
        profile_manager.write_env_file(profile_path, config)
        
        self.load_profiles_list()
        self.generator_tab.combo_profile.set(name)
        self.show_toast(f"Profile '{name}' saved!")

    def rename_profile(self):
        current = self.generator_tab.combo_profile.get().strip()
        new_name = self.generator_tab.entry_save_name.get().strip()
        if not current:
            messagebox.showwarning("No Profile Selected", "Select a profile to rename.")
            return
        if not new_name:
            messagebox.showwarning("Name Required", "Enter a new profile name first.")
            return
        if new_name == current:
            return
        old_path = os.path.join(PROFILES_DIR, f"{current}.env")
        new_path = os.path.join(PROFILES_DIR, f"{new_name}.env")
        if not os.path.exists(old_path):
            messagebox.showerror("Error", f"Profile file not found:\n{old_path}")
            return
        if os.path.exists(new_path):
            messagebox.showwarning("Name Exists", f"A profile named '{new_name}' already exists.")
            return
        os.rename(old_path, new_path)
        self.load_profiles_list()
        self.generator_tab.combo_profile.set(new_name)
        self.generator_tab.entry_save_name.delete(0, tk.END)
        self.generator_tab.entry_save_name.insert(0, new_name)
        self.show_toast(f"Profile renamed to '{new_name}'!")

    def delete_profile(self):
        name = self.generator_tab.combo_profile.get().strip()
        if not name:
            messagebox.showwarning("No Profile Selected", "Select a profile to delete.")
            return
        profile_path = os.path.join(PROFILES_DIR, f"{name}.env")
        if not os.path.exists(profile_path):
            messagebox.showerror("Error", f"Profile file not found:\n{profile_path}")
            return
        if not messagebox.askyesno("Delete Profile", f"Delete profile '{name}'?\nThis cannot be undone."):
            return
        os.remove(profile_path)
        self.load_profiles_list()
        self.generator_tab.combo_profile.set("")
        self.generator_tab.entry_save_name.delete(0, tk.END)
        self.show_toast(f"Profile '{name}' deleted!")

    def roll_seed(self):
        """Generates a new random seed and shows it in the seed field."""
        self.var_seed.set(str(random.randint(0, SEED_MAX)))
        # Guard: the generator tab is still being built the first time this runs
        # (via on_random_seed_toggle), so it may not be attached to the app yet.
        tab = getattr(self, "generator_tab", None)
        if tab is not None:
            tab.update_cmd_preview()

    def _load_last_seed(self):
        """Returns the seed of the most recent recorded run, or None if there is none."""
        try:
            rows = self.db.get_all(limit=1)
            if not rows:
                return None
            # Column order: id, date_str, model, prompt, negative_prompt,
            #               width, height, seed, ...
            seed = str(rows[0][7]).strip()
            return seed if seed and seed.lstrip("-").isdigit() else None
        except Exception:
            return None

    def apply_previous_seed(self):
        """Puts the previous run's seed back in the field and locks it."""
        if not self.last_seed:
            self.show_toast("No previous seed available")
            return
        self.var_seed.set(self.last_seed)
        # Lock the seed, otherwise the next run would immediately re-roll it.
        self.var_random_seed.set(False)
        tab = getattr(self, "generator_tab", None)
        if tab is not None:
            tab.update_cmd_preview()
        self.show_toast(f"Reused previous seed: {self.last_seed}")

    def set_record_history(self, enabled):
        """Sets the history recording toggle and persists it for the next launch."""
        self.var_record_history.set(bool(enabled))
        settings_store.write_setting("record_history", bool(enabled))

    def clear_logs(self):
        self.generator_tab.text_terminal.delete("1.0", tk.END)

    def copy_logs(self):
        logs = self.generator_tab.text_terminal.get("1.0", tk.END)
        max_len = 50000
        if len(logs) > max_len:
            logs = f"[Logs truncated - showing last {max_len} characters]\n" + logs[-max_len:]
        self.copy_to_clipboard(logs.strip())
        if len(logs) > max_len:
            self.show_toast("Logs copied (trimmed)!")
        else:
            self.show_toast("Console logs copied!")

    def show_toast(self, message, duration=1500):
        """Shows a small transient popup near the bottom-centre of the window.

        The toast is drawn inside the main window rather than as a separate
        override-redirect Toplevel. A Toplevel has no intrinsic size of its own,
        so it inherits the parent's geometry, and the window manager
        intermittently discards the requested size -- that is what made toasts
        sometimes render as a panel the size of the whole window. The toast
        sits inside the window bounds anyway, so an in-window overlay gives the
        same result with no window manager involved.
        """
        frame = getattr(self, "_toast_frame", None)
        if frame is None or not frame.winfo_exists():
            frame = tk.Frame(
                self.root, bg=self.bg_input, bd=1,
                relief=tk.SOLID, highlightbackground=self.border_color
            )
            self._toast_label = tk.Label(
                frame, text="", bg=self.bg_input, fg=self.accent_blue,
                font=styles.FONT_TITLE, padx=15, pady=8
            )
            self._toast_label.pack()
            self._toast_frame = frame
            self._toast_after = None
        elif getattr(self, "_toast_after", None) is not None:
            try:
                self.root.after_cancel(self._toast_after)
            except Exception:
                pass

        self._toast_label.config(text=message)
        self.root.update_idletasks()

        # Size from the label, then anchor the frame's bottom-left corner just
        # above the bottom edge of the window, horizontally centred.
        tw = self._toast_label.winfo_reqwidth()
        th = self._toast_label.winfo_reqheight()
        frame.place(relx=0.5, rely=1.0, x=-(tw / 2), y=-(th + 40), anchor="sw")
        frame.lift()

        self._toast_after = self.root.after(duration, self._hide_toast)

    def _hide_toast(self):
        frame = getattr(self, "_toast_frame", None)
        if frame is not None and frame.winfo_exists():
            frame.place_forget()
        self._toast_after = None

    def copy_to_clipboard(self, text):
        if not text:
            return
        try:
            # Use wl-copy/xclip for actual Wayland/X11 clipboard integration.
            # start_new_session=True isolates wl-copy in its own process group so
            # it doesn't receive or send SIGTERM to/from Antigravity's ptyHost.
            if os.environ.get("WAYLAND_DISPLAY"):
                proc = subprocess.Popen(
                    ['wl-copy'],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    start_new_session=True
                )
                proc.stdin.write(text)
                proc.stdin.close()
            elif os.environ.get("DISPLAY"):
                proc = subprocess.Popen(
                    ['xclip', '-selection', 'clipboard'],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    start_new_session=True
                )
                proc.stdin.write(text)
                proc.stdin.close()
        except Exception:
            # Fallback to Tkinter clipboard (X11 only, but better than nothing)
            try:
                self.root.clipboard_append(text)
                self.root.update_idletasks()
            except Exception:
                pass

    def start_process(self):
        if self.runner.is_running:
            return

        # Roll a fresh seed up front so the preview, the launched command and
        # the history entry all agree on the seed that was actually used.
        if self.var_random_seed.get():
            self.roll_seed()

        cmd = self.build_command_list()
        binary_path = cmd[0]
        
        if not os.path.exists(binary_path):
            messagebox.showerror("Error", f"Binary not found at:\n{binary_path}\nPlease build stable-diffusion.cpp first.")
            return
            
        self.clear_logs()
        self.generator_tab.text_terminal.insert(tk.END, f"Launching subprocess: {shlex.join(cmd)}\n\n")
        
        self.generator_tab.btn_start.configure(state=tk.DISABLED, bg="#1f2937", fg=self.text_secondary)
        self.generator_tab.btn_stop.configure(state=tk.NORMAL, bg=styles.BTN_RED, fg="#ffffff", cursor="hand2")
        
        self.start_time = time.time()
        self.timer_running = True
        self.generator_tab.label_timer.configure(text="0.0s", fg=self.accent_blue)
        self.root.after(100, self.update_timer)
        
        self.runner.start(cmd, WORKSPACE_DIR)

    def stop_process(self):
        self.runner.stop()

    def _extract_seed_from_terminal(self):
        text = self.generator_tab.text_terminal.get("1.0", "end-1c")
        for pat in (r'seed[:\s]*(\d+)', r'using seed[:\s]*(\d+)', r'seed\s*=\s*(\d+)'):
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                return m.group(1)
        return self.var_seed.get().strip() or "0"

    def poll_log_queue(self):
        try:
            while True:
                line = self.log_queue.get_nowait()
                if line == "__PROCESS_DONE__":
                    self.generator_tab.btn_start.configure(state=tk.NORMAL, bg=styles.BTN_GREEN, fg="#ffffff")
                    self.generator_tab.btn_stop.configure(state=tk.DISABLED, bg="#374151", fg=self.text_secondary, cursor="")
                    
                    self.timer_running = False
                    if self.start_time:
                        elapsed = time.time() - self.start_time
                        self.generator_tab.label_timer.configure(text=f"Finished in {elapsed:.1f}s", fg=styles.BTN_GREEN)
                        
                        prompt = self.generator_tab.entry_prompt.get("1.0", "end-1c").strip()
                        neg_p = self.generator_tab.entry_neg_prompt.get("1.0", "end-1c").strip()
                        cmd_str = shlex.join(self.build_command_list())
                        out_file = self.var_output.get().strip()
                        if not out_file.startswith("output/"):
                            out_file = f"output/{out_file}"
                        
                        actual_seed = self._extract_seed_from_terminal()
                        # Remember it for the "Reuse" button, whether or not
                        # this run gets written to the history database.
                        if actual_seed and actual_seed.lstrip("-").isdigit():
                            self.last_seed = actual_seed
                        
                        mode = self.var_mode.get().strip() or None
                        steps = self.var_steps.get().strip()
                        steps = int(steps) if steps.isdigit() else None
                        cfg = self.var_cfg.get().strip()
                        cfg = float(cfg) if cfg else None
                        sampler = self.var_sampler.get().strip() or None
                        
                        if self.var_record_history.get():
                            try:
                                self.db.add_entry(
                                    model=self.var_model.get().strip(),
                                    prompt=prompt,
                                    negative_prompt=neg_p,
                                    width=int(self.var_width.get()),
                                    height=int(self.var_height.get()),
                                    seed=actual_seed,
                                    output_path=out_file,
                                    full_cmd=cmd_str,
                                    generation_time=round(elapsed, 2),
                                    mode=mode,
                                    steps=steps,
                                    cfg_scale=cfg,
                                    sampler=sampler,
                                )
                                self.history_tab.refresh_history_table()
                            except Exception as e:
                                print(f"Error logging run to database: {e}", file=sys.stderr)

                        self.gallery_tab.refresh_gallery()
                        self.generator_tab.update_latest_output_preview(out_file)
                        try:
                            self.generator_tab.right_notebook.select(0)
                        except Exception:
                            pass
                else:
                    self.generator_tab.text_terminal.insert(tk.END, line)
                    try:
                        num_lines = int(self.generator_tab.text_terminal.index("end-1c").split(".")[0])
                        if num_lines > 500:
                            self.generator_tab.text_terminal.delete("1.0", f"{num_lines - 400}.0")
                    except Exception:
                        pass
                    self.generator_tab.text_terminal.see(tk.END)
        except queue.Empty:
            pass
        self.root.after(100, self.poll_log_queue)

    def update_timer(self):
        if self.runner.is_running and self.timer_running and self.start_time:
            elapsed = time.time() - self.start_time
            self.generator_tab.label_timer.configure(text=f"{elapsed:.1f}s")
            self.root.after(100, self.update_timer)

    def on_close(self):
        if self.runner.is_running:
            if messagebox.askokcancel("Quit", "A model generation process is currently running. Do you want to terminate it and quit?"):
                self.runner.kill_force()
                self.root.destroy()
        else:
            self.root.destroy()
