# -*- coding: utf-8 -*-
"""envdef and table_code: definitions, packages, replace, the Document settings round trip, and a real XeLaTeX build."""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from latexBuilder import envdef, importer, pkgedit, snippets, project as P  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "envtest")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)

base = "% !TEX program = xelatex\n\\documentclass[12pt]{book}\n\\usepackage{fontspec}\n\\setmainfont{Nirmala UI}\n\\usepackage{hyperref}\n\\begin{document}\nBODY\n\\end{document}\n"
specs = [
	{"name": "note", "kind": "block", "word": "Note:", "style": "\\itshape", "size": "\\small", "indent": "quote", "space": "\\medskip", "colour": "blue", "spacing": "1.5"},
	{"name": "shloka", "kind": "block", "align": "\\centering", "font": "Nirmala UI", "script": "Devanagari", "ask_title": True},
	{"name": "law", "kind": "theorem", "word": "Rule", "numbering": "chapter", "theorem_style": "definition"},
	{"name": "summary", "kind": "box", "word": "Summary", "colour": "green!50!black", "style": "\\sffamily"},
	{"name": "tip", "kind": "box", "ask_title": True},
	{"name": "mine", "kind": "own", "begin": "\\par\\textbf{#1}:", "end": "\\par", "ask_title": True, "packages": ["enumitem", "changepage"]},
]
assert envdef.name_problem("rule") and envdef.name_problem("quote") and envdef.name_problem("x1") and envdef.name_problem("abc", "\\newcommand{\\abc}{}")
assert envdef.name_problem("note") is None and envdef.name_problem("lemma") is None
text = base
for s in specs:
	new, added = envdef.apply(text, s)
	assert new is not None, (s["name"], added)
	text = new
	print(s["name"], "added", added)
assert envdef.defined_environments(text) == [s["name"] for s in specs], envdef.defined_environments(text)
assert envdef.apply(text, specs[0])[1] == "exists"
# definitions stay before hyperref
assert text.index("\\newtheorem") < text.index("\\usepackage{hyperref}")
assert "\\usepackage[breakable]{tcolorbox}" in text, text
# replace keeps one definition and removes the old \theoremstyle line
t2, _a = envdef.apply(text, dict(specs[2], word="Law", theorem_style="plain"), replace=True)
assert t2.count("\\newtheorem") == 1 and "{Law}" in t2 and t2.count("\\theoremstyle") == 1, t2
t3, _a = envdef.apply(t2, dict(specs[1], font="Nirmala Text"), replace=True)
assert t3.count("lbenvfontshloka{") == 0 or t3.count("\\newfontfamily\\lbenvfontshloka") == 1, t3
assert t3.count("\\newfontfamily\\lbenvfontshloka") == 1
text = t3

# theorem-like setup for Insert, Environment
s = envdef.setup_for("lemma", text)
assert s and s["kind"] == "theorem"
text, _a = envdef.apply(text, s)
assert envdef.setup_for("lemma", text) is None

tables = []
for lines in ("grid", "booktabs", "none"):
	for align in ("c", "l", "X"):
		for long in (False, True):
			code, pk = snippets.table_code(3, 3, True, lines, align, long, "Cap %s %s %s" % (lines, align, long), "tab:%s%s%d" % (lines, align, long))
			tables.append(code.replace(snippets.CURSOR, "A"))
			for p, o in pk:
				text = pkgedit.set_package(text, p, o)[0]
body = []
for sp in specs + [{"name": "lemma"}]:
	u = envdef.usage(sp, "Text ಕನ್ನಡ ಪಠ್ಯ संस्कृतम्").replace("{Title}", "{Title}")
	body.append(u)
body.append("\\begin{mine}{X}\\begin{adjustwidth}{1cm}{1cm}text\\end{adjustwidth}\\end{mine}\n")
body += tables
text = text.replace("BODY", "\\chapter{One}\n" + "\n".join(body))
src = os.path.join(OUT, "env.tex")
open(src, "w", encoding="utf-8").write(text)

# Document settings round trip keeps every definition
res = importer.options_from_text(text, src)
pre = P.build_preamble(res.options)
for name in envdef.defined_environments(text):
	assert name in envdef.defined_environments(pre), (name, pre)
for p in ("booktabs", "tabularx", "longtable", "array", "tcolorbox", "amsthm", "xcolor", "setspace", "enumitem", "changepage"):
	assert p in pkgedit.used_names(pre), (p, pre)
rt = pre + text[text.index("\\begin{document}"):]
src2 = os.path.join(OUT, "env_rt.tex")
open(src2, "w", encoding="utf-8").write(rt)

from latexBuilder import builder as _b  # noqa
xe = _b.find_tool("xelatex") or "xelatex"
ok = True
for f in (src, src2):
	for _ in range(2):
		r = subprocess.run([xe, "-interaction=nonstopmode", "-halt-on-error", os.path.basename(f)], cwd=OUT, capture_output=True, text=True, encoding="utf-8", errors="replace")
	pdf = f[:-4] + ".pdf"
	good = r.returncode == 0 and os.path.isfile(pdf)
	print(os.path.basename(f), "build", "OK" if good else "FAILED")
	if not good:
		ok = False
		print(r.stdout[-3000:])
print("RESULT:", "ALL OK" if ok else "FAILED")
