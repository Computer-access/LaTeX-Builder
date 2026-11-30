# -*- coding: utf-8 -*-
"""Check a document for common mistakes without running LaTeX.

Finds unbalanced braces, environments that are not closed or closed with the wrong name, unclosed
math, characters that need a backslash, missing files, missing labels and citation keys, and font
problems with Indian scripts. Every problem has the file, the line and an explanation.
"""

import os
import re

from . import logparse
from . import project as projmod
from . import scripts

VERBATIM_ENVS = ("verbatim", "verbatim*", "Verbatim", "BVerbatim", "LVerbatim", "lstlisting", "minted", "comment", "filecontents", "filecontents*", "luacode", "luacode*", "alltt")
MATH_ENVS = ("equation", "equation*", "align", "align*", "alignat", "alignat*", "gather", "gather*", "multline", "multline*",
	"flalign", "flalign*", "eqnarray", "eqnarray*", "math", "displaymath", "split", "aligned", "gathered", "cases", "array",
	"matrix", "pmatrix", "bmatrix", "Bmatrix", "vmatrix", "Vmatrix", "smallmatrix", "dmath", "dmath*", "IEEEeqnarray")
AMP_ENVS = ("tabular", "tabular*", "tabularx", "tabulary", "longtable", "longtable*", "xltabular", "supertabular", "tabu", "longtabu",
	"array", "align", "align*", "alignat", "alignat*", "aligned", "alignedat", "split", "flalign", "flalign*", "eqnarray", "eqnarray*",
	"matrix", "pmatrix", "bmatrix", "Bmatrix", "vmatrix", "Vmatrix", "smallmatrix", "cases", "dcases", "rcases", "NiceTabular",
	"NiceArray", "NiceMatrix", "IEEEeqnarray", "tblr", "longtblr", "talltblr", "cvtable", "blockarray", "block")
LIST_ENVS = ("itemize", "enumerate", "description", "list", "trivlist", "compactitem", "compactenum", "compactdesc", "inparaenum",
	"inparaitem", "asparaenum", "asparaitem", "tasks", "checklist", "todolist", "outline", "enumerate*", "itemize*", "description*")
# commands whose first argument is a name, a file or a web address: _ ^ & # are allowed there
NAME_ARGS = ("label", "ref", "eqref", "pageref", "autoref", "cref", "Cref", "vref", "nameref", "hyperref", "cite", "citep", "citet",
	"citealp", "citeauthor", "citeyear", "parencite", "textcite", "autocite", "footcite", "smartcite", "nocite", "fullcite",
	"input", "include", "subfile", "includegraphics", "includepdf", "lstinputlisting", "url", "href", "bibliography",
	"addbibresource", "bibliographystyle", "usepackage", "RequirePackage", "documentclass", "begin", "end", "bibitem",
	"newcommand", "renewcommand", "providecommand", "newenvironment", "renewenvironment", "def", "graphicspath", "includeonly",
	"verb", "path", "nolinkurl", "import", "subimport", "inputminted", "setmainfont", "newfontfamily", "setsansfont",
	"setmonofont", "fontspec", "DeclareMathOperator", "newtheorem", "hypersetup", "definecolor", "color", "textcolor",
	"pagecolor", "colorbox", "setlength", "addtolength", "setcounter", "addtocounter", "settowidth", "index", "glossary", "gls")

# how many {...} arguments of these commands are names (the rest is normal text)
ONE_ARG = {"href": 1, "textcolor": 1, "colorbox": 1, "color": 1, "hyperref": 0, "pagecolor": 1}

IMAGE_EXTS = ("", ".pdf", ".png", ".jpg", ".jpeg", ".eps", ".gif", ".svg", ".bmp", ".tif", ".tiff", ".PNG", ".JPG", ".JPEG", ".PDF")
_ENV_RE = re.compile(r"\\(begin|end)\s*\{([^{}]+)\}")


def _issue(severity, msg, path, line, kind, help_text="", fix=""):
	iss = logparse.LogIssue(severity, msg, path, line, kind=kind, source="check")
	iss.path = path
	if help_text or fix:
		iss.help, iss.fix = help_text, fix
	else:
		logparse.explain(iss)
	return iss


def _blank_comments_and_verbatim(text):
	"""Text with comments, \\verb and verbatim environments replaced by spaces (lines and columns kept)."""
	lines = text.split("\n")
	out = []
	in_verb = None
	for ln in lines:
		if in_verb:
			m = re.search(r"\\end\s*\{%s\}" % re.escape(in_verb), ln)
			if m:
				out.append(" " * m.start() + ln[m.start():])
				in_verb = None
			else:
				out.append(" " * len(ln))
			continue
		buf = list(ln)
		i = 0
		while i < len(ln):
			c = ln[i]
			if c == "\\":
				m = re.match(r"\\verb\*?([^A-Za-z\s*])", ln[i:])
				if m:
					d = m.group(1)
					j = ln.find(d, i + len(m.group(0)))
					j = len(ln) - 1 if j < 0 else j
					for k in range(i, j + 1):
						buf[k] = " "
					i = j + 1
					continue
				m = re.match(r"\\begin\s*\{([^{}]+)\}", ln[i:])
				if m and m.group(1) in VERBATIM_ENVS:
					in_verb = m.group(1)
					rest = ln[i + len(m.group(0)):]
					mm = re.search(r"\\end\s*\{%s\}" % re.escape(in_verb), rest)
					if mm:
						s = i + len(m.group(0))
						for k in range(s, s + mm.start()):
							buf[k] = " "
						in_verb = None
						i = s + mm.start()
						continue
					for k in range(i + len(m.group(0)), len(ln)):
						buf[k] = " "
					break
				i += 2
				continue
			if c == "%":
				for k in range(i, len(ln)):
					buf[k] = " "
				break
			i += 1
		out.append("".join(buf))
	return "\n".join(out)


def _line_of(text, pos):
	return text.count("\n", 0, pos) + 1


def check_braces(clean, path):
	issues = []
	stack = []
	i = 0
	n = len(clean)
	while i < n:
		c = clean[i]
		if c == "\\":
			i += 2
			continue
		if c == "{":
			stack.append(i)
		elif c == "}":
			if stack:
				stack.pop()
			else:
				issues.append(_issue("error", "Closing brace } without an opening brace", path, _line_of(clean, i), "extrabrace"))
		i += 1
	for pos in stack[:5]:
		ln = _line_of(clean, pos)
		col = pos - (clean.rfind("\n", 0, pos) + 1) + 1
		issues.append(_issue("error", "The brace { at column %d is never closed" % col, path, ln, "missingbrace"))
	return issues


def check_environments(clean, path, is_main):
	issues = []
	stack = []
	for m in _ENV_RE.finditer(clean):
		kind, name = m.group(1), m.group(2).strip()
		ln = _line_of(clean, m.start())
		if kind == "begin":
			stack.append((name, ln))
			continue
		if stack and stack[-1][0] == name:
			stack.pop()
			continue
		idx = next((k for k in range(len(stack) - 1, -1, -1) if stack[k][0] == name), None)
		if idx is None:
			issues.append(_issue("error", "\\end{%s} has no matching \\begin{%s}" % (name, name), path, ln, "envextra",
				"There is an \\end{%s} without a matching \\begin{%s}." % (name, name), "Remove this line or add the missing \\begin{%s}." % name))
			continue
		for open_name, open_ln in stack[idx + 1:]:
			iss = _issue("error", "\\begin{%s} is not closed before \\end{%s} on line %d" % (open_name, name, ln), path, open_ln, "envmismatch",
				"The environment %s that starts here must end before %s ends." % (open_name, name),
				"Add \\end{%s} before line %d." % (open_name, ln))
			iss.env = open_name
			issues.append(iss)
		del stack[idx:]
	for name, ln in stack:
		if name == "document" and not is_main:
			continue
		iss = _issue("error", "\\begin{%s} is never closed" % name, path, ln, "unclosed",
			"The environment %s starts here but there is no \\end{%s}." % (name, name), "Add \\end{%s} where the %s should end. Edit, Close the open environment does this at the cursor." % (name, name))
		iss.env = name
		issues.append(iss)
	return issues


def _math_mask(clean):
	"""Per character: True when inside math (environments, \\[ \\], \\( \\), $ $, $$ $$). Also returns problems."""
	mask = [False] * len(clean)
	problems = []
	i, n = 0, len(clean)
	mode = None  # None, "$", "$$", "\\[", "\\(", or ("env", name)
	start = 0
	depth_env = 0
	env_name = None
	while i < n:
		c = clean[i]
		if mode is None:
			if c == "\\":
				m = _ENV_RE.match(clean, i)
				if m and m.group(1) == "begin" and m.group(2).strip() in MATH_ENVS:
					mode, env_name, depth_env, start = "env", m.group(2).strip(), 1, i
					i = m.end()
					continue
				if clean.startswith("\\[", i) or clean.startswith("\\(", i):
					mode, start = clean[i:i + 2], i
					i += 2
					continue
				if clean.startswith("\\]", i) or clean.startswith("\\)", i):
					problems.append(("%s without an opening %s" % (clean[i:i + 2], "\\[" if clean[i + 1] == "]" else "\\("), i, "mathclose"))
				i += 2
				continue
			if c == "$":
				if clean.startswith("$$", i):
					mode, start = "$$", i
					i += 2
					continue
				mode, start = "$", i
				i += 1
				continue
			i += 1
			continue
		# inside math
		mask[i] = True
		if mode == "env":
			if c == "\\":
				m = _ENV_RE.match(clean, i)
				if m and m.group(2).strip() == env_name:
					depth_env += 1 if m.group(1) == "begin" else -1
					if depth_env == 0:
						mode = None
						i = m.end()
						continue
				i += 2
				continue
			i += 1
			continue
		if c == "\\":
			if (mode == "\\[" and clean.startswith("\\]", i)) or (mode == "\\(" and clean.startswith("\\)", i)):
				mode = None
				i += 2
				continue
			i += 2
			continue
		if mode == "$$" and clean.startswith("$$", i):
			mode = None
			i += 2
			continue
		if mode == "$" and c == "$":
			mode = None
			i += 1
			continue
		if mode in ("$", "\\(") and c == "\n" and re.match(r"\n[ \t]*\n", clean[i:]):
			problems.append(("%s is not closed before the end of the paragraph" % ("$" if mode == "$" else "\\("), start, "mathopen"))
			mode = None
		i += 1
	if mode is not None:
		label = {"$": "$", "$$": "$$", "\\[": "\\[", "\\(": "\\("}.get(mode, "\\begin{%s}" % env_name)
		if mode != "env":
			problems.append(("%s is never closed" % label, start, "mathopen"))
	return mask, problems


def _env_at(clean):
	"""For every line, the stack of environments open at its start."""
	result = []
	stack = []
	pos = 0
	for ln in clean.split("\n"):
		result.append(list(stack))
		for m in _ENV_RE.finditer(ln):
			if m.group(1) == "begin":
				stack.append(m.group(2).strip())
			else:
				nm = m.group(2).strip()
				for k in range(len(stack) - 1, -1, -1):
					if stack[k] == nm:
						del stack[k:]
						break
		pos += len(ln) + 1
	return result


def _blank_name_args(line):
	"""Hide the arguments of commands such as \\label{} and \\includegraphics{} in one line."""
	out = list(line)
	for m in re.finditer(r"\\(%s)(?![A-Za-z])\*?" % "|".join(NAME_ARGS), line):
		j = m.end()
		limit = ONE_ARG.get(m.group(1), 3)
		taken = 0
		for _ in range(3):
			while j < len(line) and line[j] == " ":
				j += 1
			if j < len(line) and line[j] == "{":
				if taken >= limit:
					break
				taken += 1
			if j < len(line) and line[j] in "[{":
				close = "]" if line[j] == "[" else "}"
				depth, k = 0, j
				while k < len(line):
					if line[k] == "\\":
						k += 2
						continue
					if line[k] in "[{":
						depth += 1
					elif line[k] in "]}":
						depth -= 1
						if depth == 0 and line[k] == close:
							break
					k += 1
				for x in range(j, min(k + 1, len(line))):
					out[x] = " "
				j = k + 1
			else:
				break
	return "".join(out)


def own_environment_kinds(text):
	"""Environments defined in `text` that wrap a table or a list: {name: "table" or "list"}.
	For example \newenvironment{questions}{...\begin{longtable}...}{...} is a table, so & is allowed in it."""
	out = {}
	plain = scripts.strip_comments(text)
	defs = list(re.finditer(r"\\(?:re)?newenvironment\s*\*?\s*\{(\w+\*?)\}", plain))
	for n, m in enumerate(defs):
		end = defs[n + 1].start() if n + 1 < len(defs) else min(len(plain), m.end() + 2000)
		chunk = plain[m.end():end]
		inner = re.findall(r"\\begin\s*\{(\w+\*?)\}|\\(tabularx|tabular|longtable|xltabular|array|itemize|enumerate|description|list)(?![A-Za-z])", chunk)
		names = [a or b for a, b in inner]
		if any(x in AMP_ENVS for x in names):
			out[m.group(1)] = "table"
		elif any(x in LIST_ENVS for x in names):
			out[m.group(1)] = "list"
	return out


def check_characters(clean, path, body_start_line, own=None):
	own = own or {}
	amp_envs = set(AMP_ENVS) | set(k for k, v in own.items() if v == "table")
	list_envs = set(LIST_ENVS) | set(k for k, v in own.items() if v == "list")
	issues = []
	mask, problems = _math_mask(clean)
	for msg, pos, kind in problems:
		issues.append(_issue("error", msg, path, _line_of(clean, pos), kind,
			"Math that starts with %s must end the same way, in the same paragraph." % msg.split(" ")[0],
			"Add the closing sign, or remove the extra one."))
	envs = _env_at(clean)
	pos = 0
	reported = {"_": 0, "&": 0, "#": 0, "item": 0}
	for idx, ln in enumerate(clean.split("\n")):
		line_no = idx + 1
		start = pos
		pos += len(ln) + 1
		if line_no < body_start_line:
			continue
		line_start_envs = envs[idx] if idx < len(envs) else []
		events = [(m.start(), m.group(1), m.group(2).strip()) for m in _ENV_RE.finditer(ln)]

		def envs_at(col, base=line_start_envs, events=events):
			st = list(base)
			for p, kind, name in events:
				if p >= col:
					break
				if kind == "begin":
					st.append(name)
				elif name in st:
					del st[len(st) - 1 - st[::-1].index(name):]
			return st

		hidden = _blank_name_args(ln)
		in_def = re.search(r"\\(?:new|renew|provide)command|\\def\b|\\newenvironment", ln)
		for k, ch in enumerate(hidden):
			if ch not in "_^&#":
				continue
			if k > 0 and hidden[k - 1] == "\\":
				continue
			if start + k < len(mask) and mask[start + k]:
				continue
			if ch in "_^" and reported["_"] < 20:
				reported["_"] += 1
				issues.append(_issue("error", "The character %s is used outside math" % ch, path, line_no, "dollar",
					"%s works only inside math, so LaTeX stops with Missing $ inserted." % ch,
					"Write \\%s to print it in text, or put the formula inside $ ... $." % ch if ch == "_" else "Use \\textsuperscript{...} in text, or put the formula inside $ ... $."))
			elif ch == "&" and not any(e in amp_envs for e in envs_at(k)) and reported["&"] < 20:
				reported["&"] += 1
				issues.append(_issue("warning", "The character & is used outside a table", path, line_no, "amp"))
			elif ch == "#" and not in_def and reported["#"] < 20:
				reported["#"] += 1
				issues.append(_issue("warning", "The character # needs a backslash", path, line_no, "hash"))
		mi = re.search(r"\\item\b", hidden)
		if mi and not any(e in list_envs or "list" in e.lower() or "enum" in e.lower() or "item" in e.lower() or e == "thebibliography" for e in envs_at(mi.start())) and reported["item"] < 10:
			reported["item"] += 1
			issues.append(_issue("error", "\\item outside a list", path, line_no, "item", "", ""))
			logparse.explain(issues[-1])
			issues[-1].message = "\\item outside a list"
	return issues


def labels_in(text):
	"""[(label, line)] of \\label{...} in text (comments ignored)."""
	out = []
	for i, ln in enumerate(text.split("\n"), 1):
		code = projmod._code(ln)
		for m in re.finditer(r"\\label\s*\{([^{}]+)\}", code):
			out.append((m.group(1).strip(), i))
	return out


def refs_in(text):
	out = []
	for i, ln in enumerate(text.split("\n"), 1):
		code = projmod._code(ln)
		for m in re.finditer(r"\\(?:ref|eqref|pageref|autoref|vref|nameref|cref|Cref|labelcref)\*?\s*\{([^{}]+)\}", code):
			for key in m.group(1).split(","):
				key = key.strip()
				if key and "#" not in key and "\\" not in key:
					out.append((key, i))
	return out


CITE_RE = re.compile(r"\\(?:no)?(?:cite|citep|citet|citealp|citealt|citeauthor|citeyear|parencite|textcite|autocite|footcite|smartcite|supercite|fullcite|Cite|Parencite|Textcite|Autocite)\*?\s*(?:\[[^\]]*\]\s*){0,2}\{([^{}]+)\}")


def cites_in(text):
	out = []
	for i, ln in enumerate(text.split("\n"), 1):
		code = projmod._code(ln)
		for m in CITE_RE.finditer(code):
			for key in m.group(1).split(","):
				key = key.strip()
				if key and key != "*" and "#" not in key:
					out.append((key, i))
	return out


def bib_entries(path, read=projmod.read_text_file):
	"""[(key, type, author, year, title, line)] of a .bib file."""
	try:
		text = read(path)
	except (IOError, OSError):
		return []
	out = []
	for m in re.finditer(r"@(\w+)\s*[{(]\s*([^,\s]+)\s*,", text):
		typ = m.group(1).lower()
		if typ in ("comment", "preamble", "string"):
			continue
		chunk = text[m.end():m.end() + 2000]
		nxt = re.search(r"\n\s*@\w+\s*[{(]", chunk)
		if nxt:
			chunk = chunk[:nxt.start()]

		def field(name):
			mm = re.search(r"\b%s\s*=\s*[{\"]((?:[^{}\"]|\{[^{}]*\})*)" % name, chunk, re.I)
			return re.sub(r"[{}]", "", mm.group(1)).strip() if mm else ""

		out.append((m.group(2), typ, field("author") or field("editor"), field("year") or field("date")[:4], field("title"), text.count("\n", 0, m.start()) + 1))
	return out


def bibitems_in(text):
	return [m.group(1).strip() for m in re.finditer(r"\\bibitem\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}", text)]


def graphics_paths(text):
	m = re.search(r"\\graphicspath\s*\{((?:\s*\{[^{}]*\}\s*)+)\}", text)
	return re.findall(r"\{([^{}]*)\}", m.group(1)) if m else []


def find_image(root, name, gpaths=()):
	name = name.strip()
	for d in [""] + list(gpaths):
		for ext in IMAGE_EXTS:
			cand = os.path.normpath(os.path.join(root, d, name + ext))
			if os.path.isfile(cand):
				return cand
	return None


def check_files(clean, raw_text, path, root, gpaths):
	issues = []
	for i, ln in enumerate(clean.split("\n"), 1):
		for m in re.finditer(r"\\(input|include)\s*\{([^{}]+)\}", ln):
			name = m.group(2).strip()
			if "\\" in name or "#" in name:
				continue
			target = projmod.resolve_tex(root, name)
			if not os.path.isfile(target):
				issues.append(_issue("error", "The file %s named in \\%s was not found" % (name, m.group(1)), path, i, "nofile"))
		for m in re.finditer(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}", ln):
			name = m.group(1).strip()
			if "\\" in name or "#" in name:
				continue
			if not find_image(root, name, gpaths):
				issues.append(_issue("error", "The picture %s was not found" % name, path, i, "nofile",
					"\\includegraphics names a picture file that does not exist.",
					"Check the name and folder; paths are relative to the folder of the main file."))
	return issues


def check_preamble(text, path, engine_hint=None, cfg=None):
	"""Checks that only make sense in a main file."""
	cfg = cfg or {}
	issues = []
	pre, _body, _off = projmod.split_document(text)
	if pre is None:
		if projmod.is_main_text(text):
			issues.append(_issue("error", "\\begin{document} is missing", path, None, "nobegin",
				"A main file needs \\begin{document} after the preamble.", "Add \\begin{document} after the last \\usepackage line."))
		return issues, ""
	if not re.search(r"^[ \t]*\\end\{document\}", text, re.M):
		issues.append(_issue("error", "\\end{document} is missing", path, text.count("\n") + 1, "noend",
			"The main file must end with \\end{document}.", "Add \\end{document} at the end."))
	begin_line = pre.count("\n") + 1
	body_lines = text.split("\n")
	for i in range(begin_line, len(body_lines)):
		code = projmod._code(body_lines[i])
		if re.search(r"\\usepackage\b", code):
			issues.append(_issue("error", "\\usepackage after \\begin{document}", path, i + 1, "preamble"))
		if re.match(r"^[ \t]*\\end\{document\}", body_lines[i]):
			break
	return issues, pre


def check_indic(pre, all_text, path, engine, cfg):
	issues = []
	counts = scripts.count(all_text)
	indic = [n for n in counts if n in scripts.INDIC]
	if not indic:
		return issues
	where = scripts.first_line_with(all_text, indic[0])
	if engine == "pdflatex":
		issues.append(_issue("error", "%s text needs XeLaTeX, but the document asks for pdfLaTeX" % "/".join(indic), path, where, "unicode",
			"pdfLaTeX cannot print Indian scripts.", "Choose Auto or XeLaTeX as the engine in the build dialog, and remove a % !TEX program = pdflatex line if there is one."))
		return issues
	clean_pre = scripts.strip_comments(pre)
	if re.search(r"\\usepackage\s*\[[^\]]*T1[^\]]*\]\s*\{fontenc\}", clean_pre):
		issues.append(_issue("warning", "\\usepackage[T1]{fontenc} is not needed with XeLaTeX and can hide Indian letters", path, None, "fontenc",
			"fontenc with T1 is for pdfLaTeX. With XeLaTeX it can make Indian text disappear.", "Remove the fontenc and inputenc lines, or load them only for pdfLaTeX."))
	done = scripts.configured_scripts(pre)
	missing = [n for n in indic if n not in done]
	if missing and not cfg.get("auto_fonts", True):
		issues.append(_issue("error", "No font with Script= is set for %s text" % ", ".join(missing), path, where, "font",
			"XeLaTeX joins the letters of Indian scripts correctly only when the font is loaded with the right Script option.",
			"Set a font in Project, Document Settings, Fonts, or turn on automatic fonts in Tools, Preferences, Build."))
	mf = scripts.main_font(pre)
	if mf and scripts.font_installed(mf[1]) is False:
		issues.append(_issue("error", "The font %s is not installed on this computer" % mf[1], path, None, "nofont"))
	return issues


COLLECTING_ENVS = ("tabularx", "tabulary", "xltabular", "comment", "verbatim", "Verbatim", "lstlisting", "minted")


def check_env_definitions(text, path):
	"""\\begin{tabularx} inside \\newenvironment: tabularx reads its body up to a literal \\end{tabularx}, which
	is in the definition, not in the text, so LaTeX reads to the end of the file."""
	issues = []
	plain = scripts.strip_comments(text)
	for m in re.finditer(r"\\(?:re)?newenvironment\s*\*?\s*\{(\w+\*?)\}", plain):
		start = m.end()
		chunk = plain[start:start + 1500]
		e = re.search(r"\\begin\s*\{(%s)\}" % "|".join(COLLECTING_ENVS), chunk)
		if not e:
			continue
		line = plain.count("\n", 0, m.start()) + 1
		issues.append(_issue("error", "The environment %s starts \\begin{%s} inside its definition; LaTeX will read to the end of the file" % (m.group(1), e.group(1)),
			path, line, "collectenv",
			"%s first reads its whole body and looks for a literal \\end{%s}. In a \\newenvironment that text is in the definition, not where the environment is used." % (e.group(1), e.group(1)),
			("In the definition write \\%s{...}{...} instead of \\begin{%s}{...}{...} and \\end%s instead of \\end{%s}, or use longtable, which also breaks across pages."
				% (e.group(1), e.group(1), e.group(1), e.group(1))) if e.group(1) in ("tabularx", "tabulary", "xltabular") else
			"Use the environment directly in the text, or a package made for this (for example environ)."))
	return issues


def check_digits(text, path):
	"""\\kannadadigits{\\arabic{page}} and the like print 0@ instead of the number."""
	issues = []
	for line, cmd in scripts.uses_fragile_digits(text)[:10]:
		issues.append(_issue("warning", "\\%s is given a counter; on its own LaTeX prints 0@ instead of the number" % cmd, path, line, "fragiledigits",
			"The digit command \\%s of polyglossia only understands plain digits. With \\arabic{...}, \\thepage or \\value{...} it prints 0@ "
			"in place of page, chapter, section and footnote numbers, and the table of contents breaks." % cmd,
			"LaTeX Builder repairs this automatically when it builds the PDF. To repair the file itself, use Project, Document Settings, Language "
			"and choose native digits under Numbers: it replaces these lines with a setup that works everywhere. By hand: write \\kannadanumber{\\value{page}} "
			"(or \\hindinumber, \\sanskritnumber) instead of \\%s{\\arabic{page}}." % cmd))
	return issues


def check_document(main_path, texts, cfg=None, engine=None):
	"""Check a main file and the files it brings in. ``texts``: dict path -> text (open documents)."""
	cfg = cfg or {}

	def read(p):
		k = os.path.normcase(os.path.normpath(p))
		for q, t in texts.items():
			if os.path.normcase(os.path.normpath(q)) == k:
				return t
		return projmod.read_text_file(p)

	root = os.path.dirname(os.path.abspath(main_path))
	main_text = read(main_path)
	is_main = projmod.is_main_text(main_text)
	entries = projmod.scan(main_path, read) if is_main else [projmod.Entry(os.path.abspath(main_path), "main")]
	files = [e for e in entries if e.kind != "bib" and e.exists]
	issues = []
	all_text = []
	labels = {}
	refs = []
	cites = []
	gpaths = graphics_paths(main_text)
	for e in entries:
		if e.kind != "bib" and not e.exists:
			issues.append(_issue("error", "The file %s was not found" % e.name, e.parent, (e.line or 0) + 1, "nofile"))
	own = {}
	for e in files:
		try:
			own.update(own_environment_kinds(read(e.path)))
		except (IOError, OSError):
			pass
	pre = ""
	pre_files = []  # text of files brought in from the preamble, such as Macros/Macros.tex
	pre_keys = set()  # those files, and the files they bring in
	main_pre = projmod.split_document(main_text)[0] if is_main else None
	begin_idx = main_pre.count("\n") if main_pre is not None else -1
	for e in files:
		try:
			text = read(e.path)
		except (IOError, OSError):
			continue
		all_text.append(text)
		parent_key = os.path.normcase(os.path.abspath(e.parent)) if e.parent else ""
		from_main_pre = e.line is not None and e.line < begin_idx and parent_key == os.path.normcase(os.path.abspath(main_path))
		if e.kind != "main" and (from_main_pre or parent_key in pre_keys):
			pre_keys.add(os.path.normcase(os.path.abspath(e.path)))
			# preamble code: macro definitions are not text, so only braces, definitions and digit commands are checked
			clean = _blank_comments_and_verbatim(text)
			issues += check_braces(clean, e.path)
			issues += check_env_definitions(text, e.path)
			issues += check_digits(text, e.path)
			pre_files.append(text)
			continue
		clean = _blank_comments_and_verbatim(text)
		this_main = e.kind == "main" and is_main
		body_start = 1
		if this_main:
			more, pre = check_preamble(text, e.path, engine, cfg)
			if pre:
				body_start = pre.count("\n") + 2
			issues += more
		issues += check_braces(clean, e.path)
		issues += check_environments(clean, e.path, this_main)
		issues += check_characters(clean, e.path, body_start, own)
		issues += check_files(clean, text, e.path, root, gpaths)
		issues += check_digits(text, e.path)
		issues += check_env_definitions(text, e.path)
		for key, ln in labels_in(text):
			labels.setdefault(key, []).append((e.path, ln))
		refs += [(k, e.path, ln) for k, ln in refs_in(text)]
		cites += [(k, e.path, ln) for k, ln in cites_in(text)]
	joined = "\n".join(all_text)
	for key, places in labels.items():
		if len(places) > 1:
			(p1, l1), (p2, l2) = places[0], places[1]
			issues.append(_issue("warning", "The label %s is defined twice (also in %s line %d)" % (key, os.path.basename(p1), l1), p2, l2, "duplabel",
				"Two \\label commands use the same name, so references may point to the wrong place.", "Rename one of them."))
	for key, p, ln in refs:
		if key not in labels:
			issues.append(_issue("warning", "\\ref{%s}: there is no \\label{%s}" % (key, key), p, ln, "ref",
				"This reference points to a label that does not exist, so it prints ??.",
				"Check the name; Insert, References and Links, Reference from List avoids typing mistakes."))
	bib_keys = set()
	bibs = [e for e in entries if e.kind == "bib"]
	for b in bibs:
		if not b.exists:
			issues.append(_issue("error", "The bibliography file %s was not found" % os.path.basename(b.path), b.parent, (b.line or 0) + 1, "nobib"))
		else:
			bib_keys.update(k for k, *_rest in bib_entries(b.path))
	bib_keys.update(bibitems_in(joined))
	if cites:
		if not bibs and not bib_keys:
			p, ln = cites[0][1], cites[0][2]
			issues.append(_issue("warning", "There are citations but no bibliography", p, ln, "nobib",
				"\\cite needs a .bib file named in \\bibliography or \\addbibresource, or a thebibliography list.",
				"Add \\bibliography{yourfile} (BibTeX) or \\addbibresource{yourfile.bib} (biblatex)."))
		elif all(b.exists for b in bibs):
			for key, p, ln in cites:
				if key not in bib_keys:
					issues.append(_issue("warning", "The citation key %s is not in the bibliography" % key, p, ln, "cite",
						"This key is not in the .bib file or the thebibliography list.",
						"Check the spelling; Insert, References and Links, Citation from List lists all keys."))
	if is_main:
		issues += check_indic(pre + "\n" + "\n".join(pre_files), joined, main_path, engine, cfg)
	order = {"error": 0, "warning": 1}
	issues.sort(key=lambda i: (order.get(i.severity, 2), files_index(entries, i.path), i.line or 0))
	return issues


def files_index(entries, path):
	if not path:
		return -1
	k = os.path.normcase(os.path.normpath(path))
	for i, e in enumerate(entries):
		if os.path.normcase(e.path) == k:
			return i
	return len(entries)


def first_unclosed_brace(text):
	"""1-based line of the first { that is never closed, or None."""
	issues = check_braces(_blank_comments_and_verbatim(text), None)
	for i in issues:
		if i.kind == "missingbrace":
			return i.line
	return None
