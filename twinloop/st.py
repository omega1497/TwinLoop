"""A small IEC 61131-3 Structured Text interpreter.

Enough to run typical machine-sequence logic offline, with no PLC installed:
  - PROGRAM ... END_PROGRAM with VAR_INPUT / VAR_OUTPUT / VAR / VAR_IN_OUT blocks
  - types BOOL, INT, DINT, UINT, REAL, LREAL, TIME and the blocks TON, TOF, TP,
    R_TRIG, F_TRIG, CTU (initial values with :=)
  - statements: assignment, IF/ELSIF/ELSE, CASE, FOR, WHILE, block calls,
    RETURN, EXIT
  - expressions: OR, XOR, AND/&, NOT, = <> < > <= >=, + - * / MOD, unary -,
    TRUE/FALSE, numbers, T#.. / TIME#.. literals, x.Q / x.ET member access
  - comments (* ... *) and // ...

Not supported (yet): FUNCTION / FUNCTION_BLOCK definitions, arrays, structs,
strings, pointers. The parser raises STError with the line number.
"""
import re

TYPES = {"BOOL", "INT", "DINT", "SINT", "UINT", "UDINT", "WORD", "DWORD", "BYTE",
         "REAL", "LREAL", "TIME"}
BLOCKS = {"TON", "TOF", "TP", "R_TRIG", "F_TRIG", "CTU"}


class STError(Exception):
    pass


# ---------------------------------------------------------------- lexer
TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<c1>\(\*.*?\*\))
  | (?P<c2>//[^\n]*)
  | (?P<time>(?:T|TIME)\#[0-9_.a-zA-Z]+)
  | (?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
  | (?P<id>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op>:=|<=|>=|<>|=>|[-+*/=<>();:,.&\[\]])
""", re.S | re.X)

KEYWORDS = {"PROGRAM", "END_PROGRAM", "VAR", "VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT",
            "VAR_TEMP", "END_VAR", "IF", "THEN", "ELSIF", "ELSE", "END_IF", "AND", "OR",
            "XOR", "NOT", "MOD", "TRUE", "FALSE", "CASE", "OF", "END_CASE", "FOR", "TO",
            "BY", "DO", "END_FOR", "WHILE", "END_WHILE", "RETURN", "EXIT", "CONSTANT",
            "RETAIN"}


def parse_time(lit):
    body = lit.split("#", 1)[1].upper().replace("_", "")
    total = 0.0
    for val, unit in re.findall(r"(\d+(?:\.\d+)?)(MS|D|H|M|S)", body):
        total += float(val) * {"D": 86400, "H": 3600, "M": 60, "S": 1, "MS": 0.001}[unit]
    if not re.fullmatch(r"(?:\d+(?:\.\d+)?(?:MS|D|H|M|S))+", body):
        raise STError(f"bad time literal {lit}")
    return total


def tokenize(src):
    toks, pos, line = [], 0, 1
    while pos < len(src):
        m = TOKEN.match(src, pos)
        if not m:
            raise STError(f"line {line}: unexpected character {src[pos]!r}")
        kind, text = m.lastgroup, m.group()
        if kind == "id" and text.upper() in KEYWORDS:
            toks.append(("kw", text.upper(), line))
        elif kind == "id":
            toks.append(("id", text, line))
        elif kind == "time":
            toks.append(("time", parse_time(text), line))
        elif kind == "num":
            toks.append(("num", float(text) if "." in text or "e" in text.lower() else int(text), line))
        elif kind == "op":
            toks.append(("op", text, line))
        line += text.count("\n")
        pos = m.end()
    toks.append(("eof", None, line))
    return toks


# ---------------------------------------------------------------- parser
class Parser:
    def __init__(self, src):
        self.t, self.i = tokenize(src), 0

    def peek(self, k=0):
        return self.t[self.i + k]

    def take(self):
        tok = self.t[self.i]; self.i += 1; return tok

    def accept(self, kind, val=None):
        tok = self.peek()
        if tok[0] == kind and (val is None or tok[1] == val):
            self.i += 1
            return tok
        return None

    def expect(self, kind, val=None):
        tok = self.accept(kind, val)
        if not tok:
            got = self.peek()
            raise STError(f"line {got[2]}: expected {val or kind}, found {got[1]!r}")
        return tok

    def is_kw(self, *names):
        tok = self.peek()
        return tok[0] == "kw" and tok[1] in names

    # program
    def program(self):
        self.expect("kw", "PROGRAM")
        name = self.expect("id")[1]
        decls = []
        while self.is_kw("VAR", "VAR_INPUT", "VAR_OUTPUT", "VAR_IN_OUT", "VAR_TEMP"):
            decls += self.var_block()
        body = self.stmts("END_PROGRAM", "eof")
        self.accept("kw", "END_PROGRAM")
        return {"name": name, "decls": decls, "body": body}

    def var_block(self):
        section = self.take()[1]
        while self.accept("kw", "CONSTANT") or self.accept("kw", "RETAIN"):
            pass
        out = []
        while not self.accept("kw", "END_VAR"):
            names = [self.expect("id")[1]]
            while self.accept("op", ","):
                names.append(self.expect("id")[1])
            self.expect("op", ":")
            typ_tok = self.take()
            typ = str(typ_tok[1]).upper()
            if typ not in TYPES | BLOCKS:
                raise STError(f"line {typ_tok[2]}: type {typ_tok[1]} is not supported")
            init = None
            if self.accept("op", ":="):
                init = self.expr()
            self.expect("op", ";")
            for n in names:
                out.append({"section": section, "name": n, "type": typ, "init": init})
        return out

    def stmts(self, *enders):
        out = []
        while True:
            tok = self.peek()
            if tok[0] == "eof" or (tok[0] == "kw" and tok[1] in enders):
                return out
            if tok[0] == "eof" and "eof" in enders:
                return out
            st = self.stmt()
            if st:
                out.append(st)

    def stmt(self):
        tok = self.peek()
        line = tok[2]
        if self.accept("op", ";"):
            return None
        if self.accept("kw", "IF"):
            arms = [(self.expr(), None)]
            self.expect("kw", "THEN")
            arms[0] = (arms[0][0], self.stmts("ELSIF", "ELSE", "END_IF"))
            other = []
            while True:
                if self.accept("kw", "ELSIF"):
                    c = self.expr(); self.expect("kw", "THEN")
                    arms.append((c, self.stmts("ELSIF", "ELSE", "END_IF")))
                elif self.accept("kw", "ELSE"):
                    other = self.stmts("END_IF")
                else:
                    break
            self.expect("kw", "END_IF"); self.accept("op", ";")
            return ("if", arms, other, line)
        if self.accept("kw", "CASE"):
            sel = self.expr(); self.expect("kw", "OF")
            branches, other = [], []
            while not self.is_kw("END_CASE", "ELSE"):
                labels = [self.case_label()]
                while self.accept("op", ","):
                    labels.append(self.case_label())
                self.expect("op", ":")
                branches.append((labels, self.case_body()))
            if self.accept("kw", "ELSE"):
                other = self.stmts("END_CASE")
            self.expect("kw", "END_CASE"); self.accept("op", ";")
            return ("case", sel, branches, other, line)
        if self.accept("kw", "FOR"):
            var = self.expect("id")[1]; self.expect("op", ":=")
            start = self.expr(); self.expect("kw", "TO"); stop = self.expr()
            step = self.expr() if self.accept("kw", "BY") else ("lit", 1)
            self.expect("kw", "DO")
            body = self.stmts("END_FOR"); self.expect("kw", "END_FOR"); self.accept("op", ";")
            return ("for", var, start, stop, step, body, line)
        if self.accept("kw", "WHILE"):
            cond = self.expr(); self.expect("kw", "DO")
            body = self.stmts("END_WHILE"); self.expect("kw", "END_WHILE"); self.accept("op", ";")
            return ("while", cond, body, line)
        if self.accept("kw", "RETURN"):
            self.accept("op", ";"); return ("return", line)
        if self.accept("kw", "EXIT"):
            self.accept("op", ";"); return ("exit", line)
        if tok[0] == "id":
            ref = self.ref()
            if self.accept("op", ":="):
                val = self.expr(); self.expect("op", ";")
                return ("assign", ref, val, line)
            if len(ref) == 1 and self.accept("op", "("):
                args = []
                while not self.accept("op", ")"):
                    pname = self.expect("id")[1]
                    if self.accept("op", "=>"):
                        args.append(("out", pname, self.ref()))
                    else:
                        self.expect("op", ":="); args.append(("in", pname, self.expr()))
                    self.accept("op", ",")
                self.expect("op", ";")
                return ("call", ref[0], args, line)
        raise STError(f"line {line}: cannot understand statement starting with {tok[1]!r}")

    def case_label(self):
        neg = self.accept("op", "-")
        tok = self.expect("num")
        lo = -tok[1] if neg else tok[1]
        if self.accept("op", "."):
            self.expect("op", ".")
            hi = self.expect("num")[1]
            return (lo, hi)
        return (lo, lo)

    def case_body(self):
        out = []
        while True:
            # a new label is NUM [..NUM] {, ...} :   or ELSE / END_CASE
            if self.is_kw("END_CASE", "ELSE"):
                return out
            if self.peek()[0] == "num" or (self.peek()[0] == "op" and self.peek()[1] == "-" and self.peek(1)[0] == "num"):
                j = self.i
                while self.t[j][0] in ("num", "op") and self.t[j][1] not in (":", ";", ":="):
                    j += 1
                if self.t[j][0] == "op" and self.t[j][1] == ":":
                    return out
            st = self.stmt()
            if st:
                out.append(st)

    def ref(self):
        parts = [self.expect("id")[1]]
        while self.peek()[0] == "op" and self.peek()[1] == "." and self.peek(1)[0] == "id":
            self.take(); parts.append(self.take()[1])
        return tuple(parts)

    # expressions
    def expr(self):
        left = self.xor_()
        while self.accept("kw", "OR"):
            left = ("or", left, self.xor_())
        return left

    def xor_(self):
        left = self.and_()
        while self.accept("kw", "XOR"):
            left = ("xor", left, self.and_())
        return left

    def and_(self):
        left = self.cmp()
        while self.accept("kw", "AND") or self.accept("op", "&"):
            left = ("and", left, self.cmp())
        return left

    def cmp(self):
        left = self.add()
        while self.peek()[0] == "op" and self.peek()[1] in ("=", "<>", "<", ">", "<=", ">="):
            op = self.take()[1]
            left = ("cmp", op, left, self.add())
        return left

    def add(self):
        left = self.mul()
        while self.peek()[0] == "op" and self.peek()[1] in "+-" and self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            left = ("bin", op, left, self.mul())
        return left

    def mul(self):
        left = self.unary()
        while (self.peek()[0] == "op" and self.peek()[1] in ("*", "/")) or self.is_kw("MOD"):
            op = self.take()[1]
            left = ("bin", op, left, self.unary())
        return left

    def unary(self):
        if self.accept("kw", "NOT"):
            return ("not", self.unary())
        if self.accept("op", "-"):
            return ("neg", self.unary())
        return self.primary()

    def primary(self):
        tok = self.peek()
        if self.accept("op", "("):
            e = self.expr(); self.expect("op", ")"); return e
        if tok[0] in ("num", "time"):
            self.take(); return ("lit", tok[1])
        if self.accept("kw", "TRUE"):
            return ("lit", True)
        if self.accept("kw", "FALSE"):
            return ("lit", False)
        if tok[0] == "id":
            return ("ref", self.ref())
        raise STError(f"line {tok[2]}: unexpected {tok[1]!r} in expression")


# ---------------------------------------------------------------- function blocks
class TON:
    def __init__(self): self.IN, self.PT, self.Q, self.ET = False, 0.0, False, 0.0
    def run(self, dt):
        self.ET = min(self.ET + dt, self.PT) if self.IN else 0.0
        self.Q = bool(self.IN) and self.ET >= self.PT


class TOF:
    def __init__(self): self.IN, self.PT, self.Q, self.ET = False, 0.0, False, 0.0
    def run(self, dt):
        if self.IN:
            self.Q, self.ET = True, 0.0
        elif self.Q:
            self.ET = min(self.ET + dt, self.PT)
            if self.ET >= self.PT:
                self.Q = False


class TP:
    def __init__(self): self.IN, self.PT, self.Q, self.ET, self._last = False, 0.0, False, 0.0, False
    def run(self, dt):
        if self.IN and not self._last and not self.Q:
            self.Q, self.ET = True, 0.0
        if self.Q:
            self.ET = min(self.ET + dt, self.PT)
            if self.ET >= self.PT:
                self.Q = False
        self._last = bool(self.IN)


class R_TRIG:
    def __init__(self): self.CLK, self.Q, self._m = False, False, False
    def run(self, dt):
        self.Q = bool(self.CLK) and not self._m; self._m = bool(self.CLK)


class F_TRIG:
    def __init__(self): self.CLK, self.Q, self._m = False, False, True
    def run(self, dt):
        self.Q = not self.CLK and not self._m; self._m = not bool(self.CLK)


class CTU:
    def __init__(self): self.CU, self.RESET, self.PV, self.Q, self.CV, self._m = False, False, 0, False, 0, False
    def run(self, dt):
        if self.RESET:
            self.CV = 0
        elif self.CU and not self._m:
            self.CV += 1
        self._m = bool(self.CU)
        self.Q = self.CV >= self.PV


FB = {"TON": TON, "TOF": TOF, "TP": TP, "R_TRIG": R_TRIG, "F_TRIG": F_TRIG, "CTU": CTU}


class _Return(Exception):
    pass


class _Exit(Exception):
    pass


# ---------------------------------------------------------------- interpreter
class STProgram:
    """Runs one PROGRAM cycle per step(dt)."""
    MAX_LOOP = 100_000

    def __init__(self, src):
        ast = Parser(src).program()
        self.name, self.body = ast["name"], ast["body"]
        self.vars, self.types, self.sections = {}, {}, {}
        self.dt = 0.0
        for d in ast["decls"]:
            n = d["name"]
            self.types[n.upper()] = d["type"]
            self.sections[n.upper()] = d["section"]
            if d["type"] in FB:
                self.vars[n.upper()] = FB[d["type"]]()
            else:
                default = False if d["type"] == "BOOL" else 0.0 if d["type"] in ("REAL", "LREAL", "TIME") else 0
                self.vars[n.upper()] = self.eval(d["init"]) if d["init"] else default
        self.names = {d["name"].upper(): d["name"] for d in ast["decls"]}

    def inputs(self):
        return [self.names[k] for k, s in self.sections.items() if s in ("VAR_INPUT", "VAR_IN_OUT")]

    def outputs(self):
        return [self.names[k] for k, s in self.sections.items() if s in ("VAR_OUTPUT", "VAR_IN_OUT")]

    def set(self, name, value):
        key = name.upper()
        if key not in self.vars:
            raise STError(f"variable {name} is not declared")
        self.vars[key] = self.coerce(key, value)

    def get(self, name):
        return self.vars[name.upper()]

    def coerce(self, key, v):
        t = self.types.get(key)
        if t == "BOOL":
            return bool(v)
        if t in ("REAL", "LREAL", "TIME"):
            return float(v)
        if t in TYPES:
            return int(v)
        return v

    def step(self, dt):
        self.dt = dt
        try:
            self.run(self.body)
        except _Return:
            pass

    def run(self, stmts):
        for s in stmts:
            self.exec(s)

    def exec(self, s):
        kind = s[0]
        if kind == "assign":
            _, ref, val, line = s
            v = self.eval(val)
            if len(ref) == 1:
                key = ref[0].upper()
                if key not in self.vars:
                    raise STError(f"line {line}: {ref[0]} is not declared")
                if isinstance(self.vars[key], tuple(FB.values())):
                    raise STError(f"line {line}: cannot assign to block {ref[0]}")
                self.vars[key] = self.coerce(key, v)
            else:
                obj = self.lookup(ref[:-1], line)
                setattr(obj, ref[-1].upper(), v)
        elif kind == "if":
            _, arms, other, _ = s
            for cond, body in arms:
                if self.eval(cond):
                    self.run(body); return
            self.run(other)
        elif kind == "case":
            _, sel, branches, other, _ = s
            v = self.eval(sel)
            for labels, body in branches:
                if any(lo <= v <= hi for lo, hi in labels):
                    self.run(body); return
            self.run(other)
        elif kind == "for":
            _, var, start, stop, step, body, line = s
            key = var.upper()
            i, end, inc = self.eval(start), self.eval(stop), self.eval(step)
            n = 0
            try:
                while (i <= end) if inc > 0 else (i >= end):
                    self.vars[key] = i
                    self.run(body)
                    i += inc; n += 1
                    if n > self.MAX_LOOP:
                        raise STError(f"line {line}: FOR loop runs too long")
            except _Exit:
                pass
        elif kind == "while":
            _, cond, body, line = s
            n = 0
            try:
                while self.eval(cond):
                    self.run(body); n += 1
                    if n > self.MAX_LOOP:
                        raise STError(f"line {line}: WHILE loop never ends (watchdog)")
            except _Exit:
                pass
        elif kind == "call":
            _, name, args, line = s
            fb = self.vars.get(name.upper())
            if not isinstance(fb, tuple(FB.values())):
                raise STError(f"line {line}: {name} is not a timer/trigger/counter instance")
            for direction, pname, val in args:
                if direction == "in":
                    setattr(fb, pname.upper(), self.eval(val))
            fb.run(self.dt)
            for direction, pname, ref in args:
                if direction == "out":
                    v = getattr(fb, pname.upper())
                    if len(ref) == 1:
                        self.vars[ref[0].upper()] = self.coerce(ref[0].upper(), v)
        elif kind == "return":
            raise _Return()
        elif kind == "exit":
            raise _Exit()

    def lookup(self, ref, line=0):
        key = ref[0].upper()
        if key not in self.vars:
            raise STError(f"line {line}: {ref[0]} is not declared")
        obj = self.vars[key]
        for part in ref[1:]:
            if not hasattr(obj, part.upper()):
                raise STError(f"line {line}: {'.'.join(ref)} does not exist")
            obj = getattr(obj, part.upper())
        return obj

    def eval(self, e):
        k = e[0]
        if k == "lit":
            return e[1]
        if k == "ref":
            return self.lookup(e[1])
        if k == "not":
            return not self.eval(e[1])
        if k == "neg":
            return -self.eval(e[1])
        if k == "and":
            return bool(self.eval(e[1])) and bool(self.eval(e[2]))
        if k == "or":
            return bool(self.eval(e[1])) or bool(self.eval(e[2]))
        if k == "xor":
            return bool(self.eval(e[1])) != bool(self.eval(e[2]))
        if k == "cmp":
            a, b = self.eval(e[2]), self.eval(e[3])
            return {"=": a == b, "<>": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[e[1]]
        if k == "bin":
            a, b = self.eval(e[2]), self.eval(e[3])
            op = e[1]
            if op == "+": return a + b
            if op == "-": return a - b
            if op == "*": return a * b
            if op == "/":
                if b == 0:
                    raise STError("division by zero")
                return a / b if isinstance(a, float) or isinstance(b, float) else int(a / b)
            if op == "MOD": return a % b
        raise STError(f"cannot evaluate {k}")


class STPLC:
    """Adapter so a Structured Text file can drive the simulated cell.
    mapping: optional {signal name in the cell: variable name in the program}."""
    lockstep = True

    def __init__(self, src, mapping=None):
        from .plc import INPUTS, OUTPUTS
        self.prog = STProgram(src)
        self.map = {s: (mapping or {}).get(s, s) for s in INPUTS + OUTPUTS}
        declared = {n.upper() for n in self.prog.names}
        missing = [f"{s} (as {v})" if v != s else s for s, v in self.map.items() if v.upper() not in declared]
        if missing:
            raise STError("these signals are not declared in the program: " + ", ".join(missing)
                          + ". Rename them or pass --map.")
        self.inputs, self.outputs = INPUTS, OUTPUTS

    def write_inputs(self, values):
        for s, v in values.items():
            if s in self.map:
                self.prog.set(self.map[s], v)

    def step(self, dt):
        self.prog.step(dt)

    def read_outputs(self):
        return {s: bool(self.prog.get(self.map[s])) for s in self.outputs}

    def close(self):
        pass
