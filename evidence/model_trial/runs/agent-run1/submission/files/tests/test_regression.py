"""Regression tests for closure lifetime when a scope is exited abnormally.

The root cause was two-fold: the VM never closed upvalues when unwinding a
``try`` (or a whole frame) on ``throw``, and the compiler popped captured
locals on ``break``/``continue`` without closing them. Both made escaping
closures read whatever later reused their stack slot. These tests exercise
the public CLI only.
"""

from __future__ import annotations

from tests.runner import assert_error, assert_ok


def test_same_frame_throw_closes_only_discarded_locals() -> None:
    """Locals inside ``try`` close on throw; outer captures stay live."""
    assert_ok(
        """
        fn run() {
          let outer = 1;
          let inner;
          let keep = fn() { return outer; };
          try {
            let x = 10;
            inner = fn() { return x; };
            throw "boom";
          } catch (e) {
            outer = outer + 4;
          }
          let junkA = 111;
          let junkB = 222;
          return [inner(), keep(), outer, junkA, junkB];
        }
        print(run());
        """,
        "[10, 5, 5, 111, 222]\n",
    )


def test_multi_level_unwind_closes_every_frame() -> None:
    """Every frame crossed while unwinding must close its own captures."""
    assert_ok(
        """
        let fromL1;
        let fromL2;
        fn level2() {
          let b = 2;
          fromL2 = fn() { return b; };
          throw "deep";
        }
        fn level1() {
          let a = 1;
          fromL1 = fn() { return a; };
          level2();
          return a;
        }
        fn run() {
          try {
            level1();
          } catch (e) { }
          let junk1 = 50;
          let junk2 = 60;
          return [fromL1(), fromL2(), junk1, junk2];
        }
        print(run());
        """,
        "[1, 2, 50, 60]\n",
    )


def test_cross_frame_unwind_and_rethrow_keep_values() -> None:
    """Nested try/catch with a rethrow closes each discarded scope once."""
    assert_ok(
        """
        fn run() {
          let fns = [];
          try {
            try {
              let x = 5;
              push(fns, fn() { return x; });
              throw "inner";
            } catch (e) {
              push(fns, fn() { return e; });
              throw "outer";
            }
          } catch (e2) {
            push(fns, fn() { return e2; });
          }
          let junkA = 111;
          let junkB = 222;
          return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), junkA, junkB];
        }
        print(run());
        """,
        '[5, "inner", "outer", 111, 222]\n',
    )


def test_break_closes_captures_of_skipped_scopes() -> None:
    """``break`` must close every captured local between it and the loop body."""
    assert_ok(
        """
        fn run() {
          let fns = [];
          let i = 0;
          while (i < 4) {
            let v = i * 10;
            push(fns, fn() { return v; });
            if (i == 1) {
              let w = 5;
              push(fns, fn() { return w; });
              break;
            }
            i = i + 1;
          }
          let a = 111;
          let b = 222;
          return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), a, b];
        }
        print(run());
        """,
        "[0, 10, 5, 111, 222]\n",
    )


def test_continue_closes_captures_each_iteration() -> None:
    """``continue`` must close the iteration's captures before reusing slots."""
    assert_ok(
        """
        fn run() {
          let fns = [];
          let i = 0;
          while (i < 4) {
            let v = i * 10;
            push(fns, fn() { return v; });
            i = i + 1;
            if (i < 4) { continue; }
          }
          let junk = 77;
          return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), get(fns, 3)(), junk];
        }
        print(run());
        """,
        "[0, 10, 20, 30, 77]\n",
    )


def test_catch_variable_capture_and_loop_break_from_catch() -> None:
    """The catch variable is capturable and closes when the catch block is left."""
    assert_ok(
        """
        fn collect() {
          let fns = [];
          try {
            throw 42;
          } catch (e) {
            push(fns, fn() { return e; });
            let t = 3;
            push(fns, fn() { return t; });
          }
          let junk1 = 100;
          let junk2 = 200;
          return [get(fns, 0)(), get(fns, 1)(), junk1, junk2];
        }
        print(collect());

        fn loop_break_from_catch() {
          let fns = [];
          let i = 0;
          while (i < 3) {
            try {
              throw i;
            } catch (e) {
              push(fns, fn() { return e; });
              break;
            }
            i = i + 1;
          }
          let q = 55;
          return [get(fns, 0)(), q];
        }
        print(loop_break_from_catch());
        """,
        "[42, 3, 100, 200]\n[0, 55]\n",
    )


def test_shared_capture_stays_by_reference_after_throw() -> None:
    """Closing must not snapshot too early: shared captures still alias."""
    assert_ok(
        """
        fn run() {
          let pair = [];
          try {
            let v = 1;
            push(pair, fn() { return v; });
            push(pair, fn(n) { v = n; return v; });
            throw "x";
          } catch (e) { }
          let junk = 1234;
          let reader = get(pair, 0);
          let writer = get(pair, 1);
          let before = reader();
          writer(99);
          return [before, reader(), junk];
        }
        print(run());

        fn live_outer() {
          let total = 0;
          let bump = fn(n) { total = total + n; return total; };
          let fns = [];
          let i = 0;
          while (i < 3) {
            let v = i;
            push(fns, fn() { return v + total; });
            if (i == 2) { break; }
            i = i + 1;
          }
          let junk = 77;
          bump(10);
          let out = [];
          let j = 0;
          while (j < len(fns)) { push(out, get(fns, j)()); j = j + 1; }
          return [out, total, junk];
        }
        print(live_outer());
        """,
        "[1, 99, 1234]\n[[10, 11, 12], 10, 77]\n",
    )


def test_uncaught_throw_and_uncatchable_runtime_error() -> None:
    """Unwinding to the top still works, and runtime errors bypass ``catch``."""
    assert_error(
        """
        fn boom() {
          let fns = [];
          let x = 4;
          push(fns, fn() { return x; });
          throw [1, 2];
        }
        boom();
        """,
        code=1,
        stderr="Uncaught error: [1, 2]\n",
    )
    assert_error(
        """
        try {
          let x = 1;
          let bad = x + "s";
        } catch (e) {
          print("caught");
        }
        """,
        code=1,
        stderr="Runtime error: operands must be two numbers or two strings\n",
    )
