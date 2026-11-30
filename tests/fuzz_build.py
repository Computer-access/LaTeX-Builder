# -*- coding: utf-8 -*-
"""Random Document Settings must give a document that LaTeX builds."""
import os
import shutil
import subprocess
import sys

sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else "7", "0"]
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "fuzz_settings.py"), encoding="utf-8").read().split("N = int")[0])
from latexBuilder import templates  # noqa

OUT = os.path.join(HERE, "fuzzbuild")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
from latexBuilder import builder as _b  # noqa
BIN = os.path.dirname(_b.find_tool("xelatex") or "xelatex")
N = int(os.environ.get("FUZZ_N", "30"))
bad = 0
for i in range(N):
	o = P.normalize_options(dict((k, R.choice(v)) for k, v in CHOICES.items()))
	o["extra_preamble"] = ""
	o["fontsize"] = R.choice(["10", "11", "12"])
	words = " ".join(templates.INTRO.get(n, "") for n in [o["language"]] + o["other_languages"])
	head = "\\chapter" if o["documentclass"] in ("book", "report") else "\\section"
	body = "%s{%s}\n%s Text 12.\\footnote{%s}\n\\begin{table}[h]\\centering\\begin{tabular}{c}A\\end{tabular}\\caption{T}\\end{table}\n\\begin{equation}x=1\\end{equation}\n\\begin{enumerate}\\item a\\end{enumerate}\n%s\n" % (
		head, words, words, words, "\\theendnotes" if o["en_use"] else "")
	text = P.build_preamble(o) + "\\begin{document}\n" + "\n".join(P.body_start(o)) + "\n" + (P.title_block(o) or "") + ("\\tableofcontents\n" if o["toc"] else "") + body + "\\end{document}\n"
	name = "f%02d" % i
	open(os.path.join(OUT, name + ".tex"), "w", encoding="utf-8").write(text)
	eng = "xelatex" if (P.needs_xelatex(o) or "fontspec" in text) else "pdflatex"
	for _ in range(2):
		p = subprocess.run([os.path.join(BIN, eng + ".exe"), "-interaction=nonstopmode", "-halt-on-error", name + ".tex"], cwd=OUT, capture_output=True, text=True, encoding="utf-8", errors="replace")
	if p.returncode != 0:
		bad += 1
		err = [l for l in p.stdout.splitlines() if l.startswith("!") or l.startswith("l.")]
		print("%s %s FAILED: lang=%s others=%s class=%s cols=%s en_use=%s fn=%s/%s\n   %s" % (name, eng, o["language"], o["other_languages"], o["documentclass"], o["columns"], o["en_use"], o["fn_numbering"], o["fn_style"], " | ".join(err[:4])), flush=True)
	else:
		print("%s %s ok" % (name, eng), flush=True)
print("RESULT: %d of %d failed" % (bad, N))
