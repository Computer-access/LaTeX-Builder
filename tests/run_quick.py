# -*- coding: utf-8 -*-
"""Runs the quick tests one after another (test.cmd calls this). A test passes when it ends normally and prints no
FAIL line. The last line says which tests failed, if any."""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = [
	["test_version.py"], ["test_instance.py"], ["test_digits.py"], ["test_envdef.py"],
	["gui_editor_letters.py"], ["gui_preview.py"], ["gui_missing_tools.py"], ["gui_page_notes.py"], ["gui_focus.py"], ["gui_insert.py"],
	["gui_templates.py"], ["gui_context_menus.py"], ["gui_settings_file.py"], ["fuzz_settings.py", "1", "200"], ["lifecycle.py"],
]

failed = []
env = dict(os.environ, PYTHONIOENCODING="utf-8")
for args in TESTS:
	name = args[0][:-3]
	print("===== %s" % " ".join(args), flush=True)
	t0 = time.time()
	try:
		p = subprocess.run([sys.executable] + args, cwd=HERE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1200)
		out = p.stdout.decode("utf-8", "replace")
		code = p.returncode
	except subprocess.TimeoutExpired:
		out, code = "stopped after 20 minutes", -1
	print(out.rstrip(), flush=True)
	bad = code != 0 or any(l.startswith("FAIL") for l in out.splitlines()) or "Traceback (most recent call last)" in out
	print("----- %s: %s (%.0f s)" % (name, "FAILED" if bad else "passed", time.time() - t0), flush=True)
	if bad:
		failed.append(name)

print("FAILED TESTS: " + ", ".join(failed) if failed else "ALL TESTS PASSED")
sys.exit(1 if failed else 0)
