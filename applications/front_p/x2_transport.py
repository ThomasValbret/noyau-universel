"""Transport controls in the existing X2/P window."""

from time import monotonic_ns
import tkinter as tk
from tkinter import ttk

from examples.x2_local_transport import Placed, SHELF, make_transport
from noyau.contracts import ContractError

from .x2_animation import PLAYBACK_NS
from .x2_native import _label, _layout


MESSAGES = {
    "arrived": "Présence atteinte.",
    "picked_up": "Colis ramassé.",
    "deposited": "Livraison terminée.",
}


class TransportWindow:
    def __init__(self, root, transport, *, step_delay_ms=None):
        self.root = root
        self.transport = transport
        self._timer = None
        self._step_delay_ms = step_delay_ms
        commands, self.projection = _layout(root, "Transport local", monotonic_ns)
        style = {"background": "#f4f6fb", "wraplength": 230}
        _label(commands, text="Objet", **style).pack(fill="x")
        self.item = ttk.Combobox(commands, values=(transport.read().item,), state="readonly")
        self.item.current(0)
        self.item.pack(fill="x", pady=(3, 10))
        _label(commands, text="Destination", **style).pack(fill="x")
        self.destination = ttk.Combobox(commands, values=transport.sites, state="readonly")
        self.destination.set(SHELF)
        self.destination.pack(fill="x", pady=(3, 14))
        self.destination.bind("<<ComboboxSelected>>", self.read)

        self.start_button = ttk.Button(commands, text="Transporter le colis",
                                       style="X2.TButton", command=self.start)
        self.start_button.pack(fill="x", pady=(0, 8))
        self.stop_button = ttk.Button(commands, text="Arrêter l’ordre",
                                      style="X2.TButton", command=self.stop)
        self.stop_button.pack(fill="x", pady=(0, 14))
        self.feedback = _label(commands, **style)
        self.feedback.pack(fill="x", pady=(0, 12))
        self.material = _label(commands, bold=True, **style)
        self.material.pack(fill="x", pady=(0, 8))
        self.result = _label(commands, **style)
        self.result.pack(fill="x")
        self.root.bind("<Destroy>", self._destroy)
        self.read()

    def read(self, _event=None):
        view = self.transport.read()
        destination = view.destination or self.destination.get()
        self.projection.display(view.spatial.to_wire(), access=self.transport.site(destination),
                                transport=view)
        self._observed_revision = view.revision
        self.start_button.state(["disabled" if view.reserved else "!disabled"])
        self.stop_button.state(["!disabled" if view.reserved else "disabled"])
        for selector in (self.item, self.destination):
            selector.configure(state="disabled" if view.reserved else "readonly")
        location = view.location
        where = f"posé · {location.site}" if isinstance(location, Placed) else "porté"
        reservation = "Réservation active" if view.reserved else "Aucune réservation"
        self.material.configure(text=f"Colis {where}\nDepuis le tic {view.material_at.ticks}\n{reservation}")
        deposit = view.last_deposit
        self.result.configure(text=f"Dernier dépôt · {deposit.site}\nTic {deposit.at.ticks}"
                              if deposit is not None else "")
        return view

    def start(self):
        try:
            self.transport.start(self.item.get(), self.destination.get(),
                                 expected_revision=self._observed_revision)
        except ContractError as error:
            self.feedback.configure(text=str(error))
            self.read()
            return
        self.feedback.configure(text="Ordre accepté. Colis réservé.")
        self._schedule(self.read())

    def stop(self):
        try:
            self.transport.stop(expected_revision=self._observed_revision)
        except ContractError as error:
            self.feedback.configure(text=str(error))
            self.read()
            return
        self._cancel_timer()
        self.feedback.configure(text="Ordre arrêté à la pose publiée.")
        self.read()

    def _schedule(self, view):
        if view.reserved:
            delay = self._step_delay_ms
            if delay is None:
                replay = view.spatial.mode == "travelling" and view.spatial.portion is not None
                delay = PLAYBACK_NS // 1_000_000 + 20 if replay else 700
            self._timer = self.root.after(max(1, delay), self._step)

    def _step(self):
        self._timer = None
        try:
            outcome = self.transport.advance()
        except ContractError as error:
            self.feedback.configure(text=str(error))
            self.read()
            return
        view = self.read()
        if outcome == "movement_refused":
            self.feedback.configure(text=f"Passage refusé ({view.refusal}).")
        elif outcome in MESSAGES:
            self.feedback.configure(text=MESSAGES[outcome])
        elif outcome == "departed":
            self.feedback.configure(text="Trajet en cours.")
        self._schedule(view)

    def _cancel_timer(self):
        if self._timer is not None:
            self.root.after_cancel(self._timer)
            self._timer = None

    def _destroy(self, event):
        if event.widget is self.root:
            self._cancel_timer()


def launch_transport(*, obstacle=False):
    root = tk.Tk()
    TransportWindow(root, make_transport(obstacle=obstacle))
    root.mainloop()
