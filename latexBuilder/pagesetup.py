# -*- coding: utf-8 -*-
"""What a page setup means, in words: paper, margins, the text area, lines per page and letters per line,
ready-made page setups, and guidance on fonts and sizes. For people who cannot look at the page. No wx imports."""

import re

# paper sizes in cm (portrait)
PAPER_CM = {
	"a4paper": (21.0, 29.7), "a5paper": (14.8, 21.0), "a3paper": (29.7, 42.0), "a6paper": (10.5, 14.8),
	"b5paper": (17.6, 25.0), "b4paper": (25.0, 35.3), "letterpaper": (21.59, 27.94), "legalpaper": (21.59, 35.56),
	"executivepaper": (18.415, 26.67),
}

UNITS_CM = {"cm": 1.0, "mm": 0.1, "in": 2.54, "pt": 2.54 / 72.27, "bp": 2.54 / 72, "pc": 12 * 2.54 / 72.27, "dd": 0.0376, "cc": 0.4512, "sp": 2.54 / 72.27 / 65536}
LENGTH_RE = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+))\s*(cm|mm|in|pt|bp|pc|dd|cc|sp|em|ex)?\s*$")

CLASS_LABELS = {
	"article": "Article: a paper, essay or short report; no chapters, sections are the largest headings",
	"report": "Report: a thesis, dissertation or long report; chapters, printed on one side",
	"book": "Book: chapters that start on a right-hand page, printed on both sides",
}

FONT_SIZE_LABELS = {
	"8": "8 points: very small, only for handouts",
	"9": "9 points: small",
	"10": "10 points: compact, for journals and two-column papers",
	"11": "11 points: comfortable, for many books and articles",
	"12": "12 points: the usual size for theses, reports and most documents (recommended)",
	"14": "14 points: large and easy to read",
	"17": "17 points: large print, for readers with low vision",
	"20": "20 points: very large print",
}

# point size of \scriptsize, \footnotesize, \small, \normalsize, \large and the line distance, by text size
_SIZE_TABLE = {
	10: {"scriptsize": 7, "footnotesize": 8, "small": 9, "normalsize": 10, "large": 12, "skip": 12},
	11: {"scriptsize": 8, "footnotesize": 9, "small": 10, "normalsize": 11, "large": 12, "skip": 13.6},
	12: {"scriptsize": 8, "footnotesize": 10, "small": 11, "normalsize": 12, "large": 14.4, "skip": 14.5},
}
_EXT_SKIP = {8: 9.5, 9: 11, 14: 17, 17: 22, 20: 25}


def text_size(fontsize):
	try:
		return int(re.sub(r"[^0-9]", "", str(fontsize)) or 12)
	except ValueError:
		return 12


def size_points(fontsize, name):
	"""Points of the LaTeX size ``name`` (footnotesize, small ...) with the text size ``fontsize``."""
	n = text_size(fontsize)
	if n in _SIZE_TABLE:
		return _SIZE_TABLE[n][name]
	steps = {"scriptsize": 0.7, "footnotesize": 0.8, "small": 0.9, "normalsize": 1.0, "large": 1.2}
	return round(n * steps[name])


def baselineskip(fontsize):
	n = text_size(fontsize)
	if n in _SIZE_TABLE:
		return _SIZE_TABLE[n]["skip"]
	return _EXT_SKIP.get(n, n * 1.2)


def _pt(v):
	return ("%.1f" % v).rstrip("0").rstrip(".")


def note_size_labels(fontsize):
	"""The choices for the size of footnote and endnote text, with their points for this text size."""
	n = text_size(fontsize)
	about = "" if n in _SIZE_TABLE else "about "

	def p(name):
		return about + _pt(size_points(n, name))
	return [
		("", "Default: small, %s points with %s-point text (the usual size)" % (p("footnotesize"), n)),
		("scriptsize", "Very small, %s points" % p("scriptsize")),
		("footnotesize", "Small, %s points" % p("footnotesize")),
		("small", "A little smaller than the text, %s points" % p("small")),
		("normalsize", "Same size as the text, %s points" % p("normalsize")),
		("large", "Larger than the text, %s points" % p("large")),
	]


def length_cm(value, fontsize=12):
	"""A LaTeX length such as 2.5cm, 1in, 25mm or 12pt in cm; a plain number counts as cm. None when it is not a length."""
	m = LENGTH_RE.match(str(value or ""))
	if not m:
		return None
	num = float(m.group(1))
	unit = m.group(2) or "cm"
	if unit in ("em", "ex"):
		pt = text_size(fontsize) * (1.0 if unit == "em" else 0.45)
		return num * pt * UNITS_CM["pt"]
	return num * UNITS_CM[unit]


def length_problem(value, what):
	"""A sentence when ``value`` is not empty and not a length, else None."""
	v = str(value or "").strip()
	if not v or length_cm(v) is not None:
		return None
	return "%s: \"%s\" is not a length. Type a number with cm, mm or in, for example 2.5cm or 1in (a number alone counts as cm)." % (what, v)


def _cm(v):
	return ("%.1f" % v).rstrip("0").rstrip(".")


def _in(v):
	return ("%.2f" % (v / 2.54)).rstrip("0").rstrip(".")


def paper_size(o):
	"""(width, height) of the paper in cm, after the orientation, or None for a custom size that cannot be read."""
	if o.get("paper") == "custom":
		w = length_cm(o.get("paper_width") or "21cm")
		h = length_cm(o.get("paper_height") or "29.7cm")
		if not w or not h:
			return None
	else:
		w, h = PAPER_CM.get(o.get("paper"), PAPER_CM["a4paper"])
	if o.get("orientation") == "landscape":
		w, h = h, w
	return w, h


def margins(o, paper):
	"""(top, bottom, left or inner, right or outer, how) in cm; how says where the numbers come from."""
	w, h = paper
	if not o.get("use_geometry", True) and not str(o.get("geometry_raw", "")).strip():
		# the class's own page: the text block is about 55 to 65 per cent of the paper width
		side = w * 0.2
		return 2.5, 3.5, side, side, "estimate"
	if str(o.get("geometry_raw", "")).strip():
		return None
	size = o.get("fontsize", 12)
	every = length_cm(o.get("margin_all"), size) if str(o.get("margin_all", "")).strip() else None
	vals = []
	for key, default in (("margin_top", h * 0.15), ("margin_bottom", h * 0.15), ("margin_left", w * 0.15), ("margin_right", w * 0.15)):
		t = str(o.get(key, "")).strip()
		v = length_cm(t, size) if t else None
		if v is None:
			v = every if every is not None else default
		vals.append(v)
	return vals[0], vals[1], vals[2], vals[3], "set"


def page_summary(o):
	"""(lines of text describing the page, problems) for the settings ``o`` (normalized options)."""
	lines, problems = [], []
	paper = paper_size(o)
	if paper is None:
		problems.append("The custom paper width or height is not a length (type for example 15cm and 23cm).")
		return lines, problems
	w, h = paper
	name = {"custom": "Custom paper"}.get(o.get("paper"), "")
	if not name:
		from . import project
		name = project.PAPER_LABELS.get(o.get("paper"), "").split(",")[0] or "Paper"
	lines.append("Paper: %s, %s by %s cm (%s by %s inches), %s." % (name, _cm(w), _cm(h), _in(w), _in(h),
		"landscape (wider than high)" if o.get("orientation") == "landscape" else "portrait (higher than wide)"))
	two = bool(o.get("twoside"))
	if two:
		lines.append("Printed on both sides: left and right pages mirror each other, so the left margin is the inner one, next to the binding.")
	else:
		lines.append("Printed on one side: every page has the same margins.")
	m = margins(o, paper)
	if m is None:
		lines.append("The page is set by geometry options written by hand, so it is not described here.")
		return lines, problems
	top, bottom, left, right, how = m
	bind = length_cm(o.get("bindingoffset"), o.get("fontsize")) or 0.0
	inner, outer = ("inner", "outer") if two else ("left", "right")
	if how == "estimate":
		lines.append("Margins: LaTeX's own, wide margins (page size and margins are not set; the numbers below are estimates).")
	else:
		lines.append("Margins: top %s cm, bottom %s cm, %s %s cm, %s %s cm%s." % (_cm(top), _cm(bottom), inner, _cm(left), outer, _cm(right),
			(", and %s cm more on the %s side for the binding" % (_cm(bind), inner)) if bind else ""))
	tw = w - left - right - bind
	th = h - top - bottom
	if tw <= 0 or th <= 0:
		problems.append("The margins are larger than the paper: the text area would be %s by %s cm. Make the margins smaller." % (_cm(tw), _cm(th)))
		return lines, problems
	lines.append("Text area: %s cm wide and %s cm high (%d%% of the paper width)." % (_cm(tw), _cm(th), round(100 * tw / w)))
	size = text_size(o.get("fontsize", 12))
	try:
		stretch = float(str(o.get("spacing") or "1").strip())
	except ValueError:
		stretch = 1.0
	skip_pt = baselineskip(size) * stretch
	pt_cm = UNITS_CM["pt"]
	n_lines = max(1, int((th / pt_cm - size) / skip_pt) + 1)
	cols = 2 if str(o.get("columns")) == "2" else 1
	col_w = tw
	if cols == 2:
		sep = length_cm(o.get("columnsep"), size) if str(o.get("columnsep", "")).strip() else 10 * pt_cm
		col_w = (tw - sep) / 2
	letters = int(col_w / pt_cm / (0.5 * size))
	spacing = "" if stretch == 1 else ", line spacing %g" % stretch
	lines.append("Text: %d points%s; about %d lines on a full page%s." % (size, spacing, n_lines, " in each of the two columns" if cols == 2 else ""))
	lines.append("A line holds about %d letters of English text%s; text in Indian scripts fits fewer letters." % (letters, " (each column)" if cols == 2 else ""))
	fn = o.get("fn_size") or "footnotesize"
	lines.append("Footnotes: %s%s points." % ("" if size in _SIZE_TABLE else "about ", _pt(size_points(size, fn))))
	# advice
	if how == "set" and min(top, bottom, left, right) < 1.0:
		problems.append("A margin is under 1 cm. Many printers cannot print that close to the edge, and the text may be cut off.")
	if letters > 95:
		problems.append("The lines are long (more than about 90 letters), which is tiring to read. Wider margins, a larger text size or two columns make them shorter.")
	elif letters < 35 and cols == 1:
		problems.append("The lines are short (under about 35 letters), so many words will be broken with hyphens. Smaller margins or a smaller text size give longer lines.")
	if o.get("documentclass") == "book" and not two:
		lines.append("This book is printed on one side (two-sided printing is off on the Document tab).")
	return lines, problems


def describe_page(o):
	lines, problems = page_summary(o)
	out = list(lines)
	if problems:
		out.append("")
		out.append("Worth checking:")
		out += ["- " + p for p in problems]
	return "\n".join(out)


# ready-made page setups: label, settings (missing settings stay as they are)
PRESETS = [
	("Keep the settings as they are", None),
	("Thesis or dissertation: A4, 2.5 cm margins, 3.5 cm on the left for binding, one-sided",
		{"paper": "a4paper", "orientation": "portrait", "twoside": False, "margin_all": "2.5cm", "margin_top": "", "margin_bottom": "",
			"margin_left": "3.5cm", "margin_right": "", "bindingoffset": ""}),
	("Report or article: A4, 2.5 cm margins on every side",
		{"paper": "a4paper", "orientation": "portrait", "margin_all": "2.5cm", "margin_top": "", "margin_bottom": "",
			"margin_left": "", "margin_right": "", "bindingoffset": ""}),
	("Compact: A4, 2 cm margins (more text on each page)",
		{"paper": "a4paper", "orientation": "portrait", "margin_all": "2cm", "margin_top": "", "margin_bottom": "",
			"margin_left": "", "margin_right": "", "bindingoffset": ""}),
	("Book, demy octavo: 14 by 21.6 cm (5.5 by 8.5 inches), two-sided, inner margin 2 cm, outer 1.5 cm",
		{"paper": "custom", "paper_width": "14cm", "paper_height": "21.6cm", "orientation": "portrait", "twoside": True,
			"margin_all": "", "margin_top": "2cm", "margin_bottom": "2cm", "margin_left": "2cm", "margin_right": "1.5cm", "bindingoffset": ""}),
	("Book, royal octavo: 15.6 by 23.4 cm (6.14 by 9.21 inches), two-sided, inner margin 2.2 cm, outer 1.8 cm",
		{"paper": "custom", "paper_width": "15.6cm", "paper_height": "23.4cm", "orientation": "portrait", "twoside": True,
			"margin_all": "", "margin_top": "2.2cm", "margin_bottom": "2.2cm", "margin_left": "2.2cm", "margin_right": "1.8cm", "bindingoffset": ""}),
	("Book, A5: 14.8 by 21 cm, two-sided, inner margin 2 cm, outer 1.5 cm",
		{"paper": "a5paper", "orientation": "portrait", "twoside": True,
			"margin_all": "", "margin_top": "2cm", "margin_bottom": "2cm", "margin_left": "2cm", "margin_right": "1.5cm", "bindingoffset": ""}),
	("US Letter with 1 inch (2.54 cm) margins",
		{"paper": "letterpaper", "orientation": "portrait", "margin_all": "1in", "margin_top": "", "margin_bottom": "",
			"margin_left": "", "margin_right": "", "bindingoffset": ""}),
	("Large print: A4, 2 cm margins, 17-point text, line spacing 1.25",
		{"paper": "a4paper", "orientation": "portrait", "margin_all": "2cm", "margin_top": "", "margin_bottom": "",
			"margin_left": "", "margin_right": "", "bindingoffset": "", "fontsize": "17", "spacing": "1.25"}),
	("Landscape A4 for wide tables: 2 cm margins",
		{"paper": "a4paper", "orientation": "landscape", "margin_all": "2cm", "margin_top": "", "margin_bottom": "",
			"margin_left": "", "margin_right": "", "bindingoffset": ""}),
]


# ------------------------------------------------------------------ fonts

FONT_NOTES = {
	"nirmala ui": "comes with Windows; every Indian script; plain modern letters; has bold but no italic",
	"tunga": "comes with Windows; Kannada; has bold",
	"mangal": "comes with Windows; Devanagari; plain letters",
	"kokila": "Windows Hindi supplemental font; Devanagari in book style; looks small, try 14 points or scale 1.15",
	"aparajita": "Windows Hindi supplemental font; Devanagari in book style; has italic",
	"utsaah": "Windows Hindi supplemental font; Devanagari, light and open",
	"sanskrit text": "Devanagari made for Sanskrit, with many conjunct letters",
	"latha": "comes with Windows; Tamil",
	"gautami": "comes with Windows; Telugu",
	"kartika": "comes with Windows; Malayalam",
	"vrinda": "comes with Windows; Bengali",
	"shruti": "comes with Windows; Gujarati",
	"raavi": "comes with Windows; Gurmukhi",
	"kalinga": "comes with Windows; Odia",
	"urdu typesetting": "comes with Windows; Urdu in Nastaliq style",
	"shobhika": "free; Devanagari for Sanskrit, with Vedic accents; has bold",
	"chandas": "free; Sanskrit with a very large set of conjunct letters",
	"siddhanta": "free; Sanskrit and Vedic texts",
	"sahitya": "free; Sanskrit in book style",
	"tiro devanagari sanskrit": "free; book style made for Sanskrit; has italic",
	"tiro devanagari hindi": "free; book style made for Hindi; has italic",
	"annapurna sil": "free; Devanagari for many languages, clear book style",
	"noto serif kannada": "free; Kannada in book style (serif); has bold",
	"noto sans kannada": "free; Kannada, plain letters; has bold",
	"noto serif devanagari": "free; Devanagari in book style (serif); has bold",
	"noto sans devanagari": "free; Devanagari, plain letters; has bold",
	"baloo tamma 2": "free; Kannada with rounded letters, good for headings",
	"lohit kannada": "free; Kannada, plain letters",
	"lohit devanagari": "free; Devanagari, plain letters",
	"times new roman": "comes with Windows; the classic book and thesis font for English",
	"cambria": "comes with Windows; book style, made for reading on paper and screen",
	"georgia": "comes with Windows; book style, large and easy to read",
	"calibri": "comes with Windows; plain letters, Word's usual font",
	"arial": "comes with Windows; plain letters",
	"segoe ui": "comes with Windows; plain letters",
	"latin modern roman": "LaTeX's own font (used when the main font is empty)",
	"tex gyre termes": "free; like Times, comes with MiKTeX",
	"libertinus serif": "free; book style, comes with MiKTeX",
}

ENGLISH_FONTS = ["Times New Roman", "Cambria", "Georgia", "Calibri", "Arial", "Segoe UI", "Latin Modern Roman", "TeX Gyre Termes", "Libertinus Serif"]


def font_note(name):
	return FONT_NOTES.get(str(name or "").strip().lower(), "")


def font_advice(o, installed, recommended):
	"""Advice on the font and the text size for the settings ``o``. ``installed``: font names on this computer;
	``recommended``: script -> suggested fonts (best first)."""
	from . import project
	info = project.LANG_BY_NAME.get(o.get("language"), project.LANG_INFO[0])
	lang, script, default = info[0], info[1], info[4]
	have = dict((f.lower(), f) for f in installed)
	out = []
	size = text_size(o.get("fontsize", 12))
	out.append("Text size")
	out.append("- Your text is %d points. %s." % (size, FONT_SIZE_LABELS.get(str(size), "").split(": ", 1)[-1].capitalize() or "A size of your own"))
	out.append("- 12 points is the usual size for theses, reports and most documents; 11 for books; 10 for journals and two-column papers; 14 or more for easy reading.")
	if script:
		out.append("- Indian scripts look smaller than English at the same size, because the letters carry signs above and below. "
			"For %s text 12 or 13 points is usual, and 14 is easier to read. Font scale (for example 1.1) makes only the font larger, "
			"while footnotes, headings and the line spacing keep following the text size." % lang)
	out.append("- Footnotes are set about 2 points smaller than the text by themselves (10 points with 12-point text). "
		"Their size can be changed on the Footnotes tab.")
	out.append("")
	out.append("Main font")
	cur = str(o.get("mainfont") or "").strip()
	if cur:
		state = "installed" if cur.lower() in have else "NOT found on this computer (the build will stop with a font error)"
		note = font_note(cur)
		out.append("- Chosen: %s, %s%s." % (cur, state, ("; " + note) if note else ""))
	else:
		out.append("- Empty: %s." % (("%s is used for %s" % (default, lang)) if default else "LaTeX's own font (Latin Modern) is used"))
	sug = [have[x.lower()] for x in recommended.get(script or "", ENGLISH_FONTS if not script else []) if x.lower() in have]
	if not script:
		sug = [have[x.lower()] for x in ENGLISH_FONTS if x.lower() in have]
	if sug:
		out.append("- Good fonts for %s on this computer:" % (lang if script else "English"))
		for f in sug[:8]:
			note = font_note(f)
			out.append("  - %s%s" % (f, (": " + note) if note else ""))
	elif script:
		out.append("- No font made for %s was found besides the Windows default. Free fonts such as Noto Serif %s can be installed from fonts.google.com." % (lang, script))
	out.append("- For a thesis or a book, a book-style font (serif, such as Noto Serif or Times New Roman) is easier to read on paper; plain fonts (sans-serif, such as Nirmala UI or Arial) suit screens and headings.")
	if script:
		out.append("- English words in %s text use the same main font when it has English letters (Nirmala UI and the Noto fonts do). "
			"Other languages get their own fonts with the Fonts for other scripts button." % lang)
	out.append("")
	out.append("Bold and italic")
	out.append("- Fonts without italic (Nirmala UI, Tunga, Mangal and most Indian fonts) are slanted for \\emph and \\textit when Fake italic is auto.")
	out.append("- Fake bold is only needed for a font that has no bold of its own.")
	return "\n".join(out)
