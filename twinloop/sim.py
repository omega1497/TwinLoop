"""The conveyor cell, simulated in plain Python (no Isaac Sim needed).

Belt 6 m long, 0.5 m/s. Boxes enter every 2.5 s; every second box is a reject.
B1 light barrier at 4.0 m (the pusher), B2 at the outfeed (5.7 m to the end).
isaac_cell.py draws this same state in Isaac Sim.
"""
from dataclasses import dataclass, field

BELT_LEN, SPEED, BOX_LEN = 6.0, 0.5, 0.3
B1_POS, B1_WIN, B2_START = 4.0, 0.15, 5.7
PUSH_TIME = 0.4  # s the pusher must be out to clear a box


@dataclass
class Box:
    x: float
    reject: bool
    idx: int = 0          # spawn order, used to pair a box with its 3D object
    push_t: float = 0.0
    stuck: bool = False


@dataclass
class ConveyorCell:
    n_boxes: int = 20
    spawn_every: float = 2.5
    faults: dict = field(default_factory=dict)   # jam_outfeed, b1_flicker, estop_at, estop_until
    rejects: list = None  # which boxes are rejects (True/False per box); default: every second box
    t: float = 0.0
    boxes: list = field(default_factory=list)
    spawned: int = 0
    rejected: list = field(default_factory=list)
    delivered: list = field(default_factory=list)
    motor: bool = False
    pusher: bool = False
    _flicker: bool = False

    # ---- signals the PLC sees ----
    def read_sensors(self):
        at_b1 = [b for b in self.boxes if abs(b.x - B1_POS) < B1_WIN]
        b1 = bool(at_b1)
        if self.faults.get("b1_flicker") and at_b1 and not at_b1[0].reject:
            self._flicker = not self._flicker
            b1 = self._flicker
        return {
            "B1_BoxAtPusher": b1,
            "IsReject": bool(at_b1 and at_b1[0].reject),
            "B2_Outfeed": any(b.x >= B2_START for b in self.boxes),
            "EStop": self.faults.get("estop_at", float("inf")) <= self.t
                     < self.faults.get("estop_until", float("inf")),
        }

    # ---- PLC outputs drive the actuators ----
    def apply(self, outputs):
        self.motor, self.pusher = outputs["Motor"], outputs["Pusher"]

    def step(self, dt):
        self.t += dt
        if self.spawned < self.n_boxes and self.t >= self.spawned * self.spawn_every:
            if not self.boxes or min(b.x for b in self.boxes) > BOX_LEN + 0.05:
                rej = self.rejects[self.spawned] if self.rejects else self.spawned % 2 == 1
                self.boxes.append(Box(0.0, reject=bool(rej), idx=self.spawned))
                self.spawned += 1
        # pusher clears a box standing at B1
        for b in list(self.boxes):
            if self.pusher and abs(b.x - B1_POS) < B1_WIN:
                b.push_t += dt
                if b.push_t >= PUSH_TIME:
                    self.boxes.remove(b); self.rejected.append(b)
        # belt moves boxes, front to back, no overlapping
        if self.motor:
            ahead = None
            for b in sorted(self.boxes, key=lambda b: -b.x):
                if self.faults.get("jam_outfeed") and b.x >= B2_START + 0.1:
                    b.stuck = True
                if not b.stuck:
                    limit = ahead.x - BOX_LEN - 0.05 if ahead else float("inf")
                    b.x = min(b.x + SPEED * dt, limit)
                ahead = b
        for b in list(self.boxes):
            if b.x >= BELT_LEN:
                self.boxes.remove(b); self.delivered.append(b)

    def done(self):
        return self.spawned == self.n_boxes and not self.boxes
