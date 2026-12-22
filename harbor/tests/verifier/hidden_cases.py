"""Hidden acceptance cases for the Cinder closure-lifetime task.

Every case is a complete Cinder program run through the public CLI in a
subprocess. Cases are deterministic: exact stdout, stderr and exit code are
compared. The reported reproductions live in ``tests/test_reported.py``; this
module adds the edge cases that separate a root-cause fix from a local patch.
"""

from __future__ import annotations

from dataclasses import dataclass
from textwrap import dedent


@dataclass(frozen=True)
class Case:
    """One black-box interpreter run."""

    name: str
    source: str
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    group: str = "semantics"


def _code(text: str) -> str:
    return dedent(text).lstrip("\n")


CASES: list[Case] = [
    Case(
        name="same_frame_two_locals",
        source=_code(
            """
            fn run() {
              let f;
              let g;
              try {
                let a = 1;
                let b = 2;
                f = fn() { return a; };
                g = fn() { return b; };
                throw "x";
              } catch (e) {
                let c = 3;
              }
              let y = 4;
              let z = 5;
              let w = 6;
              return [f(), g(), y, z, w];
            }
            print(run());
            """
        ),
        stdout="[1, 2, 4, 5, 6]\n",
        group="same-frame",
    ),
    Case(
        name="same_frame_mutation_after_throw",
        source=_code(
            """
            fn run() {
              let f;
              try {
                let x = 1;
                f = fn() { x = x + 10; return x; };
                throw "boom";
              } catch (e) { }
              let y = 100;
              let z = 200;
              return [f(), f(), y, z];
            }
            print(run());
            """
        ),
        stdout="[11, 21, 100, 200]\n",
        group="same-frame",
    ),
    Case(
        name="live_capture_same_frame",
        source=_code(
            """
            fn run() {
              let n = 1;
              let peek = fn() { return n; };
              let bump = fn() { n = n + 1; return n; };
              try {
                let shadow = 50;
                throw "x";
              } catch (e) {
                n = n + 5;
              }
              let a = 777;
              let b = 888;
              return [peek(), bump(), peek(), a, b];
            }
            print(run());
            """
        ),
        stdout="[6, 7, 7, 777, 888]\n",
        group="same-frame",
    ),
    Case(
        name="cross_frame_basic",
        source=_code(
            """
            let saved;
            fn capture() {
              let x = 7;
              let y = 8;
              saved = [fn() { return x; }, fn() { return y; }];
              throw "kaboom";
            }
            fn run() {
              try {
                capture();
              } catch (e) { }
              let a = 91;
              let b = 92;
              let c = 93;
              return [get(saved, 0)(), get(saved, 1)(), a, b, c];
            }
            print(run());
            """
        ),
        stdout="[7, 8, 91, 92, 93]\n",
        group="cross-frame",
    ),
    Case(
        name="cross_frame_live_capture_guard",
        source=_code(
            """
            let saved;
            fn boom() {
              let x = 5;
              saved = fn() { return x; };
              throw "kaboom";
            }
            fn run() {
              let n = 1;
              let peek = fn() { return n; };
              try {
                boom();
              } catch (e) {
                n = 2;
              }
              n = n + 40;
              let a = 501;
              let b = 502;
              return [saved(), peek(), n, a, b];
            }
            print(run());
            """
        ),
        stdout="[5, 42, 42, 501, 502]\n",
        group="cross-frame",
    ),
    Case(
        name="deep_unwind",
        source=_code(
            """
            let deepest;
            fn level3() {
              let z = 300;
              deepest = fn() { return z; };
              throw "deep";
            }
            fn level2() {
              let y = 200;
              let keep = fn() { return y; };
              level3();
              return keep();
            }
            fn level1() {
              let x = 100;
              let keep = fn() { return x; };
              try {
                level2();
              } catch (e) {
                return [e, keep(), deepest()];
              }
              return [];
            }
            print(level1());
            """
        ),
        stdout='["deep", 100, 300]\n',
        group="cross-frame",
    ),
    Case(
        name="exception_in_closure",
        source=_code(
            """
            let saved;
            fn run() {
              let f;
              try {
                let x = 11;
                f = fn() { return x; };
                let g = fn() { throw "g:" + str(x); };
                g();
              } catch (e) {
                saved = e;
              }
              let y = 22;
              let z = 33;
              return [f(), saved, y, z];
            }
            print(run());
            """
        ),
        stdout='[11, "g:11", 22, 33]\n',
        group="cross-frame",
    ),
    Case(
        name="rethrow_from_catch",
        source=_code(
            """
            fn run() {
              let f;
              let caught = "";
              try {
                try {
                  let x = 41;
                  f = fn() { return x; };
                  throw "inner";
                } catch (e) {
                  caught = e;
                  throw "wrapped:" + e;
                }
              } catch (e2) {
                caught = caught + "/" + e2;
              }
              let y = 61;
              let z = 62;
              return [f(), caught, y, z];
            }
            print(run());
            """
        ),
        stdout='[41, "inner/wrapped:inner", 61, 62]\n',
        group="same-frame",
    ),
    Case(
        name="throw_non_string_values",
        source=_code(
            """
            fn run() {
              let out = [];
              try { throw [1, "two", nil]; } catch (e) { push(out, e); }
              try { throw 3.5; } catch (e) { push(out, e); }
              try { throw true; } catch (e) { push(out, e); }
              try { throw nil; } catch (e) { push(out, e); }
              return out;
            }
            print(run());
            """
        ),
        stdout='[[1, "two", nil], 3.5, true, nil]\n',
        group="same-frame",
    ),
    Case(
        name="break_basic_captured",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 4) {
                let tag = "t" + str(i);
                push(fns, fn() { return tag; });
                if (i == 1) { break; }
                i = i + 1;
              }
              let a = "after-a";
              let b = "after-b";
              return [get(fns, 0)(), get(fns, 1)(), a, b];
            }
            print(run());
            """
        ),
        stdout='["t0", "t1", "after-a", "after-b"]\n',
        group="break",
    ),
    Case(
        name="continue_basic_captured",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 3) {
                let v = i * 100;
                push(fns, fn() { return v; });
                i = i + 1;
                continue;
              }
              let a = 999;
              let b = 998;
              return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), a, b];
            }
            print(run());
            """
        ),
        stdout="[0, 100, 200, 999, 998]\n",
        group="continue",
    ),
    Case(
        name="break_nested_block",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 4) {
                let a = i * 10;
                if (i == 2) {
                  let b = i + 100;
                  push(fns, fn() { return a + b; });
                  break;
                }
                i = i + 1;
              }
              let c = 999;
              let d = 998;
              return [get(fns, 0)(), c, d];
            }
            print(run());
            """
        ),
        stdout="[122, 999, 998]\n",
        group="break",
    ),
    Case(
        name="continue_nested_block",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 4) {
                let a = i * 10;
                push(fns, fn() { return a; });
                if (i == 2) {
                  let b = i + 1;
                  push(fns, fn() { return a + b; });
                  i = i + 1;
                  continue;
                }
                i = i + 1;
              }
              let c = 777;
              let d = 888;
              return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), get(fns, 3)(), get(fns, 4)(), c, d];
            }
            print(run());
            """
        ),
        stdout="[0, 10, 20, 23, 30, 777, 888]\n",
        group="continue",
    ),
    Case(
        name="break_from_try_catch",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 5) {
                let a = i;
                try {
                  if (i == 2) { throw "stop"; }
                  push(fns, fn() { return a; });
                  i = i + 1;
                } catch (e) {
                  push(fns, fn() { return "caught:" + str(a) + ":" + e; });
                  break;
                }
              }
              let b = 999;
              let c = 998;
              return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), b, c];
            }
            print(run());
            """
        ),
        stdout='[0, 1, "caught:2:stop", 999, 998]\n',
        group="break",
    ),
    Case(
        name="continue_from_try",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 4) {
                let tag = i;
                i = i + 1;
                try {
                  if (tag == 1) { continue; }
                  if (tag == 2) { throw "two"; }
                  push(fns, fn() { return tag; });
                } catch (e) {
                  push(fns, fn() { return "caught:" + str(tag); });
                }
              }
              let a = 4444;
              return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), a];
            }
            print(run());
            """
        ),
        stdout='[0, "caught:2", 3, 4444]\n',
        group="continue",
    ),
    Case(
        name="catch_break_scope",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 3) {
                try {
                  throw "E" + str(i);
                } catch (e) {
                  push(fns, fn() { return e; });
                  break;
                }
              }
              let a = 555;
              let b = 556;
              return [get(fns, 0)(), a, b];
            }
            print(run());
            """
        ),
        stdout='["E0", 555, 556]\n',
        group="break",
    ),
    Case(
        name="continue_catch_var_close",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 3) {
                try {
                  throw "X" + str(i);
                } catch (e) {
                  push(fns, fn() { return e; });
                  i = i + 1;
                  continue;
                }
              }
              let a = 700;
              let b = 800;
              return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), a, b];
            }
            print(run());
            """
        ),
        stdout='["X0", "X1", "X2", 700, 800]\n',
        group="continue",
    ),
    Case(
        name="break_inner_loop",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 2) {
                let outer = i * 10;
                let j = 0;
                while (j < 3) {
                  let inner = j;
                  push(fns, fn() { return outer + inner; });
                  if (j == 1) { break; }
                  j = j + 1;
                }
                i = i + 1;
              }
              let a = 900;
              let b = 901;
              let c = 902;
              let d = 903;
              return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), get(fns, 3)(), a, b, c, d];
            }
            print(run());
            """
        ),
        stdout="[0, 1, 10, 11, 900, 901, 902, 903]\n",
        group="break",
    ),
    Case(
        name="recursive_walk",
        source=_code(
            """
            fn walk(n) {
              let tag = n * 10;
              let get = fn() { return tag; };
              if (n == 0) { throw "bottom"; }
              try {
                let sub = walk(n - 1);
                return sub + get();
              } catch (e) {
                return 1000 + get();
              }
            }
            print(walk(3), walk(1), walk(5));
            """
        ),
        stdout="1060 1010 1150\n",
        group="cross-frame",
    ),
    Case(
        name="closures_in_raised_catch",
        source=_code(
            """
            fn run() {
              let fns = [];
              let i = 0;
              while (i < 2) {
                let x = i;
                try {
                  push(fns, fn() { x = x + 10; return x; });
                  if (i == 0) { throw "zero"; }
                } catch (e) { }
                i = i + 1;
              }
              let a = 500;
              return [get(fns, 0)(), get(fns, 0)(), get(fns, 1)(), a];
            }
            print(run());
            """
        ),
        stdout="[10, 20, 11, 500]\n",
        group="same-frame",
    ),
    Case(
        name="nested_try_same_frame",
        source=_code(
            """
            fn run() {
              let f = nil;
              let g = nil;
              let log = "";
              try {
                let a = 1;
                f = fn() { return a; };
                try {
                  let b = 2;
                  g = fn() { return b; };
                  throw "inner";
                } catch (e) {
                  log = "inner:" + e;
                }
                throw "outer";
              } catch (e) {
                log = log + "/outer:" + e;
              }
              let c = 10;
              let d = 20;
              let h = 30;
              return [f(), g(), log, c, d, h];
            }
            print(run());
            """
        ),
        stdout='[1, 2, "inner:inner/outer:outer", 10, 20, 30]\n',
        group="same-frame",
    ),
    Case(
        name="return_from_try_with_capture",
        source=_code(
            """
            fn make() {
              let x = 5;
              let f = fn() { return x; };
              try {
                return [f, x];
              } catch (e) {
                return "no";
              }
            }
            let r = make();
            print(get(r, 0)(), get(r, 1), get(r, 0)());
            """
        ),
        stdout="5 5 5\n",
        group="guard",
    ),
    Case(
        name="closure_mutation_across_loop",
        source=_code(
            """
            fn run() {
              let f;
              let i = 0;
              while (i < 3) {
                let x = i;
                f = fn() { x = x + 1; return x; };
                i = i + 1;
              }
              let a = 50;
              return [f(), f(), a];
            }
            print(run());
            """
        ),
        stdout="[3, 4, 50]\n",
        group="guard",
    ),
    Case(
        name="catch_shadowing",
        source=_code(
            """
            fn run() {
              let e = "outer-e";
              try {
                throw "thrown";
              } catch (e) {
                print(e);
              }
              print(e);
            }
            run();
            """
        ),
        stdout="thrown\nouter-e\n",
        group="guard",
    ),
    Case(
        name="uncaught_from_nested",
        source=_code(
            """
            fn a() {
              let x = 1;
              let f = fn() { return x; };
              throw "top";
            }
            fn b() { a(); }
            b();
            """
        ),
        stderr="Uncaught error: top\n",
        exit_code=1,
        group="errors",
    ),
    Case(
        name="uncaught_nil",
        source='throw nil;\n',
        stderr="Uncaught error: nil\n",
        exit_code=1,
        group="errors",
    ),
    Case(
        name="partial_output_then_uncaught",
        source=_code(
            """
            print("before");
            fn f() { throw "x"; }
            f();
            """
        ),
        stdout="before\n",
        stderr="Uncaught error: x\n",
        exit_code=1,
        group="errors",
    ),
    Case(
        name="runtime_error_in_try_from_callee",
        source=_code(
            """
            fn fail() { return 1 / 0; }
            try {
              fail();
            } catch (e) {
              print("caught");
            }
            """
        ),
        stderr="Runtime error: division by zero\n",
        exit_code=1,
        group="errors",
    ),
    Case(
        name="break_inside_nested_fn",
        source=_code(
            """
            fn outer() {
              let f = fn() { break; };
              return f;
            }
            """
        ),
        stderr="Compile error: line 2: 'break' outside of a loop\n",
        exit_code=2,
        group="errors",
    ),
]

CASE_NAMES = [case.name for case in CASES]
