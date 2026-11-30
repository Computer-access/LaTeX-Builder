# -*- coding: utf-8 -*-
"""Every template: skeleton + first part, built with XeLaTeX; round trip through Document Settings."""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from latexBuilder import importer, templates, project as P  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "tpltest")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
from latexBuilder import builder as _b  # noqa
XE = _b.find_tool("xelatex") or "xelatex"
only = sys.argv[1:]
ok = True
for t in templates.TEMPLATES:
	if only and t["key"] not in only:
		continue
	o = P.normalize_options(dict(templates.options(t["key"]), title="T", author="A"))
	kind = "chapter" if o["documentclass"] in ("book", "report") else "section"
	text = P.build_skeleton(o)
	head = "\\%s{}\n" % kind
	text = text.replace(head, templates.first_part(t["key"], kind) + "Text.\\footnote{Note}\n")
	# round trip
	r = importer.options_from_text(text, "x.tex").options
	pre1 = text[:text.index("\\begin{document}")].replace("% !TEX program = xelatex\n", "")
	pre2 = P.build_preamble(r)
	rt = "same" if pre2.strip() == pre1.strip() else "DIFFERENT"
	f = os.path.join(OUT, t["key"] + ".tex")
	open(f, "w", encoding="utf-8").write(text)
	eng = XE if P.needs_xelatex(o) else XE.replace("xelatex", "pdflatex")
	for _ in range(2):
		p = subprocess.run([eng, "-interaction=nonstopmode", "-halt-on-error", t["key"] + ".tex"], cwd=OUT, capture_output=True, text=True, encoding="utf-8", errors="replace")
	good = p.returncode == 0
	ok = ok and good and rt == "same"
	print("%-14s %-6s round trip %s" % (t["key"], "OK" if good else "FAILED", rt), flush=True)
	if not good:
		print("\n".join(l for l in p.stdout.splitlines() if l.startswith("!") or l.startswith("l."))[:1200])
	if rt != "same":
		import difflib
		print("\n".join(difflib.unified_diff(pre1.strip().splitlines(), pre2.strip().splitlines(), lineterm="", n=0)))
print("RESULT:", "ALL OK" if ok else "FAILED")
