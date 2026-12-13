# -*- coding: utf-8 -*-
"""The version number comes from latexBuilder/version.txt, and every build file reads it from there."""
import os
import re
import sys
import tempfile

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from latexBuilder import version  # noqa

fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what)
	if not c:
		fails.append(what)


raw = open(os.path.join(APP, "latexBuilder", "version.txt"), encoding="utf-8").read()
check(re.match(r"^\d+\.\d+\.\d+$", raw.strip()) is not None, "version.txt holds a number: %r" % raw)
check("\n" not in raw, "version.txt has no line break (NSIS reads the whole file)")
check(version.VERSION == raw.strip(), "the program reads it: %s" % version.VERSION)
d = tempfile.mkdtemp()
p = os.path.join(d, "v.txt")
with open(p, "w", encoding="utf-8-sig") as f:
	f.write(" 3.0.1\r\n")
check(version.read_version(p) == "3.0.1", "spaces, a line break and a BOM are ignored")
check(version.read_version(os.path.join(d, "none.txt")) == "unknown", "a missing file gives 'unknown'")
for name in ("installer.nsi", "installer.iss", "build_nsis.bat", "build_exe.bat", ".github/workflows/build.yml"):
	text = open(os.path.join(APP, name), encoding="utf-8").read()
	check("version.txt" in text, "%s reads version.txt" % name)
	check(not re.search(r'"\d+\.\d+\.\d+"', text), "%s has no fixed version number" % name)
print("FAILED: %d" % len(fails) if fails else "ALL OK")
