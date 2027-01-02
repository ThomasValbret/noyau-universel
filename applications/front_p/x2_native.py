"""Native consumer of the published X2 projection and its recipe controls."""

from dataclasses import replace
from time import monotonic_ns
import tkinter as tk
from tkinter import ttk

from noyau.contracts import ContractError, parse_integer
from noyau.graphics_view import CanvasRenderer

from .movement import ACTOR
from .projection import PARCEL_BRICK, parcel_pose, prepare_projection
from .x2_animation import PLAYBACK_NS, PortionPlayback
from .x2_order import make_order
from .x2_recipe import X2Recipe


def _label(parent, *, text="", size=11, bold=False, background="white", wraplength=0):
    return tk.Label(parent, text=text, bg=background, fg="#16243b",
                    font=("DejaVu Sans", size, "bold" if bold else "normal"),
                    justify="left", anchor="w", wraplength=wraplength)


class ProjectionPane:
    """The drawing and result labels consume only a publication."""

    def __init__(self, parent, *, presentation_clock=monotonic_ns):
        self._view = None
        self._clock = presentation_clock
        self._playback = PortionPlayback()
        self._timer = None
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        self.title = _label(parent, size=17, bold=True)
        self.title.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.canvas = tk.Canvas(parent, width=620, height=365, bg="#f4f6fb", highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.renderer = CanvasRenderer(self.canvas)
        self.canvas.bind("<Configure>", self._draw)
        self.canvas.bind("<Destroy>", self._cancel_timer)
        self.legend = _label(parent, size=10)
        self.legend.grid(row=2, column=0, sticky="ew", pady=(6, 8))
        self.result = _label(parent, background="#e2ece9", wraplength=570)
        self.result.configure(padx=12, pady=10)
        self.result.grid(row=3, column=0, sticky="ew")
        self.result.grid_remove()

    def display(self, record, *, access=None, transport=None):
        try:
            view = prepare_projection(record, access=access, transport=transport)
        except ValueError:
            self._playback.stop()
            self._redraw()
            raise
        self._view = view
        self._playback.observe(view, record.get("portion"), self._clock())
        self.title.configure(text=self._view.title)
        if self._view.outcome:
            self.result.configure(text="\n".join(self._view.outcome))
            self.result.grid()
        else:
            self.result.configure(text="")
            self.result.grid_remove()
        self._redraw()

    def _cancel_timer(self, _event=None):
        if self._timer is not None:
            self.canvas.after_cancel(self._timer)
            self._timer = None

    def _redraw(self):
        self._cancel_timer()
        self._frame()

    def _frame(self):
        self._timer = None
        self._draw()
        if self._playback.active:
            self._timer = self.canvas.after(20, self._frame)

    def _draw(self, _event=None):
        if self._view is None:
            return
        viewport = self._view.viewport
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        wraplength = max(1, width - 24)
        if int(self.result["wraplength"]) != wraplength:
            self.result.configure(wraplength=wraplength)
        x, y = viewport.origin
        view = replace(viewport, width=width, height=height,
                       origin=(x + (width - 700) / 2, y + (height - 400) / 2))
        position = self._playback.position(self._view.position, self._clock())
        self._view.scene.update(ACTOR, at=(*(float(value) for value in position), 0))
        if self._view.carried_parcel:
            self._view.scene.update(PARCEL_BRICK, at=parcel_pose(position, carried=True))
        legend = self._view.legend.replace("     ", "   |   ")
        if self._playback.active:
            legend = legend.replace("position publiée", "portion validée en relecture", 1)
        if legend != self.legend["text"]:
            self.legend.configure(text=legend)
        self.renderer.update(self._view.scene, view)


def _layout(root, heading, presentation_clock):
    root.title(f"P / X2 — {heading}")
    root.geometry("1000x655")
    root.minsize(890, 560)
    root.configure(bg="white")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("X2.TButton", font=("DejaVu Sans", 10), padding=(8, 8))

    header = tk.Frame(root, bg="white", padx=24, pady=16)
    header.pack(fill="x")
    _label(header, text=heading, size=22, bold=True).pack(anchor="w")
    tk.Frame(root, bg="#d4ddeb", height=1).pack(fill="x")

    body = tk.Frame(root, bg="white", padx=24, pady=16)
    body.pack(fill="both", expand=True)
    commands = tk.Frame(body, bg="#f4f6fb", width=265, padx=14, pady=12)
    commands.pack(side="right", fill="y")
    commands.pack_propagate(False)
    content = tk.Frame(body, bg="white")
    content.pack(side="left", fill="both", expand=True, padx=(0, 16))
    return commands, ProjectionPane(content, presentation_clock=presentation_clock)


class RecipeWindow:
    def __init__(self, root, recipe, *, presentation_clock=monotonic_ns):
        self.recipe = recipe
        self._observed_revision = None
        commands, self.projection = _layout(root, "Recette native X2", presentation_clock)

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

    def read(self):
        record = self.recipe.read()
        revision = parse_integer(record.get("revision"), "spatial revision", 0)
        self.projection.display(record)
        needs_enable = self._observed_revision is None
        self._observed_revision = revision
        if needs_enable:
            self._show_next()

    def _show_next(self):
        command = self.recipe.next_command
        self.next_label.configure(text=command or "Recette terminée.")
        self.advance_button.state(["!disabled" if command else "disabled"])

    def advance(self):
        if self._observed_revision is None:
            return
        try:
            feedback = self.recipe.advance_one(expected_revision=self._observed_revision)
        except (ValueError, RuntimeError) as error:
            message = str(error)
            if isinstance(error, ContractError) and error.code == "revision_conflict":
                self._observed_revision = None
                message = "Révision spatiale périmée. Relisez la projection avant de renvoyer la commande."
            self.feedback.configure(text=message)
            self.advance_button.state(["disabled"])
            return
        self.feedback.configure(text=feedback or "")
        self.read()
        self._show_next()


ORDER_MESSAGES = {
    "arrived": "Présence validée au poste.",
    "allowed": "Activité admise. Portions réservées.",
    "movement_refused": "Passage refusé. L’ordre est arrêté à la pose publiée.",
    "access_closed": "Le poste est fermé.",
    "permission_denied": "L’hôte refuse le démarrage.",
    "confirmed": "Apport confirmé par le destinataire.",
    "completed": "Activité terminée. Dernier apport confirmé.",
    "intake_refused": "Confirmation refusée. Le transfert reste en attente.",
    "limit_reached": "La recette a atteint sa limite F01.",
}


class OrderWindow:
    """Submit orders and schedule host calls independently of canvas redraws."""

    def __init__(self, root, order, *, presentation_clock=monotonic_ns, step_delay_ms=None):
        self.root = root
        self.order = order
        self._timer = None
        self._observed_revision = None
        self._step_delay_ms = step_delay_ms
        commands, self.projection = _layout(root, "Poste d’apport", presentation_clock)
        _label(commands, text="Ordre local", size=14, bold=True,
               background="#f4f6fb").pack(fill="x", pady=(0, 12))
        self.start_button = ttk.Button(commands, text="Rejoindre le poste et travailler",
                                       style="X2.TButton", command=self.start)
        self.start_button.pack(fill="x", pady=(0, 8))
        self.stop_button = ttk.Button(commands, text="Arrêter l’ordre",
                                      style="X2.TButton", command=self.stop)
        self.stop_button.pack(fill="x", pady=(0, 8))
        ttk.Button(commands, text="Relire la projection",
                   style="X2.TButton", command=self.read).pack(fill="x", pady=(0, 16))
        self.feedback = _label(commands, background="#f4f6fb", wraplength=230)
        self.feedback.pack(fill="x", pady=(0, 16))
        self.cost = _label(commands, background="#f4f6fb", wraplength=230, bold=True)
        self.cost.pack(fill="x")
        root.bind("<Destroy>", self._destroy)
        self.read()

    def read(self):
        view = self.order.read()
        self.projection.display(view.projection)
        self._observed_revision = parse_integer(view.projection["revision"], "spatial revision", 0)
        self.start_button.state(["!disabled" if view.projection["mode"] == "idle" else "disabled"])
        self.stop_button.state(["!disabled" if self.order.active else "disabled"])
        self.cost.configure(text=f"Portions prélevées · {view.spent_portions}\n"
                                 f"Portions réservées · {view.reserved_portions}\n"
                                 f"Points confirmés · {view.credited_points}")
        return view.projection

    def _submit(self, command):
        if self._observed_revision is None:
            return False
        try:
            command(expected_revision=self._observed_revision)
        except ContractError as error:
            self.feedback.configure(text=str(error))
            if error.code == "revision_conflict":
                self._observed_revision = None
                self.start_button.state(["disabled"])
                self.stop_button.state(["disabled"])
                self.feedback.configure(text="Révision spatiale périmée. Relisez la projection.")
            return False
        return True

    def start(self):
        if self._submit(self.order.start):
            self.feedback.configure(text="Trajet en cours.")
            self._schedule(self.read())

    def stop(self):
        if self._submit(self.order.stop):
            self._cancel_timer()
            self.feedback.configure(text="Ordre arrêté.")
            self.read()

    def _schedule(self, record):
        if self.order.active:
            delay = self._step_delay_ms
            if delay is None:
                # This display pacing never translates seconds into F01 ticks.
                replay = record["mode"] == "travelling" and record["portion"] is not None
                delay = PLAYBACK_NS // 1_000_000 + 20 if replay else 650
            self._timer = self.root.after(max(1, delay), self._step)

    def _step(self):
        self._timer = None
        try:
            outcome = self.order.advance()
        except ContractError as error:
            self.feedback.configure(text=str(error))
            self.read()
            return
        if outcome is not None:
            self.feedback.configure(text=ORDER_MESSAGES.get(outcome, outcome))
        self._schedule(self.read())

    def _cancel_timer(self):
        if self._timer is not None:
            self.root.after_cancel(self._timer)
            self._timer = None

    def _destroy(self, event):
        if event.widget is self.root:
            self._cancel_timer()


def launch(scenario="complet"):
    root = tk.Tk()
    RecipeWindow(root, X2Recipe(scenario))
    root.mainloop()


def launch_order(*, obstacle=False):
    root = tk.Tk()
    OrderWindow(root, make_order(obstacle=obstacle))
    root.mainloop()
