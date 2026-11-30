# -*- coding: utf-8 -*-
"""Indian scripts: find them in the text, check whether the preamble sets fonts for them, and make
the font setup that XeLaTeX needs. XeLaTeX shapes conjuncts correctly only when the font is loaded
with the right Script= option, so a document with Kannada and Devanagari text needs one font family
per script and an automatic switch between them. No wx imports."""

import os
import re
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# name, fontspec Script tag, Unicode ranges, language names (polyglossia / babel), BCP 47 code
SCRIPTS = [
	("Devanagari", "Devanagari", [(0x0900, 0x097F), (0xA8E0, 0xA8FF), (0x1CD0, 0x1CFF)], ("hindi", "sanskrit", "marathi", "nepali", "konkani"), "hi"),
	("Bengali", "Bengali", [(0x0980, 0x09FF)], ("bengali", "bangla", "assamese"), "bn"),
	("Gurmukhi", "Gurmukhi", [(0x0A00, 0x0A7F)], ("punjabi",), "pa"),
	("Gujarati", "Gujarati", [(0x0A80, 0x0AFF)], ("gujarati",), "gu"),
	("Oriya", "Oriya", [(0x0B00, 0x0B7F)], ("odia", "oriya"), "or"),
	("Tamil", "Tamil", [(0x0B80, 0x0BFF)], ("tamil",), "ta"),
	("Telugu", "Telugu", [(0x0C00, 0x0C7F)], ("telugu",), "te"),
	("Kannada", "Kannada", [(0x0C80, 0x0CFF)], ("kannada",), "kn"),
	("Malayalam", "Malayalam", [(0x0D00, 0x0D7F)], ("malayalam",), "ml"),
	("Arabic", "Arabic", [(0x0600, 0x06FF), (0x0750, 0x077F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF)], ("urdu", "arabic"), "ur"),
]
NAMES = [s[0] for s in SCRIPTS]
BY_NAME = dict((s[0], s) for s in SCRIPTS)
INDIC = [n for n in NAMES if n != "Arabic"]  # scripts that get automatic fonts
LANG_CODE = {"hindi": "hi", "sanskrit": "sa", "marathi": "mr", "nepali": "ne", "konkani": "kok", "bengali": "bn",
	"bangla": "bn", "assamese": "as", "punjabi": "pa", "gujarati": "gu", "odia": "or", "oriya": "or", "tamil": "ta",
	"telugu": "te", "kannada": "kn", "malayalam": "ml", "urdu": "ur", "arabic": "ar"}

# The danda signs are shared by most Indian scripts: they stay in the current font.
SHARED = (0x0964, 0x0965)
JOINERS = (0x200C, 0x200D)

DEFAULT_FONT = "Nirmala UI"  # Windows 10 and 11: covers Latin and every Indian script
SUGGESTED = {
	"Devanagari": ["Nirmala UI", "Mangal", "Sanskrit 2003", "Shobhika", "Noto Serif Devanagari", "Noto Sans Devanagari", "Lohit Devanagari", "Annapurna SIL", "FreeSerif"],
	"Kannada": ["Nirmala UI", "Tunga", "Noto Serif Kannada", "Noto Sans Kannada", "Lohit Kannada", "Kedage", "FreeSerif"],
	"Tamil": ["Nirmala UI", "Latha", "Noto Serif Tamil", "Noto Sans Tamil", "Lohit Tamil", "FreeSerif"],
	"Telugu": ["Nirmala UI", "Gautami", "Noto Serif Telugu", "Noto Sans Telugu", "Lohit Telugu"],
	"Malayalam": ["Nirmala UI", "Kartika", "Noto Serif Malayalam", "Noto Sans Malayalam", "Rachana", "Lohit Malayalam", "FreeSerif"],
	"Bengali": ["Nirmala UI", "Vrinda", "Shonar Bangla", "Noto Serif Bengali", "Noto Sans Bengali", "Lohit Bengali", "FreeSerif"],
	"Gujarati": ["Nirmala UI", "Shruti", "Noto Serif Gujarati", "Noto Sans Gujarati", "Lohit Gujarati", "FreeSerif"],
	"Gurmukhi": ["Nirmala UI", "Raavi", "Noto Sans Gurmukhi", "Lohit Gurmukhi", "FreeSerif"],
	"Oriya": ["Nirmala UI", "Kalinga", "Noto Sans Oriya", "Lohit Odia", "FreeSerif"],
}

_RANGE_RE = None


def _script_regex():
	global _RANGE_RE
	if _RANGE_RE is None:
		parts = []
		for _n, _t, ranges, _l, _c in SCRIPTS:
			for a, b in ranges:
				parts.append("\\u%04x-\\u%04x" % (a, b) if b <= 0xFFFF else "")
		_RANGE_RE = re.compile("[%s]" % "".join(parts))
	return _RANGE_RE


def script_of(ch):
	o = ord(ch)
	if o in SHARED:
		return None
	for name, _t, ranges, _l, _c in SCRIPTS:
		for a, b in ranges:
			if a <= o <= b:
				return name
	return None


def strip_comments(text):
	out = []
	for ln in text.split("\n"):
		i, cut = 0, -1
		while i < len(ln):
			if ln[i] == "\\":
				i += 2
				continue
			if ln[i] == "%":
				cut = i
				break
			i += 1
		out.append(ln if cut < 0 else ln[:cut])
	return "\n".join(out)


def count(text):
	"""Characters of each script in ``text`` (comments ignored): dict name -> count."""
	counts = {}
	for ch in _script_regex().findall(strip_comments(text)):
		s = script_of(ch)
		if s:
			counts[s] = counts.get(s, 0) + 1
	return counts


def first_line_with(text, name):
	"""1-based line of the first character of script ``name`` (comments ignored), or None."""
	for i, ln in enumerate(strip_comments(text).split("\n"), 1):
		for ch in _script_regex().findall(ln):
			if script_of(ch) == name:
				return i
	return None


def has_indic(text):
	return any(n in INDIC for n in count(text))


def describe(counts):
	return ", ".join(n for n, _c in sorted(counts.items(), key=lambda kv: -kv[1]))


# ------------------------------------------------------------------ what the preamble already does

def _langs_in(preamble):
	langs = set()
	for m in re.finditer(r"\\set(?:main|other)languages?\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}", preamble):
		langs.update(x.strip().lower() for x in m.group(1).split(","))
	for m in re.finditer(r"\\babelprovide\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}", preamble):
		langs.add(m.group(1).strip().lower())
	for m in re.finditer(r"\\babelfont\s*\[([^\]]*)\]", preamble):
		langs.update(x.strip().lower() for x in m.group(1).split(","))
	for m in re.finditer(r"\\usepackage\s*\[([^\]]*)\]\s*\{babel\}", preamble):
		langs.update(x.strip().lower().split("=")[0] for x in m.group(1).split(","))
	return langs


def configured_scripts(preamble):
	"""Scripts for which the preamble loads a font with the right Script= or sets the language up."""
	pre = strip_comments(preamble)
	done = set()
	for m in re.finditer(r"Script\s*=\s*\{?([A-Za-z]+)", pre):
		v = m.group(1).lower()
		for name, tag, _r, _l, _c in SCRIPTS:
			if v == tag.lower() or (name == "Oriya" and v == "odia") or (name == "Bengali" and v == "bangla"):
				done.add(name)
	langs = _langs_in(pre)
	for name, _t, _r, lnames, _c in SCRIPTS:
		if langs & set(lnames):
			done.add(name)
	return done


def main_font(preamble):
	"""(options, font name) of \\setmainfont, or None."""
	m = re.search(r"\\setmainfont\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}\s*(?:\[([^\]]*)\])?", strip_comments(preamble))
	if not m:
		return None
	opts = ",".join(x for x in (m.group(1), m.group(3)) if x)
	return opts, m.group(2).strip()


def font_in_preamble(preamble, script):
	"""The font the preamble loads for ``script`` (Script= option or a polyglossia family), or ''."""
	pre = strip_comments(preamble)
	tag = BY_NAME[script][1]
	for m in re.finditer(r"\\(?:setmainfont|setsansfont|newfontfamily\s*\\\w+|babelfont\s*(?:\[[^\]]*\])?\s*\{\w+\})\s*\[([^\]]*)\]\s*\{([^}]*)\}", pre):
		if re.search(r"Script\s*=\s*\{?%s\b" % tag, m.group(1), re.I):
			return m.group(2).strip()
	langs = "|".join([tag.lower()] + list(BY_NAME[script][3]))
	m = re.search(r"\\newfontfamily\s*\\(?:%s)font\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}" % langs, pre)
	return m.group(1).strip() if m else ""


def uses_fontspec(preamble):
	pre = strip_comments(preamble)
	return bool(re.search(r"\\usepackage\s*(?:\[[^\]]*\])?\s*\{[^}]*\b(?:fontspec|polyglossia|unicode-math|xeCJK|mathspec)\b", pre)) or "\\babelfont" in pre


def language_code(preamble, counts):
	"""BCP 47 language of the document (for Word output), or ''."""
	pre = strip_comments(preamble)
	m = re.search(r"\\setmainlanguage\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}", pre)
	if m:
		return LANG_CODE.get(m.group(1).strip().lower(), "")
	m = re.search(r"\\usepackage\s*\[([^\]]*)\]\s*\{babel\}", pre)
	if m:
		last = [x.strip().lower() for x in m.group(1).split(",") if x.strip()]
		for l in reversed(last):
			if l.split("=")[0] in LANG_CODE:
				return LANG_CODE[l.split("=")[0]]
	if counts:
		top = max(counts.items(), key=lambda kv: kv[1])[0]
		return BY_NAME[top][4]
	return ""


# ------------------------------------------------------------------ fonts on this computer

_font_cache = None


def installed_font_names():
	"""Lower-case names of fonts installed on this computer (best effort, cached)."""
	global _font_cache
	if _font_cache is not None:
		return _font_cache
	names = set()
	if sys.platform == "win32":
		try:
			import winreg
			for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
				try:
					key = winreg.OpenKey(root, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts")
				except OSError:
					continue
				i = 0
				while True:
					try:
						value = winreg.EnumValue(key, i)[0]
					except OSError:
						break
					i += 1
					value = re.sub(r"\s*\((?:TrueType|OpenType|All res)\)\s*$", "", value)
					for part in value.split("&"):
						names.add(part.strip().lower())
		except Exception:
			pass
	else:
		try:
			out = subprocess.run(["fc-list", ":", "family"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30).stdout.decode("utf-8", "replace")
			for ln in out.splitlines():
				for part in ln.split(","):
					names.add(part.strip().replace("\\", "").lower())
		except Exception:
			pass
	_font_cache = names
	return names


_STYLE_WORDS = ("regular", "bold", "italic", "oblique", "medium", "heavy", "black", "light", "thin", "semibold", "semilight",
	"extrabold", "extralight", "demibold", "book", "condensed")


def registry_font_families(user_only=False):
	"""Font family names from the Windows registry (all users and this user, or only this user), in their own spelling."""
	out = []
	if sys.platform != "win32":
		return out
	try:
		import winreg
	except ImportError:
		return out
	for root in ((winreg.HKEY_CURRENT_USER,) if user_only else (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER)):
		try:
			key = winreg.OpenKey(root, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts")
		except OSError:
			continue
		i = 0
		while True:
			try:
				value = winreg.EnumValue(key, i)[0]
			except OSError:
				break
			i += 1
			if not re.search(r"\((?:TrueType|OpenType)\)\s*$", value):
				continue  # bitmap and vector fonts of old Windows: not usable by XeLaTeX
			value = re.sub(r"\s*\((?:TrueType|OpenType)\)\s*$", "", value)
			for part in value.split("&"):
				words = part.strip().split()
				while len(words) > 1 and words[-1].lower() in _STYLE_WORDS:
					words.pop()
				name = " ".join(words)
				if name and name not in out:
					out.append(name)
	return out


def font_installed(name):
	"""True, False, or None when this cannot be checked."""
	names = installed_font_names()
	if not names:
		return None
	n = name.strip().lower()
	return any(x == n or x.startswith(n + " ") for x in names)


def has_italic(name):
	"""True when an italic (or oblique) style of the font family is installed, False when not, None if unknown."""
	names = installed_font_names()
	if not names:
		return None
	n = name.strip().lower()
	return any(x.startswith(n + " ") and ("italic" in x[len(n):] or "oblique" in x[len(n):]) for x in names)


def font_for(script, cfg):
	"""Font for ``script``: the user's choice, else the first suggested font that is installed."""
	chosen = (cfg.get("script_fonts") or {}).get(script, "").strip()
	if chosen:
		return chosen
	for cand in SUGGESTED.get(script, [DEFAULT_FONT]):
		if font_installed(cand):
			return cand
	return DEFAULT_FONT


# ------------------------------------------------------------------ native digits

# script -> code point of its digit zero
DIGIT_ZERO = {"Devanagari": 0x0966, "Bengali": 0x09E6, "Gurmukhi": 0x0A66, "Gujarati": 0x0AE6, "Oriya": 0x0B66,
	"Tamil": 0x0BE6, "Telugu": 0x0C66, "Kannada": 0x0CE6, "Malayalam": 0x0D66}

# digit commands of polyglossia that end their loop at an @ sign. Given \arabic{page} or \thepage they print
# "0@" instead of the number. (command, script, condition under which polyglossia defines it)
FRAGILE_DIGITS = [
	("kannadadigits", "Kannada"),
	("devanagaridigits", "Devanagari"),
	("bengalidigits", "Bengali"),
	("odiadigits", "Oriya"),
	("digits", "Gurmukhi"),
]
FRAGILE_RE = re.compile(r"\\(kannadadigits|devanagaridigits|bengalidigits|odiadigits|digits)\s*\{\s*(\\(?:arabic\s*\{[^{}]*\}|the\w+|value\s*\{[^{}]*\}|number\b|@arabic)[^{}]*)\}")


def _digit_case(script):
	zero = DIGIT_ZERO[script]
	parts = ["\\ifx%d#1%s\\else" % (k, chr(zero + k)) for k in range(10)]
	return "".join(parts) + "#1" + "\\fi" * 10


def native_digits_code(script):
	"""Preamble lines that print every \\arabic number (pages, chapters, sections, footnotes, lists,
	equations) in the digits of ``script``. Fully expandable, so it also works in the table of contents,
	references, PDF bookmarks and headers. Returns [] for scripts without digits."""
	if script not in DIGIT_ZERO:
		return []
	return [
		"\\makeatletter",
		"%% page, section, footnote and list numbers in %s digits" % script,
		"\\def\\lb@stop{\\lb@stop}",
		"\\def\\lb@digits#1{\\ifx\\lb@stop#1\\else\\lb@onedigit{#1}\\expandafter\\lb@digits\\fi}",
		"\\def\\lb@onedigit#1{%s}" % _digit_case(script),
		"\\def\\@arabic#1{\\expandafter\\lb@digits\\number#1\\lb@stop}",
		"\\makeatother",
	]


# the digit packages of polyglossia (script -> package) and the digit command of every script
DIGIT_PACKAGES = {"Devanagari": "devanagaridigits", "Bengali": "bengalidigits", "Gurmukhi": "gurmukhidigits", "Oriya": "odiadigits"}
DIGIT_COMMANDS = {"Devanagari": "devanagaridigits", "Bengali": "bengalidigits", "Gurmukhi": "digits", "Oriya": "odiadigits",
	"Kannada": "kannadadigits", "Tamil": "tamildigits", "Telugu": "telugudigits", "Malayalam": "malayalamdigits", "Gujarati": "gujaratidigits"}

# where numbers can be printed in native digits: key, label, counters (None: see the code)
DIGIT_PLACES = [
	("page", "Page numbers (also in the contents and headers)", ("page",)),
	("sections", "Chapter and section numbers", ("chapter", "section", "subsection", "subsubsection", "paragraph", "subparagraph")),
	("notes", "Footnote and endnote numbers", ("footnote", "mpfootnote", "endnote")),
	("floats", "Table and figure numbers", ("table", "figure")),
	("equations", "Equation numbers", ("equation",)),
	("lists", "Numbered lists", ("enumi", "enumii", "enumiii", "enumiv")),
	("other", "Other numbers (theorems, numbered blocks of your own)", None),
	("date", "Dates (\\today)", None),
]
PLACE_KEYS = [p[0] for p in DIGIT_PLACES]
DIGIT_PKG_RE = re.compile(r"^[ \t]*\\usepackage\s*\{(?:devanagari|bengali|gurmukhi|odia)digits\}[ \t]*\n?", re.M)


def digit_commands_code(script_list):
	"""\\usepackage lines of the digit packages and safe digit commands (\\devanagaridigits{...},
	\\kannadadigits{...}...) for the scripts in ``script_list``. The commands accept anything that
	expands to a number, also \\thepage or \\arabic{page}, so they never print 0@."""
	scs = [s for s in script_list if s in DIGIT_COMMANDS]
	if not scs:
		return []
	lines = ["\\usepackage{%s}" % DIGIT_PACKAGES[s] for s in scs if s in DIGIT_PACKAGES]
	lines += ["\\makeatletter", "%% digit commands that also work with counters, for example \\%s{\\thepage} or \\%s{2025}" % (DIGIT_COMMANDS[scs[0]], DIGIT_COMMANDS[scs[0]]),
		"\\def\\lb@stop{\\lb@stop}"]
	for s in scs:
		n = "lb@" + s
		lines += [
			"\\def\\%s@one#1{\\ifx\\relax#1\\else%s\\fi}" % (n, _digit_case(s)),
			"\\def\\%s@loop#1{\\ifx\\lb@stop#1\\else\\%s@one{#1}\\expandafter\\%s@loop\\fi}" % (n, n, n),
			# \value{counter} is a count register, not digits: it goes through \number first
			"\\def\\%s@arg#1#2\\lb@nil{\\ifx\\value#1\\expandafter\\@firstoftwo\\else\\expandafter\\@secondoftwo\\fi"
			"{\\expandafter\\%s@loop\\number\\value#2\\lb@stop}{\\expandafter\\%s@loop\\expanded{#1#2}\\lb@stop}}" % (n, n, n),
			"\\def\\%s#1{\\%s@arg#1\\relax\\lb@nil}" % (DIGIT_COMMANDS[s], n),
		]
		if s == "Gurmukhi":
			lines.append("\\let\\gurmukhidigits\\digits")
	lines.append("\\makeatother")
	return lines


def native_counter_code(script, places=None, chapters=False):
	"""Lines that print the numbers of the chosen ``places`` (keys of DIGIT_PLACES; None = all) in the
	digits of ``script``; the other numbers stay 1, 2, 3. Needs digit_commands_code(script) before it.
	Fully expandable, so it also works in the contents, references, PDF bookmarks and headers.
	``chapters``: the class has chapters, so table, figure and equation numbers such as 2.3 follow their own place."""
	if script not in DIGIT_COMMANDS:
		return []
	places = PLACE_KEYS if places is None else [p for p in places if p in PLACE_KEYS]
	everywhere = all(p in places for p in PLACE_KEYS if p != "date")
	L = ["\\makeatletter",
		"%% numbers in %s digits: %s" % (script, "everywhere" if everywhere else ", ".join(l.split(" (")[0].lower() for k, l, _c in DIGIT_PLACES if k in places and k != "date") or "none"),
		"\\def\\lb@native#1{\\expandafter\\lb@%s@loop\\number#1\\lb@stop}" % script,
		"\\def\\lb@num#1#2{\\csname lb@k@\\ifcsname lb@k@#1\\endcsname#1\\else other\\fi\\endcsname{\\number#2}{\\lb@native#2}}",
		"\\def\\@arabic#1{\\lb@num{\\expandafter\\@gobble\\string#1}#1}",
		"\\let\\lb@k@other\\%s" % ("@secondoftwo" if (everywhere or "other" in places) else "@firstoftwo"),
	]
	if not everywhere:
		for key, _label, counters in DIGIT_PLACES:
			if counters:
				which = "@secondoftwo" if key in places else "@firstoftwo"
				L += ["\\let\\lb@k@c@%s\\%s" % (c, which) for c in counters]
		if chapters:
			for c in ("figure", "table", "equation"):
				L.append("\\def\\the%s{\\ifnum\\c@chapter>\\z@\\lb@num{c@%s}\\c@chapter.\\fi\\lb@num{c@%s}\\c@%s}" % (c, c, c, c))
	L.append("\\makeatother")
	return L


def native_digits_code(script):
	"""Old name: native digits for every number (digit command and counters)."""
	return digit_commands_code([script]) + native_counter_code(script)


def places_from_text(s):
	"""Read back the places written by native_counter_code: list of place keys, or None if there is none."""
	if not re.search(r"\\def\\@arabic#1\{\\lb@num", s):
		return None
	flags = dict(re.findall(r"\\let\\lb@k@(c@\w+|other)\\@(first|second)oftwo", s))
	other = flags.get("other") == "second"
	out = []
	for key, _label, counters in DIGIT_PLACES:
		if key == "date":
			continue
		if counters:
			f = flags.get("c@" + counters[0])
			if f == "second" or (f is None and other):
				out.append(key)
		elif key == "other" and other:
			out.append(key)
	return out


DIGIT_CODE_RE = re.compile(
	r"^[ \t]*(?:\\def\\lb@\w+(?:@\w+)*(?:#1#2\\lb@nil|#1#2|#1)?\{[^\n]*|\\let\\lb@k@[\w@]+\\@\w+|\\let\\gurmukhidigits\\digits|"
	r"\\def\\@arabic#1\{\\(?:lb@num|expandafter\\lb@dig)[^\n]*|\\def\\(?:%s)#1\{\\(?:expandafter\\)?lb@[^\n]*|"
	r"\\def\\the(?:figure|table|equation)\{\\ifnum\\c@chapter>\\z@\\lb@num[^\n]*)[ \t]*\n?" % "|".join(sorted(set(DIGIT_COMMANDS.values()))), re.M)


def uses_fragile_digits(text):
	"""Places where a polyglossia digit command is given a counter: [(line, command)]."""
	out = []
	plain = strip_comments(text)
	safe = set(re.findall(r"\\def\\(\w+)#1\{\\(?:expandafter\\lb@\w+@loop\\expanded|lb@\w+@arg#1\\relax)", plain))
	for i, ln in enumerate(plain.split("\n"), 1):
		for m in FRAGILE_RE.finditer(ln):
			if m.group(1) not in safe:
				out.append((i, m.group(1)))
	return out


def digits_fix(text):
	"""Code that makes the polyglossia digit commands (\\kannadadigits and the like) accept anything
	that expands to a number, such as \\arabic{page} or \\thepage. '' when the text does not use them."""
	plain = strip_comments(text)
	used = set(re.findall(r"\\(kannadadigits|devanagaridigits|bengalidigits|odiadigits|digits)\b", plain))
	# commands that the preamble already defines safely (Document Settings writes them) need no repair
	used -= set(re.findall(r"\\def\\(\w+)#1\{\\(?:expandafter\\lb@\w+@loop\\expanded|lb@\w+@arg#1\\relax)", plain))
	if not used:
		return ""
	lines = ["% Safe digit commands added by LaTeX Builder for this build only", "\\makeatletter",
		"\\providecommand\\lb@stop{\\lb@stop}"]
	for cmd, script in FRAGILE_DIGITS:
		if cmd not in used:
			continue
		name = "lb@%s" % cmd
		new = "\\def\\%s#1{\\expandafter\\%s@loop\\expanded{#1}\\lb@stop}" % (cmd, name)
		lines += [
			"\\def\\%s@one#1{%s}" % (name, _digit_case(script)),
			"\\def\\%s@loop#1{\\ifx\\lb@stop#1\\else\\%s@one{#1}\\expandafter\\%s@loop\\fi}" % (name, name, name),
			("\\@ifpackageloaded{gurmukhidigits}{%s}{}" % new) if cmd == "digits" else ("\\@ifundefined{%s}{}{%s}" % (cmd, new)),
		]
	lines.append("\\makeatother")
	return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ the automatic font setup

def _fs_opts(*parts):
	parts = [p.strip().strip(",") for p in parts if p and p.strip().strip(",")]
	return "[%s]" % ",".join(parts) if parts else ""


def _class_lines(name, family):
	cls = "\\lbclass" + name
	lines = ["\\newXeTeXintercharclass%s" % cls]
	for a, b in BY_NAME[name][2]:
		lines.append("\\count255=\"%04X \\loop\\ifnum\\count255<\"%04X \\XeTeXcharclass\\count255=%s \\advance\\count255 by 1 \\repeat" % (a, b + 1, cls))
	for o in SHARED:
		if BY_NAME[name][2][0][0] <= o <= BY_NAME[name][2][0][1]:
			lines.append("\\XeTeXcharclass\"%04X=0" % o)
	lines += [
		"\\XeTeXinterchartoks 0 %s = {\\begingroup%s}" % (cls, family),
		"\\XeTeXinterchartoks 4095 %s = {\\begingroup%s}" % (cls, family),
		"\\XeTeXinterchartoks %s 0 = {\\endgroup}" % cls,
		"\\XeTeXinterchartoks %s 4095 = {\\endgroup}" % cls,
	]
	return lines


def font_fix(preamble, counts, engine, cfg):
	"""LaTeX code that sets fonts for the Indian scripts the preamble does not handle.

	Returns (code, notes); code is '' when nothing is needed. The code is loaded at the end of the
	preamble, so it can re-declare the main font with the right Script= option.
	"""
	used = [n for n, _c in sorted(counts.items(), key=lambda kv: -kv[1]) if n in INDIC]
	if not used or engine not in ("xelatex", "lualatex"):
		return "", []
	done = configured_scripts(preamble)
	missing = [n for n in used if n not in done]
	if not missing:
		return "", []
	lua = engine == "lualatex"
	notes = []
	lines = ["% Font setup added by LaTeX Builder for this build only"]
	if not re.search(r"\\usepackage\s*(?:\[[^\]]*\])?\s*\{[^}]*\bfontspec\b", strip_comments(preamble)):
		lines.append("\\usepackage{fontspec}")
	mf = main_font(preamble)
	primary = used[0]
	rest = list(missing)
	if primary in missing:
		rest.remove(primary)
		extra = "Renderer=HarfBuzz" if lua else ""
		if mf:
			opts, name = mf
			opts = re.sub(r"(?:^|,)\s*Script\s*=\s*[^,]*", "", opts)
			lines.append("\\setmainfont%s{%s}" % (_fs_opts(opts, "Script=" + BY_NAME[primary][1], extra), name))
			notes.append("The main font %s was loaded with Script=%s, so %s letters join correctly." % (name, BY_NAME[primary][1], primary))
		else:
			name = font_for(primary, cfg)
			lines.append("\\setmainfont%s{%s}" % (_fs_opts("Script=" + BY_NAME[primary][1], extra), name))
			notes.append("%s text was found but no font was set, so %s was used." % (primary, name))
	if rest:
		if lua:
			notes.append("%s text needs its own font. With LuaLaTeX this is not set automatically; build with XeLaTeX or wrap the text in a font command." % ", ".join(rest))
		else:
			lines.append("\\XeTeXinterchartokenstate=1")
			for o in JOINERS:
				lines.append("\\XeTeXcharclass\"%04X=4096" % o)
			for name in rest:
				font = font_for(name, cfg)
				fam = "\\lbfont" + name
				lines.append("\\newfontfamily%s[Script=%s]{%s}" % (fam, BY_NAME[name][1], font))
				lines += _class_lines(name, fam)
			notes.append("Fonts were switched automatically for %s text (%s)." % (", ".join(rest), ", ".join(font_for(n, cfg) for n in rest)))
	return "\n".join(lines) + "\n", notes
