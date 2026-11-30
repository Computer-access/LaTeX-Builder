# -*- coding: utf-8 -*-
"""Random Document Settings -> preamble -> read back -> preamble must be the same (Apply twice changes nothing)."""
import random
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from latexBuilder import importer, scripts, project as P  # noqa

R = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
LANGS = [l for l in P.LANGUAGES if not l.startswith("Urdu")]
CHOICES = {
	"documentclass": P.CLASSES, "fontsize": P.FONT_SIZES, "twoside": [True, False], "toc": [True, False],
	"maketitle": [True, False], "title": ["", "Book"], "author": ["", "Me"], "date": ["\\today", "", "2025"],
	"language": LANGS, "use_polyglossia": [True, False], "native_digits": [True, False],
	"digit_places": [None, ["page"], ["sections", "notes"], ["floats", "equations", "date"], ["other", "lists"]],
	"other_languages": [[], ["Sanskrit"], ["English"], ["Kannada", "Sanskrit"], ["Tamil"]],
	"pdf_lang": [True, False], "mainfont": ["", "Nirmala UI"], "sansfont": ["", "Arial"], "monofont": ["", "Consolas"],
	"font_scale": ["1", "1.1"], "fake_bold": ["", "2"], "fake_italic": ["auto", "", "0.2"], "letterspace": ["", "2"],
	"paper": P.PAPERS, "orientation": P.ORIENTATIONS, "columns": ["1", "2"], "columnsep": ["", "1cm"], "columnrule": [True, False],
	"margin_all": ["2.5cm", ""], "margin_top": ["", "3cm"], "margin_left": ["", "2cm"], "bindingoffset": ["", "5mm"],
	"spacing": ["1", "1.5", "2", "1.15"], "parindent": ["", "0pt", "1.5em"], "parskip": ["", "6pt"],
	"pagenumbering": P.PAGE_NUMBERINGS, "firstpage": ["", "5"],
	"amsmath": [True, False], "graphicx": [True, False], "hyperref": [True, False], "legacy_fonts": [True, False],
	"titlepage_template": [t[0] for t in P.TITLEPAGE_TEMPLATES], "tp_subtitle": ["", "Sub"],
	"fn_numbering": [x[0] for x in P.FN_NUMBERINGS], "fn_style": [x[0] for x in P.NOTE_STYLES], "fn_size": [x[0] for x in P.NOTE_SIZES],
	"fn_layout": [x[0] for x in P.FN_LAYOUTS], "fn_rule": [True, False], "fn_bottom": [True, False], "fn_sep": ["", "2pt"],
	"en_use": [True, False], "en_style": [x[0] for x in P.EN_STYLES], "en_numbering": [x[0] for x in P.EN_NUMBERINGS],
	"extra_preamble": ["", "\\newcommand{\\x}{y}"],
}
N = int(sys.argv[2]) if len(sys.argv) > 2 else 300
bad = 0
seen = set()
for i in range(N):
	o = dict((k, R.choice(v)) for k, v in CHOICES.items())
	o = P.normalize_options(o)
	try:
		pre = P.build_preamble(o)
		text = pre + "\\begin{document}\n" + "\n".join(P.body_start(o)) + "\nx\n\\end{document}\n"
		r = importer.options_from_text(text, "f.tex").options
		pre2 = P.build_preamble(r)
	except Exception as exc:
		import traceback
		sig = ("exc", str(exc))
		if sig not in seen:
			seen.add(sig)
			print("#%d EXCEPTION %s\n%s" % (i, exc, traceback.format_exc()[-800:]))
		bad += 1
		continue
	if pre2 != pre:
		import difflib
		d = [l for l in difflib.unified_diff(pre.splitlines(), pre2.splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("---", "+++")]
		sig = tuple(sorted(set(l[:40] for l in d)))
		bad += 1
		if sig not in seen:
			seen.add(sig)
			diffo = dict((k, o[k]) for k in CHOICES if o.get(k) != r.get(k))
			print("#%d DIFF (options read back differently: %s)\n%s\n" % (i, diffo, "\n".join(d[:12])))
print("RESULT: %d of %d differ, %d kinds" % (bad, N, len(seen)))
