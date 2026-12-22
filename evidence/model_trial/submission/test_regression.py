"""Black-box regression tests for closure lifetime across abrupt scope exits.

Every test drives the public CLI (via :mod:`tests.runner`) and asserts on
stdout/stderr/exit code only, per ``docs/SPEC.md`` sections 6 and 7.
"""

from __future__ import annotations

from tests.runner import assert_error, assert_ok


def test_closure_survives_same_frame_catch_and_nested_block_throw() -> None:
    """Captures above the handler height close; deeper ones in nested blocks too."""
    assert_ok(
        """
        let g;
        fn run() {
          let f;
          try {
            let x = 11;
            f = fn() { return x; };
            {
              let y = 22;
              g = fn() { return y; };
              throw "z";
            }
          } catch (e) { }
          let p = 33;
          let q = 44;
          return [f(), g(), p, q];
        }
        print(run());
        """,
        "[11, 22, 33, 44]\n",
    )


def test_closure_survives_multi_level_cross_frame_unwind() -> None:
    """Every frame popped during unwinding closes its own still-open captures."""
    assert_ok(
        """
        let s1;
        let s2;
        fn lvl3() {
          let a = 1;
          let b = 2;
          s1 = fn() { return a; };
          s2 = fn() { return b; };
          throw "x";
        }
        fn lvl2() {
          let m = 20;
          let n = 21;
          lvl3();
          return m + n;
        }
        fn lvl1() {
          try {
            lvl2();
          } catch (e) { }
          let z = 30;
          return [s1(), s2(), z];
        }
        print(lvl1());
        """,
        "[1, 2, 30]\n",
    )


def test_break_closes_nested_block_and_inner_loop_captures() -> None:
    """``break`` closes every skipped scope but leaves outer captures open."""
    assert_ok(
        """
        fn run() {
          let fns = [];
          let outer_live = 1;
          let peek = fn() { return outer_live; };
          let i = 0;
          while (i < 3) {
            let v = i * 10;
            push(fns, fn() { return v; });
            {
              let w = i * 10 + 5;
              push(fns, fn() { return w; });
              if (i == 1) { break; }
            }
            let junk = 700;
            i = i + 1;
          }
          outer_live = 9;
          let a = 111;
          let b = 222;
          return [
            get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), get(fns, 3)(),
            peek(), a, b
          ];
        }
        print(run());
        """,
        "[0, 5, 10, 15, 9, 111, 222]\n",
    )


def test_continue_closes_loop_body_captures_per_iteration() -> None:
    """Each iteration's captures are closed before the slot is reused."""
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
            let tail = 88;
          }
          let a = 999;
          return [get(fns, 0)(), get(fns, 1)(), get(fns, 2)(), get(fns, 3)(), a];
        }
        print(run());
        """,
        "[0, 10, 20, 30, 999]\n",
    )


def test_catch_variable_capture_closed_on_break_and_rethrow() -> None:
    """A captured ``catch`` variable closes when the catch scope is left abruptly."""
    assert_ok(
        """
        let escaped;
        fn inner() {
          try {
            throw "a";
          } catch (e) {
            escaped = fn() { return e; };
            throw "b";
          }
        }
        fn run() {
          let fns = [];
          let i = 0;
          while (i < 3) {
            try {
              throw i * 100;
            } catch (e) {
              let k = e + 1;
              push(fns, fn() { return k; });
              if (i == 1) { break; }
            }
            i = i + 1;
          }
          try { inner(); } catch (x) { }
          let z = 555;
          return [
            get(fns, 0)(), get(fns, 1)(), escaped(), z
          ];
        }
        print(run());
        """,
        "[1, 101, \"a\", 555]\n",
    )


def test_live_captures_stay_open_and_shared_after_unwind() -> None:
    """Captures below the handler height stay open and stay shared by reference."""
    assert_ok(
        """
        fn run() {
          let n = 1;
          let peek = fn() { return n; };
          let bump = fn() { n = n + 5; return n; };
          try {
            {
              let inner = 50;
              let f = fn() { return inner; };
              throw "x";
            }
          } catch (e) {
            n = 2;
          }
          let after_bump = bump();
          n = n + 10;
          let a = 4242;
          return [peek(), bump(), after_bump, a];
        }
        print(run());
        """,
        "[17, 22, 7, 4242]\n",
    )


def test_shared_capture_mutation_from_escaped_closures() -> None:
    """Escaped closures from a broken loop still share one closed variable."""
    assert_ok(
        """
        fn run() {
          let fns = [];
          let i = 0;
          while (i < 2) {
            let n = 1;
            push(fns, fn() { return n; });
            push(fns, fn() { n = n + 5; return n; });
            if (i == 1) { break; }
            i = i + 1;
          }
          let g0 = get(fns, 0);
          let g1 = get(fns, 1);
          let g2 = get(fns, 2);
          let g3 = get(fns, 3);
          let a = 100;
          return [g0(), g1(), g0(), g2(), g3(), a];
        }
        print(run());
        """,
        "[1, 6, 6, 1, 6, 100]\n",
    )


def test_unwinding_preserves_uncaught_and_runtime_error_reporting() -> None:
    """Unwinding must not change uncaught-throw or runtime-error behaviour."""
    assert_error(
        """
        let saved;
        fn capture() {
          let x = 8;
          saved = fn() { return x; };
          throw "boom";
        }
        capture();
        """,
        code=1,
        stderr="Uncaught error: boom\n",
    )
    assert_error(
        """
        fn run() {
          try {
            let x = 1;
            let y = x + nil;
          } catch (e) {
            print("caught");
          }
        }
        run();
        """,
        code=1,
        stderr="Runtime error: operands must be two numbers or two strings\n",
    )
