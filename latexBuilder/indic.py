# -*- coding: utf-8 -*-
"""Indian languages in the preamble. No wx imports.

Document settings (Language and Fonts tabs) hold the main language, the other languages of the text,
the font of each script, native digits, hyphenation (polyglossia) and the PDF language. From them
``block_lines`` writes one marked block for XeLaTeX: fontspec, polyglossia, fonts with the right
Script=, automatic font switching between scripts, native digits that work everywhere, pdflang for
screen readers, and cleveref in English. ``absorb`` reads such a block back, and also understands
setups written by hand, removing lines that would fight with the block.
"""

import re

from . import project as projmod
from . import scripts

BEGIN_MARK = "% ===== Indian language setup (LaTeX Builder: Project, Document settings, Language changes it) ====="
END_MARK = "% ===== end of the Indian language setup ====="

# languages offered: name, polyglossia name or None, script, numerals option or None, BCP 47 code
LANGUAGES = []
for _n, _script, _poly, _num, _font in projmod.LANG_INFO:
	if _n.startswith("Urdu"):
		continue
	LANGUAGES.append((_n, _poly, _script, _num, projmod.LANG_CODES.get(_n, "en")))
BY_NAME = dict((l[0], l) for l in LANGUAGES)
NAMES = [l[0] for l in LANGUAGES]
BY_POLY = dict((l[1], l[0]) for l in LANGUAGES if l[1])


def uses_block(o):
	"""True when the document needs the Indian language block (an Indian main language, or other languages)."""
	lang = o.get("language", "English")
	return (lang != "English" and lang in BY_NAME) or bool(o.get("other_languages"))


def digit_places(o):
	"""The places with native digits (keys of scripts.DIGIT_PLACES); all of them unless chosen."""
	p = o.get("digit_places")
	if p is None:
		return list(scripts.PLACE_KEYS)
	return [k for k in scripts.PLACE_KEYS if k in p]


def other_scripts(o):
	"""Scripts of the other languages that differ from the main script, in order."""
	main_script = BY_NAME.get(o.get("language"), BY_NAME["English"])[2]
	out = []
	for n in o.get("other_languages") or []:
		sc = BY_NAME[n][2] if n in BY_NAME else None
		if sc and sc != main_script and sc not in out:
			out.append(sc)
	return out


def font_of(o, script, cfg=None):
	return ((o.get("other_fonts") or {}).get(script) or "").strip() or scripts.font_for(script, cfg or {})


def _lig(opts):
	r"""Font options with Ligatures=TeX: \newfontfamily (unlike \setmainfont) does not turn on ` '' -- --- by itself."""
	inner = opts[1:-1] if opts else ""
	return "[%s]" % ",".join(x for x in ("Ligatures=TeX", inner) if x)


def block_lines(o, cfg=None):
	"""The block for the settings ``o`` (normalised options), as a list of lines."""
	main = BY_NAME.get(o["language"], BY_NAME["English"])
	others = [BY_NAME[n] for n in o.get("other_languages", []) if n in BY_NAME and n != main[0]]
	main_script = main[2]
	use_poly = bool(o.get("use_polyglossia")) and bool(main[1])
	digits = bool(o.get("native_digits")) and main_script in scripts.DIGIT_ZERO
	places = digit_places(o)
	if digits and not places:
		digits = False
	L = [BEGIN_MARK, "\\usepackage{fontspec}"]
	if others:
		# read back by Document Settings (the other languages are not always visible in polyglossia lines)
		L.append("\\def\\lbotherlanguages{%s}" % ",".join(o2[0] for o2 in others))
	if use_poly:
		L.append("\\usepackage{polyglossia}")
		num = ("[numerals=%s]" % (main[3] if (digits and "date" in places) else "western")) if main[3] else ""
		L.append("\\setmainlanguage%s{%s}" % (num, main[1]))
		names = [o2[1] for o2 in others if o2[1]]
		if main[1] != "english" and "english" not in names:
			names.append("english")
		for o2 in others:
			if o2[1]:
				L.append("\\setotherlanguage%s{%s}" % ("[numerals=western]" if (o2[3] and not digits) else "", o2[1]))
		if "english" in names and not any(o2[1] == "english" for o2 in others):
			L.append("\\setotherlanguage{english}")
		if "odia" in [main[1]] + names:
			# polyglossia's Odia sets \Roman and \Alph to a command it never defines; keep them Latin
			L.append("\\makeatletter\\def\\odia@numbers{\\let\\@alph\\odia@alph\\let\\@roman\\odia@akshar}\\makeatother")
	mf = o.get("mainfont", "").strip() or (scripts.font_for(main_script, cfg or {}) if main_script else "")
	if mf:
		opts = projmod._fontspec_options(o, scripts.BY_NAME[main_script][1] if main_script else None, True, mf)
		L.append("\\setmainfont%s{%s}" % (opts, mf))
		if use_poly and main_script:
			L.append("\\newfontfamily\\%sfont%s{%s}" % (main[1], _lig(opts), mf))
		if main_script and not o.get("sansfont", "").strip():
			# sans-serif text (\textsf, headings and boxes in sans) needs a font with these letters too
			sopts = projmod._fontspec_options(o, scripts.BY_NAME[main_script][1], False)
			L.append("\\setsansfont%s{%s}" % (sopts, mf))
			if use_poly:
				L.append("\\newfontfamily\\%sfontsf%s{%s}" % (main[1], _lig(sopts), mf))
	switched = []
	for o2 in others:
		sc = o2[2]
		if not sc or sc == main_script:
			continue
		f = font_of(o, sc, cfg)
		slant = projmod.fake_slant_value(o, f)
		opts = "[%s]" % ",".join(x for x in ("Script=%s" % scripts.BY_NAME[sc][1], ("AutoFakeSlant=" + slant) if slant else "") if x)
		if use_poly and o2[1]:
			L.append("\\newfontfamily\\%sfont%s{%s}" % (o2[1], _lig(opts), f))
			L.append("\\newfontfamily\\%sfontsf%s{%s}" % (o2[1], _lig(opts), f))
		if sc not in [s for s, _f, _o in switched]:
			switched.append((sc, f, opts))
	if switched:
		L.append("% text in other scripts gets its font by itself (XeLaTeX), no \\text<language>{...} needed")
		L.append("\\XeTeXinterchartokenstate=1")
		for j in scripts.JOINERS:
			L.append("\\XeTeXcharclass\"%04X=4096" % j)
		for sc, f, opts in switched:
			fam = "\\lbfont" + sc
			L.append("\\newfontfamily%s%s{%s}" % (fam, _lig(opts), f))
			L += scripts._class_lines(sc, fam)
	digit_scripts = [s for s in [main_script] + [o2[2] for o2 in others] if s in scripts.DIGIT_COMMANDS]
	digit_scripts = [s for i, s in enumerate(digit_scripts) if s not in digit_scripts[:i]]
	L += scripts.digit_commands_code(digit_scripts)
	if digits:
		L += scripts.native_counter_code(main_script, places, o.get("documentclass") in ("book", "report"))
	if o.get("pdf_lang", True):
		L += ["% the language of the PDF, so screen readers read it with the right voice (used when hyperref is loaded)",
			"\\PassOptionsToPackage{pdflang=%s}{hyperref}" % (main[4] if main[0] != "English" else "en")]
	if use_poly and main[1] != "english":
		L += ["% cleveref has no words for this language: let it use English (used when cleveref is loaded)",
			"\\PassOptionsToPackage{english}{cleveref}"]
	L.append(END_MARK)
	return L


# ------------------------------------------------------------------ reading setups back

_LANGS_RX = "|".join(sorted(set(BY_POLY) | set(s.lower() for s in scripts.NAMES), key=len, reverse=True))
FRAGILE_LINE_RE = re.compile(r"^[ \t]*\\(?:renewcommand|def|let)\s*\{?\\the\w+\}?[^\n]*\\(?:kannada|devanagari|bengali|odia|hindi|sanskrit|marathi)?(?:digits|number)\b[^\n]*\n?", re.M)
_REMOVE = [
	# (regex, what it is, sets)
	(re.compile(r"^[ \t]*\\setotherlanguages?\s*(?:\[[^\]]*\])?\s*\{([^{}]*)\}[ \t]*\n?", re.M), "other languages", "others"),
	(re.compile(r"^[ \t]*\\newfontfamily\s*\\(?:lbfont(\w+)|(" + _LANGS_RX + r")font)\s*(?:\[[^\]]*\])?\s*\{([^{}]*)\}(?:\s*\[[^\]]*\])?[ \t]*\n?", re.M), "font of a script", "font"),
	(re.compile(r"^[ \t]*\\XeTeXinterchartokenstate\s*=?\s*\d+[ \t]*\n?|^[ \t]*\\XeTeXcharclass[^\n]*\n?|^[ \t]*\\newXeTeXintercharclass\\lbclass\w+[ \t]*\n?|"
		r"^[ \t]*\\count255=[^\n]*\\lbclass\w+[^\n]*\n?|^[ \t]*\\XeTeXinterchartoks[^\n]*\\lbfont\w*[^\n]*\n?|^[ \t]*\\XeTeXinterchartoks[^\n]*\\lbclass\w+[^\n]*\n?", re.M), "font switching", None),
	(re.compile(r"^[ \t]*\\newfontfamily\s*\\(?:" + _LANGS_RX + r")fontsf\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}[ \t]*\n?", re.M), "sans-serif font of a language", None),
	(re.compile(r"^[ \t]*\\PassOptionsToPackage\s*\{\s*pdflang\s*=\s*([^{}\s]*)\s*\}\s*\{hyperref\}[ \t]*\n?", re.M), "PDF language", "pdflang"),
	(re.compile(r"^[ \t]*\\PassOptionsToPackage\s*\{english\}\s*\{cleveref\}[ \t]*\n?", re.M), "cleveref language", None),
	(re.compile(r"^[ \t]*\\makeatletter\\def\\odia@numbers\{[^\n]*\\makeatother[ \t]*\n?", re.M), "Odia numbering repair", None),
	(re.compile(r"^[ \t]*\\usepackage\s*\[[^\]]*\bT1\b[^\]]*\]\s*\{fontenc\}[ \t]*\n?|^[ \t]*\\usepackage\s*\[[^\]]*\]\s*\{inputenc\}[ \t]*\n?|^[ \t]*\\usepackage\s*\{lmodern\}[ \t]*\n?", re.M), "pdfLaTeX font line", None),
]


def absorb(s, o, notes, rec):
	"""Take the Indian language setup out of the (comment-free) preamble text ``s`` into the options ``o``.

	Understands the block written by LaTeX Builder and the usual hand-written lines. Returns the rest of ``s``."""
	main_script = BY_NAME.get(o["language"], BY_NAME["English"])[2]
	others = list(o.get("other_languages") or [])
	fonts = dict(o.get("other_fonts") or {})
	found = []
	if not str(o.get("fake_italic", "")).strip():
		# no main font line to read it from: take it from the fonts of the other scripts
		fm = re.search(r"\\newfontfamily\s*\\\w+font\w*\s*\[[^\]]*AutoFakeSlant=([\d.]+)", s)
		if fm:
			o["fake_italic"] = "auto" if fm.group(1) == "0.2" else fm.group(1)
	m = re.search(r"^[ \t]*\\def\\lbotherlanguages\{([^{}]*)\}[ \t]*\n?", s, re.M)
	if m:
		for n in m.group(1).split(","):
			n = n.strip()
			if n in BY_NAME and n != o["language"] and n not in others:
				others.append(n)
		s = s[:m.start()] + s[m.end():]
		found.append("other languages")
	for rx, what, sets in _REMOVE:
		for m in list(rx.finditer(s)):
			if sets == "others":
				for name in m.group(1).split(","):
					n = BY_POLY.get(name.strip().lower())
					if n and n != o["language"] and n not in others:
						others.append(n)
			elif sets == "font":
				sc = m.group(1)
				if not sc:
					key = m.group(2)
					n = BY_POLY.get(key)
					sc = BY_NAME[n][2] if n else next((x for x in scripts.NAMES if x.lower() == key), None)
				if sc and sc != main_script and m.group(3).strip():
					fonts[sc] = m.group(3).strip()
				elif sc == main_script and not o.get("mainfont"):
					o["mainfont"] = m.group(3).strip()
			elif sets == "pdflang":
				o["pdf_lang"] = True
				# languages without polyglossia (Nepali, Konkani, Assamese) are known only by this code
				by_code = dict((c, n) for n, c in projmod.LANG_CODES.items())
				n = by_code.get(m.group(1).strip())
				if n and n in BY_NAME and o["language"] != n and BY_NAME[n][2] == BY_NAME.get(o["language"], BY_NAME["English"])[2] and not o.get("use_polyglossia"):
					o["language"] = n
			found.append(what)
		s = rx.sub("", s)
	frag = FRAGILE_LINE_RE.findall(s)
	if frag:
		s = FRAGILE_LINE_RE.sub("", s)
		o["native_digits"] = True
		notes.append("%d line(s) such as %s printed 0@ instead of numbers; they were replaced by native digits that work everywhere." % (len(frag), frag[0].strip()))
	o["other_languages"] = others
	o["other_fonts"] = fonts
	if str(o.get("fake_italic")) == "0.2":
		o["fake_italic"] = "auto"
	if found:
		rec.append("Indian language setup: %s" % ", ".join(sorted(set(found))))
	if "pdfLaTeX font line" in found:
		notes.append("\\usepackage[T1]{fontenc}, inputenc or lmodern were removed: they are for pdfLaTeX and can hide Indian letters in XeLaTeX.")
	return s
