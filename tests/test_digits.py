# -*- coding: utf-8 -*-
"""Native digits per place, digit packages, automatic sans font: preamble, round trip and real XeLaTeX builds."""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from latexBuilder import importer, lint, pkgedit, scripts, project as P  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "digtest")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
from latexBuilder import builder as _b  # noqa
XE = _b.find_tool("xelatex") or "xelatex"
sys.path.insert(0, HERE)

BODY = r"""\begin{document}
\tableofcontents
\chapter{%(w)s}
\section{%(w)s}
%(w)s\footnote{%(w)s}. \textsf{%(w)s sans}. \devanagaridigits{2025}, \devanagaridigits{\thepage}.
\begin{table}[h]\centering\begin{tabular}{c}A\end{tabular}\caption{T}\end{table}
\begin{equation}x=1\end{equation}
\begin{enumerate}\item a\item b\end{enumerate}
\section{%(w)s}
\end{document}
"""
cases = [
	("sa_all", {"documentclass": "book", "language": "Sanskrit", "native_digits": True}, "संस्कृतम्"),
	("sa_some", {"documentclass": "book", "language": "Sanskrit", "native_digits": True, "digit_places": ["sections", "notes"]}, "संस्कृतम्"),
	("kn_sa_page", {"documentclass": "book", "language": "Kannada", "other_languages": ["Sanskrit"], "native_digits": True, "digit_places": ["page", "date"]}, "ಕನ್ನಡ संस्कृतम्"),
	("kn_west", {"documentclass": "report", "language": "Kannada", "other_languages": ["Sanskrit"], "native_digits": False}, "ಕನ್ನಡ"),
	("hi_nopoly", {"documentclass": "report", "language": "Hindi", "use_polyglossia": False, "native_digits": True, "digit_places": ["page", "sections", "floats"]}, "हिन्दी"),
]
ok = True
for name, opts, word in cases:
	o = P.normalize_options(dict(opts, amsmath=True, hyperref=True))
	pre = P.build_preamble(o)
	if "Sanskrit" in [o["language"]] + o["other_languages"] or o["language"] == "Hindi":
		assert "\\usepackage{devanagaridigits}" in pre, (name, pre)
	assert "\\setsansfont" in pre, (name, pre)
	text = pre + BODY % {"w": word}
	if "devanagari" not in pre:
		text = text.replace("\\devanagaridigits{2025}, \\devanagaridigits{\\thepage}", "\\kannadadigits{2025}, \\kannadadigits{\\thepage}")
	assert not scripts.uses_fragile_digits(text), (name, scripts.uses_fragile_digits(text))
	assert scripts.digits_fix(text) == "", name
	# round trip through Document Settings
	res = importer.options_from_text(text, name + ".tex")
	r = res.options
	assert bool(r["native_digits"]) == bool(o["native_digits"]), (name, r["native_digits"])
	if o["native_digits"]:
		assert sorted(r["digit_places"]) == sorted(o["digit_places"]), (name, r["digit_places"], o["digit_places"])
	assert r["sansfont"] == "", (name, r["sansfont"])
	assert not r["extra_preamble"].strip(), (name, r["extra_preamble"])
	pre2 = P.build_preamble(r)
	assert pre2 == pre, (name, "\n" + pre + "\n----\n" + pre2)
	f = os.path.join(OUT, name + ".tex")
	open(f, "w", encoding="utf-8").write(text)
	for _ in range(2):
		p = subprocess.run([XE, "-interaction=nonstopmode", "-halt-on-error", name + ".tex"], cwd=OUT, capture_output=True, text=True, encoding="utf-8", errors="replace")
	good = p.returncode == 0
	print("%-11s build %s" % (name, "OK" if good else "FAILED"))
	if not good:
		ok = False
		print(p.stdout[-2500:])
		continue
	q = subprocess.run([sys.executable, os.path.join(HERE, "pdftext.py"), os.path.join(OUT, name + ".pdf")], capture_output=True, text=True, encoding="utf-8", errors="replace")
	print("   ", q.stdout.replace("\n", " ")[:900])
print("RESULT:", "ALL OK" if ok else "FAILED")
