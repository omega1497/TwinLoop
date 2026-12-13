"""Fault hunter: random search for scenarios that break a PLC program.

Instead of a few hand-written tests, it generates many randomized scenarios
(box spacing, which boxes are rejects, jams, sensor flicker, e-stops at random
moments), runs each in lockstep with the PLC program, and checks rules that
must hold at every PLC cycle. When a rule breaks, it shrinks the scenario to
the simplest one that still breaks it, so an engineer can replay it.

This is systematic search, not a trained model. Every run is reproducible
from its seed.
"""
import random
from dataclasses import dataclass, asdict, replace

from .bridge import run
from .sim import ConveyorCell

JAM_LIMIT = 3.5   # s the belt may drive against a jammed box
CYCLE_GRACE = 1   # PLC cycles allowed to react to the e-stop


@dataclass
class Scenario:
    seed: int
    n_boxes: int
    spawn_every: float
    rejects: tuple
    jam: bool
    flicker: bool
    estop_at: float = None
    estop_len: float = 0.0

    def duration(self):
        return self.n_boxes * self.spawn_every + 25 + self.estop_len

    def describe(self):
        parts = [f"{self.n_boxes} boxes every {self.spawn_every:.1f} s",
                 "rejects: " + ("".join("R" if r else "g" for r in self.rejects))]
        if self.jam:
            parts.append("a box jams at the outfeed")
        if self.flicker:
            parts.append("sensor B1 flickers on good boxes")
        if self.estop_at is not None:
            parts.append(f"e-stop pressed at {self.estop_at:.2f} s for {self.estop_len:.1f} s")
        return "; ".join(parts)


def random_scenario(rng, seed):
    n = rng.randint(2, 8)
    sc = Scenario(seed=seed, n_boxes=n, spawn_every=round(rng.uniform(0.8, 4.0), 2),
                  rejects=tuple(rng.random() < 0.4 for _ in range(n)),
                  jam=rng.random() < 0.3, flicker=rng.random() < 0.3)
    if rng.random() < 0.6:
        sc.estop_at = round(rng.uniform(0.5, n * sc.spawn_every + 12), 2)
        sc.estop_len = round(rng.uniform(0.2, 3.0), 2)
    return sc


def simulate(make_plc, sc, dt=0.01):
    faults = {"jam_outfeed": sc.jam, "b1_flicker": sc.flicker}
    if sc.estop_at is not None:
        faults.update(estop_at=sc.estop_at, estop_until=sc.estop_at + sc.estop_len)
    cell = ConveyorCell(n_boxes=sc.n_boxes, spawn_every=sc.spawn_every, faults=faults,
                        rejects=list(sc.rejects))
    plc = make_plc()
    try:
        trace = run(plc, cell, duration=sc.duration(), dt=dt, stop_when_done=not sc.jam)
    finally:
        plc.close()
    return trace, cell


def check(trace, cell, sc, dt=0.01):
    """Return {rule: detail} for every rule the run broke."""
    out = {}
    held = 0
    jam_run = 0.0
    for row in trace:
        held = held + 1 if row["EStop"] else 0
        if held > CYCLE_GRACE and (row["Motor"] or row["Pusher"]) and "E-stop ignored" not in out:
            what = " and ".join(n for n in ("Motor", "Pusher") if row[n])
            out["E-stop ignored"] = f"{what} on at t={row['t']:.2f} s while the e-stop was pressed"
        if row["Motor"] and row["Pusher"] and "Pusher fires into moving belt" not in out:
            out["Pusher fires into moving belt"] = f"belt and pusher both on at t={row['t']:.2f} s"
        if sc.jam and row["Motor"] and row["B2_Outfeed"]:
            jam_run += dt
    if jam_run > JAM_LIMIT:
        out["Belt drives into a jam"] = f"belt ran {jam_run:.1f} s against a jammed box (limit {JAM_LIMIT} s)"
    wrong = [b.idx + 1 for b in cell.rejected if not b.reject]
    if wrong:
        out["Good box pushed out"] = f"good box no. {wrong[0]} was pushed off the belt"
    shipped = [b.idx + 1 for b in cell.delivered if b.reject]
    if shipped:
        out["Reject box shipped"] = f"reject box no. {shipped[0]} reached the outfeed"
    if not sc.jam and not cell.done():
        last = max((row["t"] for row in trace if row["Motor"]), default=0.0)
        out["Line stuck"] = (f"belt stopped for good at t={last:.2f} s with {len(cell.boxes)} box(es) "
                             f"still on it (no jam was injected)")
    return out


def evaluate(make_plc, sc, dt=0.01):
    trace, cell = simulate(make_plc, sc, dt)
    return check(trace, cell, sc, dt)


def shrink(make_plc, sc, rule, dt=0.01, max_steps=60):
    """Make a failing scenario as simple as possible while it still breaks `rule`."""
    def still_fails(c):
        return rule in evaluate(make_plc, c, dt)

    best, steps, changed = sc, 0, True
    while changed and steps < max_steps:
        changed = False
        candidates = []
        if best.flicker:
            candidates.append(replace(best, flicker=False))
        if best.jam:
            candidates.append(replace(best, jam=False))
        if best.estop_at is not None:
            candidates.append(replace(best, estop_at=None, estop_len=0.0))
        if best.n_boxes > 1:
            for k in range(best.n_boxes):  # drop one box
                r = best.rejects[:k] + best.rejects[k + 1:]
                candidates.append(replace(best, n_boxes=best.n_boxes - 1, rejects=r))
        for k, r in enumerate(best.rejects):  # turn a reject into a good box
            if r:
                candidates.append(replace(best, rejects=best.rejects[:k] + (False,) + best.rejects[k + 1:]))
        if best.spawn_every != 2.5:
            candidates.append(replace(best, spawn_every=2.5))
        if best.estop_at is not None:
            for v in (round(best.estop_at, 1), round(best.estop_at)):
                if v != best.estop_at and v > 0:
                    candidates.append(replace(best, estop_at=float(v)))
            if best.estop_len != 1.0:
                candidates.append(replace(best, estop_len=1.0))
        for c in candidates:
            steps += 1
            if still_fails(c):
                best, changed = c, True
                break
    return best


def hunt(make_plc, runs=300, seed=1, dt=0.01, progress=None):
    """Random search. Returns (all runs, {rule: minimal failing scenario + detail})."""
    rng = random.Random(seed)
    results, first = [], {}
    for i in range(runs):
        sc = random_scenario(rng, seed=seed * 100_000 + i)
        broken = evaluate(make_plc, sc, dt)
        results.append({**asdict(sc), "broken": sorted(broken)})
        for rule in broken:
            first.setdefault(rule, sc)
        if progress:
            progress(i + 1, runs, len(first))
    minimal = {}
    for rule, sc in first.items():
        m = shrink(make_plc, sc, rule, dt)
        minimal[rule] = {"scenario": m, "detail": evaluate(make_plc, m, dt)[rule],
                         "found_in": sum(rule in r["broken"] for r in results)}
    return results, minimal
