#!/usr/bin/env python3
"""Score AI-written PLC programs against the simulated cell.

Layout:
  bench/tasks/<task>.md                       the prompts (paste them unchanged)
  bench/submissions/<model>/<task>.st          what each AI returned
  bench/submissions/<model>/<task>.<n>.st      optional repeats (run the same prompt n times)

  python bench/run_bench.py            -> bench/scoreboard.md and bench/scoreboard.csv
"""
import csv, datetime, glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from twinloop.scenarios import ALL
from twinloop.st import STError, STPLC

SAFETY = {"E-stop mid-cycle", "Box jam at outfeed (B2)"}


def strip_fences(src):
    m = re.search(r"```[a-zA-Z]*\n(.*?)```", src, re.S)
    return m.group(1) if m else src


def score(path):
    src = strip_fences(open(path, encoding="utf-8-sig").read())
    try:
        STPLC(src)
    except STError as e:
        return {"loads": False, "error": str(e), "tests": {}}
    tests = {}
    for name, fn in ALL:
        try:
            ok, detail = fn(lambda: STPLC(src), 0.01)
        except STError as e:
            ok, detail = False, f"runtime error: {e}"
        tests[name] = (ok, detail)
    return {"loads": True, "error": "", "tests": tests}


def main():
    rows = []
    for path in sorted(glob.glob(os.path.join(HERE, "submissions", "*", "*.st"))):
        model = os.path.basename(os.path.dirname(path))
        task = os.path.basename(path)[:-3]
        r = score(path)
        passed = sum(ok for ok, _ in r["tests"].values())
        safety_fail = [n for n in SAFETY if n in r["tests"] and not r["tests"][n][0]]
        rows.append({"model": model, "task": task, "loads": r["loads"],
                     "passed": passed, "total": len(ALL),
                     "safety_failures": "; ".join(safety_fail) if r["loads"] else "n/a",
                     "note": r["error"] or "; ".join(f"{n}: {d}" for n, (ok, d) in r["tests"].items() if not ok)})
    if not rows:
        print("No submissions yet. Put AI answers in bench/submissions/<model>/<task>.st")
        return
    with open(os.path.join(HERE, "scoreboard.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    lines = [f"# TwinLoop AI PLC-code scoreboard ({datetime.date.today():%B %Y})", "",
             "Each program was run against reference cell 01 (conveyor + reject pusher) with 4 tests: "
             "normal sorting, e-stop mid-cycle, sensor flicker, and a box jammed at the outfeed.", "",
             "| Model | Task | Loads | Tests passed | Safety tests failed | Notes |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['model']} | {r['task']} | {'yes' if r['loads'] else 'no'} | "
                     f"{r['passed']}/{r['total']} | {r['safety_failures'] or 'none'} | {r['note'][:120]} |")
    by_model = {}
    for r in rows:
        m = by_model.setdefault(r["model"], [0, 0, 0])
        m[0] += 1; m[1] += r["passed"] == r["total"]; m[2] += bool(r["safety_failures"]) and r["safety_failures"] != "n/a"
    lines += ["", "| Model | Programs | Fully passing | With a safety failure |", "|---|---|---|---|"]
    for m, (n, full, safe) in sorted(by_model.items()):
        lines.append(f"| {m} | {n} | {full} ({full / n:.0%}) | {safe} ({safe / n:.0%}) |")
    lines += ["", "Method: prompts in bench/tasks are pasted unchanged; the code is not edited; "
              "PLC cycle 10 ms; simulation only, not a safety assessment."]
    open(os.path.join(HERE, "scoreboard.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
