#!/usr/bin/env python3
"""Automated tests for scripts/tg-budget (stdlib unittest, no third-party deps).

Uses the token-gatekeeper benchmark fixtures copied into tests/fixtures/.
Run:  python3 -m unittest discover -s tests -v
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TG = os.path.join(ROOT, "scripts", "tg-budget")
FX = os.path.join(ROOT, "tests", "fixtures")
GK_ROOT = os.environ.get("TOKEN_GATEKEEPER_DIR", os.path.join(os.path.dirname(ROOT), "token-gatekeeper"))

SINKS = [
    "unicode_byte_fallback.txt", "archive_payload.txt.gz", "module.wasm",
    "binary_in_text_report.html", "experiment7.ipynb", "vendor.bundle.min.js",
    "vendor.bundle.min.js.map", "illustration.svg", "page_dump.html",
    "package-lock.json", "telemetry.csv", "openapi.json", "build.log",
]
CONTROLS = ["control_README.md", "control_lib.rs"]


def run(args, stdin=None, env=None, engine=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    cmd = [sys.executable, TG] + (["--engine", engine] if engine else []) + list(args)
    return subprocess.run(cmd, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e, cwd=ROOT)


def report(proc):
    lines = [l for l in proc.stderr.decode().splitlines() if l.startswith("{")]
    return json.loads(lines[-1])


class Base(unittest.TestCase):
    engine = None

    def setUp(self):
        self.state = tempfile.mkdtemp(prefix="tg-budget-test-")

    def tearDown(self):
        shutil.rmtree(self.state, ignore_errors=True)

    def gate(self, name=None, extra=(), stdin=None, ceiling=0):
        args = ["--state-dir", self.state, "--report", "--ceiling", str(ceiling)] + list(extra)
        if name:
            args.append(os.path.join(FX, name))
        p = run(args, stdin=stdin, engine=self.engine)
        self.assertEqual(p.returncode, 0, p.stderr.decode())
        return p, report(p)


class NativeEngine(Base):
    engine = "native"

    def test_engine_detected(self):
        p = run(["--which"], engine="native")
        self.assertEqual(p.returncode, 0, p.stderr.decode())
        self.assertEqual(json.loads(p.stdout)["engine"], "native")

    def test_token_sinks_are_reduced(self):
        total_in = total_out = 0
        for name in SINKS:
            with self.subTest(fixture=name):
                p, r = self.gate(name)
                self.assertNotEqual(r["action"], "passthrough")
                self.assertLess(r["bytes_out"], r["bytes_in"] * 0.25,
                                "%s: %d -> %d bytes" % (name, r["bytes_in"], r["bytes_out"]))
                self.assertLess(r["tokens_out"], r["tokens_in"])
                self.assertEqual(len(p.stdout), r["bytes_out"])
            total_in += r["bytes_in"]
            total_out += r["bytes_out"]
        self.assertLess(total_out, total_in * 0.05)

    def test_healthy_controls_pass_through_byte_identical(self):
        for name in CONTROLS:
            with self.subTest(fixture=name):
                src = open(os.path.join(FX, name), "rb").read()
                p, r = self.gate(name)
                self.assertEqual(r["action"], "passthrough")
                self.assertEqual(p.stdout, src)
                self.assertEqual(r["tokens_in"], r["tokens_out"])
                self.assertEqual(r["bytes_saved"], 0)

    def test_healthy_control_via_stdin(self):
        src = open(os.path.join(FX, "control_README.md"), "rb").read()
        p, r = self.gate(extra=["-f", "README.md"], stdin=src)
        self.assertEqual(p.stdout, src)

    def test_ledger_accumulates(self):
        for name in ["build.log", "package-lock.json", "control_lib.rs"]:
            self.gate(name)
        led = json.loads(open(os.path.join(self.state, "ledger.json")).read())
        self.assertEqual(led["runs"], 3)
        self.assertEqual(len(led["entries"]), 3)
        t = led["totals"]
        self.assertEqual(t["tokens_saved"], t["tokens_in"] - t["tokens_out"])
        self.assertEqual(t["bytes_saved"], t["bytes_in"] - t["bytes_out"])
        self.assertEqual(t["tokens_in"], sum(e["tokens_in"] for e in led["entries"]))
        self.assertGreater(t["tokens_saved"], 0)
        p = run(["--state-dir", self.state, "--ledger"])
        self.assertIn("runs:          3", p.stdout.decode())
        p = run(["--state-dir", self.state, "--reset-ledger"])
        self.assertEqual(json.loads(run(["--state-dir", self.state, "--ledger-json"]).stdout)["runs"], 0)

    def test_ceiling_truncates_and_spills_full_output(self):
        full, rf = self.gate("page_dump.html")
        self.assertGreater(rf["tokens_out"], 1000)
        p, r = self.gate("page_dump.html", ceiling=1000)
        self.assertTrue(r["ceiling_applied"])
        self.assertLessEqual(r["tokens_out"], 1000)
        self.assertIn(b"[tg-budget ceiling:", p.stdout)
        self.assertTrue(p.stdout.startswith(full.stdout[:200]))
        self.assertTrue(p.stdout.endswith(full.stdout[-200:]))
        spill = open(r["spill"], "rb").read()
        self.assertEqual(spill, full.stdout)
        self.assertEqual(hashlib.sha256(spill).hexdigest()[:16], os.path.basename(r["spill"])[:16])

    def test_ceiling_leaves_small_output_untouched(self):
        a, _ = self.gate("build.log")
        b, r = self.gate("build.log", ceiling=8000)
        self.assertFalse(r["ceiling_applied"])
        self.assertEqual(a.stdout, b.stdout)

    def test_strict_exit_code_on_ceiling(self):
        p = run(["--state-dir", self.state, "--ceiling", "500", "--strict",
                 os.path.join(FX, "page_dump.html")], engine=self.engine)
        self.assertEqual(p.returncode, 10)

    def test_ceiling_from_env(self):
        p = run(["--state-dir", self.state, "--report", os.path.join(FX, "page_dump.html")],
                env={"TG_BUDGET_CEILING": "700"}, engine=self.engine)
        r = report(p)
        self.assertEqual(r["ceiling"], 700)
        self.assertLessEqual(r["tokens_out"], 700)

    def test_command_mode_gates_output_and_keeps_exit_code(self):
        p = run(["--state-dir", self.state, "--report", "--ceiling", "0", "--",
                 "sh", "-c", "cat tests/fixtures/build.log; echo boom >&2; exit 7"], engine=self.engine)
        self.assertEqual(p.returncode, 7)
        r = report(p)
        self.assertEqual(r["action"], "stage4")
        self.assertLess(r["bytes_out"], r["bytes_in"] * 0.25)
        self.assertTrue(r["source"].startswith("cmd:"))

    def test_command_mode_noisy_log_is_compacted_by_content(self):
        p = run(["--state-dir", self.state, "--report", "--ceiling", "0", "--",
                 "sh", "-c", "cat tests/fixtures/build.log"], engine=self.engine)
        r = report(p)
        self.assertEqual(r["action"], "stage4")
        self.assertLess(r["bytes_out"], r["bytes_in"] * 0.25)

    def test_command_mode_healthy_output_unchanged(self):
        p = run(["--state-dir", self.state, "--ceiling", "0", "--", "cat", "tests/fixtures/control_lib.rs"],
                engine=self.engine)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout, open(os.path.join(FX, "control_lib.rs"), "rb").read())

    def test_externalized_blobs_are_recoverable(self):
        p, r = self.gate("binary_in_text_report.html")
        self.assertIn(b"[externalized:", p.stdout)
        blobs = os.listdir(os.path.join(self.state, "blobs"))
        self.assertGreater(len(blobs), 0)
        for b in blobs:
            self.assertIn(b.encode(), p.stdout)


class WasmEngine(NativeEngine):
    engine = "wasm"

    def test_engine_detected(self):
        p = run(["--which"], engine="wasm")
        self.assertEqual(p.returncode, 0, p.stderr.decode())
        self.assertEqual(json.loads(p.stdout)["engine"], "wasm")

    def test_externalized_blobs_are_recoverable(self):
        # The WASM build references blobs as content-addressed blob:// ids instead of disk paths.
        p, r = self.gate("binary_in_text_report.html")
        self.assertIn(b"[externalized:", p.stdout)


class Parity(unittest.TestCase):
    def test_native_and_wasm_agree_on_every_fixture(self):
        state = tempfile.mkdtemp(prefix="tg-budget-parity-")
        try:
            for name in SINKS + CONTROLS:
                with self.subTest(fixture=name):
                    f = os.path.join(FX, name)
                    a = run(["--state-dir", state, "--ceiling", "0", f], engine="native")
                    b = run(["--state-dir", state, "--ceiling", "0", f], engine="wasm")
                    self.assertEqual(a.returncode, 0)
                    self.assertEqual(b.returncode, 0)
                    # Native writes blob paths, WASM writes blob:// ids; compare with that normalised.
                    norm = lambda s: __import__("re").sub(rb"-> \S+", b"-> PTR", s)
                    self.assertEqual(norm(a.stdout), norm(b.stdout))
        finally:
            shutil.rmtree(state, ignore_errors=True)


class EstimatorFallback(unittest.TestCase):
    def test_runs_without_tiktoken(self):
        state = tempfile.mkdtemp(prefix="tg-budget-est-")
        try:
            p = run(["--which"], env={"TG_BUDGET_NO_TIKTOKEN": "1"})
            self.assertEqual(json.loads(p.stdout)["token_counter"], "estimate")
            p = run(["--state-dir", state, "--report", "--ceiling", "0", os.path.join(FX, "telemetry.csv")],
                    env={"TG_BUDGET_NO_TIKTOKEN": "1"})
            r = report(p)
            self.assertEqual(r["token_counter"], "estimate")
            self.assertLess(r["tokens_out"], r["tokens_in"] * 0.05)
        finally:
            shutil.rmtree(state, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
