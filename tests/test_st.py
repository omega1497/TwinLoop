"""Checks for the Structured Text interpreter. Run: python -m unittest discover tests"""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from twinloop.st import STError, STProgram

STEP = 0.01


def run(src, cycles=1, **inputs):
    p = STProgram(src)
    for k, v in inputs.items():
        p.set(k, v)
    for _ in range(cycles):
        p.step(STEP)
    return p


class TestST(unittest.TestCase):
    def test_if_elsif_else_and_comments(self):
        src = """PROGRAM P (* block comment *)
        VAR_INPUT a, b : BOOL; END_VAR
        VAR_OUTPUT y : INT; END_VAR
        IF a AND NOT b THEN y := 1; // line comment
        ELSIF b THEN y := 2;
        ELSE y := 3; END_IF;
        END_PROGRAM"""
        self.assertEqual(run(src, a=True).get("y"), 1)
        self.assertEqual(run(src, b=True).get("y"), 2)
        self.assertEqual(run(src).get("y"), 3)

    def test_ton_timer(self):
        src = """PROGRAM P VAR_INPUT go : BOOL; END_VAR VAR t : TON; END_VAR
        VAR_OUTPUT q : BOOL; END_VAR
        t(IN := go, PT := T#500MS); q := t.Q; END_PROGRAM"""
        self.assertFalse(run(src, cycles=49, go=True).get("q"))
        self.assertTrue(run(src, cycles=50, go=True).get("q"))

    def test_tof_and_trigger(self):
        src = """PROGRAM P VAR_INPUT x : BOOL; END_VAR VAR f : TOF; r : R_TRIG; END_VAR
        VAR_OUTPUT q, edge : BOOL; END_VAR
        f(IN := x, PT := T#100MS); r(CLK := x); q := f.Q; edge := r.Q; END_PROGRAM"""
        p = run(src, x=True)
        self.assertTrue(p.get("edge"))
        p.step(STEP)
        self.assertFalse(p.get("edge"))
        p.set("x", False)
        for _ in range(5):
            p.step(STEP)
        self.assertTrue(p.get("q"))
        for _ in range(10):
            p.step(STEP)
        self.assertFalse(p.get("q"))

    def test_case_for_arithmetic(self):
        src = """PROGRAM P VAR s : INT := 2; i, acc : INT; END_VAR VAR_OUTPUT y : INT; END_VAR
        acc := 0;
        FOR i := 1 TO 10 BY 1 DO acc := acc + i; END_FOR;
        CASE s OF 1: y := 10; 2, 3: y := acc MOD 7; ELSE y := -1; END_CASE;
        END_PROGRAM"""
        self.assertEqual(run(src).get("y"), 55 % 7)

    def test_step_sequence_with_state(self):
        src = """PROGRAM P VAR_INPUT start : BOOL; END_VAR VAR step : INT; t : TON; END_VAR
        VAR_OUTPUT busy : BOOL; END_VAR
        CASE step OF
          0: IF start THEN step := 10; END_IF
          10: busy := TRUE; t(IN := TRUE, PT := T#50MS); IF t.Q THEN step := 20; END_IF
          20: busy := FALSE; t(IN := FALSE);
        END_CASE
        END_PROGRAM"""
        p = run(src, start=True, cycles=3)
        self.assertTrue(p.get("busy"))
        for _ in range(10):
            p.step(STEP)
        self.assertFalse(p.get("busy"))

    def test_errors_have_line_numbers(self):
        with self.assertRaisesRegex(STError, "line 2"):
            STProgram("PROGRAM P\n y := ;\n")
        with self.assertRaisesRegex(STError, "not declared"):
            run("PROGRAM P\n z := TRUE;\nEND_PROGRAM")

    def test_while_watchdog(self):
        with self.assertRaisesRegex(STError, "never ends"):
            run("PROGRAM P VAR x : BOOL := TRUE; END_VAR WHILE x DO ; END_WHILE END_PROGRAM")


if __name__ == "__main__":
    unittest.main()
