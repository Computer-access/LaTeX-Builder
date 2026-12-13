# -*- coding: utf-8 -*-
"""Projects and LaTeX skeleton generation.

A project is simply a main .tex file (the one with \\documentclass) and the files it brings in with
\\input, \\include and \\subfile. Nothing else is stored: the main file is the project.
"""

import io
import json
import os
import re

from . import pkgedit
from . import scripts
from . import structure

CLASSES = ["article", "report", "book"]
FONT_SIZES = ["8", "9", "10", "11", "12", "14", "17", "20"]
PAPERS = ["a4paper", "a5paper", "a3paper", "a6paper", "b5paper", "b4paper", "letterpaper", "legalpaper", "executivepaper", "custom"]
PAPER_LABELS = {
	"a4paper": "A4, 21 by 29.7 cm (8.27 by 11.69 inches): the usual paper in India and most countries",
	"a5paper": "A5, 14.8 by 21 cm (half of A4): small books and booklets",
	"a3paper": "A3, 29.7 by 42 cm (twice A4): posters and charts",
	"a6paper": "A6, 10.5 by 14.8 cm: pocket books and cards",
	"b5paper": "B5, 17.6 by 25 cm: books and journals",
	"b4paper": "B4, 25 by 35.3 cm: large printing",
	"letterpaper": "US Letter, 21.6 by 27.9 cm (8.5 by 11 inches): the usual paper in the USA and Canada",
	"legalpaper": "US Legal, 21.6 by 35.6 cm (8.5 by 14 inches)",
	"executivepaper": "Executive, 18.4 by 26.7 cm (7.25 by 10.5 inches)",
	"custom": "Custom size: type the width and height below (for book sizes such as 14 by 21.6 cm)",
}
ORIENTATIONS = ["portrait", "landscape"]
ENGINES = ["auto", "pdflatex", "xelatex", "lualatex"]
LINE_SPACINGS = ["1", "1.15", "1.25", "1.5", "2"]
PAGE_NUMBERINGS = ["arabic", "roman", "Roman", "alph", "Alph", "none"]
PAGE_NUMBERING_LABELS = {
	"arabic": "1, 2, 3", "roman": "i, ii, iii", "Roman": "I, II, III",
	"alph": "a, b, c", "Alph": "A, B, C", "none": "No page numbers",
}

# language -> (script for fontspec, polyglossia name or None, value of polyglossia's numerals= option for
# native digits or None, default font). Only languages that polyglossia really has get a polyglossia
# name, and only those whose module has a numerals option get one (anything else stops the build).
LANG_INFO = [
	("English", None, "english", None, ""),
	("Kannada", "Kannada", "kannada", "kannada", "Nirmala UI"),
	("Hindi", "Devanagari", "hindi", "devanagari", "Nirmala UI"),
	("Sanskrit", "Devanagari", "sanskrit", "devanagari", "Nirmala UI"),
	("Marathi", "Devanagari", "marathi", "devanagari", "Nirmala UI"),
	("Nepali", "Devanagari", None, None, "Nirmala UI"),
	("Konkani (Devanagari script)", "Devanagari", None, None, "Nirmala UI"),
	("Tamil", "Tamil", "tamil", None, "Nirmala UI"),
	("Telugu", "Telugu", "telugu", None, "Nirmala UI"),
	("Malayalam", "Malayalam", "malayalam", None, "Nirmala UI"),
	("Bengali", "Bengali", "bengali", "bengali", "Nirmala UI"),
	("Assamese", "Bengali", None, None, "Nirmala UI"),
	("Gujarati", "Gujarati", None, None, "Nirmala UI"),
	("Punjabi (Gurmukhi)", "Gurmukhi", "punjabi", "gurmukhi", "Nirmala UI"),
	("Odia", "Oriya", "odia", "odia", "Nirmala UI"),
	("Urdu (right to left, experimental)", "Arabic", "urdu", None, "Urdu Typesetting"),
]
LANG_CODES = {
	"Kannada": "kn-IN", "Hindi": "hi-IN", "Sanskrit": "sa-IN", "Marathi": "mr-IN", "Nepali": "ne-NP",
	"Konkani (Devanagari script)": "kok-IN", "Tamil": "ta-IN", "Telugu": "te-IN", "Malayalam": "ml-IN",
	"Bengali": "bn-IN", "Assamese": "as-IN", "Gujarati": "gu-IN", "Punjabi (Gurmukhi)": "pa-IN",
	"Odia": "or-IN", "Urdu (right to left, experimental)": "ur-IN",
}
LANGUAGES = [l[0] for l in LANG_INFO]
DIGIT_ZERO = scripts.DIGIT_ZERO
# the block written for Indian languages by Document settings (see indic.py)
INDIC_BLOCK_RE = re.compile(r"^[ \t]*% =+ Indian language setup \(LaTeX Builder[^\n]*\n.*?^[ \t]*% =+ end of the Indian language setup =+[ \t]*(?:\n|$)", re.M | re.S)
LANG_BY_NAME = dict((l[0], l) for l in LANG_INFO)

DEFAULT_OPTIONS = {
	# document
	"documentclass": "article", "title": "", "author": "", "date": "\\today",
	"maketitle": True, "toc": False, "twoside": False, "columns": "1", "columnsep": "", "columnrule": False,
	# language and fonts
	"language": "English", "use_polyglossia": True, "native_digits": False, "digit_places": None,
	"other_languages": [], "other_fonts": {}, "pdf_lang": True,
	"mainfont": "", "sansfont": "", "monofont": "", "fontsize": "12", "font_scale": "1",
	"fake_bold": "", "fake_italic": "auto", "letterspace": "",
	"bold_font": "", "italic_font": "", "bolditalic_font": "",
	# page
	"paper": "a4paper", "orientation": "portrait", "paper_width": "", "paper_height": "",
	"margin_all": "2.5cm", "margin_top": "", "margin_bottom": "", "margin_left": "", "margin_right": "",
	"bindingoffset": "", "headsep": "", "footskip": "",
	# text layout
	"spacing": "1", "parindent": "", "parskip": "", "pagenumbering": "arabic", "firstpage": "",
	# packages
	"amsmath": True, "graphicx": True, "hyperref": True, "extra_preamble": "",
	# contents, chapters, verses, quotations, tables (structure.py)
	**structure.DEFAULTS,
	# advanced (set by the importer)
	"class_extra": "", "class_line": "", "use_geometry": True, "geometry_raw": "",
	"script_fontfamily": True, "legacy_fonts": True,
	# title page design
	"titlepage_template": "standard", "tp_subtitle": "", "tp_institution": "", "tp_department": "", "tp_extra": "", "tp_logo": "",
	# footnotes
	"fn_numbering": "continuous", "fn_style": "arabic", "fn_size": "", "fn_font": "", "fn_layout": "standard",
	"fn_rule": True, "fn_bottom": False, "fn_sep": "",
	# endnotes
	"en_use": False, "en_title": "", "en_size": "", "en_style": "arabic", "en_numbering": "continuous", "en_auto": True,
}

TITLEPAGE_TEMPLATES = [
	("standard", "Standard: title, author and date at the top, text follows on the same page"),
	("centered", "Centered: title page on its own page, everything centered"),
	("book", "Book cover: title between two rules, author, publisher and year at the bottom"),
	("thesis", "Thesis or report: institution, department, title between rules, degree line, author"),
	("left", "Minimal: left aligned with a short rule"),
	("boxed", "Boxed: title, author and date inside a frame"),
]
FN_NUMBERINGS = [
	("continuous", "Continue through the whole document"),
	("page", "Restart on every page"),
	("chapter", "Restart in every chapter (in articles: every section)"),
	("section", "Restart in every section"),
]
EN_NUMBERINGS = [FN_NUMBERINGS[0], FN_NUMBERINGS[2], FN_NUMBERINGS[3]]
NOTE_STYLES = [
	("arabic", "Numbers: 1, 2, 3"), ("roman", "Small roman: i, ii, iii"), ("Roman", "Capital roman: I, II, III"),
	("alph", "Letters: a, b, c"), ("Alph", "Capital letters: A, B, C"),
	("fnsymbol", "Symbols: * and dagger, double dagger, section, paragraph... (nine symbols; best with restart on every page)"),
]
# the endnotes package cannot number with symbols (\fnsymbol overflows TeX's input stack)
EN_STYLES = [s for s in NOTE_STYLES if s[0] != "fnsymbol"]
NOTE_SIZES = [
	("", "Default (small)"), ("scriptsize", "Very small"), ("footnotesize", "Small"), ("small", "A little smaller than the text"),
	("normalsize", "Same size as the text"), ("large", "Larger than the text"),
]
FN_LAYOUTS = [
	("standard", "Standard: first line indented"),
	("hang", "Hanging: the lines after the first are indented under the text"),
	("flushmargin", "Flush with the margin, no indent"),
	("dot", "Number not raised, with a dot: 1. Text"),
	("bracket", "Number in brackets: [1] Text"),
]
# the note text for the two layouts that write the number themselves
FN_MARK_LINES = {
	"dot": "\\makeatletter\\renewcommand\\@makefntext[1]{\\parindent1em\\noindent\\hbox to 1.8em{\\@thefnmark.\\hss}#1}\\makeatother",
	"bracket": "\\makeatletter\\renewcommand\\@makefntext[1]{\\parindent1em\\noindent\\hbox to 2.2em{[\\@thefnmark]\\hss}#1}\\makeatother",
}


def normalize_options(opts):
	"""Merge with defaults and migrate options saved by version 1.0."""
	src = dict(opts or {})
	o = dict(DEFAULT_OPTIONS)
	o.update(src)
	if "margin" in src and "margin_all" not in src:
		o["margin_all"] = src["margin"]
	o.pop("margin", None)
	o["fontsize"] = re.sub(r"[^0-9]", "", str(o.get("fontsize", "12"))) or "12"
	lang = str(o.get("language", "English"))
	if lang not in LANG_BY_NAME:
		lang = next((n for n in LANGUAGES if lang.lower().startswith(n.split(" ")[0].lower())), "English")
	o["language"] = lang
	if o.get("paper") not in PAPERS:
		o["paper"] = "a4paper"
	others = o.get("other_languages") or []
	if isinstance(others, str):
		others = [x.strip() for x in others.split(",")]
	o["other_languages"] = [x for x in others if x in LANG_BY_NAME and x != lang]
	o["other_fonts"] = dict(o.get("other_fonts") or {})
	if o.get("en_style") not in [s[0] for s in EN_STYLES]:
		o["en_style"] = "arabic"
	places = o.get("digit_places")
	o["digit_places"] = list(scripts.PLACE_KEYS) if not isinstance(places, (list, tuple)) else [k for k in scripts.PLACE_KEYS if k in places]
	# a length typed as a plain number ("1.2") is not valid LaTeX: give it the usual unit
	for keys, unit in ((DIM_CM, "cm"), (("parindent",), "em"), (("parskip", "fn_sep"), "pt")):
		for k in keys:
			o[k] = with_unit(o.get(k, ""), unit)
	structure.normalize(o)
	return o


DIM_CM = ("margin_all", "margin_top", "margin_bottom", "margin_left", "margin_right", "bindingoffset", "headsep",
	"footskip", "paper_width", "paper_height", "columnsep")


def with_unit(value, unit):
	"""'1.2' -> '1.2cm'; values with a unit, other text and '' are left as they are."""
	v = str(value or "").strip()
	if re.match(r"^[+-]?(\d+\.?\d*|\.\d+)$", v):
		return "0pt" if float(v) == 0 else v + unit
	return v


def language_info(o):
	return LANG_BY_NAME.get(normalize_options(o)["language"], LANG_INFO[0])


def needs_xelatex(opts):
	o = normalize_options(opts)
	return o["language"] != "English" or bool(o["other_languages"]) or bool(o["mainfont"].strip() or o["sansfont"].strip() or o["monofont"].strip() or o["fn_font"].strip())


is_kannada = needs_xelatex  # old name kept for compatibility


def _size_and_class(o):
	n = int(o["fontsize"])
	base = o["documentclass"]
	if n in (10, 11, 12):
		return base, n
	allowed = [8, 9, 10, 11, 12, 14, 17, 20]
	n = min(allowed, key=lambda a: abs(a - n))
	if n in (10, 11, 12):
		return base, n
	return "ext" + base, n


def _num(v):
	v = str(v).strip()
	return v if v and v not in ("1", "1.0") else ""


def fake_slant_value(o, font):
	"""The AutoFakeSlant value for ``font``: "auto" slants only fonts that have no italic (AutoFakeSlant
	would replace a real italic too)."""
	v = str(o.get("fake_italic", "")).strip()
	if v == "auto":
		return "0.2" if font and scripts.has_italic(font) is not True else ""
	return v


def _fontspec_options(o, script, full, font=""):
	opts = []
	if script:
		opts.append("Script=%s" % script)
	if _num(o.get("font_scale")):
		opts.append("Scale=%s" % o["font_scale"].strip())
	if full:
		if str(o.get("fake_bold", "")).strip():
			opts.append("AutoFakeBold=%s" % o["fake_bold"].strip())
		slant = fake_slant_value(o, font)
		if slant:
			opts.append("AutoFakeSlant=%s" % slant)
		if str(o.get("letterspace", "")).strip():
			opts.append("LetterSpace=%s" % o["letterspace"].strip())
		for key, name in (("bold_font", "BoldFont"), ("italic_font", "ItalicFont"), ("bolditalic_font", "BoldItalicFont")):
			if str(o.get(key, "")).strip():
				opts.append("%s={%s}" % (name, o[key].strip()))
	return "[%s]" % ",".join(opts) if opts else ""


def _geometry(o):
	if o.get("geometry_raw", "").strip():
		return o["geometry_raw"].strip()
	opts = []
	if o["paper"] == "custom":
		w, h = o["paper_width"].strip() or "21cm", o["paper_height"].strip() or "29.7cm"
		opts += ["paperwidth=%s" % w, "paperheight=%s" % h]
	else:
		opts.append(o["paper"])
	if o["orientation"] == "landscape":
		opts.append("landscape")
	uniform = o["margin_all"].strip()
	if uniform:
		opts.append("margin=%s" % uniform)
	left, right = ("inner", "outer") if o["twoside"] else ("left", "right")
	for key, name in (("margin_top", "top"), ("margin_bottom", "bottom"), ("margin_left", left), ("margin_right", right),
					("bindingoffset", "bindingoffset"), ("headsep", "headsep"), ("footskip", "footskip")):
		if o[key].strip():
			opts.append("%s=%s" % (name, o[key].strip()))
	hh = _head_height(o)
	if hh:
		opts.append("headheight=%dpt" % hh)
	return "\\usepackage[%s]{geometry}" % ",".join(opts)


def _head_height(o):
	r"""Room for the page header: Indian scripts (with their top line and vowel signs) and scaled fonts are taller
	than the 12pt LaTeX keeps, which gives Overfull \vbox on every page. 0 when the default is enough."""
	try:
		scale = float(str(o.get("font_scale") or "1").strip())
	except ValueError:
		scale = 1.0
	indian = o.get("language", "English") != "English" or bool(o.get("other_languages"))
	if o.get("language", "English") == "English" and not any(str(o.get(k, "")).strip() for k in ("mainfont", "sansfont", "monofont")):
		scale = 1.0  # the scale is written only with a font of its own; without one it changes nothing
	if not indian and scale <= 1.0:
		return 0
	size = int(re.sub(r"[^0-9]", "", str(o.get("fontsize", "12"))) or 12)
	return int(size * scale * (1.4 if indian else 1.25) + 0.999)


def _lines(text):
	return [l.strip() for l in str(text).replace("\r", "").split("\n") if l.strip()]


def titlepage_code(opts):
	"""LaTeX for the chosen title page design, or None for the standard \\maketitle."""
	o = normalize_options(opts)
	t = o["titlepage_template"]
	if t == "standard":
		return None
	title, sub, author, date = o["title"], o["tp_subtitle"].strip(), o["author"], o["date"].strip()
	inst, dept = o["tp_institution"].strip(), o["tp_department"].strip()
	extra = " \\\\\n".join(_lines(o["tp_extra"]))
	logo = o["tp_logo"].strip().replace("\\", "/")
	L = ["\\begin{titlepage}"]

	def add(*x):
		L.extend(x)

	logo_line = "\\includegraphics[height=3cm]{%s}\\par\\vspace{1cm}" % logo if logo else ""
	if t == "centered":
		add("\\centering")
		if logo_line:
			add("\\vspace*{1cm}", logo_line)
		add("\\vspace*{\\fill}", "{\\Huge\\bfseries %s\\par}" % title)
		if sub:
			add("\\vspace{0.6cm}", "{\\Large %s\\par}" % sub)
		if author:
			add("\\vspace{1.5cm}", "{\\Large %s\\par}" % author)
		if date:
			add("\\vspace{0.5cm}", "{\\large %s\\par}" % date)
		add("\\vspace*{\\fill}")
		for part in (inst, dept, extra):
			if part:
				add("{\\large %s\\par}" % part)
	elif t == "book":
		add("\\centering", "\\vspace*{2cm}", "\\rule{\\textwidth}{1.5pt}\\par", "\\vspace{0.8cm}",
			"{\\fontsize{34}{40}\\selectfont\\bfseries %s\\par}" % title)
		if sub:
			add("\\vspace{0.4cm}", "{\\LARGE\\itshape %s\\par}" % sub)
		add("\\vspace{0.8cm}", "\\rule{\\textwidth}{1.5pt}\\par")
		if author:
			add("\\vspace{2cm}", "{\\Huge %s\\par}" % author)
		add("\\vfill")
		for part in (inst, dept, extra, date):
			if part:
				add("{\\Large %s\\par}" % part)
	elif t == "thesis":
		add("\\centering")
		if logo_line:
			add(logo_line)
		if inst:
			add("{\\Large\\scshape %s\\par}" % inst, "\\vspace{0.3cm}")
		if dept:
			add("{\\large %s\\par}" % dept)
		add("\\vspace{2cm}", "\\rule{\\textwidth}{0.8pt}\\par", "\\vspace{0.4cm}", "{\\huge\\bfseries %s\\par}" % title)
		if sub:
			add("\\vspace{0.2cm}", "{\\Large %s\\par}" % sub)
		add("\\rule{\\textwidth}{0.8pt}\\par")
		if extra:
			add("\\vspace{1.5cm}", "{\\large %s\\par}" % extra)
		if author:
			add("\\vspace{1cm}", "{\\Large\\bfseries %s\\par}" % author)
		add("\\vfill")
		if date:
			add("{\\large %s\\par}" % date)
	elif t == "left":
		add("\\raggedright", "\\vspace*{3cm}", "{\\Huge\\bfseries %s\\par}" % title)
		if sub:
			add("\\vspace{0.4cm}", "{\\Large %s\\par}" % sub)
		add("\\vspace{0.4cm}", "\\rule{0.4\\textwidth}{1pt}\\par", "\\vspace{0.6cm}")
		if author:
			add("{\\large %s\\par}" % author)
		if date:
			add("{\\large %s\\par}" % date)
		add("\\vfill")
		block = " \\\\\n".join(x for x in (inst, dept, extra) if x)
		if block:
			add("{\\large %s\\par}" % block)
	elif t == "boxed":
		add("\\centering", "\\vspace*{\\fill}", "\\fbox{\\parbox{0.85\\textwidth}{\\centering\\vspace{1cm}",
			"{\\Huge\\bfseries %s\\par}" % title)
		if sub:
			add("\\vspace{0.4cm}", "{\\Large %s\\par}" % sub)
		if author:
			add("\\vspace{0.8cm}", "{\\large %s\\par}" % author)
		if date:
			add("\\vspace{0.3cm}", "{\\large %s\\par}" % date)
		add("\\vspace{1cm}}}", "\\vspace*{\\fill}")
		for part in (inst, dept, extra):
			if part:
				add("{\\large %s\\par}" % part)
	else:
		return None
	add("\\end{titlepage}")
	return "\n".join(L) + "\n"


def title_block(opts):
	"""Code that prints the title: the chosen design, or \\maketitle."""
	o = normalize_options(opts)
	if not (o.get("maketitle") and (o.get("title") or o.get("author"))):
		return ""
	return titlepage_code(o) or "\\maketitle\n"


def notes_preamble(opts, xe=False):
	"""Preamble lines for footnote and endnote numbering, style, size, font and layout."""
	o = normalize_options(opts)
	lines = []
	has_chapter = o["documentclass"] in ("report", "book")
	fm = []
	if o["fn_numbering"] == "page":
		fm.append("perpage")
	if o["fn_layout"] in ("hang", "flushmargin"):
		fm.append(o["fn_layout"])
	if not o["fn_rule"]:
		fm.append("norule")
	if o["fn_bottom"]:
		fm.append("bottom")
	font = o["fn_font"].strip()
	use_hook = bool(o["fn_size"] or (font and xe))
	if fm or use_hook:
		lines.append("\\usepackage[%s]{footmisc}" % ",".join(fm) if fm else "\\usepackage{footmisc}")
	if o["fn_numbering"] in ("chapter", "section"):
		unit = o["fn_numbering"] if (o["fn_numbering"] == "section" or has_chapter) else "section"
		lines.append("\\counterwithin*{footnote}{%s}" % unit)  # in LaTeX itself since 2018
	if o["fn_style"] != "arabic":
		form = "\\fnsymbol{footnote}" if o["fn_style"] == "fnsymbol" else "\\%s{footnote}" % o["fn_style"]
		lines.append("\\renewcommand{\\thefootnote}{%s}" % form)
	if use_hook:
		parts = ""
		if font and xe:
			lines.append("\\newfontfamily\\lbnotefont{%s}" % font)
			parts += "\\lbnotefont"
		if o["fn_size"]:
			parts += "\\" + o["fn_size"]
		lines.append("\\renewcommand{\\footnotelayout}{%s}" % parts)
	if o["fn_sep"].strip():
		lines.append("\\setlength{\\footnotesep}{%s}" % o["fn_sep"].strip())
	if o["fn_layout"] in FN_MARK_LINES:
		lines.append(FN_MARK_LINES[o["fn_layout"]])
	# endnotes
	if o["en_use"] or o["en_title"].strip() or o["en_size"] or o["en_style"] != "arabic" or o["en_numbering"] != "continuous":
		lines.append("\\usepackage{endnotes}")
		if o["en_use"]:
			lines.append("\\let\\footnote=\\endnote")
		if o["en_title"].strip():
			lines.append("\\renewcommand{\\notesname}{%s}" % o["en_title"].strip())
		if o["en_size"]:
			lines.append("\\renewcommand{\\enotesize}{\\%s}" % o["en_size"])
		if o["en_style"] != "arabic":
			form = "\\fnsymbol{endnote}" if o["en_style"] == "fnsymbol" else "\\%s{endnote}" % o["en_style"]
			lines.append("\\renewcommand{\\theendnote}{%s}" % form)
		if o["en_numbering"] in ("chapter", "section"):
			unit = o["en_numbering"] if (o["en_numbering"] == "section" or has_chapter) else "section"
			lines.append("\\counterwithin*{endnote}{%s}" % unit)
	return lines


def _loads(extra, names):
	return bool(re.search(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*\b(?:%s)\b" % "|".join(names), extra))


def build_preamble(opts, cfg=None):
	"""The preamble for the settings ``opts``. ``cfg`` (the preferences) supplies the default font of each script."""
	from . import indic
	o = normalize_options(opts)
	info = LANG_BY_NAME[o["language"]]
	script = info[1]
	extra_text = (o.get("extra_preamble") or "")
	xe = needs_xelatex(o) or _loads(extra_text, ("fontspec", "polyglossia", "unicode-math"))
	cls, size = _size_and_class(o)
	copts = ["%dpt" % size]
	if not o["use_geometry"] and not o["geometry_raw"].strip():
		if o["paper"] != "custom":
			copts.append(o["paper"])
		if o["orientation"] == "landscape":
			copts.append("landscape")
	if o["twoside"]:
		copts.append("twoside")
	elif o["documentclass"] == "book":
		copts.append("oneside")  # the book class is two-sided by itself
	if str(o["columns"]) == "2":
		copts.append("twocolumn")
	if o["class_extra"].strip():
		copts.append(o["class_extra"].strip())
	if o["class_line"].strip():
		lines = [o["class_line"].strip()]
	else:
		lines = ["\\documentclass[%s]{%s}" % (",".join(copts), cls)]
	main = o["mainfont"].strip() or info[4]
	fl = []
	block = xe and indic.uses_block(o)
	if block:
		# Indian languages: one marked block with fonts per script, polyglossia, font switching, digits
		fl += indic.block_lines(o, cfg)
		if o["sansfont"].strip():
			fl.insert(-1, "\\setsansfont%s{%s}" % (_fontspec_options(o, script, False), o["sansfont"].strip()))
		if o["monofont"].strip():
			fl.insert(-1, "\\setmonofont%s{%s}" % (_fontspec_options(o, None, False), o["monofont"].strip()))
	elif xe:
		if not _loads(extra_text, ("fontspec",)):
			fl.append("\\usepackage{fontspec}")
		poly = bool(o["use_polyglossia"] and info[2] and info[0] != "English")
		if poly:
			fl.append("\\usepackage{polyglossia}")
			dig = ("[numerals=%s]" % (info[3] if o["native_digits"] else "western")) if info[3] else ""
			fl.append("\\setmainlanguage%s{%s}" % (dig, info[2]))
			fl.append("\\setotherlanguage{english}")
		if main:
			fl.append("\\setmainfont%s{%s}" % (_fontspec_options(o, script, True, main), main))
			if poly and script and o["script_fontfamily"]:
				fl.append("\\newfontfamily\\%sfont%s{%s}" % (script.lower(), _fontspec_options(o, script, True, main).replace("[", "[Ligatures=TeX,", 1) or "[Ligatures=TeX]", main))
		if o["sansfont"].strip():
			fl.append("\\setsansfont%s{%s}" % (_fontspec_options(o, script, False), o["sansfont"].strip()))
		if o["monofont"].strip():
			fl.append("\\setmonofont%s{%s}" % (_fontspec_options(o, None, False), o["monofont"].strip()))
	elif o["legacy_fonts"]:
		lines += ["\\usepackage[T1]{fontenc}", "\\usepackage[utf8]{inputenc}", "\\usepackage{lmodern}"]
	if xe and not block and o["native_digits"] and script in DIGIT_ZERO:
		fl += scripts.native_digits_code(script)
	defer_fonts = _loads(extra_text, ("fontspec",))
	if not defer_fonts:
		lines += fl
	if o["use_geometry"] or o["geometry_raw"].strip():
		lines.append(_geometry(o))
	if str(o["spacing"]).strip() not in ("", "1"):
		lines += ["\\usepackage{setspace}", "\\setstretch{%s}" % o["spacing"].strip()]
	if o["parindent"].strip():
		lines.append("\\setlength{\\parindent}{%s}" % o["parindent"].strip())
	if o["parskip"].strip():
		lines.append("\\setlength{\\parskip}{%s}" % o["parskip"].strip())
	if str(o["columns"]) == "2":
		if o["columnsep"].strip():
			lines.append("\\setlength{\\columnsep}{%s}" % o["columnsep"].strip())
		if o["columnrule"]:
			lines.append("\\setlength{\\columnseprule}{0.4pt}")
	if o["pagenumbering"] == "none":
		lines.append("\\pagestyle{empty}")
	if o["amsmath"]:
		lines.append("\\usepackage{amsmath,amssymb}")
	if o["graphicx"] or o["tp_logo"].strip():
		lines.append("\\usepackage{graphicx}")
	# contents, chapter names, headings, verses, quotations, tables: before your own lines, so those can change them
	poly_loaded = any("\\usepackage{polyglossia}" in l for l in fl)
	lines += structure.lines(o, info[2] if poly_loaded and info[2] else None)
	extra = (o.get("extra_preamble") or "").strip("\n")
	if extra:
		lines.append(extra)
	if defer_fonts:
		lines += fl
	lines += notes_preamble(o, xe)
	if o["hyperref"]:
		lines.append("\\usepackage{hyperref}")
	if o["title"] or o["author"]:
		# \maketitle stops with "No \title given" without it
		lines.append("\\title{%s}" % o["title"])
	if o["author"]:
		lines.append("\\author{%s}" % o["author"])
	if o["title"] or o["author"]:
		lines.append("\\date{%s}" % (o.get("date") or ""))
	return "\n".join(lines) + "\n"


def body_start(opts):
	"""Lines placed right after \\begin{document}."""
	o = normalize_options(opts)
	out = []
	if o["pagenumbering"] not in ("arabic", "none"):
		out.append("\\pagenumbering{%s}" % o["pagenumbering"])
	if o["firstpage"].strip().lstrip("-").isdigit():
		out.append("\\setcounter{page}{%s}" % o["firstpage"].strip())
	return out


def program_line(opts):
	"""'% !TEX program = xelatex' for documents that need XeLaTeX (TeXstudio, TeXworks and others read it), else ''."""
	return "% !TEX program = xelatex\n" if needs_xelatex(opts) else ""


def build_skeleton(opts):
	"""Complete small document used by 'New from Template': one file, the introduction written in it."""
	o = normalize_options(opts)
	out = [program_line(o) + build_preamble(o), "\\begin{document}\n"]
	bs = body_start(o)
	if bs:
		out.append("\n".join(bs) + "\n")
	first = "chapter" if o["documentclass"] in ("report", "book") else "section"
	out.append(structure.body(o, title_block(o), "\\%s{}\n" % first, structure.preface_text(o)))
	if o["en_use"] and o["en_auto"]:
		out.append("\\theendnotes\n")
	out.append("\n\\end{document}\n")
	return "\n".join(out)

class LegacyProject(object):
	"""A project file of LaTeX Builder 1.x (.texproj). Only read, to convert it into a main .tex file."""

	def __init__(self, path=None):
		self.path = path
		self.name = "Untitled project"
		self.files = []  # absolute paths, in order
		self.options = normalize_options({})
		self.engine = "auto"
		self.use_include = False  # True -> \include (each part on a new page)
		self.own_preamble = False  # True -> use preamble found in the first part that has one
		self.main_file = ""  # an imported main .tex file
		self.root_dir = ""  # folder of the imported project (relative \\input paths start here)
		self.build_original = False  # True -> compile main_file as it is
		self.body_template = None  # body of the imported main file with {{INPUT:n}} markers
		self.use_body_template = True

	# ------------------------------------------------------------ persistence
	def folder(self):
		return os.path.dirname(self.path) if self.path else os.getcwd()

	def to_json(self):
		base = self.folder()
		rel = []
		for f in self.files:
			try:
				rel.append(os.path.relpath(f, base))
			except ValueError:
				rel.append(f)
		return {
			"name": self.name,
			"files": rel,
			"options": self.options,
			"engine": self.engine,
			"use_include": self.use_include,
			"own_preamble": self.own_preamble,
			"main_file": self._rel(self.main_file),
			"root_dir": self._rel(self.root_dir),
			"build_original": self.build_original,
			"body_template": self.body_template,
			"use_body_template": self.use_body_template,
		}

	def _rel(self, f):
		if not f:
			return ""
		try:
			return os.path.relpath(f, self.folder())
		except ValueError:
			return f

	def save(self, path=None):
		if path:
			self.path = path
		with io.open(self.path, "w", encoding="utf-8") as fh:
			json.dump(self.to_json(), fh, ensure_ascii=False, indent=2)

	@classmethod
	def load(cls, path):
		with io.open(path, "r", encoding="utf-8") as fh:
			data = json.load(fh)
		p = cls(path)
		p.name = data.get("name", os.path.splitext(os.path.basename(path))[0])
		base = os.path.dirname(path)
		p.files = [os.path.normpath(f if os.path.isabs(f) else os.path.join(base, f)) for f in data.get("files", [])]
		p.options = normalize_options(data.get("options", {}))
		p.engine = data.get("engine", "auto")
		p.use_include = bool(data.get("use_include", False))
		p.own_preamble = bool(data.get("own_preamble", False))

		def absolute(v):
			return os.path.normpath(v if os.path.isabs(v) else os.path.join(base, v)) if v else ""

		p.main_file = absolute(data.get("main_file", ""))
		p.root_dir = absolute(data.get("root_dir", ""))
		p.build_original = bool(data.get("build_original", False))
		p.body_template = data.get("body_template")
		p.use_body_template = bool(data.get("use_body_template", True))
		return p


def read_text_file(path):
	for enc in ("utf-8-sig", "cp1252", "latin-1"):
		try:
			with io.open(path, "r", encoding=enc, newline="") as fh:
				return fh.read().replace("\r\n", "\n").replace("\r", "\n")
		except UnicodeDecodeError:
			continue
		except FileNotFoundError:
			raise
	return ""


def write_text_file(path, text):
	with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
		fh.write(text)


# ------------------------------------------------------------------ the settings file of a project

SETTINGS_INPUT = "Macros/Macros"  # as written in \input{...} in the main file
SETTINGS_HEADER = ("% LaTeX Builder settings file: fonts, language, page, packages and notes of {main}.\n"
	"% Project, Document Settings rewrite it. Lines of your own (packages, \\newcommand ...) are kept:\n"
	"% they are shown in the Extra preamble lines box on the Packages tab. Comment lines are not kept.\n")
_TITLE_LINE_RE = re.compile(r"^\\(?:title|author|date)\{")


def _preamble_inputs(pre):
	"""(line index, name) of the \\input commands in the preamble ``pre`` (comments ignored)."""
	out = []
	for i, ln in enumerate(pre.split("\n")):
		m = re.match(r"^[ \t]*\\input\s*\{([^{}]+)\}", _code(ln))
		if m:
			out.append((i, m.group(1).strip()))
	return out


def settings_file(main_path, text, read=None):
	"""Path of the settings file the main file brings in (first line SETTINGS_MARK), or None."""
	read = read or read_text_file
	pre = split_document(text)[0]
	if pre is None or not main_path:
		return None
	base = os.path.dirname(os.path.abspath(main_path))
	for _i, name in _preamble_inputs(pre):
		p = resolve_tex(base, name)
		try:
			if os.path.isfile(p) and pkgedit.is_settings_file(read(p)):
				return p
		except (IOError, OSError):
			pass
	return None


def new_settings_path(main_path, read=None):
	"""Where the settings of ``main_path`` go when they move out of the main file: Macros/Macros.tex, or
	Macros/Settings.tex when a Macros.tex of the user's own is already there (it is never overwritten)."""
	read = read or read_text_file
	base = os.path.dirname(os.path.abspath(main_path))
	for name in (SETTINGS_INPUT, "Macros/Settings", "Macros/DocumentSettings"):
		p = resolve_tex(base, name)
		if not os.path.exists(p):
			return p
		try:
			if pkgedit.is_settings_file(read(p)):
				return p
		except (IOError, OSError):
			pass
	return resolve_tex(base, "Macros/Settings-%d" % os.getpid())


def settings_input_name(main_path, pre, settings_path):
	"""The name written in the \\input that brings in ``settings_path``, or None."""
	base = os.path.dirname(os.path.abspath(main_path))
	for _i, name in _preamble_inputs(pre or ""):
		if os.path.normcase(resolve_tex(base, name)) == os.path.normcase(os.path.abspath(settings_path)):
			return name
	return None


def expand_preamble(main_path, pre, read=None):
	"""The preamble with the files it brings in with \\input written out (for checks and the build's font set-up)."""
	read = read or read_text_file
	if not pre or not main_path:
		return pre
	base = os.path.dirname(os.path.abspath(main_path))
	lines = pre.split("\n")
	for i, name in reversed(_preamble_inputs(pre)):
		p = resolve_tex(base, name)
		try:
			if os.path.isfile(p):
				lines[i] = read(p).rstrip("\n")
		except (IOError, OSError):
			pass
	return "\n".join(lines)


def split_settings(opts, main_name="the main file", cfg=None, program=True):
	"""(main preamble, settings file text) for a project whose settings live in Macros/Macros.tex.
	The main file keeps the class, the \\input of the settings file, and the title, author and date."""
	o = normalize_options(opts)
	lines = build_preamble(o, cfg).rstrip("\n").split("\n")
	head = [lines[0]]
	title = [l for l in lines[1:] if _TITLE_LINE_RE.match(l)]
	rest = [l for l in lines[1:] if not _TITLE_LINE_RE.match(l)]
	main_pre = (program_line(o) if program else "") + "\n".join(head + ["\\input{%s}" % SETTINGS_INPUT] + title) + "\n"
	settings = SETTINGS_HEADER.format(main=main_name) + "\n".join(rest) + "\n"
	return main_pre, settings


def join_settings(main_path, main_text, settings_path, settings_text):
	"""The main file with the settings file written in place of its \\input (for reading the settings)."""
	pre = split_document(main_text)[0]
	base = os.path.dirname(os.path.abspath(main_path))
	lines = pre.split("\n")
	for i, name in _preamble_inputs(pre):
		if os.path.normcase(resolve_tex(base, name)) == os.path.normcase(os.path.abspath(settings_path)):
			lines[i] = settings_text.rstrip("\n")
			break
	return "\n".join(lines) + main_text[len(pre):]


def split_document(text):
	"""Return (preamble, body, line_offset) if text is a full document, else (None, text, 0)."""
	m = re.search(r"^[ \t]*\\begin\{document\}[ \t]*\n?", text, re.M)
	if not m:
		return None, text, 0
	pre = text[:m.start()]
	rest = text[m.end():]
	e = re.search(r"^[ \t]*\\end\{document\}", rest, re.M)
	body = rest[:e.start()] if e else rest
	return pre, body, text[:m.end()].count("\n")


def fwd(path):
	"""Path formatted for \\input / \\includegraphics (forward slashes)."""
	return os.path.abspath(path).replace("\\", "/")


INPUT_RE = re.compile(r"\\(input|include|subfile)\s*\{([^{}]+)\}|\\(import|subimport|includefrom|subincludefrom|inputfrom|subinputfrom)\s*\{([^{}]*)\}\s*\{([^{}]+)\}")
BIB_RE = re.compile(r"\\bibliography\s*\{([^{}]+)\}|\\addbibresource\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}")


def _code(line):
	"""The line without its % comment."""
	i = 0
	while i < len(line):
		if line[i] == "\\":
			i += 2
			continue
		if line[i] == "%":
			return line[:i]
		i += 1
	return line


def is_main_text(text):
	return bool(re.search(r"^[^%\n]*\\documentclass", text, re.M))


def resolve_tex(base_dir, name):
	"""Full path of a file named in \\input (``.tex`` may be left out)."""
	name = name.strip().strip('"')
	cand = os.path.normpath(os.path.join(base_dir, name))
	if os.path.isfile(cand) and not os.path.isdir(cand):
		return cand
	if not os.path.splitext(cand)[1] or not os.path.isfile(cand):
		if os.path.isfile(cand + ".tex"):
			return cand + ".tex"
	return cand if os.path.splitext(cand)[1] else cand + ".tex"


class Entry(object):
	"""One file of a project: the main file, a part, or a bibliography."""

	__slots__ = ("path", "kind", "parent", "line", "depth", "exists", "name")

	def __init__(self, path, kind, parent=None, line=None, depth=0, name=""):
		self.path = path
		self.kind = kind  # main, input, include, subfile, import, bib
		self.parent = parent
		self.line = line  # 0-based line in the parent
		self.depth = depth
		self.exists = os.path.isfile(path)
		self.name = name  # the name as written in the parent

	def label(self, root):
		try:
			rel = os.path.relpath(self.path, root)
		except ValueError:
			rel = self.path
		if self.kind == "main":
			what = "main file"
		elif self.kind == "bib":
			what = "bibliography"
		else:
			what = "%s in %s line %d" % (self.kind, os.path.basename(self.parent), self.line + 1)
		return "%s%s (%s)%s" % ("    " * self.depth, rel, what, "" if self.exists else ", missing")


def scan(main_path, read=None, max_depth=12):
	"""All files of the project whose main file is ``main_path``, in the order they are used."""
	read = read or read_text_file
	root = os.path.dirname(os.path.abspath(main_path))
	main_path = os.path.normpath(os.path.abspath(main_path))
	out = [Entry(main_path, "main")]
	seen = set([os.path.normcase(main_path)])
	bibs = set()

	def walk(path, depth):
		if depth > max_depth:
			return
		try:
			text = read(path)
		except (IOError, OSError):
			return
		here = os.path.dirname(path)
		for i, raw in enumerate(text.split("\n")):
			code = _code(raw)
			if "\\" not in code:
				continue
			for m in INPUT_RE.finditer(code):
				if m.group(1):
					kind, name = m.group(1), m.group(2)
					base = here if kind == "subfile" else root
				else:
					kind, name = "import", m.group(5)
					base = os.path.join(here if m.group(3).startswith("sub") else root, m.group(4))
				if any(c in name for c in "\\#"):
					continue
				target = resolve_tex(base, name)
				key = os.path.normcase(target)
				if key in seen:
					continue
				seen.add(key)
				out.append(Entry(target, kind, path, i, depth + 1, name.strip()))
				walk(target, depth + 1)
			for m in BIB_RE.finditer(code):
				names = (m.group(1) or "").split(",") if m.group(1) else [m.group(2)]
				for n in names:
					n = n.strip()
					if not n or "\\" in n:
						continue
					if not n.lower().endswith(".bib"):
						n += ".bib"
					target = os.path.normpath(os.path.join(root, n))
					if os.path.normcase(target) in bibs:
						continue
					bibs.add(os.path.normcase(target))
					out.append(Entry(target, "bib", path, i, depth + 1, n))

	walk(main_path, 0)
	return out


def tex_files(main_path, read=None):
	return [e.path for e in scan(main_path, read) if e.kind != "bib" and e.exists]


def find_main_for(path, read=None, open_texts=None):
	"""A main file in the same folder or the folder above that brings in ``path``, or None."""
	read = read or read_text_file
	target = os.path.normcase(os.path.normpath(os.path.abspath(path)))
	here = os.path.dirname(os.path.abspath(path))
	for folder in (here, os.path.dirname(here)):
		try:
			names = sorted(os.listdir(folder))
		except OSError:
			continue
		for n in names:
			if not n.lower().endswith(".tex"):
				continue
			cand = os.path.join(folder, n)
			if os.path.normcase(cand) == target:
				continue
			try:
				text = read(cand)
			except (IOError, OSError):
				continue
			if not is_main_text(text):
				continue
			if any(os.path.normcase(e.path) == target for e in scan(cand, read)):
				return cand
	return None


def input_name(main_path, part_path):
	"""The name to write in \\input for ``part_path``: relative to the main folder, / separators, no .tex."""
	root = os.path.dirname(os.path.abspath(main_path))
	try:
		rel = os.path.relpath(os.path.abspath(part_path), root)
	except ValueError:
		rel = os.path.abspath(part_path)
	rel = rel.replace("\\", "/")
	if rel.lower().endswith(".tex"):
		rel = rel[:-4]
	return rel


def add_part(main_text, name, cmd="input"):
	"""Main text with a new \\input{name} after the last \\input / \\include of the body (or before \\end{document})."""
	lines = main_text.split("\n")
	begin = next((i for i, l in enumerate(lines) if re.match(r"^[ \t]*\\begin\{document\}", l)), None)
	end = next((i for i, l in enumerate(lines) if re.match(r"^[ \t]*\\end\{document\}", l)), None)
	start = (begin + 1) if begin is not None else 0
	stop = end if end is not None else len(lines)
	last = None
	for i in range(start, stop):
		if re.search(r"\\(?:input|include|subfile)\s*\{", _code(lines[i])):
			last = i
	at = (last + 1) if last is not None else stop
	lines.insert(at, "\\%s{%s}" % (cmd, name))
	return "\n".join(lines), at


def remove_line_command(text, line_index, name):
	"""Remove the \\input (or similar) of ``name`` from line ``line_index``. Returns new text or None."""
	lines = text.split("\n")
	if not (0 <= line_index < len(lines)):
		return None
	ln = lines[line_index]
	rx = re.compile(r"\\(?:input|include|subfile)\s*\{\s*%s\s*\}|\\(?:sub)?(?:import|includefrom|inputfrom)\s*\{[^{}]*\}\s*\{\s*%s\s*\}" % (re.escape(name), re.escape(name)))
	m = rx.search(_code(ln))
	if not m:
		return None
	rest = (ln[:m.start()] + ln[m.end():])
	if rest.strip():
		lines[line_index] = rest
	else:
		del lines[line_index]
	return "\n".join(lines)


def swap_lines(text, a, b):
	lines = text.split("\n")
	if not (0 <= a < len(lines) and 0 <= b < len(lines)):
		return None
	lines[a], lines[b] = lines[b], lines[a]
	return "\n".join(lines)


def new_main_text(opts, first_part=None, settings_pre=None, preface_part=None):
	"""A new main file from settings, optionally bringing in ``first_part`` (and ``preface_part``, the introduction)
	with \\input. ``settings_pre``: the short preamble from split_settings, when the settings live in their own file."""
	o = normalize_options(opts)
	out = [settings_pre or (program_line(o) + build_preamble(o)), "\\begin{document}\n"]
	bs = body_start(o)
	if bs:
		out.append("\n".join(bs) + "\n")
	first = "chapter" if o["documentclass"] in ("report", "book") else "section"
	main = ("\\input{%s}\n" % first_part) if first_part else "\\%s{}\n" % first
	pre = ("\\input{%s}\n" % preface_part) if preface_part else structure.preface_text(o)
	out.append(structure.body(o, title_block(o), main, pre))
	if o["en_use"] and o["en_auto"]:
		out.append("\\theendnotes\n")
	out.append("\n\\end{document}\n")
	return "\n".join(out)

def convert_legacy(texproj_path, read=None):
	"""Write a main .tex file for a LaTeX Builder 1.x project. Returns (main path, notes)."""
	read = read or read_text_file
	p = LegacyProject.load(texproj_path)
	folder = p.folder()
	notes = []
	if p.main_file and os.path.isfile(p.main_file):
		notes.append("This project was imported from %s. That file is the main file now." % os.path.basename(p.main_file))
		return p.main_file, notes
	safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in p.name).strip() or "main"
	target = os.path.join(folder, safe + ".tex")
	k = 2
	while os.path.exists(target):
		target = os.path.join(folder, "%s-%d.tex" % (safe, k))
		k += 1
	full_docs = False
	found_pre = None
	for f in p.files:
		try:
			pre, _b, _o = split_document(read(f))
		except (IOError, OSError):
			notes.append("File not found: %s" % f)
			continue
		if pre is not None:
			full_docs = True
			if found_pre is None and "\\documentclass" in pre:
				found_pre = pre
	o = normalize_options(p.options)
	preamble = found_pre.rstrip("\n") + "\n" if (p.own_preamble and found_pre) else build_preamble(o)
	if full_docs and "docmute" not in preamble:
		preamble += "\\usepackage{docmute}% lets \\input bring in only the body of complete documents\n"
		notes.append("Some parts are complete documents, so the package docmute was added: it uses only their body.")
	body = []
	names = [input_name(target, f) for f in p.files]
	cmd = "include" if p.use_include else "input"
	if p.body_template and p.use_body_template:
		def sub(m):
			k = int(m.group(2))
			if k >= len(names):
				return ""
			return "\\%s{%s}" % ("include" if m.group(1) == "INCLUDE" else "input", names[k])
		body.append(re.sub(r"\{\{(INPUT|INCLUDE|SUBFILE):(\d+)\}\}", sub, p.body_template).rstrip("\n") + "\n")
	else:
		bs = body_start(o)
		if bs and not p.own_preamble:
			body.append("\n".join(bs) + "\n")
		tb = title_block(o)
		if tb and not p.own_preamble:
			body.append(tb)
		if o.get("toc"):
			body.append("\\tableofcontents\n\\newpage\n")
		for n in names:
			body.append("\\%s{%s}\n" % (cmd, n))
	alltext = ""
	for f in p.files:
		try:
			alltext += read(f)
		except (IOError, OSError):
			pass
	if ("\\endnote" in alltext or o["en_use"]) and o["en_auto"] and "\\theendnotes" not in alltext:
		if "endnotes" not in preamble:
			preamble += "\\usepackage{endnotes}\n"
		body.append("\\theendnotes\n")
	write_text_file(target, preamble + "\\begin{document}\n" + "".join(body) + "\\end{document}\n")
	notes.append("The main file %s was created. Open it as the project from now on; the .texproj file is no longer needed." % os.path.basename(target))
	return target, notes
