# -*- coding: utf-8 -*-
"""Book structure settings: page numbers of the front and main matter, the name and depth of the contents,
chapter and section names, the heading style, verses, quotations and tables. No wx imports.

``lines(o)`` writes the preamble lines, ``absorb(s, o)`` reads exactly those lines back (so Document Settings
can be opened again without changing anything), and ``body`` helpers write the start of a new book.
"""

import re

# page numbers: (key, label)
PAGE_STYLES = [("arabic", "1, 2, 3"), ("roman", "i, ii, iii"), ("Roman", "I, II, III"), ("alph", "a, b, c"), ("Alph", "A, B, C")]
FM_DEFAULT = "roman"  # what \frontmatter of the book class uses

DEPTHS = [("", "Default"), ("0", "Chapters only"), ("1", "Down to sections"), ("2", "Down to subsections"), ("3", "Down to subsubsections")]
CHAPTER_STYLES = [
	("standard", "Word and number above the title (standard)"),
	("centred", "Word and number above the title, centred"),
	("hang", "Number and title on one line"),
	("title", "Title only, without the word and number"),
]
_CHAPTER_LINES = {
	"centred": "\\titleformat{\\chapter}[display]{\\centering\\normalfont\\huge\\bfseries}{\\chaptertitlename\\ \\thechapter}{20pt}{\\Huge}",
	"hang": "\\titleformat{\\chapter}[hang]{\\normalfont\\huge\\bfseries}{\\thechapter.}{1em}{}",
	"title": "\\titleformat{\\chapter}[display]{\\normalfont\\huge\\bfseries}{}{0pt}{\\Huge}",
}
_SECTION_FMT = {"section": ("\\normalfont\\Large\\bfseries", "1em"), "subsection": ("\\normalfont\\large\\bfseries", "1em")}

VERSE_ALIGNS = [("", "Indented (standard)"), ("centre", "Centred")]
TEXT_STYLES = [("", "Normal"), ("\\itshape", "Italic"), ("\\bfseries", "Bold")]
TEXT_SIZES = [("", "As the text"), ("\\small", "Small"), ("\\large", "Large")]

TABLE_PACKAGES = [
	("booktabs", "booktabs: book-style lines"), ("longtable", "longtable: tables over several pages"),
	("tabularx", "tabularx: columns that fill the width"), ("multirow", "multirow: cells over several rows"),
	("array", "array: column formats"), ("makecell", "makecell: line breaks inside cells"),
	("colortbl", "colortbl: coloured rows and cells"),
]
TABLE_NAMES = [p for p, _l in TABLE_PACKAGES]
ROW_SPACINGS = ["", "1.2", "1.4", "1.6", "2"]

PREFACE_PLACES = [("none", "No introduction"), ("before", "Introduction before the contents"), ("after", "Introduction after the contents")]

DEFAULTS = {
	"fm_numbering": FM_DEFAULT, "contents_title": "", "tocdepth": "", "secnumdepth": "",
	"toc_chapter_word": False, "toc_section_word": False, "lof": False, "lot": False,
	"chapter_name": "", "chapter_style": "standard", "section_name": "", "subsection_name": "",
	"verse_align": "", "verse_style": "", "verse_size": "", "quote_style": "", "quote_size": "",
	"table_packages": [], "row_spacing": "",
	# body of a new book only (not read back from the preamble)
	"matter": True, "preface": "none", "preface_title": "",
}


def _has_chapters(o):
	return o.get("documentclass") in ("book", "report")


def _is_book(o):
	return o.get("documentclass") == "book"


def _key(pairs, value, default=""):
	keys = [k for k, _l in pairs]
	return value if value in keys else default


def normalize(o):
	for k, v in DEFAULTS.items():
		o.setdefault(k, list(v) if isinstance(v, list) else v)
	o["fm_numbering"] = _key(PAGE_STYLES, o.get("fm_numbering"), FM_DEFAULT)
	o["tocdepth"] = _key(DEPTHS, str(o.get("tocdepth", "")))
	o["secnumdepth"] = _key(DEPTHS, str(o.get("secnumdepth", "")))
	o["chapter_style"] = _key(CHAPTER_STYLES, o.get("chapter_style"), "standard")
	o["verse_align"] = _key(VERSE_ALIGNS, o.get("verse_align"))
	for k in ("verse_style", "quote_style"):
		o[k] = _key(TEXT_STYLES, o.get(k))
	for k in ("verse_size", "quote_size"):
		o[k] = _key(TEXT_SIZES, o.get(k))
	tp = o.get("table_packages") or []
	o["table_packages"] = [p for p in TABLE_NAMES if p in tp]
	o["row_spacing"] = str(o.get("row_spacing") or "").strip()
	o["preface"] = _key(PREFACE_PLACES, o.get("preface"), "none")
	for k in ("contents_title", "chapter_name", "section_name", "subsection_name", "preface_title"):
		o[k] = str(o.get(k) or "").strip()
	for k in ("toc_chapter_word", "toc_section_word", "lof", "lot", "matter"):
		o[k] = bool(o.get(k))
	return o


def _captions_line(o, poly_name):
	parts = []
	if o["contents_title"]:
		parts.append("\\renewcommand{\\contentsname}{%s}" % o["contents_title"])
	if o["chapter_name"] and _has_chapters(o):
		parts.append("\\renewcommand{\\chaptername}{%s}" % o["chapter_name"])
	if not parts:
		return []
	if poly_name:
		# polyglossia sets the names of its language when the document starts: add ours to that
		return ["\\addto\\captions%s{%s}" % (poly_name, "".join(parts))]
	return parts


def lines(o, poly_name=None):
	"""Preamble lines for the structure settings (only what differs from LaTeX's own defaults)."""
	L = []
	book = _is_book(o)
	if book:
		if o["fm_numbering"] != FM_DEFAULT:
			L.append("\\makeatletter\\g@addto@macro\\frontmatter{\\pagenumbering{%s}}\\makeatother" % o["fm_numbering"])
		main = o.get("pagenumbering", "arabic")
		if main not in ("arabic", "none"):
			L.append("\\makeatletter\\g@addto@macro\\mainmatter{\\pagenumbering{%s}}\\makeatother" % main)
		fp = str(o.get("firstpage", "")).strip()
		if fp.lstrip("-").isdigit():
			L.append("\\makeatletter\\g@addto@macro\\mainmatter{\\setcounter{page}{%s}}\\makeatother" % fp)
	L += _captions_line(o, poly_name)
	if o["tocdepth"]:
		L.append("\\setcounter{tocdepth}{%s}" % o["tocdepth"])
	if o["secnumdepth"]:
		L.append("\\setcounter{secnumdepth}{%s}" % o["secnumdepth"])
	titles = []
	if _has_chapters(o) and o["chapter_style"] in _CHAPTER_LINES:
		titles.append(_CHAPTER_LINES[o["chapter_style"]])
	for level in ("section", "subsection"):
		word = o["%s_name" % level]
		if word:
			fmt, sep = _SECTION_FMT[level]
			titles.append("\\titleformat{\\%s}{%s}{%s~\\the%s}{%s}{}" % (level, fmt, word, level, sep))
	if titles:
		L.append("\\usepackage{titlesec}")
		L += titles
	toc = []
	if o["toc_chapter_word"] and _has_chapters(o):
		toc += ["\\renewcommand{\\cftchappresnum}{\\chaptername~}", "\\addtolength{\\cftchapnumwidth}{4em}"]
	if o["toc_section_word"] and o["section_name"]:
		toc += ["\\renewcommand{\\cftsecpresnum}{%s~}" % o["section_name"], "\\addtolength{\\cftsecnumwidth}{4em}"]
	if toc:
		# titles: the contents and lists keep the headings of the class, so each still starts on a new page
		L.append("\\usepackage[titles]{tocloft}")
		L += toc
	verse = o["verse_style"] + o["verse_size"] + ("\\centering" if o["verse_align"] == "centre" else "")
	if verse:
		L.append("\\let\\lbOrigVerse\\verse\\let\\lbOrigEndVerse\\endverse")
		L.append("\\renewenvironment{verse}{\\lbOrigVerse%s}{\\lbOrigEndVerse}" % verse)
	quote = o["quote_style"] + o["quote_size"]
	if quote:
		L.append("\\let\\lbOrigQuote\\quote\\let\\lbOrigEndQuote\\endquote\\let\\lbOrigQuotation\\quotation\\let\\lbOrigEndQuotation\\endquotation")
		L.append("\\renewenvironment{quote}{\\lbOrigQuote%s}{\\lbOrigEndQuote}" % quote)
		L.append("\\renewenvironment{quotation}{\\lbOrigQuotation%s}{\\lbOrigEndQuotation}" % quote)
	if o["table_packages"]:
		L.append("\\usepackage{%s}" % ",".join(o["table_packages"]))
	if o["row_spacing"] and o["row_spacing"] != "1":
		L.append("\\renewcommand{\\arraystretch}{%s}" % o["row_spacing"])
	return L


def _cut(s, rx):
	m = re.search(r"^[ \t]*" + rx + r"[ \t]*\n?", s, re.M)
	if not m:
		return s, None
	return s[:m.start()] + s[m.end():], m


def absorb(s, o, rec=None):
	"""Take the lines written by ``lines`` out of the (comment-free) preamble ``s`` into ``o``. Returns the rest."""
	found = []
	s, m = _cut(s, r"\\makeatletter\\g@addto@macro\\frontmatter\{\\pagenumbering\{(\w+)\}\}\\makeatother")
	if m:
		o["fm_numbering"] = m.group(1)
		found.append("front matter numbers")
	s, m = _cut(s, r"\\makeatletter\\g@addto@macro\\mainmatter\{\\pagenumbering\{(\w+)\}\}\\makeatother")
	if m:
		o["pagenumbering"] = m.group(1)
		found.append("main matter numbers")
	s, m = _cut(s, r"\\makeatletter\\g@addto@macro\\mainmatter\{\\setcounter\{page\}\{(-?\d+)\}\}\\makeatother")
	if m:
		o["firstpage"] = m.group(1)
	m = re.search(r"^[ \t]*\\addto\\captions\w+\{((?:\\renewcommand\{\\(?:contentsname|chaptername)\}\{[^{}]*\})+)\}[ \t]*\n?", s, re.M)
	body = None
	if m:
		body, s = m.group(1), s[:m.start()] + s[m.end():]
	else:
		parts = []
		for name in ("contentsname", "chaptername"):
			s, mm = _cut(s, r"\\renewcommand\{\\%s\}\{([^{}]*)\}" % name)
			if mm:
				parts.append("\\renewcommand{\\%s}{%s}" % (name, mm.group(1)))
		body = "".join(parts) or None
	if body:
		for name, key in (("contentsname", "contents_title"), ("chaptername", "chapter_name")):
			mm = re.search(r"\\renewcommand\{\\%s\}\{([^{}]*)\}" % name, body)
			if mm:
				o[key] = mm.group(1)
		found.append("names")
	for key in ("tocdepth", "secnumdepth"):
		s, m = _cut(s, r"\\setcounter\{%s\}\{(-?\d+)\}" % key)
		if m:
			o[key] = m.group(1)
	ours = False
	for style, line in _CHAPTER_LINES.items():
		s, m = _cut(s, re.escape(line))
		if m:
			o["chapter_style"] = style
			ours = True
	for level in ("section", "subsection"):
		fmt, sep = _SECTION_FMT[level]
		s, m = _cut(s, r"\\titleformat\{\\%s\}\{%s\}\{([^{}~]+)~\\the%s\}\{%s\}\{\}" % (level, re.escape(fmt), level, re.escape(sep)))
		if m:
			o["%s_name" % level] = m.group(1)
			ours = True
	if ours:
		s, _m = _cut(s, r"\\usepackage\{titlesec\}")
		found.append("headings")
	toc = False
	s, m = _cut(s, re.escape("\\renewcommand{\\cftchappresnum}{\\chaptername~}"))
	if m:
		s, _m = _cut(s, re.escape("\\addtolength{\\cftchapnumwidth}{4em}"))
		o["toc_chapter_word"] = toc = True
	s, m = _cut(s, r"\\renewcommand\{\\cftsecpresnum\}\{([^{}~]+)~\}")
	if m:
		s, _m = _cut(s, re.escape("\\addtolength{\\cftsecnumwidth}{4em}"))
		o["toc_section_word"] = toc = True
	if toc:
		s, _m = _cut(s, r"\\usepackage(?:\[titles\])?\{tocloft\}")
		found.append("contents")
	s, m = _cut(s, re.escape("\\let\\lbOrigVerse\\verse\\let\\lbOrigEndVerse\\endverse"))
	if m:
		s, mm = _cut(s, r"\\renewenvironment\{verse\}\{\\lbOrigVerse([^{}]*)\}\{\\lbOrigEndVerse\}")
		code = mm.group(1) if mm else ""
		o["verse_align"] = "centre" if "\\centering" in code else ""
		o["verse_style"] = next((k for k, _l in TEXT_STYLES if k and k in code), "")
		o["verse_size"] = next((k for k, _l in TEXT_SIZES if k and k in code), "")
		found.append("verses")
	s, m = _cut(s, re.escape("\\let\\lbOrigQuote\\quote\\let\\lbOrigEndQuote\\endquote\\let\\lbOrigQuotation\\quotation\\let\\lbOrigEndQuotation\\endquotation"))
	if m:
		s, mm = _cut(s, r"\\renewenvironment\{quote\}\{\\lbOrigQuote([^{}]*)\}\{\\lbOrigEndQuote\}")
		s, _m2 = _cut(s, r"\\renewenvironment\{quotation\}\{\\lbOrigQuotation[^{}]*\}\{\\lbOrigEndQuotation\}")
		code = mm.group(1) if mm else ""
		o["quote_style"] = next((k for k, _l in TEXT_STYLES if k and k in code), "")
		o["quote_size"] = next((k for k, _l in TEXT_SIZES if k and k in code), "")
		found.append("quotations")
	m = re.search(r"^[ \t]*\\usepackage\{([a-z,]+)\}[ \t]*\n?", s, re.M)
	while m:
		names = [n.strip() for n in m.group(1).split(",") if n.strip()]
		if names and all(n in TABLE_NAMES for n in names):
			o["table_packages"] = [p for p in TABLE_NAMES if p in set(o.get("table_packages") or []) | set(names)]
			s = s[:m.start()] + s[m.end():]
			found.append("table packages")
			m = re.search(r"^[ \t]*\\usepackage\{([a-z,]+)\}[ \t]*\n?", s, re.M)
			continue
		m = re.compile(r"^[ \t]*\\usepackage\{([a-z,]+)\}[ \t]*\n?", re.M).search(s, m.end())
	s, m = _cut(s, r"\\renewcommand\{\\arraystretch\}\{([\d.]+)\}")
	if m:
		o["row_spacing"] = m.group(1)
	if found and rec is not None:
		rec.append("Structure: %s" % ", ".join(sorted(set(found))))
	return s


# ------------------------------------------------------------------ the body of a new book

PREFACE_WORD = {"English": "Preface", "Kannada": "ಉಪೋದ್ಘಾತ", "Sanskrit": "उपोद्घातः", "Hindi": "प्रस्तावना", "Marathi": "प्रस्तावना",
	"Tamil": "முன்னுரை", "Telugu": "ఉపోద్ఘాతం", "Malayalam": "ആമുഖം", "Bengali": "ভূমিকা", "Gujarati": "પ્રસ્તાવના",
	"Punjabi (Gurmukhi)": "ਭੂਮਿਕਾ", "Odia": "ଭୂମିକା", "Nepali": "भूमिका", "Konkani (Devanagari script)": "प्रस्तावना", "Assamese": "ভূমিকা"}


def preface_title(o):
	return o.get("preface_title") or PREFACE_WORD.get(o.get("language"), "Preface")


def preface_text(o):
	"""An unnumbered introduction chapter that still appears in the contents and the page header."""
	t = preface_title(o)
	head = "chapter" if _has_chapters(o) else "section"
	return "\\%s*{%s}\n\\addcontentsline{toc}{%s}{%s}\n\\markboth{%s}{%s}\n\n" % (head, t, head, t, t, t)


def front_lists(o):
	out = []
	if o.get("toc"):
		out.append("\\tableofcontents")
	if o.get("lof"):
		out.append("\\listoffigures")
	if o.get("lot"):
		out.append("\\listoftables")
	return "\n".join(out) + "\n" if out else ""


def body(o, title_code, main_part, preface_part=None):
	"""The body of a new document: front matter (title, introduction, contents), main matter, back matter.
	``main_part``/``preface_part``: text to place (an \\input line or the text itself)."""
	book = _is_book(o) and o.get("matter", True)
	pre = preface_part if (preface_part is not None and o.get("preface") != "none") else ""
	out = []
	if book:
		out.append("\\frontmatter\n")
	if title_code:
		out.append(title_code)
	if o.get("preface") == "before" and pre:
		out.append(pre)
	lists = front_lists(o)
	if lists:
		out.append(lists + ("" if book else "\\newpage\n"))
	if o.get("preface") == "after" and pre:
		out.append(pre)
	if book:
		out.append("\\mainmatter\n")
	out.append(main_part)
	if book:
		out.append("\n\\backmatter\n")
	return "\n".join(out)
