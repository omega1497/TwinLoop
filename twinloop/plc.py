"""PLC adapters. Every adapter has the same four methods:

    write_inputs(dict)   sensor values -> PLC inputs
    step(dt)             let the PLC run one cycle (or wait dt for a real-time PLC)
    read_outputs()       PLC outputs -> dict
    close()

INPUTS / OUTPUTS below are the signal names shared with the simulation.
"""
import time

INPUTS = ["B1_BoxAtPusher", "B2_Outfeed", "IsReject", "EStop"]
OUTPUTS = ["Motor", "Pusher"]


class TON:
    """IEC 61131-3 on-delay timer."""
    def __init__(self, pt):
        self.pt, self.et, self.q = pt, 0.0, False

    def __call__(self, inp, dt):
        self.et = min(self.et + dt, self.pt) if inp else 0.0
        self.q = inp and self.et >= self.pt
        return self.q


class PythonPLC:
    """SortCell.st re-implemented in Python, so the whole loop runs with no PLC
    installed. buggy=True mirrors SortCell_v1_buggy.st. Fully deterministic:
    it advances exactly one cycle per step(), which is true lockstep."""
    lockstep = True

    def __init__(self, buggy=False):
        self.buggy = buggy
        self.i = {k: False for k in INPUTS}
        self.o = {k: False for k in OUTPUTS}
        self.jam = TON(3.0)

    def write_inputs(self, values):
        self.i.update({k: bool(v) for k, v in values.items() if k in self.i})

    def step(self, dt):
        i = self.i
        jam_q = False if self.buggy else self.jam(i["B2_Outfeed"], dt)
        if i["EStop"] or jam_q:
            self.o = {"Motor": False, "Pusher": False}
        elif i["B1_BoxAtPusher"] and i["IsReject"]:
            self.o = {"Motor": False, "Pusher": True}
        else:
            self.o = {"Motor": True, "Pusher": False}

    def read_outputs(self):
        return dict(self.o)

    def close(self):
        pass


class OpcUaPLC:
    """A real soft-PLC (e.g. CODESYS Control Win) over OPC UA.

    NOT lockstep: the PLC runs on its own clock, so step() just waits one
    cycle. Fine for a demo; TwinLoop's product replaces this with emulator APIs
    (PLCSIM Advanced virtual time, TwinCAT external control) for determinism.

    node_ids maps each signal name to an OPC UA node id, e.g. for CODESYS:
      "Motor": "ns=4;s=|var|CODESYS Control Win V3 x64.Application.SortCell.Motor"
    Use UaExpert to copy the exact ids from your PLC.
    """
    lockstep = False

    def __init__(self, url, node_ids):
        from asyncua.sync import Client  # pip install asyncua
        from asyncua import ua
        self._ua = ua
        self.client = Client(url)
        self.client.connect()
        self.nodes = {k: self.client.get_node(v) for k, v in node_ids.items()}
        missing = [k for k in INPUTS + OUTPUTS if k not in self.nodes]
        if missing:
            raise ValueError(f"mapping is missing: {missing}")

    def write_inputs(self, values):
        ua = self._ua
        for k, v in values.items():
            if k in INPUTS:
                self.nodes[k].write_value(ua.DataValue(ua.Variant(bool(v), ua.VariantType.Boolean)))

    def step(self, dt):
        time.sleep(dt)

    def read_outputs(self):
        return {k: bool(self.nodes[k].read_value()) for k in OUTPUTS}

    def close(self):
        self.client.disconnect()


class AdsPLC:
    """Beckhoff TwinCAT over ADS (pip install pyads). Not lockstep either:
    real lockstep needs the TwinCAT Usermode Runtime with external control.
    symbols maps signal names to PLC symbols, e.g. "Motor": "SortCell.Motor"."""
    lockstep = False

    def __init__(self, ams_net_id, symbols, port=851):
        import pyads
        self.plc = pyads.Connection(ams_net_id, port)
        self.plc.open()
        self.symbols = symbols
        self._bool = pyads.PLCTYPE_BOOL

    def write_inputs(self, values):
        for k, v in values.items():
            if k in INPUTS:
                self.plc.write_by_name(self.symbols[k], bool(v), self._bool)

    def step(self, dt):
        time.sleep(dt)

    def read_outputs(self):
        return {k: bool(self.plc.read_by_name(self.symbols[k], self._bool)) for k in OUTPUTS}

    def close(self):
        self.plc.close()
