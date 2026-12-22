"""Reference regression tests for the closure-lifetime fix.

These tests exercise the root cause from several angles: captured locals in
scopes that end through an exception, through ``break`` or through
``continue``; closures that must be closed; and still-live captures that must
stay open. They go through the public CLI via ``tests.runner``.
"""

from __future__ import annotations

from tests.runner import assert_ok


def test_same_frame_catch_preserves_two_captures() -> None:
    """Every captured local above the handler must be closed, not just one."""
    assert_ok(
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
        """,
        "[1, 2, 4, 5, 6]\n",
    )


def test_same_frame_capture_mutation_after_throw() -> None:
    """A closure closed during unwinding keeps working and owns its value."""
    assert_ok(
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
        """,
        "[11, 21, 100, 200]\n",
    )


def test_live_capture_outside_try_remains_mutable() -> None:
    """Closing on unwind must stop at the handler's stack height."""
    assert_ok(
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
        """,
        "[6, 7, 7, 777, 888]\n",
    )


def test_cross_frame_unwind_preserves_callee_captures() -> None:
    """Unwinding a callee frame must close the upvalues living in that frame."""
    assert_ok(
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
        """,
        "[7, 8, 91, 92, 93]\n",
    )


def test_cross_frame_unwind_keeps_caller_capture_live() -> None:
    """Unwinding a callee must not close still-live upvalues in the caller."""
    assert_ok(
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
        """,
        "[5, 42, 42, 501, 502]\n",
    )


def test_deep_unwind_closes_every_frame() -> None:
    """All frames between the throw site and the handler are unwound and closed."""
    assert_ok(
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
        """,
        '["deep", 100, 300]\n',
    )


def test_continue_closes_loop_body_capture() -> None:
    """``continue`` must close captured locals of every scope it leaves."""
    assert_ok(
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
        """,
        "[0, 100, 200, 999, 998]\n",
    )


def test_break_closes_nested_block_captures() -> None:
    """``break`` from an inner block must close captures of outer loop-body blocks."""
    assert_ok(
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
        """,
        "[122, 999, 998]\n",
    )


def test_continue_closes_nested_block_captures() -> None:
    """``continue`` from an inner block closes each exited captured scope."""
    assert_ok(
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
        """,
        "[0, 10, 20, 23, 30, 777, 888]\n",
    )


def test_break_out_of_catch_closes_catch_binding() -> None:
    """A closure capturing the catch variable survives ``break`` out of the handler."""
    assert_ok(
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
        """,
        '["E0", 555, 556]\n',
    )


def test_continue_out_of_catch_closes_catch_binding() -> None:
    """``continue`` out of a catch block closes the captured catch binding."""
    assert_ok(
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
        """,
        '["X0", "X1", "X2", 700, 800]\n',
    )


def test_break_and_continue_out_of_try() -> None:
    """Leaving a try block via break/continue closes loop-body captures too."""
    assert_ok(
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
        """,
        '[0, 1, "caught:2:stop", 999, 998]\n',
    )
    assert_ok(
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
        """,
        '[0, "caught:2", 3, 4444]\n',
    )


def test_rethrow_preserves_try_capture() -> None:
    """Rethrowing from a catch block keeps the try block's closed captures."""
    assert_ok(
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
        """,
        '[41, "inner/wrapped:inner", 61, 62]\n',
    )


def test_recursive_frames_with_handlers() -> None:
    """Handlers in recursive frames unwind only the frames below them."""
    assert_ok(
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
        """,
        "1060 1010 1150\n",
    )


def test_loop_closure_mutation_after_catch() -> None:
    """A closure closed by a throw keeps its own mutable value per iteration."""
    assert_ok(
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
        """,
        "[10, 20, 11, 500]\n",
    )
