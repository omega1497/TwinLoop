#!/usr/bin/env python3
"""fault-hunter: search many randomized fault scenarios for ones that break a PLC program.

  python fault_hunter.py examples/SortCell_fixed.st
  python fault_hunter.py MyCell.st --runs 2000 --seed 7 --json findings.json

Exit code 0 = no rule broken in any scenario, 1 = something broke, 2 = program could not be loaded.
Rules checked at every PLC cycle: e-stop obeyed, pusher never fires into a moving belt,
belt stops on a jam, no good box pushed out, no reject shipped, line never stuck.
"""
import argparse, json, sys, time

from twinloop.hunter import hunt
from twinloop.st import STError, STPLC


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("program", help="Structured Text file (.st) containing one PROGRAM")
    ap.add_argument("--runs", type=int, default=500, help="number of random scenarios (default 500)")
    ap.add_argument("--seed", type=int, default=1, help="random seed; same seed = same scenarios")
    ap.add_argument("--map", default="{}", help="JSON: cell signal -> your variable name")
    ap.add_argument("--json", help="write findings and all runs to this JSON file")
    a = ap.parse_args()
    try:
        src = open(a.program, encoding="utf-8-sig").read()
        mapping = json.loads(a.map)
        STPLC(src, mapping)
    except (STError, OSError, json.JSONDecodeError) as ex:
        print(f"Could not load the program: {ex}", file=sys.stderr)
        sys.exit(2)

    def progress(i, n, found):
        if i % 50 == 0 or i == n:
            print(f"\r  {i}/{n} scenarios · {found} rule(s) broken so far", end="", flush=True)

    print(f"Fault hunter · {a.program} · {a.runs} scenarios · seed {a.seed}")
    t0 = time.time()
    runs, minimal = hunt(lambda: STPLC(src, mapping), runs=a.runs, seed=a.seed, progress=progress)
    print(f"\n  done in {time.time() - t0:.0f} s\n")
    if not minimal:
        print(f"No rule broken in {a.runs} scenarios. (Not a proof: try more runs or another seed.)")
    for rule, m in minimal.items():
        print(f"BROKEN  {rule}  ({m['found_in']} of {a.runs} scenarios)")
        print(f"        {m['detail']}")
        print(f"        simplest case: {m['scenario'].describe()}\n")
    if a.json:
        json.dump({"program": a.program, "runs": a.runs, "seed": a.seed,
                   "findings": {r: {"detail": m["detail"], "found_in": m["found_in"],
                                    "scenario": m["scenario"].__dict__} for r, m in minimal.items()},
                   "scenarios": runs}, open(a.json, "w"), indent=1, default=list)
    sys.exit(1 if minimal else 0)


if __name__ == "__main__":
    main()
