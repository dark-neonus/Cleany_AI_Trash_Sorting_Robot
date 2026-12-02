"""The start-position column of the pick recorder's panel (scripts/run/pick_panel.py): the drawing of
config/start_positions.yaml with a clickable circle or line per position, the slideshow through them, and the
picture of the chosen object at the chosen position ("No Image recorded yet" until there is one).

Green: the chosen object has its picture there (a training object: the first frame of a kept episode, a test
object: a picture taken at home with Record image), amber ring: the chosen position, white blinking: the slideshow's
current one. Choosing a position (a click, Previous / Next, the slideshow) is what the session reads before an
episode or an image. The logic is scripts/common/start_positions.py; this file is only Tk.
"""

from __future__ import annotations

import tkinter as tk

import numpy as np
from item_registry import Registry
from start_positions import Picker, layout_for

BG, GRID, MUTED, GREEN, AMBER, WHITE = "#1c1c1c", "#555555", "#8a8a8a", "#3cdc3c", "#ffab00", "#ffffff"
CIRCLE = 20  # radius of a drawn circle, in drawing pixels
CANVAS = (400, 436)
STRIP = 46  # height under the map for the freestyle cells
CELL = 17  # half-diagonal of a freestyle diamond
PREVIEW = (192, 144)
PULSE_MS = 450
NOTHING = "No Image recorded yet"


class PositionsView:
    """Tk widgets of the column; refresh() is called by the panel every 100 ms and redraws only on a change."""

    def __init__(self, parent: tk.Misc, layouts: dict, registry: Registry, commands, status, store):
        from PIL import Image, ImageTk

        self.Image, self.ImageTk = Image, ImageTk
        self.registry, self.commands, self.status, self.store = registry, commands, status, store
        self.picker = Picker(layouts, self.recorded)
        self.chosen = False  # the person has chosen a position (until then none is highlighted and episodes are refused)
        self.signature, self.pulse, self.taken = None, False, 0
        self.photos: dict = {}
        frame = tk.Frame(parent)
        frame.pack(side="left", fill="y", padx=(0, 12), pady=(8, 8), anchor="n")
        tk.Label(frame, text="Start position", font=("Sans", 13, "bold")).pack(anchor="w")
        self.title = tk.Label(frame, font=("Sans", 10), fg="#555555", justify="left", wraplength=CANVAS[0])
        self.title.pack(anchor="w")
        self.canvas = tk.Canvas(frame, width=CANVAS[0], height=CANVAS[1], bg=BG, highlightthickness=0)
        self.canvas.pack(pady=4)
        self.canvas.bind("<Button-1>", self.click)
        bar = tk.Frame(frame)
        bar.pack(fill="x")
        tk.Button(bar, text="◀ Prev", font=("Sans", 10), command=lambda: self.move(-1)).pack(side="left")
        tk.Button(bar, text="Next ▶", font=("Sans", 10), command=lambda: self.move(1)).pack(side="left", padx=4)
        self.slideshow_button = tk.Button(bar, text="Slideshow", font=("Sans", 10, "bold"), command=self.toggle_slideshow)
        self.slideshow_button.pack(side="left", padx=(10, 4))
        self.skip = tk.BooleanVar(value=True)
        tk.Checkbutton(bar, text="skip recorded", variable=self.skip, font=("Sans", 9),
                       command=lambda: setattr(self.picker, "skip_recorded", self.skip.get())).pack(side="left")
        self.preview_title = tk.Label(frame, font=("Sans", 10, "bold"), anchor="w")
        self.preview_title.pack(anchor="w", pady=(8, 0))
        row = tk.Frame(frame)
        row.pack(anchor="w")
        self.pixel = tk.PhotoImage(width=1, height=1)  # a Label with an image is sized in pixels
        self.previews = {}
        for name in ("front", "wrist"):
            cell = tk.Frame(row)
            cell.pack(side="left", padx=(0, 4))
            tk.Label(cell, text=name, font=("Sans", 8), fg="#666666").pack(anchor="w")
            self.previews[name] = tk.Label(cell, image=self.pixel, compound="center", bg="#101010", fg="#aaaaaa",
                                           width=PREVIEW[0], height=PREVIEW[1], font=("Sans", 9))
            self.previews[name].pack()
        self.hint = tk.Label(frame, font=("Sans", 9), fg="#555555", justify="left", wraplength=CANVAS[0], anchor="w")
        self.hint.pack(anchor="w", pady=(6, 0))
        parent.winfo_toplevel().after(PULSE_MS, self.blink)

    # -- what is recorded ---------------------------------------------------------------------------

    def split_of(self, object_id: str) -> str:
        item = self.registry.items.get(object_id)
        return item.split if item is not None else "train"

    def recorded(self, object_id: str, position_id: str) -> bool:
        if self.split_of(object_id) == "test":
            return self.store.has_test_image(object_id, position_id)
        return self.store.has_start(object_id, position_id)

    def paths(self, object_id: str, position_id: str):
        root = self.store.test_images if self.split_of(object_id) == "test" else self.store.starts
        return {c: self.store.picture_path(root, object_id, position_id, c) for c in ("front", "wrist")}

    # -- actions ------------------------------------------------------------------------------------

    def choose(self, position_id: str | None = None):
        if position_id is not None:
            self.picker.select(position_id)
        self.chosen = True
        self.commands.position = self.picker.position.id

    def click(self, event):
        layout = self.picker.layout
        for position, (cx, cy) in self.free_cells():
            if abs(event.x - cx) + abs(event.y - cy) <= CELL + 2:
                self.picker.stop_slideshow()
                self.choose(position.id)
                return
        x0, y0, k = self.geometry()
        w, h = layout.size
        position = layout.nearest((event.x - x0) / (k * w), (event.y - y0) / (k * h), limit=14, circle=CIRCLE + 2)
        if position is not None:
            self.picker.stop_slideshow()
            self.choose(position.id)

    def move(self, direction: int):
        self.picker.step(direction)
        self.choose()

    def toggle_slideshow(self):
        if self.picker.slideshow:
            self.picker.stop_slideshow()
        elif not self.commands.item:
            self.hint.config(text="Choose an object first (the library on the right)", fg="#b71c1c")
            return
        elif not self.picker.start_slideshow():
            self.hint.config(text="Every position of this object has its picture: untick 'skip recorded' to go "
                                  "through them again", fg="#b71c1c")
            return
        self.choose()

    # -- drawing ------------------------------------------------------------------------------------

    def geometry(self):
        w, h = self.picker.layout.size
        k = min((CANVAS[0] - 20) / w, (CANVAS[1] - 20 - STRIP) / h)
        return (CANVAS[0] - w * k) / 2, 10, k

    def free_cells(self):
        """[(position, (x, y))]: the freestyle cells in a row under the map."""
        cells = self.picker.layout.free
        step = (CANVAS[0] - 20) / max(len(cells), 1)
        return [(p, (10 + step * (i + 0.5), CANVAS[1] - STRIP / 2 - 2)) for i, p in enumerate(cells)]

    def draw(self):
        canvas, picker = self.canvas, self.picker
        canvas.delete("all")
        x0, y0, k = self.geometry()
        w, h = picker.layout.size
        canvas.create_rectangle(x0, y0, x0 + w * k, y0 + h * k, outline=GRID, width=2)
        done = picker.done()
        for position, (cx, cy) in self.free_cells():
            current = self.chosen and position is picker.position
            ok = position.id in done
            r = CELL
            canvas.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, outline=GREEN if ok else MUTED, width=3,
                                  fill="#1f5f1f" if ok else "")
            if current:
                r += 6
                canvas.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, fill="", width=4,
                                      outline=WHITE if picker.slideshow and self.pulse else AMBER)
            canvas.create_text(cx, cy, text=position.id[1:].lstrip("0"), fill=AMBER if current else MUTED,
                               font=("Sans", 8, "bold" if current else "normal"))
        canvas.create_text(10, CANVAS[1] - STRIP + 2, text="freestyle (any place)", fill=MUTED, anchor="w", font=("Sans", 7))
        for position in picker.layout.positions:
            if position.pose == "free":
                continue
            colour = GREEN if position.id in done else MUTED
            current = self.chosen and position is picker.position
            width = max(3, 6 * k)
            if position.at is not None:
                cx, cy, r = x0 + position.at[0] * w * k, y0 + position.at[1] * h * k, CIRCLE * k
                canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=colour, width=width,
                                   fill="#1f5f1f" if position.id in done else "")
                label = (cx, cy - (CIRCLE + 12) * k)
                if current:
                    r += 8 * k
                    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, width=4,
                                       outline=WHITE if picker.slideshow and self.pulse else AMBER)
            else:
                ax, ay = x0 + position.start[0] * w * k, y0 + position.start[1] * h * k
                bx, by = x0 + position.end[0] * w * k, y0 + position.end[1] * h * k
                canvas.create_line(ax, ay, bx, by, fill=colour, width=width, capstyle="round",
                                   arrow="last" if position.directed else None, arrowshape=(14 * k, 18 * k, 7 * k))
                label = ((ax + bx) / 2, (ay + by) / 2 - 12 * k)
                if current:
                    canvas.create_line(ax, ay, bx, by, fill=WHITE if picker.slideshow and self.pulse else AMBER,
                                       width=width + 10, capstyle="round", stipple="gray50")
            canvas.create_text(*label, text=position.id, fill=AMBER if current else MUTED,
                               font=("Sans", 8, "bold" if current else "normal"))

    def show_preview(self, object_id: str):
        picker = self.picker
        position = picker.position
        paths = self.paths(object_id, position.id) if object_id and self.chosen else {}
        have = bool(paths) and all(p.exists() for p in paths.values())
        for name, label in self.previews.items():
            if not have:
                label.config(image=self.pixel, text=NOTHING if self.chosen and object_id else "")
                continue
            path = paths[name]
            key = (str(path), path.stat().st_mtime)
            if key not in self.photos:
                image = self.Image.open(path).convert("RGB")
                if name == "front":  # the camera hangs upside down: turned round, as the panel's view is
                    image = self.Image.fromarray(np.ascontiguousarray(np.asarray(image)[::-1, ::-1]))
                self.photos[key] = self.ImageTk.PhotoImage(image.resize(PREVIEW))
            label.config(image=self.photos[key], text="")

    # -- the panel's refresh --------------------------------------------------------------------------

    def blink(self):
        self.pulse = not self.pulse
        if self.picker.slideshow:
            self.draw()
        self.canvas.after(PULSE_MS, self.blink)

    def refresh(self):
        s, picker = self.status, self.picker
        item = self.registry.items.get(self.commands.item)
        if item is not None and (picker.object_id != item.id or layout_for(item.kind) != picker.layout_key):
            before = picker.layout_key
            picker.set_object(item.id, item.kind)
            if picker.layout_key != before:  # another drawing: nothing is chosen on it yet
                self.chosen, self.commands.position = False, ""
        taken = s.episodes_kept + s.test_images_taken
        if taken != self.taken:  # a picture was just recorded: the slideshow goes on to the next position
            self.taken = taken
            picker.after_record()
            if picker.slideshow:
                self.choose()
        if not self.commands.position and self.chosen:  # the session cleared it
            self.chosen = False
        signature = (picker.object_id, picker.layout_key, picker.position.id, self.chosen, picker.slideshow,
                     s.pictures_version, picker.skip_recorded, s.library_version)
        if signature == self.signature:
            return
        self.signature = signature
        self.slideshow_button.config(text="Stop slideshow" if picker.slideshow else "Slideshow",
                                     bg="#ef9a9a" if picker.slideshow else self.slideshow_button.master["bg"])
        object_id = picker.object_id
        done = len(picker.done())
        total = len(picker.layout.positions)
        if item is None:
            self.title.config(text="Choose an object in the library first")
            self.preview_title.config(text="")
        else:
            test = item.split == "test"
            where = f"{picker.position.id} · {picker.position.name} ({ {'stand': 'stands', 'lie': 'lies'}.get(picker.position.pose, 'anywhere') })"
            self.title.config(text=f"{item.label()}  ·  {done}/{total} positions" + (f"  ·  {where}" if self.chosen else ""))
            self.preview_title.config(text=("Test image at home" if test else "First frame of its episode")
                                      + (f" · {picker.position.id}" if self.chosen else ""))
            self.hint.config(text=("TEST object: put it at the position, then Record image [I]: the picture is taken with "
                                   "the arm at home, no episode." if test else
                                   "Put the item at the chosen position, then Metal / Plastic / Pick other: the episode "
                                   "starts there. Slideshow: the next position comes up after each kept episode."),
                             fg="#555555")
        self.draw()
        self.show_preview(object_id)
