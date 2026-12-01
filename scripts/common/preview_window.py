"""The box pipeline's live view (--display): both cameras, the emergency stop, a screenshot button and
"End session" (as typing exit: the arm goes home and the run ends).

Over the front camera (Overlay): the tray region, the pipeline's state, YOLO's boxes while it looks for an
item, and after classification each item's DINO result until the arm carries it away. The overlay is drawn
by the window only: the recording and the screenshots stay clean. F11 or the button: fullscreen, Esc: back.

A plain Tk window, dark, redrawn at most `fps` times a second. It replaced the Rerun viewer, which took a
whole CPU core next to the models (2026-12-01). Tk must stay in one thread, so this window holds the
emergency stop button itself instead of estop.start_estop_window()'s. The recording does not go through it.
"""

from __future__ import annotations

import gc
import threading
import time
import tkinter as tk

from estop import add_estop_button
from screenshot import add_screenshot_button

BACKGROUND, PANEL, TEXT = "#121212", "#2a2a2a", "#e0e0e0"
CAMERAS = ("front", "wrist")  # side by side, each scaled to fit its half of the window
CLASS_COLORS = {"metal": "#4f8cff", "plastic": "#3cdc3c"}  # anything else: grey
OTHER_COLOR, YOLO_COLOR, TRAY_COLOR = "#b0b0b0", "#ffd54f", "#707070"
YOLO_HOLD_S = 0.5  # YOLO only runs every few frames while waiting: keep its boxes that long
CLEARS_RESULTS = ("WAIT", "SETTLE", "CARRY", "HOME")  # states in which the classified items are gone or stale


class Overlay:
    """What to draw over the front camera. frame() and event() come from the pipeline's thread, shapes() is
    read by the window's; attributes are only ever replaced whole."""

    def __init__(self):
        self.state = ""
        self.yolo: tuple[list[dict], float] = ([], 0.0)  # detections, when
        self.items: list[dict] = []  # the last classification: cls, box, distances, why
        self.target: list | None = None

    def frame(self, detections: list | None, state: str, now: float) -> None:
        self.state = state
        if detections and not self.items:
            self.yolo = (list(detections), now)

    def event(self, name: str, data: dict) -> None:
        if name == "classified":
            self.items, self.target, self.yolo = list(data.get("items", [])), None, ([], 0.0)
        elif name == "target":
            self.target = list(data["box"])
        elif name == "state" and data.get("state") in CLEARS_RESULTS:
            self.items, self.target = [], None

    def shapes(self, now: float) -> list[dict]:
        """Boxes in the 640x480 front image: {"box", "color", "width", "label"}."""
        if self.items:
            shapes = []
            for item in self.items:
                target = self.target is not None and [round(v) for v in item["box"]] == self.target
                lines = [("> " if target else "") + item["cls"]]
                distances = item.get("distances") or {}
                if distances:
                    lines.append("  ".join(f"{name} {d:.3f}" for name, d in sorted(distances.items())))
                if item.get("why", "ok") != "ok":
                    lines.append(item["why"])
                shapes.append({"box": item["box"], "color": CLASS_COLORS.get(item["cls"], OTHER_COLOR),
                               "width": 4 if target else 2, "label": "\n".join(lines)})
            return shapes
        detections, when = self.yolo
        if now - when > YOLO_HOLD_S:
            return []
        return [{"box": d["box"], "color": YOLO_COLOR, "width": 2, "label": f"YOLO {d['class']} {d['conf']:.2f}"}
                for d in detections]


def _darken(widget: tk.Misc, keep: tk.Misc) -> None:
    """Dark colours for widget and everything in it, except `keep` (the stop button sets its own)."""
    if widget is not keep:
        options = widget.keys()
        if "bg" in options:
            widget.config(bg=PANEL if isinstance(widget, tk.Button) else BACKGROUND)
        if isinstance(widget, tk.Button):
            widget.config(fg=TEXT, activebackground="#3a3a3a", activeforeground=TEXT)
        elif isinstance(widget, tk.Label):
            widget.config(fg=TEXT)
        if "highlightthickness" in options:
            widget.config(highlightthickness=0)
    for child in widget.winfo_children():
        _darken(child, keep)


class PreviewWindow:
    """show() and event() are called from the pipeline's thread; the window's own thread draws."""

    def __init__(self, fps: float = 10, tray_region=None, on_end=None, title: str = "Cleany pipeline"):
        self.period_ms = max(1, round(1000 / (fps or 30)))
        self.tray = tray_region
        self.on_end = on_end
        self.title = title
        self.overlay = Overlay()
        self.latest: dict = {}
        self.closing = threading.Event()
        self.thread = threading.Thread(target=self._run, name="preview_window", daemon=True)
        self.thread.start()

    def show(self, front_rgb, wrist_rgb=None, detections: list | None = None, state: str = "") -> None:
        self.latest = {"front": front_rgb, "wrist": wrist_rgb}  # replaced whole: no lock needed
        self.overlay.frame(detections, state, time.monotonic())

    def event(self, name: str, data: dict) -> None:
        self.overlay.event(name, data)

    def close(self) -> None:
        self.closing.set()
        self.thread.join(timeout=2)

    def _run(self) -> None:
        try:
            self._window()
        except tk.TclError as error:  # no display
            print(f"Preview window unavailable ({error}): no live view and no stop button.")
        gc.collect()  # free the Tk objects in their own thread, or Tcl aborts at exit

    def _window(self) -> None:
        from PIL import Image, ImageTk

        root = tk.Tk()
        root.title(self.title)
        root.configure(bg=BACKGROUND)
        root.geometry("1296x680")
        root.minsize(640, 420)
        root.attributes("-topmost", True)
        root.protocol("WM_DELETE_WINDOW", root.iconify)  # closing it must not lose the stop button

        # The buttons first, at the bottom: they stay on screen however small the window gets
        controls = tk.Frame(root)
        controls.pack(side="bottom", fill="x")
        canvas = tk.Canvas(root, bg=BACKGROUND, highlightthickness=0)
        canvas.pack(side="top", fill="both", expand=True)
        estop_frame = add_estop_button(controls)
        add_screenshot_button(controls)

        def fullscreen(on: bool | None = None) -> None:
            root.attributes("-fullscreen", not root.attributes("-fullscreen") if on is None else on)

        row = tk.Frame(controls)
        row.pack(padx=16, pady=(0, 8), fill="x")

        def end_session() -> None:
            end_button.config(text="Ending: the arm goes home\u2026", state="disabled")
            self.on_end()

        tk.Button(row, text="Fullscreen (F11, Esc to leave)", command=fullscreen).pack(
            side="left", expand=True, fill="x", padx=(0, 4))
        end_button = tk.Button(row, text="End session (arm goes home)", command=end_session,
                               state="normal" if self.on_end else "disabled")
        end_button.pack(side="left", expand=True, fill="x", padx=(4, 0))
        root.bind("<F11>", lambda event: fullscreen())
        root.bind("<Escape>", lambda event: fullscreen(False))
        stop_button = next(w for w in estop_frame.winfo_children() if isinstance(w, tk.Button))
        _darken(root, keep=stop_button)

        photos: dict = {}  # name -> PhotoImage, kept and pasted into while the size stays the same
        images: dict = {}  # name -> its canvas item
        drawn: dict = {}  # name -> (frame, size) in the PhotoImage now

        def label(x: float, y: float, text: str, color: str) -> None:
            """Text on a dark box whose lower left corner is (x, y); below y when there is no room above."""
            item = canvas.create_text(x + 4, y - 3, text=text, anchor="sw", fill=color, font=("Sans", 11, "bold"),
                                      tags="overlay")
            if canvas.bbox(item)[1] < 24:
                canvas.coords(item, x + 4, y + 4)
                canvas.itemconfig(item, anchor="nw")
            x0, y0, x1, y1 = canvas.bbox(item)
            canvas.tag_lower(canvas.create_rectangle(x0 - 3, y0 - 1, x1 + 3, y1 + 1, fill="#000000", width=0,
                                                     tags="overlay"), item)

        def draw() -> None:
            width, height = canvas.winfo_width(), canvas.winfo_height()
            latest = self.latest
            canvas.delete("overlay")
            pane = width // len(CAMERAS)
            for column, name in enumerate(CAMERAS):
                frame = latest.get(name)
                canvas.create_text(column * pane + 8, 6, text=name, anchor="nw", fill=TEXT, tags="overlay")
                if frame is None:
                    continue
                scale = min((pane - 8) / frame.shape[1], (height - 28) / frame.shape[0])
                if scale <= 0:
                    continue
                w, h = round(frame.shape[1] * scale), round(frame.shape[0] * scale)
                x, y = column * pane + (pane - w) // 2, 24 + (height - 28 - h) // 2
                if name not in drawn or drawn[name][0] is not frame or drawn[name][1] != (w, h):
                    # PIL, not cv2: cv2's resize woke a thread pool that spun a whole core (2026-12-01)
                    picture = Image.fromarray(frame).resize((w, h), Image.Resampling.BILINEAR)
                    if name in photos and (photos[name].width(), photos[name].height()) == (w, h):
                        photos[name].paste(picture)
                    else:
                        photos[name] = ImageTk.PhotoImage(picture, master=root)
                        canvas.delete(images.get(name, ""))
                        images[name] = canvas.create_image(x, y, image=photos[name], anchor="nw")
                    drawn[name] = (frame, (w, h))
                canvas.coords(images[name], x, y)
                if name != "front":
                    continue
                sx, sy = w / 640, h / 480  # boxes are in 640x480 coordinates
                if self.tray:
                    x0, y0, x1, y1 = self.tray
                    canvas.create_rectangle(x + x0 * sx, y + y0 * sy, x + x1 * sx, y + y1 * sy,
                                            outline=TRAY_COLOR, dash=(4, 4), tags="overlay")
                for shape in self.overlay.shapes(time.monotonic()):
                    x0, y0, x1, y1 = shape["box"]
                    canvas.create_rectangle(x + x0 * sx, y + y0 * sy, x + x1 * sx, y + y1 * sy,
                                            outline=shape["color"], width=shape["width"], tags="overlay")
                    label(x + x0 * sx, y + y0 * sy, shape["label"], shape["color"])
                if self.overlay.state:
                    state = canvas.create_text(x + 8, y + h - 8, text=self.overlay.state, anchor="sw", fill=TEXT,
                                               font=("Sans", 14, "bold"), tags="overlay")
                    bx0, by0, bx1, by1 = canvas.bbox(state)
                    canvas.tag_lower(canvas.create_rectangle(bx0 - 5, by0 - 2, bx1 + 5, by1 + 2, fill="#000000",
                                                             width=0, tags="overlay"), state)

        def refresh() -> None:
            if self.closing.is_set():
                root.destroy()
                return
            draw()
            root.after(self.period_ms, refresh)

        refresh()
        root.mainloop()
