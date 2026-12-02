"""Generator page: profiles, every parameter section, and the live command."""

import os

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QFontMetrics, QKeySequence, QShortcut, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QFileDialog, QFormLayout, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QScrollArea,
    QSlider, QVBoxLayout, QWidget,
)

import resolution
import settings_store
from art_styles import ART_STYLES

from .command import build_command
from .state import WORKSPACE_DIR
from .theme import TEXT_SECONDARY
from .widgets import (
    AUDIO_FILTER, DEFAULT_NEG_LINES, DEFAULT_PROMPT_LINES, FIELD_WIDTH, IMAGE_FILTER,
    LABEL2_WIDTH, LORA_FILTER, MAX_LINES, MIN_LINES, MODEL_FILTER, UPSCALE_FILTER,
    VIDEO_FILTER, ICON_WIDTH, LABEL_WIDTH, PILL_WIDTH, Combo, Form, HoverButton, ResizableText,
    Section, add_word_deletion, fill_column, fill_path, native_directory, native_file,
    pair_field, path_inner, set_path_text,
)

# label, file filter, is a directory, and whether the row has an image preview cell.
# Audio rows have no preview, as in Tk: there is no picture to show for them.
REF_KINDS = {
    "image": ("Reference Image (-r)", IMAGE_FILTER, False, True),
    "video": ("Reference Video Frames", None, True, True),
    "audio": ("Reference Audio", AUDIO_FILTER, False, False),
    "video_audio": ("Reference Video Audio", AUDIO_FILTER, False, False),
}
# -r is read by the image modes too (Flux Kontext), but --ref-video, --ref-audio and
# --ref-video-audio are MiniMax-H3 Ref2VA video references: vid_gen is the only mode
# that acts on them, so the image modes hide those rows.
VIDEO_REF_KINDS = ("video", "audio", "video_audio")
THUMB = 48
# The megapixel budget the +/- buttons step through, as in the Tk app.
# Which sections each Generation Mode uses. The rows that feed a flag the mode ignores
# are hidden, so the form shows only what the mode can act on; the command builder
# still writes the flags for whatever is filled in.
BASE_SECTIONS = ("Base Generation", "VAE & Performance Flags", "Advanced & Extra Flags")
GENERATION_SECTIONS = ("Prompts", "Resolution & Sampling", "Sample & Steps",
                       "Guidance & SLG", "LoRA Configuration",
                       "Image-to-Image & Highres Fix", "ControlNet", "Cache Settings")
MODE_SECTIONS = {
    "img_gen": BASE_SECTIONS + GENERATION_SECTIONS + ("Reference Conditioning (Ref2VA)",),
    "adetailer": BASE_SECTIONS + GENERATION_SECTIONS + ("Reference Conditioning (Ref2VA)",),
    "vid_gen": BASE_SECTIONS + GENERATION_SECTIONS + ("Video & Flow",
                                                       "Reference Conditioning (Ref2VA)"),
    "upscale": BASE_SECTIONS + ("Resolution & Sampling",
                                "Image-to-Image & Highres Fix", "Upscale"),
    "convert": BASE_SECTIONS + ("Resolution & Sampling",),
    "metadata": BASE_SECTIONS + ("Resolution & Sampling",),
}

MP_MIN = 0.1
MP_MAX = 16.0

# The frame names a video-directory preview cell shows, same list as the Tk app.
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def preview_source(path):
    """The image a path previews: the file itself, or the alphabetically first
    frame when the path is a video frame directory. None when it is missing, as in
    Tk's ref_preview_source. The row thumbnail and the preview window share this one.
    """
    full = os.path.join(WORKSPACE_DIR, path) if path and not os.path.isabs(path) else path
    if not full:
        return None
    if os.path.isdir(full):
        frames = sorted(name for name in os.listdir(full)
                        if name.lower().endswith(IMAGE_EXTS))
        if not frames:
            return None
        full = os.path.join(full, frames[0])
    return full if os.path.isfile(full) else None


class ThumbLabel(QLabel):
    """A fixed preview cell; a click opens the image in its own window."""

    def __init__(self, path_getter, fallback="?"):
        super().__init__(fallback)
        self.setFixedSize(THUMB, THUMB)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("border: 1px solid #374151; background: #0b1220;")
        self.path_getter = path_getter
        self.mousePressEvent = self.open_preview

    def set_path(self, path):
        full = preview_source(path)
        if not full:
            self.setPixmap(QPixmap())
            self.setText("?" if path else "")
            return
        pix = QPixmap(full)
        if pix.isNull():
            self.setPixmap(QPixmap())
            self.setText("?")
            return
        self.setText("")
        self.setPixmap(pix.scaled(THUMB, THUMB, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def open_preview(self, event):
        full = preview_source(self.path_getter())
        if not full:
            return
        preview = QPixmap(full).scaled(400, 400, Qt.KeepAspectRatio,
                                       Qt.SmoothTransformation)
        if preview.isNull():
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(os.path.basename(full))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(4)
        label = QLabel(dialog)
        label.setPixmap(preview)
        layout.addWidget(label)
        # The full path is captioned under the picture, wrapped to the image width,
        # as in the Tk preview window.
        caption = QLabel(full, dialog)
        caption.setStyleSheet(f"color: {TEXT_SECONDARY};")
        caption.setWordWrap(True)
        caption.setMaximumWidth(preview.width())
        layout.addWidget(caption)
        # Escape closes it, the same as Tk's binding, and the window is fixed to the
        # image plus the caption line so it opens exactly around the picture.
        QShortcut(QKeySequence("Escape"), dialog, activated=dialog.close)
        dialog.setFixedSize(preview.width() + 20, preview.height() + 56)
        dialog.exec()


class GeneratorTab(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.state = app.state
        settings = settings_store.read_settings()
        self._prompt_lines = self._clamped_lines(settings.get("prompt_lines"),
                                                 DEFAULT_PROMPT_LINES)
        self._neg_lines = self._clamped_lines(settings.get("neg_prompt_lines"),
                                              DEFAULT_NEG_LINES)
        self.form = Form(self.state, app.refresh_command)
        self.sections = {}
        self.lora_container = None
        self.lora_combos = []
        self.preview_thumbs = []
        self.ref_containers = {}
        self.ref_groups = {}
        self.ref_add = {}
        self.ref_browse = {}
        self.prompt_box = ResizableText(self._prompt_lines, self.on_prompt_height)
        self.neg_box = ResizableText(self._neg_lines, self.on_neg_height)
        self.prompt_edit = self.prompt_box.text
        self.neg_edit = self.neg_box.text
        self.profile_combo = Combo()
        self.save_name = QLineEdit()
        self.server_widgets = []
        self.cli_widgets = []
        self.readout = QLabel()
        self.build_ui()

    # ---------- construction helpers ----------

    def field_label(self, text):
        """A form label in the shared label column, so fields line up."""
        name = QLabel(text)
        name.setFixedWidth(LABEL_WIDTH)
        return name

    def add_row(self, layout, label, widget, extra=None):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.field_label(label))
        row.addWidget(widget)
        if extra is not None:
            row.addWidget(extra)
        # The field keeps its width and the trailing stretch absorbs the rest, so
        # the box sits right after the label.
        row.addStretch(1)
        layout.addLayout(row)
        return row

    def section(self, title):
        section = Section(title)
        self.sections[title] = section
        return section

    def build_ui(self):
        # The form column's minimum is the widest form row plus the scroll bar; the
        # run controls live on the Output tab, so the tab is the form alone.
        left = self.build_left()
        left.setMinimumWidth(432)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(left)

    def build_left(self):
        left = QWidget()
        layout = QVBoxLayout(left)
        layout.setContentsMargins(4, 4, 4, 4)
        header = QHBoxLayout()
        header.addWidget(QLabel("Profiles"))
        header.addStretch(1)
        reload_btn = HoverButton("Reload")
        reload_btn.clicked.connect(self.app.reload_workspace)
        header.addWidget(reload_btn)
        layout.addLayout(header)

        profile_row = QHBoxLayout()
        # Editable so typing a fragment filters the profile list to the entries
        # containing it; a partial word is not a profile, so the load is gated in
        # on_profile_text.
        self.profile_combo.setEditable(True)
        self.profile_combo.currentTextChanged.connect(self.on_profile_text)
        # Both boxes share the row's slack: a row with no stretch leaves the combo
        # its 39 px minimum, which cannot show a profile name.
        profile_row.addWidget(self.profile_combo, 1)
        self.save_name.setPlaceholderText("profile name")
        profile_row.addWidget(self.save_name, 1)
        for text, slot in (("Save", self.app.save_profile), ("Rename", self.app.rename_profile),
                           ("Delete", self.app.delete_profile)):
            button = HoverButton(text)
            button.clicked.connect(slot)
            profile_row.addWidget(button)
        layout.addLayout(profile_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        form_widget = QWidget()
        form = QVBoxLayout(form_widget)
        form.setContentsMargins(4, 4, 4, 4)
        form.setSpacing(6)
        self.build_form(form)
        scroll.setWidget(form_widget)
        layout.addWidget(scroll)
        return left

    def build_form(self, form):
        base = self.section("Base Generation")
        base.setChecked(True)
        # The binary decides which rows the form shows: sd-server has no negative
        # prompt, batch or output filename, and gains Listen IP / Port.
        binary_combo = self.binary_combo = self.form.combo("binary", ["sd-cli", "sd-server"], editable=False)
        binary_combo.currentTextChanged.connect(self.update_layout_for_binary_mode)
        base.add(self.field_row("Binary Mode", binary_combo, fill=False))
        # The mode decides which option sections the form shows, so picking one both
        # hides the sections it ignores and rebuilds the command preview.
        mode_combo = self.form.combo("mode", ["img_gen", "adetailer", "vid_gen", "convert", "upscale", "metadata"], editable=False)
        mode_combo.currentTextChanged.connect(self.apply_mode)
        base.add(self.field_row("Generation Mode", mode_combo, fill=False))
        base.add(self.field_row("Backend Execution", self.form.combo("backend", ["llm=cpu", "llm=gpu", "cpu", "gpu", "llm=cpu,controlnet=cpu"], editable=False), fill=False))
        base.add(self.field_row("Art Style", self.form.combo("art_style", ["None"] + [n for n, _, _ in ART_STYLES], editable=False), fill=False))
        # Every model box is a dropdown over the scanned models, so the user picks a
        # file from the workspace scan and can still type a path.
        for label, attr, title, pattern in (
            ("Diffusion Model", "model", "Select Diffusion Model", MODEL_FILTER),
            ("Text Encoder (T5XXL)", "t5xxl", "Select T5XXL Text Encoder", MODEL_FILTER),
            ("Text Encoder (LLM)", "llm", "Select LLM Text Encoder", MODEL_FILTER),
            ("VAE Decoder", "vae", "Select VAE Decoder", MODEL_FILTER),
            ("LLM Vision Tower", "llm_vision", "Select LLM Vision Tower", MODEL_FILTER),
            ("Audio VAE Decoder", "audio_vae", "Select Audio VAE Decoder", MODEL_FILTER),
        ):
            base.add(self.path_row(label, attr, title, pattern,
                                   values=lambda: self.state.scanned_models))
        form.addWidget(base)

        prompt_section = self.section("Prompts")
        prompt_section.setChecked(True)
        self.prompt_edit.setPlainText(self.state.prompt)
        self.prompt_edit.textChanged.connect(self.on_prompt_changed)
        # Ctrl+Delete / Ctrl+BackSpace delete a word, as the Tk prompt boxes do.
        add_word_deletion(self.prompt_edit)
        add_word_deletion(self.neg_edit)
        prompt_section.add(QLabel("Prompt"))
        prompt_section.add(self.prompt_box)
        self.neg_edit.setPlainText(self.state.neg_prompt)
        self.neg_edit.textChanged.connect(self.on_prompt_changed)
        # sd-server has no -n flag, so the negative prompt row is hidden with the
        # other CLI-only rows, as Tk's grid_remove does.
        neg_label = self.neg_label = QLabel("Negative Prompt")
        prompt_section.add(neg_label)
        prompt_section.add(self.neg_box)
        self.cli_widgets.extend([neg_label, self.neg_box])
        form.addWidget(prompt_section)

        params = self.section("Resolution & Sampling")
        params.setChecked(True)
        width_combo = self.form.combo("width", ["384", "512", "704", "768", "832", "896", "1024"])
        height_combo = self.form.combo("height", ["384", "480", "512", "704", "768", "896", "1024"])
        # The size readout follows the boxes as the user picks or types a size.
        width_combo.currentTextChanged.connect(self.update_readout)
        height_combo.currentTextChanged.connect(self.update_readout)
        params.add(self.two_fields("Width", width_combo, "Height", height_combo))
        # Picking an aspect ratio recomputes W and H from the megapixel budget, as Tk's
        # combo does; "Custom" leaves a manually typed size alone.
        aspect_combo = self.form.combo("aspect_ratio", resolution.ASPECT_RATIO_LABELS, editable=False)
        aspect_combo.currentTextChanged.connect(lambda text: self.on_resolution_change())
        params.add(self.field_row("Aspect Ratio", aspect_combo, fill=False))
        mp_row = QHBoxLayout()
        mp_row.setContentsMargins(0, 0, 0, 0)
        mp_row.setSpacing(6)
        mp_row.addWidget(self.field_label("Megapixels"))
        mp_edit = self.form.line("megapixels", width=70)
        mp_edit.textChanged.connect(self.on_resolution_change)
        mp_row.addWidget(mp_edit)
        for text, step in (("-", -0.1), ("+", 0.1)):
            button = HoverButton(text)
            button.setFixedWidth(ICON_WIDTH)
            button.setToolTip(f"{'Decrease' if step < 0 else 'Increase'} megapixels by 0.1")
            button.clicked.connect(lambda _, s=step: self.step_megapixels(s))
            mp_row.addWidget(button)
        # The budget is dragged, as the inpaint Opacity slider is: the box keeps the
        # exact number, the slider moves it in 0.1 steps, and the image size follows.
        self.mp_slider = QSlider(Qt.Horizontal)
        self.mp_slider.setRange(int(MP_MIN * 10), int(MP_MAX * 10))
        self.mp_slider.setSingleStep(1)
        self.mp_slider.setFixedWidth(120)
        self.mp_slider.setToolTip("Drag to change the megapixel budget")
        self.mp_slider.setValue(int(round(float(self.state.megapixels) * 10)))
        self.mp_slider.valueChanged.connect(self.on_mp_slider)
        mp_row.addWidget(self.mp_slider)
        mp_row.addWidget(QLabel("MP"))
        # The step box, the "/ step" text and the readout move to the row below: the
        # slider is 120 px wide, and all of them in one row is wider than the pane,
        # which widens the form and clips the path fields.
        params.add_layout(mp_row)
        step_row = QHBoxLayout()
        step_row.setContentsMargins(0, 0, 0, 0)
        step_row.setSpacing(6)
        # The box starts at the same x as the Megapixels box, so the columns line up.
        step_row.addSpacing(LABEL_WIDTH + 6)
        mult_edit = self.form.line("res_multiple", width=60)
        mult_edit.textChanged.connect(self.on_resolution_change)
        step_row.addWidget(mult_edit)
        step_row.addWidget(QLabel("/ step"))
        # The readout sits at the right edge of the row, as in Tk's packed row.
        step_row.addStretch(1)
        step_row.addWidget(self.readout)
        params.add_layout(step_row)
        params.add(self.two_fields("Steps", self.form.line("steps", width=70),
                                   "CFG", self.form.line("cfg", width=70)))
        seed_row = QHBoxLayout()
        seed_row.setContentsMargins(0, 0, 0, 0)
        seed_row.setSpacing(6)
        seed_row.addWidget(self.field_label("Seed"))
        # The minimum is the field column width, so the seed box starts at the same x
        # as every paired row; it hugs its text, so Random sits right after it, as in Tk.
        seed_row.addWidget(self.form.line("seed", width=FIELD_WIDTH))
        seed_check = self.form.check("random_seed", "Random")
        # Checking Random re-rolls the box right away, so the value shown is the one
        # the next run uses; unchecking locks the current seed.
        seed_check.toggled.connect(lambda on: self.app.roll_seed() if on else None)
        seed_row.addWidget(seed_check)
        seed_row.addStretch(1)
        params.add_layout(seed_row)
        params.add(self.field_row("Max VRAM", self.form.line("max_vram", width=80)))
        # Tk's Batch Count / Index row: the batch box and the begin-index box side by
        # side. Both feed CLI-only flags, so the row is hidden for sd-server.
        batch_row = self.batch_row = self.two_fields("Batch Count", self.form.line("batch_count", width=60),
                                    "Begin Idx", self.form.line("output_begin_idx", width=60))
        output_row = self.output_row = self.path_row("Output Filename", "output", "Select Output", IMAGE_FILTER)
        params.add(batch_row)
        params.add(output_row)
        self.cli_widgets.extend([batch_row, output_row])
        listen_row = self.listen_row = self.two_fields("Listen IP", self.form.line("listen_ip", width=120),
                                     "Port", self.form.line("listen_port", width=70))
        params.add(listen_row)
        self.server_widgets.append(listen_row)
        form.addWidget(params)

        sample = self.section("Sample & Steps")
        self.combo_sampler = self.form.combo("sampler", self.app.capabilities["sampling_methods"], editable=False)
        self.combo_scheduler = self.form.combo("scheduler", [""] + self.app.capabilities["schedulers"], editable=False)
        sample.add(self.field_row("Sampling Method", self.combo_sampler, fill=False))
        sample.add(self.field_row("Scheduler", self.combo_scheduler, fill=False))
        form.addWidget(sample)

        # The video rows live in their own section, so the mode can hide them: only
        # vid_gen uses Flow, seconds, frames and FPS.
        video = self.section("Video & Flow")
        vid_row = QHBoxLayout()
        vid_row.setContentsMargins(0, 0, 0, 0)
        vid_row.setSpacing(6)
        vid_fields = {}
        for label, attr in (("Flow", "flow_shift"), ("Sec", "video_seconds"), ("Frames", "video_frames"), ("FPS", "fps")):
            edit = self.form.line(attr, width=70)
            vid_fields[attr] = edit
            vid_row.addWidget(QLabel(label))
            vid_row.addWidget(edit)
        # Seconds, frames and FPS are one calculation: typing any of them fills the
        # others, so the entries never have to be updated by hand.
        vid_fields["video_seconds"].textChanged.connect(self.on_video_seconds_change)
        vid_fields["video_frames"].textChanged.connect(self.on_video_frames_change)
        vid_fields["fps"].textChanged.connect(self.on_fps_change)
        vid_row.addStretch(1)
        video.add_layout(vid_row)
        form.addWidget(video)

        guide = self.section("Guidance & SLG")
        guide.add(self.field_row("Distilled Guidance", self.form.line("guidance", width=90), fill=False))
        # Tk's row is scale and skip layers side by side, and --skip-layers is built
        # from state.skip_layers, so the box has to be on the form.
        guide.add(self.two_fields("SLG Scale", self.form.line("slg_scale", width=70),
                                  "Skip Layers", self.form.line("skip_layers", width=70)))
        form.addWidget(guide)

        lora = self.section("LoRA Configuration")
        top = QHBoxLayout()
        top.addWidget(self.form.check("lora_enabled", "Enable LoRA"))
        top.addWidget(QLabel("Multiplier"))
        top.addWidget(self.form.line("lora_strength", width=70))
        top.addStretch(1)
        lora.add_layout(top)
        lora.add(self.field_row("Apply Mode", self.form.combo("lora_apply_mode", ["", "auto", "immediately", "at_runtime"], editable=False), fill=False))
        # One empty row is ready from the start, so a LoRA can be typed straight in;
        # the small + adds more rows. The tooltip says what the icon does.
        self.lora_container = QVBoxLayout()
        holder = QWidget()
        holder.setLayout(self.lora_container)
        lora.add(holder)
        add = HoverButton("+")
        add.setFixedWidth(ICON_WIDTH)
        add.setToolTip("Add a LoRA row")
        add.clicked.connect(self.add_lora_row)
        # The second pill picks a LoRA file from anywhere on disk and appends a row
        # for it, as Tk's ">" does.
        pick = HoverButton(">")
        pick.setFixedWidth(PILL_WIDTH)
        pick.setToolTip("Pick a LoRA file and add a row for it")
        pick.clicked.connect(self.browse_lora_dir)
        tail = QHBoxLayout()
        tail.addWidget(add)
        tail.addWidget(pick)
        tail.addStretch(1)
        lora.add_layout(tail)
        self.add_lora_row()
        form.addWidget(lora)

        hires = self.section("Image-to-Image & Highres Fix")
        hires.add(self.path_row("Input Image (-i)", "init_img", "Select Input Image for img2img", IMAGE_FILTER, preview=True))
        hires.add(self.path_row("End Image (--end-img)", "end_img", "Select End Frame Image for FL2VA", IMAGE_FILTER, preview=True))
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(QLabel("Denoise / Hires Fix"))
        top.addWidget(self.form.line("strength", width=70))
        top.addWidget(self.form.check("hires", "Enable Hires Fix"))
        top.addStretch(1)
        hires.add_layout(top)
        hires.add(self.two_fields("Hires Scale", self.form.line("hires_scale", width=70),
                                  "Denoise", self.form.line("hires_denoise", width=70)))
        hires.add(self.field_row("Hires Steps", self.form.line("hires_steps", width=90), fill=False))
        hires.add(self.field_row("Hires Upscaler", self.form.line("hires_upscaler")))
        hires.add(self.two_fields("Hires Width", self.form.line("hires_width", width=70),
                                  "Height", self.form.line("hires_height", width=70)))
        hires.add(self.path_row("Hires Upscalers Dir", "hires_upscalers_dir", "Select Hires Upscalers Directory", directory=True))
        hires.add(self.field_row("Hires Tile Size", self.form.line("hires_upscale_tile_size", width=90), fill=False))
        hires.add(self.field_row("Hires Sigmas", self.form.line("hires_sigmas")))
        form.addWidget(hires)

        upscale = self.section("Upscale")
        upscale.add(self.path_row("Upscale Model", "upscale_model", "Select ESRGAN Upscale Model", UPSCALE_FILTER))
        upscale.add(self.two_fields("Upscale Repeats", self.form.line("upscale_repeats", width=80),
                                    "Tile Size", self.form.line("upscale_tile_size", width=90)))
        form.addWidget(upscale)

        control = self.section("ControlNet")
        control.add(self.path_row("Control Net Model", "control_net", "Select Control Net Model", MODEL_FILTER))
        control.add(self.path_row("Control Image", "control_image", "Select Control Image", IMAGE_FILTER))
        control.add(self.field_row("Control Strength", self.form.line("control_strength", width=80), fill=False))
        control.add(self.path_row("Control Video Frames", "control_video", "Select Control Video Frames", directory=True))
        form.addWidget(control)

        vae = self.section("VAE & Performance Flags")
        vae.add(self.field_row("VAE Tile Size", self.form.line("vae_tile_size", width=90)))
        for attr, text in (("vae_tiling", "VAE Tiling"), ("vae_conv_direct", "VAE Conv Direct"),
                           ("offload", "Offload to CPU"), ("fa", "Diffusion FA"),
                           ("circular", "Circular Padding"), ("disable_metadata", "Disable Metadata")):
            vae.add(self.form.check(attr, text))
        form.addWidget(vae)

        refs = self.section("Reference Conditioning (Ref2VA)")
        for kind, (label, pattern, directory, _has_thumb) in REF_KINDS.items():
            # Label, a small + to add a row, and a > that picks a file and adds it as
            # a row, as Tk's "+ Add" and ">" in the head line.
            head = QWidget()
            head_layout = QHBoxLayout(head)
            head_layout.setContentsMargins(0, 0, 0, 0)
            head_layout.addWidget(QLabel(label))
            add = HoverButton("+")
            add.setFixedWidth(ICON_WIDTH)
            add.setToolTip(f"Add a {label} row")
            add.clicked.connect(lambda _, k=kind: self.add_ref_row(k))
            head_layout.addWidget(add)
            self.ref_add[kind] = add
            browse = HoverButton(">")
            browse.setFixedWidth(PILL_WIDTH)
            browse.setToolTip(f"Pick a {label.lower()} and add it as a row")
            browse.clicked.connect(lambda _, k=kind: self.browse_ref_file(k))
            head_layout.addWidget(browse)
            self.ref_browse[kind] = browse
            head_layout.addStretch(1)
            holder = QVBoxLayout()
            container = QWidget()
            container.setLayout(holder)
            self.ref_containers[kind] = holder
            # Head line and rows travel as one group, so the mode can hide the
            # references it does not read.
            group = QWidget()
            group_layout = QVBoxLayout(group)
            group_layout.setContentsMargins(0, 0, 0, 0)
            group_layout.setSpacing(2)
            group_layout.addWidget(head)
            group_layout.addWidget(container)
            self.ref_groups[kind] = group
            refs.add(group)
            # One empty row is there from the start, so a path can be typed in
            # without pressing anything.
            self.add_ref_row(kind)
        form.addWidget(refs)

        cache = self.section("Cache Settings")
        self.combo_cache = self.form.combo("cache", ["none"] + self.app.capabilities["cache_modes"], editable=False)
        cache.add(self.field_row("Cache Mode", self.combo_cache, fill=False))
        cache.add(self.field_row("Cache Options", self.form.line("cache_option")))
        form.addWidget(cache)

        advanced = self.section("Advanced & Extra Flags")
        advanced.add(self.path_row("Extra CLI Flags", "extra_flags", "Select Extra Flags File", "*.*", no_button=True))
        form.addWidget(advanced)
        # The form starts showing the sections the current mode uses.
        self.apply_mode()

    def apply_mode(self):
        """Show the sections the current Generation Mode uses, hide the rest.

        The mode is what decides whether a section's rows can do anything: Flow,
        seconds, frames and FPS are only read by vid_gen, the upscale flags only by
        upscale, sampling and prompts not at all by convert or metadata. The reference
        rows are split the same way: -r is read by the image modes, --ref-video,
        --ref-audio and --ref-video-audio only by vid_gen. The command builder is
        untouched, so a hidden section's value still goes into the command if it is
        filled in.
        """
        mode = self.state.mode.strip()
        allowed = set(MODE_SECTIONS.get(mode, MODE_SECTIONS["img_gen"]))
        for title, section in self.sections.items():
            section.setVisible(title in allowed)
        show_refs = "Reference Conditioning (Ref2VA)" in allowed
        for kind, group in self.ref_groups.items():
            group.setVisible(show_refs
                             and (kind not in VIDEO_REF_KINDS or mode == "vid_gen"))
        self.app.refresh_command()

    def two_fields(self, label1, widget1, label2, widget2):
        """Two boxes on one row, each right next to its label.

        The label column and the two field columns have one width for every row, so
        the first box and the second box start at the same x across the whole form.
        The spare space goes to the end of the row, so a pair stays packed together
        like the Tk row of small entries.
        """
        holder = QWidget()
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        grid.addWidget(self.field_label(label1), 0, 0)
        grid.addWidget(pair_field(widget1), 0, 1)
        grid.addWidget(self.pair_label(label2), 0, 2)
        if widget2 is not None:
            grid.addWidget(pair_field(widget2), 0, 3)
        grid.setColumnMinimumWidth(0, LABEL_WIDTH)
        grid.setColumnMinimumWidth(1, FIELD_WIDTH)
        grid.setColumnMinimumWidth(2, LABEL2_WIDTH)
        grid.setColumnMinimumWidth(3, FIELD_WIDTH)
        grid.setColumnStretch(4, 1)
        holder.setLayout(grid)
        return holder

    def pair_label(self, text):
        """The label in front of the second box, one width for every row."""
        name = QLabel(text)
        name.setFixedWidth(LABEL2_WIDTH)
        return name

    def field_row(self, label, widget, fill=True, extra=None):
        """One field after its label, the way Tk's sticky column fills the row.

        Used where the field is longer than a paired column: the picklists (binary,
        mode, backend, art style, sampler, scheduler, cache, apply mode, aspect ratio)
        and the long text values. The box starts at the same x as every other field
        and takes the rest of the row, so its widest entry stays readable. fill=False
        keeps a small value box hugging its text, the way Tk's sticky 'w' rows do.
        """
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(self.field_label(label))
        if fill:
            fill_column(widget)
            row.addWidget(widget, 1)
        else:
            row.addWidget(widget)
            row.addStretch(1)
        if extra is not None:
            row.addWidget(extra)
        holder = QWidget()
        holder.setLayout(row)
        return holder

    def path_row(self, label, attr, title, pattern="*.*", directory=False, preview=False,
                 no_button=False, values=None):
        if no_button:
            widget = self.form.line(attr, fill=True, bind=False)
            # Bound as a path field, so sync() keeps the box filling the row instead
            # of shrinking it to the text like a value field.
            self.form.bindings.append((widget, attr, "path"))
        else:
            widget = self.form.path(attr, title, pattern, directory, self, values)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        row.addWidget(self.field_label(label))
        if preview:
            thumb = ThumbLabel(lambda a=attr: getattr(self.state, a))
            thumb.set_path(getattr(self.state, attr))
            inner = path_inner(widget)
            if inner:
                inner.textChanged.connect(lambda text, t=thumb: t.set_path(text))
            # Registered so a profile restore refreshes the thumbnail: sync() blocks
            # the text signal, so the live connection does not fire there.
            self.preview_thumbs.append((attr, thumb))
            row.addWidget(thumb)
        row.addWidget(widget, 1)
        holder = QWidget()
        holder.setLayout(row)
        return holder

    # ---------- state <-> widgets ----------

    def set_profiles(self, names):
        """Refills the profile list without triggering a profile load."""
        blocker = QSignalBlocker(self.profile_combo)
        self.profile_combo.clear()
        self.profile_combo.addItems([""] + list(names))
        # The box has to show the whole profile name plus its drop-down arrow.
        metrics = QFontMetrics(self.profile_combo.font())
        widest = max([metrics.horizontalAdvance(name) for name in names] + [0])
        self.profile_combo.setMinimumWidth(widest + 22)
        self.profile_combo.setCurrentText(self.state.profile_name or "")

    def on_profile_text(self, name):
        """Loads a profile only when the box holds a complete profile name.

        The box is editable so the user can type a fragment and filter the list, and
        typing that fragment fires currentTextChanged as well. A fragment is not a
        profile, so the load is skipped until the text matches a saved name.
        """
        if name.strip() in self.state.profile_list:
            self.app.on_profile_selected(name)

    def update_option_lists(self, capabilities):
        """Repopulates sampler, scheduler and cache lists from sd-cli --help."""
        lists = ((self.combo_sampler, capabilities["sampling_methods"]),
                 (self.combo_scheduler, [""] + capabilities["schedulers"]),
                 (self.combo_cache, ["none"] + capabilities["cache_modes"]))
        for combo, values in lists:
            current = combo.currentText()
            with QSignalBlocker(combo):
                combo.clear()
                combo.addItems([str(v) for v in values])
                if current:
                    combo.setCurrentText(current)

    def refresh_paths(self):
        """Re-seeds every scanned dropdown after a workspace rescan: the model boxes,
        the reference boxes, and each LoRA row's list, keeping the text in each box."""
        self.form.refresh_paths()
        for combo in self.lora_combos:
            current = combo.currentText()
            with QSignalBlocker(combo):
                combo.clear()
                combo.addItems(["lora"] + self.state.scanned_loras)
                combo.setCurrentText(current)

    def on_prompt_changed(self):
        self.state.prompt = self.prompt_edit.toPlainText()
        self.state.neg_prompt = self.neg_edit.toPlainText()
        self.app.refresh_command()

    @staticmethod
    def _clamped_lines(value, default):
        """Reads a stored line count, falling back to the default on junk."""
        try:
            lines = int(value)
        except (TypeError, ValueError):
            return default
        return max(MIN_LINES, min(lines, MAX_LINES))

    def on_prompt_height(self, lines, committed):
        """Keeps the dragged prompt height, persisting it when a drag is released."""
        self._prompt_lines = lines
        if committed:
            settings_store.write_setting("prompt_lines", lines)

    def on_neg_height(self, lines, committed):
        """Keeps the dragged negative-prompt height, persisting it on release."""
        self._neg_lines = lines
        if committed:
            settings_store.write_setting("neg_prompt_lines", lines)

    def res_multiple(self):
        """The latent multiple the sizes are rounded to, clamped like the Tk app."""
        try:
            multiple = int(float(self.state.res_multiple.strip() or 8))
        except (ValueError, TypeError):
            multiple = 8
        return max(1, multiple)

    def step_megapixels(self, step):
        """Nudges the megapixel budget by one step and applies it to the size."""
        try:
            current = float(self.state.megapixels)
        except (TypeError, ValueError):
            current = MP_MIN
        stepped = max(MP_MIN, min(MP_MAX, round(current + step, 2)))
        self.state.megapixels = f"{stepped:.1f}"
        self.apply_megapixels()

    def on_mp_slider(self, value):
        """Dragging the megapixel slider writes the budget (slider is in tenths),
        then applies it to the image size like the +/- buttons do."""
        self.state.megapixels = f"{value / 10:.1f}"
        self.apply_megapixels()

    def apply_megapixels(self):
        """Applies the current megapixel budget to the image size.

        A preset aspect ratio recomputes W/H from that ratio. Custom keeps the ratio
        the current size has, so the slider moves the image size in every mode.
        """
        label = self.state.aspect_ratio
        if label == resolution.CUSTOM or not label:
            try:
                width, height = resolution.scale_to_megapixels(self.state.width, self.state.height,
                                                               self.state.megapixels, self.res_multiple())
            except ValueError:
                self.update_readout()
                self.app.refresh_command()
                return
            self.state.width, self.state.height = str(width), str(height)
            self.update_readout()
            self.form.sync()
            self.app.refresh_command()
        else:
            self.on_resolution_change()

    def update_readout(self):
        """Shows the size and the megapixels it produces, so the readout follows
        every size field as it changes, and keeps the megapixel slider in step with
        the budget the other size fields write.
        """
        mp = resolution.megapixels_of(self.state.width, self.state.height)
        self.readout.setText(f"{self.state.width}x{self.state.height}" if mp <= 0
                             else f"{self.state.width}x{self.state.height} = {mp:.2f} MP")
        try:
            value = int(round(float(self.state.megapixels) * 10))
        except (TypeError, ValueError):
            return
        value = max(self.mp_slider.minimum(), min(self.mp_slider.maximum(), value))
        if self.mp_slider.value() != value:
            # Blocking so the slider does not fire the write it is mirroring.
            with QSignalBlocker(self.mp_slider):
                self.mp_slider.setValue(value)

    def on_resolution_change(self):
        """Recomputes width/height from the aspect ratio and megapixel budget.

        "Custom" is a no-op, so a manually typed size is never silently overwritten.
        """
        label = self.state.aspect_ratio
        if label == resolution.CUSTOM or not label:
            self.update_readout()
            self.app.refresh_command()
            return
        try:
            width, height = resolution.resolution_from_megapixels(
                label, self.state.megapixels.strip() or "1.0", self.res_multiple())
        except ValueError:
            return
        self.state.width, self.state.height = str(width), str(height)
        # Readout last, so it reflects the dimensions just written above.
        self.update_readout()
        self.form.sync()
        self.app.refresh_command()

    def on_video_seconds_change(self):
        """Typing Seconds writes Frames (seconds x fps), as the Tk app does."""
        try:
            seconds = self.state.video_seconds.strip()
            fps = float(self.state.fps.strip()) if self.state.fps.strip() else 24.0
            if seconds:
                frames = max(1, int(round(float(seconds) * fps)))
                if self.state.video_frames.strip() != str(frames):
                    self.state.video_frames = str(frames)
            else:
                self.state.video_frames = ""
        except ValueError:
            pass
        self.form.sync()
        # The derivation writes the partner field with signals blocked, so the preview
        # has to be rebuilt here: on its own the binding fires before the derived value
        # exists and the command shows the pre-derivation Frames/Seconds.
        self.app.refresh_command()

    def on_video_frames_change(self):
        """Typing Frames writes Seconds (frames / fps)."""
        try:
            frames = self.state.video_frames.strip()
            fps = float(self.state.fps.strip()) if self.state.fps.strip() else 24.0
            if frames:
                seconds = round(int(frames) / fps, 2)
                if self.state.video_seconds.strip() != str(seconds):
                    self.state.video_seconds = str(seconds)
            else:
                self.state.video_seconds = ""
        except ValueError:
            pass
        self.form.sync()
        self.app.refresh_command()

    def on_fps_change(self):
        """A new frame rate re-derives whichever of Seconds and Frames is filled in."""
        if self.state.video_seconds.strip():
            self.on_video_seconds_change()
        elif self.state.video_frames.strip():
            self.on_video_frames_change()
        else:
            self.app.refresh_command()

    def browse_lora_dir(self):
        """Adds a row for a LoRA file picked from anywhere on disk."""
        filename = native_file(self, "Select LoRA Model", LORA_FILTER)
        if filename:
            self.add_lora_row(self.state.relative_path(filename))

    def add_lora_row(self, path="", strength="1.0", enabled=True):
        row = self.state.add_lora_row(path, strength, enabled)
        self.build_lora_widget(row)

    def build_lora_widget(self, row):
        """One LoRA row: path, strength, browse, remove. The widgets write into
        the row dict, which is the same dict the command builder reads."""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        check = QCheckBox()
        check.setChecked(row["enabled"])
        # The path box is a dropdown over the scanned LoRAs, and a path can be typed
        # into it as well, exactly like the Tk combobox row.
        path_edit = Combo()
        path_edit.setEditable(True)
        fill_path(path_edit)
        path_edit.addItems(["lora"] + self.state.scanned_loras)
        path_edit.setCurrentText(row["path"])
        self.lora_combos.append(path_edit)
        strength_edit = QLineEdit()
        strength_edit.setText(str(row["strength"]))
        strength_edit.setFixedWidth(60)
        browse = HoverButton(">")
        browse.setFixedWidth(PILL_WIDTH)
        browse.setToolTip("Pick a LoRA file for this row")
        remove = HoverButton("x")
        remove.setFixedWidth(ICON_WIDTH)
        remove.setToolTip("Remove this LoRA row")
        check.toggled.connect(lambda on: (row.update(enabled=on), self.app.refresh_command()))
        path_edit.currentTextChanged.connect(lambda text: (row.update(path=text), self.app.refresh_command()))
        strength_edit.textChanged.connect(lambda text: (row.update(strength=text), self.app.refresh_command()))
        browse.clicked.connect(lambda: self.set_lora_path(path_edit, row))
        remove.clicked.connect(lambda: self.remove_lora_row(widget, row))
        # The path box is the only stretch item, so the extra width goes to the path
        # and the small boxes keep their own size.
        layout.addWidget(check)
        layout.addWidget(path_edit, 1)
        layout.addWidget(strength_edit)
        layout.addWidget(browse)
        layout.addWidget(remove)
        self.lora_container.addWidget(widget)

    def set_lora_path(self, edit, row):
        picked = native_file(self, "Select LoRA Model", LORA_FILTER)
        if picked:
            set_path_text(edit, self.state.relative_path(picked))

    def remove_lora_row(self, widget, row):
        for combo in widget.findChildren(Combo):
            if combo in self.lora_combos:
                self.lora_combos.remove(combo)
        widget.setParent(None)
        if row in self.state.lora_rows:
            self.state.lora_rows.remove(row)
        self.app.refresh_command()

    def add_ref_row(self, kind, path=""):
        """Records a new row in the state and builds its widgets."""
        self.state.ref_rows[kind].append(path)
        self.build_ref_widget(kind, path)

    def build_ref_widget(self, kind, path):
        """One reference row: preview cell (image and video kinds only), path, remove.
        Used by add_ref_row and by sync_from_state, so rebuilding from the state never
        appends to it."""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        label, pattern, directory, has_thumb = REF_KINDS[kind]
        thumb = None
        if has_thumb:
            thumb = ThumbLabel(lambda p=path: p)
            thumb.set_path(path)
            layout.addWidget(thumb)
        edit = QLineEdit()
        edit.setText(path)
        fill_path(edit)
        if thumb is not None:
            edit.textChanged.connect(lambda text, t=thumb: t.set_path(text))
        edit.textChanged.connect(lambda text, k=kind, e=edit: self.update_ref_path(k, e, text))
        remove = HoverButton("x")
        remove.setFixedWidth(ICON_WIDTH)
        remove.setToolTip("Remove this row")
        remove.clicked.connect(lambda: self.remove_ref_row(widget, kind, edit.text()))
        # The path box takes the extra width; the preview cell and the icon keep theirs.
        layout.addWidget(edit, 1)
        layout.addWidget(remove)
        self.ref_containers[kind].addWidget(widget)

    def update_ref_path(self, kind, edit, text):
        index = self.ref_containers[kind].indexOf(edit.parentWidget())
        if 0 <= index < len(self.state.ref_rows[kind]):
            self.state.ref_rows[kind][index] = text
        self.app.refresh_command()

    def browse_ref_file(self, kind):
        """Picks a reference file, or a frame directory for --ref-video, and adds the
        picked path as a new row, as Tk's browse button does."""
        label, pattern, directory, _has_thumb = REF_KINDS[kind]
        picked = native_directory(self, f"Select {label}") if directory else native_file(self, label, pattern or IMAGE_FILTER)
        if picked:
            self.add_ref_row(kind, self.state.relative_path(picked))

    def remove_ref_row(self, widget, kind, path):
        index = self.ref_containers[kind].indexOf(widget)
        if 0 <= index < len(self.state.ref_rows[kind]):
            self.state.ref_rows[kind].pop(index)
        widget.setParent(None)
        self.app.refresh_command()

    def set_init_img_text(self, text):
        """Updates the Input Image box and its thumbnail when the inpaint tab picks the
        same image. Signals are blocked, so the write does not loop back through state."""
        for widget, attr, kind in self.form.bindings:
            if attr == "init_img" and kind == "path":
                inner = path_inner(widget)
                if inner:
                    with QSignalBlocker(inner):
                        set_path_text(inner, text)
        for attr, thumb in self.preview_thumbs:
            if attr == "init_img":
                thumb.set_path(text)

    def sync_from_state(self):
        self.form.sync()
        # A profile or history load writes state directly, so the inpaint tab's Input
        # Image box is refreshed here as well.
        self.app.sync_init_img()
        # The path boxes are written with signals blocked, so the preview thumbnails
        # are refreshed from state here as well.
        for attr, thumb in self.preview_thumbs:
            thumb.set_path(getattr(self.state, attr))
        for edit in (self.prompt_edit, self.neg_edit):
            blocker = QSignalBlocker(edit)
            edit.setPlainText(self.state.prompt if edit is self.prompt_edit else self.state.neg_prompt)
        self.profile_combo.setCurrentText(self.state.profile_name or "")
        self.save_name.setText(self.state.profile_name or "")
        self.update_readout()
        self.lora_combos = []
        while self.lora_container.count():
            item = self.lora_container.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        for row in list(self.state.lora_rows):
            self.build_lora_widget(row)
        for kind in REF_KINDS:
            while self.ref_containers[kind].count():
                item = self.ref_containers[kind].takeAt(0)
                if item.widget():
                    item.widget().setParent(None)
        for kind in REF_KINDS:
            for path in list(self.state.ref_rows[kind]):
                self.build_ref_widget(kind, path)
        self.update_layout_for_binary_mode()
        self.app.refresh_command()

    def update_layout_for_binary_mode(self):
        server = self.state.binary == "sd-server"
        for widget in self.server_widgets:
            if isinstance(widget, QWidget):
                widget.setVisible(server)
        for widget in self.cli_widgets:
            if isinstance(widget, QWidget):
                widget.setVisible(not server)
        # Tk's version ends by rebuilding the preview, so the command shown matches
        # the rows the binary can actually use.
        self.app.refresh_command()
