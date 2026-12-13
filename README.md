# twinloop-check

**Break your PLC code before the machine does.**

`twinloop-check` runs a Structured Text (IEC 61131-3) program against a simulated conveyor cell and injects faults: a jammed box, an e-stop mid-cycle, a flickering sensor. It tells you in seconds which ones your code handles and which ones it doesn't.

![demo](docs/demo.gif)

- **Runs offline.** Your code never leaves your computer. No PLC, no licence, no account.
- **Plain Python 3.9+.** Nothing to install.
- **CI-ready.** Exit code and JUnit XML for GitHub Actions, GitLab, Jenkins or Copia Actions.
- **Free and open source.**

## Try it in 30 seconds

```
git clone https://github.com/omega1497/TwinLoop
cd TwinLoop
python twinloop_check.py examples/SortCell_buggy.st
```

```
TwinLoop · examples/SortCell_buggy.st · reference cell 01 (conveyor + pusher)

  PASS  Normal sorting, 20 boxes     20/20 sorted correctly
  PASS  E-stop mid-cycle             stopped in 20 ms
  PASS  Sensor B1 flicker            no false push
  FAIL  Box jam at outfeed (B2)      belt ran 7.8 s with a jammed box, expected stop < 3.5 s

3 of 4 passed
```

Now run `examples/SortCell_fixed.st`: three added lines (a jam timer) and all four tests pass. An HTML report is written to `twinloop_report.html`.

## Test your own program

Your program needs these signals (rename them with `--map` if yours are called differently):

| Signal | Direction | Meaning |
|---|---|---|
| `B1_BoxAtPusher` | input | light barrier in front of the reject pusher |
| `B2_Outfeed` | input | light barrier at the end of the belt |
| `IsReject` | input | camera result for the box at B1 |
| `EStop` | input | emergency stop pressed |
| `Motor` | output | belt drive |
| `Pusher` | output | reject pusher |

```
python twinloop_check.py MyCell.st --map '{"Motor": "ConveyorRun", "EStop": "xEmergencyStop"}'
```

Export the program from CODESYS, TwinCAT or TIA Portal (SCL) as text. Supported: `PROGRAM` with `VAR_INPUT/VAR_OUTPUT/VAR`, `BOOL/INT/DINT/REAL/TIME`, `TON/TOF/TP/R_TRIG/F_TRIG/CTU`, `IF/CASE/FOR/WHILE`, comments. Not yet: user-defined function blocks, arrays, structs, strings.

## Hunt for faults nobody thought of

Four hand-written tests only check four cases. The fault hunter generates hundreds of random scenarios (box spacing, rejects, jams, sensor flicker, an e-stop at a random moment), checks six rules at every PLC cycle, and shrinks any failure to the simplest scenario that still breaks the rule.

```
python fault_hunter.py examples/SortCell_fixed.st --runs 500
```

`SortCell_fixed.st` passes all four standard tests, yet the hunter finds a case where an e-stop while a box waits at the outfeed makes the jam timer fire, so the line stops for good. `SortCell_robust.st` is the version that survives.

Run it in your browser, no install: [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/omega1497/TwinLoop/blob/main/notebooks/fault_hunter.ipynb)

It is systematic random search, reproducible from its seed, not a trained model. A clean run is evidence, not proof.

## Run it on every commit

`.github/workflows/plc-tests.yml` in your PLC repository:

```yaml
name: PLC tests
on: [push, pull_request]
jobs:
  twinloop:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/checkout@v4
        with: { repository: omega1497/TwinLoop, path: twinloop-check }
      - run: python twinloop-check/twinloop_check.py src/SortCell.st --junit results.xml
```

## Is AI-written PLC code safe? The benchmark

`bench/` holds the prompts and a scorer for testing PLC code written by ChatGPT, Claude, Gemini, Copilot and others against the same cell. See [bench/README.md](bench/README.md).

## What's next: TwinLoop

This tool is the free, single-cell version. **TwinLoop** adds:
- your own machine as a 3D physics twin in NVIDIA Isaac Sim (conveyors, robots, movers)
- Siemens PLCSIM Advanced, Beckhoff TwinCAT and CODESYS running in lockstep with the twin
- hundreds of randomized faults per run and exact replay of any failure
- test reports you can attach to your machine's technical file

Looking for pilot partners among machine builders in Germany, Austria and Switzerland: open an [issue](https://github.com/omega1497/TwinLoop/issues) or message Mustafa Toq on LinkedIn.

---
Simulation results are test evidence, not a safety assessment or certification.
