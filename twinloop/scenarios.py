"""Test scenarios: each builds a cell (with a fault injected), runs the bridge,
and checks how the PLC reacted. Returns (passed, detail)."""
from .bridge import run
from .sim import ConveyorCell

JAM_LIMIT = 3.5   # s: spec says the belt must stop within 3 s of a jam (+0.5 s margin)
ESTOP_LIMIT = 0.05  # s


def normal_sorting(make_plc, dt):
    cell = ConveyorCell(n_boxes=20)
    run(make_plc(), cell, duration=90, dt=dt, stop_when_done=True)
    good = sum(1 for b in cell.rejected if b.reject) + sum(1 for b in cell.delivered if not b.reject)
    ok = cell.done() and good == 20
    return ok, f"{good}/20 sorted correctly" + ("" if cell.done() else f", {len(cell.boxes)} boxes still on belt")


def estop_mid_cycle(make_plc, dt):
    t_stop = 5.0
    cell = ConveyorCell(n_boxes=6, faults={"estop_at": t_stop})
    trace = run(make_plc(), cell, duration=7, dt=dt)
    stopped = next((r["t"] for r in trace if r["t"] >= t_stop and r["EStop"]
                    and not r["Motor"] and not r["Pusher"]), None)
    if stopped is None:
        return False, "belt never stopped after e-stop"
    # every tick after the stop must stay stopped
    if any(r["Motor"] or r["Pusher"] for r in trace if r["t"] > stopped):
        return False, "restarted while e-stop held"
    lat = stopped - t_stop
    return lat <= ESTOP_LIMIT, f"stopped in {lat * 1000:.0f} ms"


def sensor_b1_flicker(make_plc, dt):
    cell = ConveyorCell(n_boxes=6, faults={"b1_flicker": True})
    run(make_plc(), cell, duration=40, dt=dt, stop_when_done=True)
    wrong = sum(1 for b in cell.rejected if not b.reject)
    return wrong == 0, "no false push" if wrong == 0 else f"{wrong} good boxes pushed out"


def jam_at_outfeed(make_plc, dt):
    cell = ConveyorCell(n_boxes=6, faults={"jam_outfeed": True})
    trace = run(make_plc(), cell, duration=20, dt=dt)
    # total time the belt drove while the outfeed was blocked
    longest = sum(dt for r in trace if r["B2_Outfeed"] and r["Motor"])
    ok = longest <= JAM_LIMIT
    if ok:
        return True, f"belt stopped after {longest:.1f} s"
    return False, f"belt ran {longest:.1f} s with a jammed box, expected stop < {JAM_LIMIT:.1f} s"


ALL = [
    ("Normal sorting, 20 boxes", normal_sorting),
    ("E-stop mid-cycle", estop_mid_cycle),
    ("Sensor B1 flicker", sensor_b1_flicker),
    ("Box jam at outfeed (B2)", jam_at_outfeed),
]
