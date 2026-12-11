"""The core loop: PLC and simulation advance together, one cycle at a time.

Per tick: sensors -> PLC inputs, PLC runs one cycle, PLC outputs -> actuators,
physics advances dt. With a lockstep PLC (PythonPLC, and later PLCSIM Advanced
or TwinCAT in external-control mode) every run is exactly repeatable.
"""


def tick(plc, cell, dt):
    sensors = cell.read_sensors()
    plc.write_inputs(sensors)
    plc.step(dt)
    outputs = plc.read_outputs()
    cell.apply(outputs)
    cell.step(dt)
    return {"t": round(cell.t, 6), **sensors, **outputs}


def run(plc, cell, duration, dt=0.01, stop_when_done=False):
    trace = []
    n = int(round(duration / dt))
    for _ in range(n):
        trace.append(tick(plc, cell, dt))
        if stop_when_done and cell.done():
            break
    return trace
