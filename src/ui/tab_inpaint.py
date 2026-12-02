"""The Inpaint tab: brush a mask on the img2img input image.

Prompt, model, steps and output settings stay in the Generator tab. This tab
only owns the mask image: it paints a mask at the input image's full resolution,
keeps `var_mask` pointing at the PNG, and leaves the command builder to emit
`--mask`. This sd.cpp build has no `inpaint` mode; the flag is used alongside
`-i` on an img2img run.
"""

import os
import tkinter as tk
from tkinter import ttk, colorchooser

from PIL import Image, ImageDraw, ImageTk

import styles

# Relative to WORKSPACE_DIR, which is also the cwd the CLI is launched in.
MASK_FILENAME = "inpaint_mask.png"
# The canvas shows the image no larger than this, scaled to keep its aspect.
MAX_DISPLAY = 480


class InpaintTab:
    """Manages the mask canvas and its controls inside the right-hand notebook."""

    def __init__(self, parent_frame, app):
        self.parent = parent_frame
        self.app = app
        self.bg_main = app.bg_main
        self.bg_card = app.bg_card
        self.bg_input = app.bg_input
        self.border_color = app.border_color
        self.text_primary = app.text_primary
        self.text_secondary = app.text_secondary

        self.source_path = None
        self.source = None
        self.mask = None
        self.scale = 1.0
        self.photo = None
        self.overlay_photo = None
        self.last_point = None
        self.erase = False

        # Display-only settings: the overlay tint, and which tool a left-drag
        # uses. None of these change the mask PNG the CLI reads.
        self.color = tk.StringVar(value="#ef4444")
        self.opacity = tk.IntVar(value=43)
        self.tool = tk.StringVar(value="brush")

        self.build_ui()
        self.color.trace_add("write", lambda *_: self.on_color())
        self.opacity.trace_add("write", lambda *_: self.refresh_overlay())
        # A pick, a typed path, or a profile load all change the input image out
        # from under the mask. Reload only when the resolved file actually
        # changed, so a write of the same path does not wipe a drawn mask.
        app.var_init_img.trace_add("write", lambda *_: self.load_image())
        self.load_image()

    @property
    def mask_path(self):
        return os.path.join(self.app.WORKSPACE_DIR, MASK_FILENAME)

    def full_init_path(self, path):
        return path if os.path.isabs(path) else os.path.join(self.app.WORKSPACE_DIR, path)

    def build_ui(self):
        header = tk.Frame(self.parent, bg=self.bg_card)
        header.pack(fill=tk.X, padx=12, pady=(12, 6))
        tk.Label(header, text="Inpaint Mask", bg=self.bg_card,
                 fg=self.text_primary, font=styles.FONT_TITLE).pack(side=tk.LEFT)
        tk.Label(header, text="Brush the area to regenerate; pick Eraser or right-drag to remove",
                 bg=self.bg_card, fg=self.text_secondary,
                 font=styles.FONT_SMALL).pack(side=tk.LEFT, padx=12)

        card = tk.Frame(self.parent, bg=self.bg_input, bd=1, relief=tk.SOLID,
                        highlightbackground=self.border_color)
        card.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)
        self.canvas = tk.Canvas(card, bg=self.bg_input, highlightthickness=0,
                                cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<ButtonPress-3>", self.on_press_erase)
        self.canvas.bind("<B3-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-3>", self.on_release)

        controls = tk.Frame(self.parent, bg=self.bg_card)
        controls.pack(fill=tk.X, padx=12, pady=(4, 2))
        tk.Checkbutton(controls, text="Use mask", variable=self.app.var_mask_enabled,
                       bg=self.bg_card, fg=self.text_primary, selectcolor=self.bg_main,
                       activebackground=self.bg_card, activeforeground=self.text_primary,
                       font=styles.FONT_MAIN, command=self.on_toggle).pack(side=tk.LEFT)
        ttk.Radiobutton(controls, text="Brush", variable=self.tool, value="brush").pack(side=tk.LEFT, padx=(12, 0))
        ttk.Radiobutton(controls, text="Eraser", variable=self.tool, value="eraser").pack(side=tk.LEFT, padx=(4, 0))
        tk.Label(controls, text="Size", bg=self.bg_card, fg=self.text_secondary,
                 font=styles.FONT_SMALL).pack(side=tk.LEFT, padx=(12, 4))
        brush = styles.create_custom_entry(controls, textvariable=self.app.var_brush_size,
                                           width=6)
        brush.pack(side=tk.LEFT, ipady=3)
        ttk.Button(controls, text="Clear", command=self.clear_mask).pack(side=tk.LEFT,
                                                                         padx=(8, 0))

        style = tk.Frame(self.parent, bg=self.bg_card)
        style.pack(fill=tk.X, padx=12, pady=(2, 2))
        tk.Label(style, text="Overlay", bg=self.bg_card, fg=self.text_secondary,
                 font=styles.FONT_SMALL).pack(side=tk.LEFT)
        self.swatch = tk.Label(style, bg=self.color.get(), width=3, relief=tk.SOLID,
                               cursor="hand2")
        self.swatch.pack(side=tk.LEFT, padx=(6, 2))
        self.swatch.bind("<Button-1>", lambda e: self.choose_color())
        ttk.Button(style, text="Color", command=self.choose_color).pack(side=tk.LEFT)
        tk.Label(style, text="Opacity", bg=self.bg_card, fg=self.text_secondary,
                 font=styles.FONT_SMALL).pack(side=tk.LEFT, padx=(12, 4))
        tk.Scale(style, from_=0, to=100, orient=tk.HORIZONTAL, variable=self.opacity,
                 length=120, showvalue=True, bg=self.bg_card, fg=self.text_primary,
                 highlightthickness=0).pack(side=tk.LEFT)

        self.status = tk.Label(self.parent, text="No input image", bg=self.bg_card,
                               fg=self.text_secondary, font=styles.FONT_SMALL, anchor="w")
        self.status.pack(fill=tk.X, padx=12, pady=(0, 10))

    # ---------- image and mask state ----------

    def load_image(self):
        """Loads the current input image into the canvas and starts a blank
        mask. A missing or unreadable image leaves an empty canvas."""
        path = self.app.var_init_img.get().strip()
        full = self.full_init_path(path) if path else None
        # Only skip an unchanged write of a real path: the first call with no
        # input image must still set the "no image" message.
        if full is not None and full == self.source_path:
            return
        self.source_path = full
        self.source = None
        self.mask = None
        self.photo = None
        self.overlay_photo = None
        self.canvas.delete("all")
        if full and os.path.isfile(full):
            try:
                self.source = Image.open(full).convert("RGB")
            except (OSError, Image.DecompressionBombError):
                self.source = None
        if self.source is None:
            self.status.config(text="Set an Input Image in the Generator tab first.")
            if self.app.var_mask_enabled.get():
                self.app.var_mask.set("")
            return
        self.mask = Image.new("L", self.source.size, 0)
        self.scale = min(1.0, MAX_DISPLAY / self.source.width,
                         MAX_DISPLAY / self.source.height)
        size = (max(1, int(self.source.width * self.scale)),
                max(1, int(self.source.height * self.scale)))
        display = self.source.resize(size, Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(display)
        self.canvas.config(width=size[0], height=size[1])
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.refresh_overlay()
        self.save_mask()

    def overlay_rgba(self):
        """The chosen tint at the chosen opacity. Only the on-screen overlay
        uses it; the PNG keeps binary 0/255 pixels."""
        try:
            r, g, b = self.parent.winfo_rgb(self.color.get())[:3]
            rgb = (r // 257, g // 257, b // 257)
        except (tk.TclError, ValueError):
            rgb = (239, 68, 68)
        alpha = max(0, min(255, int(self.opacity.get() * 255 / 100)))
        return (*rgb, alpha)

    def on_color(self):
        self.swatch.config(bg=self.color.get())
        self.refresh_overlay()

    def choose_color(self):
        chosen = colorchooser.askcolor(color=self.color.get(), title="Mask Overlay Color")
        if chosen and chosen[1]:
            self.color.set(chosen[1])

    def refresh_overlay(self):
        """Tints the painted part of the mask on top of the image, so the stroke
        is visible over both dark and light areas. Colour and opacity are
        display-only aesthetics; the saved mask is still a binary cutout."""
        if self.overlay_photo is not None:
            self.canvas.delete(self.overlay_photo[1])
        if self.mask is None:
            return
        size = (max(1, int(self.source.width * self.scale)),
                max(1, int(self.source.height * self.scale)))
        alpha = self.mask.resize(size, Image.Resampling.NEAREST)
        overlay = Image.new("RGBA", size, (0, 0, 0, 0))
        overlay.paste(Image.new("RGBA", size, self.overlay_rgba()), (0, 0), alpha)
        photo = ImageTk.PhotoImage(overlay)
        item = self.canvas.create_image(0, 0, anchor="nw", image=photo)
        self.overlay_photo = (photo, item)

    def brush_width(self):
        try:
            return max(1, int(self.app.var_brush_size.get().strip()))
        except (ValueError, AttributeError):
            return 30

    def to_source(self, event):
        return (max(0, min(self.source.width - 1, int(event.x / self.scale))),
                max(0, min(self.source.height - 1, int(event.y / self.scale))))

    # ---------- painting ----------

    def on_press(self, event):
        self.erase = self.tool.get() == "eraser"
        self.start_stroke(event)

    def on_press_erase(self, event):
        self.erase = True
        self.start_stroke(event)

    def start_stroke(self, event):
        if self.mask is None:
            return
        self.last_point = self.to_source(event)
        self.paint(self.last_point, self.last_point)

    def on_drag(self, event):
        if self.mask is None or self.last_point is None:
            return
        point = self.to_source(event)
        self.paint(self.last_point, point)
        self.last_point = point

    def on_release(self, event):
        if self.last_point is None:
            return
        self.last_point = None
        self.save_mask()

    def paint(self, start, end):
        draw = ImageDraw.Draw(self.mask)
        fill = 0 if self.erase else 255
        width = self.brush_width()
        draw.line([start, end], fill=fill, width=width)
        r = max(1, width // 2)
        draw.ellipse((end[0] - r, end[1] - r, end[0] + r, end[1] + r), fill=fill)
        self.refresh_overlay()

    def clear_mask(self):
        if self.mask is None:
            return
        self.mask = Image.new("L", self.source.size, 0)
        self.refresh_overlay()
        self.save_mask()

    def save_mask(self):
        """Writes the mask PNG and points var_mask at it. The file exists even
        before a stroke, so enabling the checkbox immediately yields a valid
        --mask path."""
        if self.mask is None:
            return
        self.mask.save(self.mask_path)
        if self.app.var_mask_enabled.get():
            self.app.var_mask.set(MASK_FILENAME)
        self.status.config(text=f"Mask: {MASK_FILENAME} ({self.source.width}x{self.source.height})")
        # During construction the App has not assigned `generator_tab` yet.
        gt = getattr(self.app, "generator_tab", None)
        if gt is not None:
            gt.update_cmd_preview()

    def on_toggle(self):
        self.app.var_mask.set(MASK_FILENAME if (self.app.var_mask_enabled.get()
                                                 and self.mask is not None) else "")
        gt = getattr(self.app, "generator_tab", None)
        if gt is not None:
            gt.update_cmd_preview()
