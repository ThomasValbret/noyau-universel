"""Native consumer of the published X2 projection and its recipe controls."""

from dataclasses import replace
from time import monotonic_ns
import tkinter as tk
from tkinter import ttk

from noyau.graphics_view import CanvasRenderer

from .movement import ACTOR
from .projection import prepare_projection
from .x2_recipe import X2Recipe


PORTION_REPLAY_NS = 600_000_000
FRAME_MS = 25


def _label(parent, *, text="", size=11, bold=False, background="white", wraplength=0):
    return tk.Label(parent, text=text, bg=background, fg="#16243b",
                    font=("DejaVu Sans", size, "bold" if bold else "normal"),
                    justify="left", anchor="w", wraplength=wraplength)


class ProjectionPane:
    """The drawing and result labels consume only a publication."""

    def __init__(self, parent, *, now_ns=monotonic_ns):
        self._view = None
        self._now_ns = now_ns
        self._started_ns = None
        self._frame_job = None
        self.title = _label(parent, size=17, bold=True)
        self.title.pack(fill="x", pady=(0, 10))
        self.canvas = tk.Canvas(parent, width=620, height=365, bg="#f4f6fb", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.renderer = CanvasRenderer(self.canvas)
        self.canvas.bind("<Configure>", self._draw)
        self.canvas.bind("<Destroy>", self._stop_replay)
        self.legend = _label(parent, size=10)
        self.legend.pack(fill="x", pady=(6, 8))
        self.result = _label(parent, background="#e2ece9", wraplength=570)
        self.result.configure(padx=12, pady=10)

    def display(self, record):
        view = prepare_projection(record, with_motion=True)
        previous = self._view.portion if self._view is not None else None
        if view.portion != previous:
            self._stop_replay()
            if view.portion is not None:
                self._started_ns = self._now_ns()
        self._view = view
        self.title.configure(text=self._view.title)
        self._show_legend()
        if self._view.outcome:
            self.result.configure(text="\n".join(self._view.outcome))
            self.result.pack(fill="x")
        else:
            self.result.configure(text="")
            self.result.pack_forget()
        self._draw()
        self._schedule_frame()

    def _show_legend(self):
        text = self._view.legend.replace("     ", "   |   ")
        if self._started_ns is not None:
            text = text.replace("position publiée", "lecture de la portion validée")
        self.legend.configure(text=text)

    def _stop_replay(self, _event=None):
        self._started_ns = None
        if self._frame_job is not None:
            self.canvas.after_cancel(self._frame_job)
            self._frame_job = None

    def _schedule_frame(self):
        if self._started_ns is not None and self._frame_job is None:
            self._frame_job = self.canvas.after(FRAME_MS, self._frame)

    def _frame(self):
        self._frame_job = None
        self._draw()
        self._schedule_frame()

    def _draw(self, _event=None):
        if self._view is None:
            return
        if self._started_ns is not None:
            elapsed = max(0, self._now_ns() - self._started_ns)
            phase = min(1.0, elapsed / PORTION_REPLAY_NS)
            portion = self._view.portion
            coordinates = tuple((1 - phase) * a + phase * b
                                for a, b in zip(portion.origin.coordinates, portion.destination.coordinates))
            self._view.scene.update(ACTOR, at=(*coordinates, 0))
            if phase == 1:
                self._stop_replay()
                self._show_legend()
        viewport = self._view.viewport
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        x, y = viewport.origin
        view = replace(viewport, width=width, height=height,
                       origin=(x + (width - 700) / 2, y + (height - 400) / 2))
        self.renderer.update(self._view.scene, view)


class RecipeWindow:
    def __init__(self, root, recipe):
        self.recipe = recipe
        root.title("P / X2 — Recette native")
        root.geometry("1000x655")
        root.minsize(890, 560)
        root.configure(bg="white")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("X2.TButton", font=("DejaVu Sans", 10), padding=(8, 8))

        header = tk.Frame(root, bg="white", padx=24, pady=16)
        header.pack(fill="x")
        _label(header, text="Recette native X2", size=22, bold=True).pack(anchor="w")
        _label(header, text="Projection publiée par X · Hôte local à commandes explicites").pack(anchor="w")
        tk.Frame(root, bg="#d4ddeb", height=1).pack(fill="x")

        body = tk.Frame(root, bg="white", padx=24, pady=16)
        body.pack(fill="both", expand=True)
        commands = tk.Frame(body, bg="#f4f6fb", width=265, padx=14, pady=12)
        commands.pack(side="right", fill="y")
        commands.pack_propagate(False)
        content = tk.Frame(body, bg="white")
        content.pack(side="left", fill="both", expand=True, padx=(0, 16))
        self.projection = ProjectionPane(content)

        _label(commands, text="Commandes X2", size=14, bold=True,
               background="#f4f6fb").pack(fill="x", pady=(0, 14))
        self.next_label = _label(commands, background="#f4f6fb", wraplength=230)
        self.next_label.configure(height=2)
        self.next_label.pack(fill="x", pady=(0, 8))
        self.advance_button = ttk.Button(commands, text="Envoyer cette commande",
                                         style="X2.TButton", command=self.advance)
        self.advance_button.pack(fill="x", pady=(0, 8))
        self.read_button = ttk.Button(commands, text="Relire la projection",
                                      style="X2.TButton", command=self.read)
        self.read_button.pack(fill="x", pady=(0, 14))
        self.feedback = _label(commands, background="#f4f6fb", wraplength=230)
        self.feedback.pack(fill="x")
        self.read()
        self._show_next()

    def read(self):
        self.projection.display(self.recipe.read())

    def _show_next(self):
        command = self.recipe.next_command
        self.next_label.configure(text=command or "Recette terminée.")
        self.advance_button.state(["!disabled" if command else "disabled"])

    def advance(self):
        try:
            feedback = self.recipe.advance_one()
        except (ValueError, RuntimeError) as error:
            self.feedback.configure(text=str(error))
            self.advance_button.state(["disabled"])
            return
        self.feedback.configure(text=feedback or "")
        self.read()
        self._show_next()


def launch():
    root = tk.Tk()
    RecipeWindow(root, X2Recipe())
    root.mainloop()
