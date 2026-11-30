# -*- coding: utf-8 -*-
"""Environments of the user's own: the preamble code for them and the packages they need. No wx imports.

A definition is written as ordinary LaTeX lines (\\newenvironment, \\newtheorem or \\newtcolorbox), so the
import of Document settings keeps it word for word, and it can be found and replaced later by its name.
"""

import re

from . import pkgedit

KINDS = [
	("block", "Text block with its own format"),
	("theorem", "Numbered block, like Theorem 1 or Example 2"),
	("box", "Box with a frame"),
	("own", "My own begin and end code"),
]
STYLES = [("", "Normal"), ("\\itshape", "Italic"), ("\\bfseries", "Bold"), ("\\scshape", "Small capitals"), ("\\sffamily", "Sans-serif")]
SIZES = [("", "Normal"), ("\\footnotesize", "Smaller"), ("\\small", "Small"), ("\\large", "Large"), ("\\Large", "Larger")]
ALIGNS = [("", "As the text"), ("\\raggedright", "Left"), ("\\centering", "Centred"), ("\\raggedleft", "Right")]
INDENTS = [("", "None"), ("quote", "Both sides, like a quotation")]
SPACES = [("", "None"), ("\\smallskip", "Small"), ("\\medskip", "Medium"), ("\\bigskip", "Large")]
SPACINGS = [("", "As the text"), ("1", "Single"), ("1.5", "One and a half"), ("2", "Double")]
COLOURS = [("", "Black (normal)"), ("blue", "Blue"), ("red", "Red"), ("green!50!black", "Green"), ("orange", "Orange"), ("violet", "Violet"), ("gray", "Grey"), ("brown", "Brown")]
NUMBERINGS = [("", "Numbered 1, 2, 3"), ("chapter", "Numbered within chapters (2.1)"), ("section", "Numbered within sections (2.1)"), ("*", "Not numbered")]
THEOREM_STYLES = [("plain", "Italic text"), ("definition", "Upright text"), ("remark", "Upright text, italic title")]

# packages the user may want inside a block: (name, label)
EXTRA_PACKAGES = [
	("xcolor", "xcolor: colours"), ("tcolorbox", "tcolorbox: boxes"), ("setspace", "setspace: line spacing"),
	("ragged2e", "ragged2e: better left and right alignment"), ("multicol", "multicol: text in columns"),
	("enumitem", "enumitem: list layout"), ("amsmath", "amsmath: mathematics"), ("amssymb", "amssymb: math symbols"),
	("amsthm", "amsthm: theorems and proofs"), ("graphicx", "graphicx: pictures"), ("changepage", "changepage: wider or narrower text"),
	("framed", "framed: frame or shade around text"), ("fontspec", "fontspec: fonts (XeLaTeX)"),
]

# environments of LaTeX and common packages: a new environment may not take these names
RESERVED = set("""document itemize enumerate description center flushleft flushright quote quotation verse verbatim
abstract figure table tabular tabularx longtable equation align gather multline minipage proof lstlisting titlepage
thebibliography appendix multicols landscape justify list trivlist array eqnarray math displaymath split cases
matrix pmatrix bmatrix tcolorbox frame framed""".split())

DEF_RE = re.compile(r"\\(?:re)?(?:newenvironment|newtheorem|newtcolorbox|NewDocumentEnvironment|RenewDocumentEnvironment|DeclareTColorBox|NewTColorBox|newmdenv)\s*\*?\s*(?:\[[^\]]*\]\s*)?\{(\w+\*?)\}")


def defined_environments(text):
	"""Names of environments defined in ``text`` (comments ignored), in order."""
	out = []
	for m in DEF_RE.finditer(pkgedit.mask_comments(text)):
		if m.group(1) not in out:
			out.append(m.group(1))
	return out


# an environment named x defines the command \x, so these common commands cannot be used as names
COMMANDS = set("""rule par item label text line box frame title author date caption footnote url ref cite color emph
small large Large LARGE huge Huge tiny normalsize footnotesize scriptsize hline vspace hspace newline newpage space and
the def let relax begin end input include index value list table figure math array vector circle oval put framebox
makebox mbox fbox parbox raisebox sbox savebox usebox phantom strut today hfill vfill fill appendix top bottom left right
over under sum prod int lim max min sin cos tan log exp det dim ker gcd arg deg inf sup sec path verb href link empty
rm bf it sl sf tt sc em cal textbf textit part chapter section subsection paragraph enspace quad qquad bar hat dot vec
tilde check breve acute grave matrix cases split align gather centering raggedright raggedleft noindent indent clearpage
cleardoublepage maketitle tableofcontents listoffigures listoftables bibliography item marginpar thanks and or not in
mid lefteqn eqref pageref nocite thepage arabic roman Roman alph Alph fnsymbol number counter year month day""".split())


def valid_name(name):
	return bool(re.match(r"^[A-Za-z]+$", name or ""))


def name_problem(name, text=""):
	"""Why ``name`` cannot be used for a new environment, or None. ``text``: the preamble, for own commands."""
	if not valid_name(name):
		return "Type a name made of letters only, for example note."
	if name in RESERVED or name in COMMANDS:
		return "%s is already used by LaTeX. Choose another name, for example my%s." % (name, name)
	if re.search(r"\\(?:re)?newcommand\*?\s*\{?\\%s(?![A-Za-z])|\\def\\%s(?![A-Za-z])|\\(?:New|Renew|Declare)DocumentCommand\s*\{?\\%s(?![A-Za-z])" % ((re.escape(name),) * 3), pkgedit.mask_comments(text)):
		return "The preamble already has a command \\%s. Choose another name." % name
	return None


def _group_end(text, i):
	"""``text[i]`` is '{' or '['; index after the matching closing bracket, or -1."""
	open_ch = text[i]
	close_ch = "}" if open_ch == "{" else "]"
	depth = 0
	j = i
	while j < len(text):
		c = text[j]
		if c == "\\":
			j += 2
			continue
		if c == open_ch:
			depth += 1
		elif c == close_ch:
			depth -= 1
			if depth == 0:
				return j + 1
		j += 1
	return -1


def _definition_span(text, name):
	"""(start, end) of the command defining ``name`` with all its arguments, or None."""
	masked = pkgedit.mask_comments(text)
	for m in DEF_RE.finditer(masked):
		if m.group(1) != name:
			continue
		j = m.end()
		while True:
			k = j
			while k < len(text) and text[k] in " \t":
				k += 1
			if k < len(text) and text[k] == "\n" and k + 1 < len(text) and text[k + 1] in "{[":
				k += 1
			if k < len(text) and text[k] in "{[":
				e = _group_end(text, k)
				if e < 0:
					break
				j = e
			else:
				break
		return m.start(), j
	return None


def remove_definition(text, name):
	"""``text`` without the definition of ``name`` (and the \\theoremstyle or font line written just before it)."""
	span = _definition_span(text, name)
	if span is None:
		return text
	a, b = span
	ls = text.rfind("\n", 0, a) + 1
	le = text.find("\n", b)
	le = len(text) if le < 0 else le
	if not text[ls:a].strip() and not pkgedit.mask_comments(text[b:le]).strip():
		a, b = ls, min(le + 1, len(text))
	text = text[:a] + text[b:]
	# a \theoremstyle or \newfontfamily line of this environment right before it
	prev_end = a
	prev_start = text.rfind("\n", 0, max(0, prev_end - 1)) + 1
	prev = text[prev_start:prev_end]
	if re.match(r"^[ \t]*\\theoremstyle\{\w+\}[ \t]*\n?$", prev):
		text = text[:prev_start] + text[prev_end:]
	return re.sub(r"^[ \t]*\\newfontfamily\\lbenvfont%s\b[^\n]*\n?" % re.escape(name), "", text, flags=re.M)


def _pick(pairs, i):
	return pairs[max(0, min(int(i or 0), len(pairs) - 1))][0]


def build(spec):
	"""Preamble code and packages for a new environment.

	spec: dict with name, kind (key of KINDS), word (title word), ask_title, style, size, align, indent,
	space, spacing, colour (keys of the lists above), numbering, theorem_style, font, script (fontspec
	Script name or ""), begin, end (for 'own'), packages (list of names).
	Returns (code, [(package, options)]).
	"""
	name = spec["name"]
	kind = spec.get("kind", "block")
	word = (spec.get("word") or "").strip()
	pkgs = []

	def need(p, o=""):
		if p not in [x[0] for x in pkgs]:
			pkgs.append((p, o))

	lines = []
	font_cmd = ""
	if spec.get("font", "").strip():
		need("fontspec")
		opt = "[Script=%s]" % spec["script"] if spec.get("script") else ""
		lines.append("\\newfontfamily\\lbenvfont%s%s{%s}" % (name, opt, spec["font"].strip()))
		font_cmd = "\\lbenvfont%s" % name
	style, size, colour = spec.get("style", ""), spec.get("size", ""), spec.get("colour", "")
	font_fmt = "".join(x for x in (font_cmd, style, size) if x)
	fmt = font_fmt
	if colour and kind != "box":
		need("xcolor")
		fmt += "\\color{%s}" % colour

	if kind == "theorem":
		need("amsthm")
		lines.append("\\theoremstyle{%s}" % (spec.get("theorem_style") or "plain"))
		num = spec.get("numbering", "")
		star = "*" if num == "*" else ""
		within = "[%s]" % num if num in ("chapter", "section") else ""
		lines.append("\\newtheorem%s{%s}{%s}%s" % (star, name, word or name.capitalize(), within))
	elif kind == "box":
		need("tcolorbox", "breakable")
		need("xcolor")
		c = colour or "blue"
		opts = ["colback=%s!5!white" % c, "colframe=%s!75!black" % c, "breakable"]
		if font_fmt:
			opts.append("fontupper=%s" % font_fmt)
		if spec.get("align"):
			opts.append("halign=%s" % {"\\raggedright": "left", "\\centering": "center", "\\raggedleft": "right"}[spec["align"]])
		arg = ""
		if spec.get("ask_title"):
			opts.append("title={#1}")
			arg = "[1]"
		elif word:
			opts.append("title={%s}" % word)
		lines.append("\\newtcolorbox{%s}%s{%s}" % (name, arg, ",".join(opts)))
	elif kind == "own":
		arg = "[1]" if spec.get("ask_title") else ""
		lines.append("\\newenvironment{%s}%s{%s}{%s}" % (name, arg, (spec.get("begin") or "").strip(), (spec.get("end") or "").strip()))
	else:
		begin, end = [], []
		space = spec.get("space", "")
		if space:
			begin.append("\\par" + space)
		if spec.get("indent") == "quote":
			begin.append("\\begin{quote}")
		if spec.get("spacing"):
			need("setspace")
			begin.append("\\begin{spacing}{%s}" % spec["spacing"])
		if spec.get("align"):
			begin.append(spec["align"])
		if fmt:
			begin.append(fmt)
		if spec.get("ask_title"):
			begin.append("\\noindent\\textbf{#1}\\enspace")
		elif word:
			begin.append("\\noindent\\textbf{%s}\\enspace" % word)
		if spec.get("spacing"):
			end.append("\\end{spacing}")
		if spec.get("indent") == "quote":
			end.append("\\end{quote}")
		end.append("\\par" + space if space else "\\par")
		arg = "[1]" if spec.get("ask_title") else ""
		lines.append("\\newenvironment{%s}%s{%s}{%s}" % (name, arg, "".join(begin) if begin else "\\par", "".join(end)))
	for p in spec.get("packages") or []:
		need(p)
	return "\n".join(lines) + "\n", pkgs


def apply(text, spec, replace=False):
	"""Add the environment to the preamble of ``text``. Returns (new text, added packages) or (None, msg)."""
	if pkgedit.preamble_end(text) is None:
		return None, "no preamble"
	name = spec["name"]
	if name in defined_environments(text):
		if not replace:
			return None, "exists"
		text = remove_definition(text, name)
	code, pkgs = build(spec)
	added = []
	for p, o in pkgs:
		new, what = pkgedit.set_package(text, p, o, merge=True)
		if what == "added":
			added.append(p)
		text = new
	# before hyperref and the packages after it, so that cleveref knows the new theorems
	return pkgedit.insert_preamble_code(text, code, before=pkgedit.LAST_GROUP), added


def usage(spec, inner="\u2038"):
	"""The text to insert for one use of the environment."""
	arg = "{Title}" if spec.get("ask_title") else ""
	return "\\begin{%s}%s\n%s\n\\end{%s}\n" % (spec["name"], arg, inner, spec["name"])


# environments offered in Insert, Environment that need a package or a definition first
THEOREM_LIKE = {"theorem": "Theorem", "lemma": "Lemma", "corollary": "Corollary", "proposition": "Proposition",
	"definition": "Definition", "example": "Example", "remark": "Remark", "exercise": "Exercise"}
ENV_PACKAGES = {
	"multicols": [("multicol", "")], "landscape": [("pdflscape", "")], "justify": [("ragged2e", "")],
	"lstlisting": [("listings", "")], "align": [("amsmath", "")], "align*": [("amsmath", "")], "gather": [("amsmath", "")],
	"gather*": [("amsmath", "")], "multline": [("amsmath", "")], "multline*": [("amsmath", "")], "equation*": [("amsmath", "")],
	"proof": [("amsthm", "")], "tabularx": [("tabularx", "")], "longtable": [("longtable", "")], "tcolorbox": [("tcolorbox", "")],
	"spacing": [("setspace", "")], "framed": [("framed", "")], "shaded": [("framed", ""), ("xcolor", "")],
	"comment": [("comment", "")], "subfigure": [("subcaption", "")], "wrapfigure": [("wrapfig", "")],
}


def setup_for(name, text):
	"""Spec for a theorem-like name that is not defined in ``text`` yet, else None."""
	if name in THEOREM_LIKE and name not in defined_environments(text):
		style = "definition" if name in ("definition", "example", "exercise") else ("remark" if name == "remark" else "plain")
		return {"name": name, "kind": "theorem", "word": THEOREM_LIKE[name], "theorem_style": style, "numbering": ""}
	return None
