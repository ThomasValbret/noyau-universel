"""Run the native Front P scene: python -m applications.front_p."""

from dataclasses import replace
from fractions import Fraction
from time import monotonic_ns
import tkinter as tk
from tkinter import ttk

from noyau.contracts import ContractError
from noyau.graphics_view import CanvasRenderer, Viewport

from .movement import ACTOR, DETOUR, DIRECT, MAP_SIZE, Movement
from .view import make_scene, project_actor


PAPER = "#f4f6fb"
INK = "#16243b"
MUTED = "#50627e"
BLUE = "#2851bd"
GRID = "#d4ddeb"
ERROR = "#99442b"


class Window:
    def __init__(self, root):
        self.root = root
        self.movement = Movement()
        self.scene = make_scene()
        self.selected = None
        self.request = DETOUR
        self.origin = self.movement.state.position.coordinates
        self.base_ns = 0
        self.boundary_job = None
        self.paint_job = None
        self.offset = (0, 0)
        self.drag_origin = (0, 0)
        self.error = None
        self.viewport = Viewport(background=PAPER)

        root.title("Front P — Atelier spatial")
        root.geometry("1120x735")
        root.minsize(890, 630)
        root.configure(background="white")
        styles = ttk.Style(root)
        styles.theme_use("clam")
        styles.configure("TButton", font=("DejaVu Sans", 10), padding=(10, 8))
        styles.configure("Primary.TButton", foreground="white", background=BLUE)
        styles.map("Primary.TButton", foreground=[("disabled", MUTED)],
                   background=[("disabled", "#e7edf9"), ("active", "#21449f")])

        top = tk.Frame(root, background="white", padx=24, pady=14)
        top.pack(fill="x")
        self.label(top, "Atelier spatial", size=22, bold=True).pack(anchor="w")
        self.label(top, "Parcours prescrit · projection logicielle C10a", color=MUTED).pack(anchor="w")
        tk.Frame(root, background=GRID, height=1).pack(fill="x")
        body = tk.Frame(root, background="white")
        body.pack(fill="both", expand=True)
        panel = tk.Frame(body, background="white", width=282, padx=20, pady=18)
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        map_panel = tk.Frame(body, background=PAPER)
        map_panel.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(map_panel, background=PAPER, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.renderer = CanvasRenderer(self.canvas)

        self.label(panel, "Acteur", size=13, bold=True).pack(anchor="w")
        self.selection = self.label(panel, "", color=MUTED)
        self.selection.pack(anchor="w", pady=(3, 14))
        self.label(panel, "Trajet proposé", size=13, bold=True).pack(anchor="w")
        self.direct_button = ttk.Button(panel, text="Direct vers (15, 2)", command=lambda: self.choose(DIRECT))
        self.direct_button.pack(fill="x", pady=(6, 3))
        self.detour_button = ttk.Button(panel, text="Contour par y = 8 m", command=lambda: self.choose(DETOUR))
        self.detour_button.pack(fill="x")
        self.destination = self.label(panel, "", color=MUTED)
        self.destination.pack(anchor="w", pady=(5, 12))
        self.launch_button = ttk.Button(panel, text="Lancer le trajet", style="Primary.TButton",
                                        command=self.launch)
        self.launch_button.pack(fill="x")
        self.pause_button = ttk.Button(panel, text="Pause", command=self.toggle_pause)
        self.pause_button.pack(fill="x", pady=(5, 17))
        tk.Frame(panel, background=GRID, height=1).pack(fill="x")
        self.status = self.label(panel, "", size=12, bold=True, wrap=234)
        self.status.pack(anchor="w", pady=(10, 4))
        self.position = self.label(panel, "", color=MUTED)
        self.position.pack(anchor="w")
        ttk.Button(panel, text="Recentrer la vue", command=self.recenter).pack(fill="x", pady=(14, 8))
        self.label(panel, "Clic acteur : sélectionner\nClic au sol : destination\nGlisser à droite : déplacer la vue",
                   color=MUTED, size=9).pack(anchor="w")

        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Button-3>", self.begin_pan)
        self.canvas.bind("<B3-Motion>", self.pan)

    @staticmethod
    def label(parent, text, *, size=10, color=INK, bold=False, wrap=0):
        weight = "bold" if bold else "normal"
        return tk.Label(parent, text=text, background="white", foreground=color,
                        font=("DejaVu Sans", size, weight), justify="left", wraplength=wrap)

    @property
    def can_prepare(self):
        return self.selected == ACTOR and (
            self.movement.state.execution.mode in {"idle", "arrived"} or self.movement.refusal is not None
        )

    def logical_now(self):
        return (monotonic_ns() - self.base_ns) // 1_000_000

    def choose(self, request):
        if self.can_prepare:
            self.request = request
            self.origin = self.movement.state.position.coordinates
            self.error = None
            self.refresh_map()

    def click(self, event):
        hit = self.renderer.cache.pick(event.x, event.y)
        if hit == ACTOR:
            self.selected = ACTOR
            self.draw()
        elif hit is None and self.can_prepare:
            x, y, _ = self.viewport.ground_point(event.x, event.y)
            if 0 <= x < MAP_SIZE[0] and 0 <= y < MAP_SIZE[1]:
                self.choose(((Fraction(round(2 * x), 2), Fraction(round(2 * y), 2)),))

    def launch(self):
        if self.can_prepare:
            self.origin = self.movement.state.position.coordinates
            self.transition(lambda: self.movement.launch(self.request), restart=True)

    def toggle_pause(self):
        if self.movement.state.execution.mode == "paused":
            self.transition(self.movement.resume, restart=True)
        elif self.movement.deadline is not None:
            self.transition(lambda: self.movement.pause(self.logical_now()))

    def transition(self, command, *, restart=False):
        self.error = None
        try:
            result = command()
            if result is not None:
                if not result.accepted:
                    self.error = result.reason
                elif restart:
                    self.base_ns = monotonic_ns() - self.movement.state.execution.now.ticks * 1_000_000
        except ContractError as error:
            self.error = error.code
        self.schedule_boundary()
        self.draw()

    def schedule_boundary(self):
        if self.boundary_job is not None:
            self.root.after_cancel(self.boundary_job)
            self.boundary_job = None
        deadline = self.movement.deadline
        if deadline is not None:
            self.boundary_job = self.root.after(max(1, deadline - self.logical_now()), self.advance)
            if self.paint_job is None:
                self.paint_job = self.root.after(25, self.paint)

    def advance(self):
        self.boundary_job = None
        self.movement.commit_due(self.logical_now())
        self.schedule_boundary()
        self.draw()

    def paint(self):
        self.paint_job = None
        self.draw()
        if self.movement.deadline is not None:
            self.paint_job = self.root.after(25, self.paint)

    def resize(self, event):
        self.viewport = replace(self.viewport, width=event.width, height=event.height)
        self.refresh_map()

    def begin_pan(self, event):
        self.drag_origin = (event.x - self.offset[0], event.y - self.offset[1])

    def pan(self, event):
        self.offset = (event.x - self.drag_origin[0], event.y - self.drag_origin[1])
        self.refresh_map()

    def recenter(self):
        self.offset = (0, 0)
        self.refresh_map()

    def refresh_map(self):
        width, height = self.viewport.width, self.viewport.height
        scale = max(1, min((width - 80) / sum(MAP_SIZE), (height - 110) / 14))
        self.viewport = replace(self.viewport, scale=scale,
                                origin=(width / 2 - 4 * scale + self.offset[0],
                                        height / 2 - 7 * scale + self.offset[1]))
        self.canvas.delete("map")
        project = self.viewport.project
        xmax, ymax = MAP_SIZE
        for x in range(xmax + 1):
            self.canvas.create_line(*project((x, 0, 0)), *project((x, ymax, 0)), fill=GRID, tags="map")
        for y in range(ymax + 1):
            self.canvas.create_line(*project((0, y, 0)), *project((xmax, y, 0)), fill=GRID, tags="map")
        points = [project((float(x), float(y), 0)) for x, y in (self.origin, *self.request)]
        self.canvas.create_line(*(v for xy in points for v in xy),
                                fill=BLUE, width=2, dash=(5, 4), tags="map")
        for x, y in points[1:]:
            self.canvas.create_oval(x-4, y-4, x+4, y+4, fill="white", outline=BLUE, width=2, tags="map")
        self.canvas.create_text(18, 19, text="Plan XY · 1 m par trait", fill=MUTED, anchor="nw", tags="map")
        self.canvas.create_text(18, height - 19, text="■  Acteur     ···  Trajet proposé",
                                fill=BLUE, anchor="sw", tags="map")
        self.canvas.create_text(230, height - 19, text="■  Obstacle", fill=ERROR, anchor="sw", tags="map")
        self.canvas.tag_lower("map")
        self.draw()

    def draw(self):
        position = self.movement.displayed_position(self.logical_now())
        project_actor(self.scene, position)
        self.renderer.update(self.scene, self.viewport, selected=self.selected)
        state = self.movement.state.execution
        error = self.error or self.movement.refusal
        summary = {"idle": "Prêt", "running": "En déplacement",
                   "paused": "En pause", "arrived": "Arrivé"}[state.mode]
        if error == "blocked_contact":
            summary = "Trajet refusé · obstacle"
        elif error:
            summary = f"Trajet refusé · {error}"
        self.status.configure(text=summary, foreground=ERROR if error else INK)
        self.selection.configure(text="Acteur sélectionné" if self.selected else "Cliquez sur le bloc bleu")
        self.destination.configure(text=f"{len(self.request)} étape(s) · arrivée à "
                                   f"({float(self.request[-1][0]):g}, {float(self.request[-1][1]):g}) m")
        x, y = map(float, position.coordinates)
        self.position.configure(text=f"Pose affichée  {x:.2f} · {y:.2f} m\nTic publié  {state.now.ticks}")
        for button in (self.direct_button, self.detour_button, self.launch_button):
            button.state(["!disabled" if self.can_prepare else "disabled"])
        self.pause_button.configure(text="Reprendre" if state.mode == "paused" else "Pause")
        self.pause_button.state(["!disabled" if state.mode == "paused" or self.movement.deadline is not None
                                 else "disabled"])


def main():
    root = tk.Tk()
    Window(root)
    root.mainloop()


if __name__ == "__main__":
    main()
