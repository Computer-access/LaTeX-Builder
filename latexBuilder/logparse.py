# -*- coding: utf-8 -*-
"""Reads the output of LaTeX, BibTeX, Biber and Pandoc and turns it into a list of problems.

Every problem gets the file and line it belongs to (when the log tells it), the text around the
mistake, and a plain explanation with a way to fix it. No wx imports, so it is testable anywhere.
"""

import os
import re


class LogIssue(object):
	def __init__(self, severity, message, file=None, line=None, kind="", source="latex"):
		self.severity = severity  # "error" or "warning"
		self.message = message
		self.file = file  # as written in the log (may be relative to the build folder)
		self.line = line
		self.kind = kind  # short code used for grouping and explanations
		self.source = source  # latex, bibtex, biber, pandoc, check
		self.env = None  # environment that is not closed (Pandoc and checker)
		self.context = ""  # the source text where TeX stopped
		self.help = ""  # what the message means
		self.fix = ""  # what to do
		self.path = None  # absolute path, filled in by the builder

	def where(self, name=None, line=None):
		f = name or (os.path.basename(self.path or self.file) if (self.path or self.file) else None)
		ln = line if line is not None else self.line
		if f and ln:
			return "%s, line %d" % (f, ln)
		if f:
			return f
		if ln:
			return "line %d" % ln
		return ""

	def describe(self, name=None, line=None):
		"""One sentence: 'Error in chapter2.tex, line 45: message'."""
		w = self.where(name, line)
		return "%s%s: %s" % (self.severity.capitalize(), (" in " + w) if w else "", self.message)

	def details(self, source_line=None):
		out = [self.describe()]
		if source_line is not None and source_line.strip():
			out.append("The line: %s" % source_line.strip())
		if self.context:
			out.append("Where LaTeX stopped: %s" % self.context)
		if self.help:
			out.append("What it means: %s" % self.help)
		if self.fix:
			out.append("How to fix it: %s" % self.fix)
		return "\n".join(out)


# ------------------------------------------------------------------ explanations

_CS = r"(\\[A-Za-z@]+\*?)"

HELP = [
	(r"Undefined control sequence", "undefined",
		"LaTeX does not know the command {cmd}. It is either misspelt, or it belongs to a package that is not loaded.",
		"Check the spelling of {cmd}. If it comes from a package, add the package with Tools, Package Manager."),
	(r"Unicode character .* not set up for use with LaTeX", "unicode",
		"pdfLaTeX cannot print Indian scripts and many other Unicode letters.",
		"Build with XeLaTeX: choose Auto or XeLaTeX as the engine in the build dialog. In Auto mode XeLaTeX is chosen when Indian text is found."),
	(r"Missing character|has no letters for", "font",
		"The font used for this text does not contain these letters, so they are missing from the PDF.",
		"Choose a font that has these letters (for example Nirmala UI) in Project, Document Settings, Fonts, or turn on automatic fonts in Tools, Preferences, Build."),
	(r"The font \"?([^\"]+)\"? cannot be found", "nofont",
		"The font named in the preamble is not installed on this computer.",
		"Install the font, or choose an installed font in Project, Document Settings, Fonts. A font installed only for your own user account is not seen by MiKTeX: right-click the font file and choose Install for all users."),
	(r"File `([^']+)\.(sty|cls)' not found", "nopackage",
		"A package or document class that the document loads is not installed, or its name is misspelt.",
		"Check the name. Tools, Package Manager can install it, or turn on automatic installation of missing packages in Tools, Preferences, Build."),
	(r"File `([^']+)' not found", "nofile",
		"A file named in \\input, \\include or \\includegraphics was not found.",
		"Check the file name and folder. Paths are relative to the folder of the main file."),
	(r"Missing \$ inserted", "dollar",
		"A math-only character such as _ or ^, or a math command, was used outside math, or a $ was not closed.",
		"Put the formula inside $ ... $, or write \\_ for an underscore in normal text. Check that every $ has a partner."),
	(r"Lonely \\item", "item",
		"\\item was used outside a list.",
		"Put the items inside \\begin{itemize} ... \\end{itemize} or another list."),
	(r"\\begin\{([^}]*)\} on input line (\d+) ended by \\end\{([^}]*)\}", "envmismatch",
		"An environment was closed with the wrong name: \\begin{{a}} on line {b} is ended by \\end{{c}}.",
		"Make the names match, or add the missing \\end line. Edit, Go to matching begin or end helps to check."),
	(r"\\begin\{document\} ended by \\end\{([^}]*)\}", "envextra",
		"There is an \\end{{a}} without a matching \\begin{{a}}.",
		"Remove the extra \\end line or add the missing \\begin."),
	(r"Environment ([^ ]+) undefined", "noenv",
		"LaTeX does not know the environment {a}. It is misspelt or its package is not loaded.",
		"Check the name, or add the package that defines it."),
	(r"Extra \}, or forgotten|Too many \}'s|Extra \\endgroup", "extrabrace",
		"There is a closing brace } without an opening one, or an environment was closed too early.",
		"Remove the extra } or add the missing {. Build, Check Document finds unbalanced braces."),
	(r"Missing \} inserted", "missingbrace",
		"An opening brace { was not closed.",
		"Add the missing }. Build, Check Document finds unbalanced braces."),
	(r"Infinite glue shrinkage found in box being split", "ignored",
		"TeX reports this when a long table (longtable) continues on the next page; it ignores the problem itself and the page comes out normally. The LaTeX of 2025 (longtable 4.24) shows it for every table that crosses a page.",
		"Nothing needs to be done. Look at the page in the PDF if you want to be sure."),
	(r"File ended while scanning use of \\(?:TX@get@body|Collect@Body|@xverbatim|lst@|BODY)", "collectenv",
		"An environment such as tabularx, which first reads its whole body, was started inside a \\newenvironment. It looks for a literal \\end{tabularx} and never finds it, so LaTeX read to the end of the file.",
		"In the \\newenvironment, write \\tabularx{...}{...} instead of \\begin{tabularx}{...}{...} and \\endtabularx instead of \\end{tabularx}, or use longtable, which can also break across pages. Build, Check Document points to the definition."),
	(r"Command \\(devanagari|kannada|bengali|odia|tamil|telugu|malayalam|gujarati)digits already defined", "defined",
		"\\{a}digits is already defined: Project, Document Settings (or polyglossia) provide it, and it also works with \\value{...} and \\thepage.",
		"Delete your own \\newcommand for \\{a}digits; the one that is already there does the same."),
	(r"File ended while scanning use of " + _CS, "runaway",
		"The argument of {a} was never closed with }, so LaTeX read to the end of the file.",
		"Add the missing } after the text of {a}. Build, Check Document shows the line of the opening brace."),
	(r"Paragraph ended before " + _CS + r" was complete", "runawaypar",
		"The argument of {a} contains a blank line or is missing its closing }.",
		"Close the braces before the blank line."),
	(r"Misplaced alignment tab character &", "amp",
		"The character & was used outside a table or an aligned formula.",
		"Write \\& to print an ampersand."),
	(r"There's no line here to end", "noline",
		"\\\\ (line break) was used where no line is being written, for example at the start of a paragraph or after a blank line.",
		"Remove the \\\\, or use \\vspace{1em} for extra space."),
	(r"Illegal parameter number in definition|You can't use `macro parameter character #'", "hash",
		"The character # has a special meaning in LaTeX.",
		"Write \\# to print a hash sign."),
	(r"Missing number, treated as zero", "number",
		"A command that needs a number or a length did not get one, for example \\vspace{} or text in square brackets after \\\\.",
		"Give the command a value such as 1em or 2cm."),
	(r"Illegal unit of measure", "unit",
		"A length was given without a unit.",
		"Add a unit: cm, mm, in, pt or em."),
	(r"Command " + _CS + r" already defined", "defined",
		"\\newcommand was used for a command that already exists.",
		"Use \\renewcommand, or choose another name."),
	(r"Can be used only in preamble", "preamble",
		"A command that belongs before \\begin{document}, such as \\usepackage, was used in the text.",
		"Move the line above \\begin{document}."),
	(r"Missing \\begin\{document\}", "nobegin",
		"Text or a typing mistake appears in the preamble, before \\begin{document}.",
		"Move the text below \\begin{document}, or remove the stray characters."),
	(r"Option clash for package ([^ .]+)", "clash",
		"The package {a} is loaded twice with different options.",
		"Load it only once, with all the options together."),
	(r"Not in outer par mode", "outerpar",
		"A figure or table was put inside a box, a minipage, a footnote or another float.",
		"Move the figure or table out of the box, or use a plain \\includegraphics there."),
	(r"Too many unprocessed floats", "floats",
		"Too many figures and tables are waiting for a place on the page.",
		"Add \\clearpage after some of them, or use [htbp] placement."),
	(r"Reference `([^']+)' on page \d+ undefined", "ref",
		"\\ref{{a}} points to a label that does not exist yet.",
		"Check the label name; Insert, References and Links, Reference from List avoids typing mistakes. If the label is new, the next build fixes it."),
	(r"Citation `([^']+)'.* undefined", "cite",
		"The citation {a} is not in the bibliography.",
		"Check the key; Insert, References and Links, Citation from List lists all keys. The .bib file must be named in \\bibliography or \\addbibresource."),
	(r"There were undefined references", "refs",
		"Some \\ref or \\cite commands point to labels or keys that do not exist.",
		"See the reference and citation warnings in this list."),
	(r"Label\(s\) may have changed|Rerun to get", "rerun",
		"Cross-references changed during the last pass.",
		"Build again."),
	(r"Overfull \\hbox", "overfull",
		"A line is too wide and sticks out into the margin, often because of a long word, URL or formula.",
		"Rephrase, allow a hyphenation such as long\\-word, or break the URL."),
	(r"Underfull \\hbox", "underfull",
		"A line has too much space between its words.",
		"Usually harmless. Avoid \\\\ followed by a blank line."),
	(r"I couldn't open database file|Cannot find '.*\.bib'|Cannot find .*\.bib", "nobib",
		"The .bib file named in \\bibliography or \\addbibresource was not found.",
		"Check the name and put the .bib file in the folder of the main file."),
	(r"I didn't find a database entry for", "nobibentry",
		"A citation key is not in the .bib file.",
		"Check the spelling of the key, or add the entry to the .bib file."),
	(r"Emergency stop|job aborted", "emergency",
		"LaTeX had to stop. The cause is usually the error just before this one.",
		"Fix the first error in this list and build again."),
	(r"unexpected end of input", "pandoceof",
		"Pandoc reached the end of the file while something was still open: an environment or a brace.",
		"Close the environment named in the message. Build, Check Document finds unclosed environments and braces."),
	(r"unexpected", "pandocsyntax",
		"Pandoc could not read the LaTeX here.",
		"Check the braces and environments near this line. Build, Check Document helps."),
	(r"Not converted", "skipped",
		"Pandoc does not know this command, so it is left out of the Word or HTML file.",
		"If the text matters, use a standard LaTeX command, or define the command with \\newcommand in the preamble."),
	(r"Could not fetch resource|replacing image with description", "noimage",
		"A picture was not found, or its type cannot be used in this format.",
		"Check the picture file name. Word cannot show PDF or EPS pictures; use PNG or JPG."),
	(r"Citeproc: citation .* not found", "nobibentry",
		"A citation key is not in the .bib file.",
		"Check the key, or add the entry to the .bib file."),
]
_HELP_RX = [(re.compile(p), kind, h, f) for p, kind, h, f in HELP]


def explain(issue):
	"""Fill in issue.kind, help and fix from the message."""
	for rx, kind, h, f in _HELP_RX:
		m = rx.search(issue.message)
		if not m:
			continue
		g = list(m.groups()) + ["", "", ""]
		cmd = ""
		if kind == "undefined":
			found = re.findall(r"\\[A-Za-z@]+\*?", issue.context.split(" ...", 1)[0] if issue.context else "")
			cmd = found[-1] if found else "used here"
			if found:
				issue.message = "Undefined control sequence %s" % cmd
		vals = {"{cmd}": cmd, "{a}": g[0] or "", "{b}": g[1] or "", "{c}": g[2] or ""}
		for k, v in vals.items():
			h = h.replace(k, v)
			f = f.replace(k, v)
		if kind == "undefined" and re.match(r"^\\c(?:page|chapter|section|subsection|subsubsection|paragraph|part|footnote|enum[iv]+|equation|figure|table)$", cmd):
			kind = "fragiledigits"
			h = ("A number was written with a digit command such as \\kannadadigits{\\arabic{page}}. That command only understands plain "
				"digits, so it printed 0@ and wrote %s into the table of contents or the .aux file." % cmd)
			f = ("Build again: LaTeX Builder now repairs these commands during the build. To repair the file itself, use Project, Document Settings, Language "
				"with native digits, or write \\kannadanumber{\\value{page}} instead of \\kannadadigits{\\arabic{page}}.")
		issue.help, issue.fix = h, f
		if not issue.kind:
			issue.kind = kind
		return issue
	if issue.kind:
		for _rx, kind, h, f in _HELP_RX:
			if kind == issue.kind:
				for k in ("{cmd}", "{a}", "{b}", "{c}"):
					h, f = h.replace(k, ""), f.replace(k, "")
				issue.help, issue.fix = h, f
				return issue
	if issue.severity == "error" and not issue.help:
		issue.help = "LaTeX could not continue normally here."
		issue.fix = "Look at the line and at the text shown after Where LaTeX stopped; the mistake is usually there or just before it."
	return issue


# ------------------------------------------------------------------ LaTeX log

FILE_LINE_RE = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:]*?\.[A-Za-z]{2,4}):(?P<line>\d+): (?P<msg>.*)$")
BANG_RE = re.compile(r"^! (?P<msg>.*)$")
LNUM_RE = re.compile(r"^l\.(?P<line>\d+) ?(?P<ctx>.*)$")
WARN_RE = re.compile(r"^(?:LaTeX|Package ([^ ]+)|Class ([^ ]+)) Warning: (?P<msg>.*)$")
BOX_RE = re.compile(r"^(Overfull|Underfull) \\[hv]box \((?P<what>[^)]*)\) (?:in paragraph|in alignment|detected|has occurred while \\output is active)(?: at lines? (?P<line>\d+))?")
MISSING_CHAR_RE = re.compile(r"^Missing character: There is no (?P<ch>.+?) (?:\(U\+(?P<code>[0-9A-Fa-f]+)\) )?in font (?P<font>.+?)!?$")
FILE_OPEN_RE = re.compile(r"\(\"(?P<q>[^\"]+)\"|\((?P<p>[^\s()\"]+)")
SKIP_FILES = (".sty", ".cls", ".clo", ".cfg", ".def", ".fd", ".aux", ".toc", ".lof", ".lot", ".out", ".bbl", ".ldf", ".dict", ".map", ".enc", ".tfm", ".mkii", ".code.tex", ".nav", ".ind", ".gls")


def unwrap(text, width=79):
	"""Join the lines that TeX broke at ``width`` characters."""
	out = []
	buf = ""
	for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
		buf += ln
		if len(ln) == width:
			continue
		out.append(buf)
		buf = ""
	if buf:
		out.append(buf)
	return out


class _Stack(object):
	"""Follows the (file ... ) groups in the log to know which file is being read."""

	def __init__(self):
		self.items = []

	def feed(self, line):
		i = 0
		n = len(line)
		while i < n:
			c = line[i]
			if c == "(":
				m = FILE_OPEN_RE.match(line, i)
				name = (m.group("q") or m.group("p")) if m else None
				if name and ("." in os.path.basename(name) or "/" in name):
					self.items.append(name)
					i = m.end()
					continue
				self.items.append(None)
			elif c == ")":
				if self.items:
					self.items.pop()
			i += 1

	def current_tex(self):
		for name in reversed(self.items):
			if name and name.lower().endswith(".tex") and not name.lower().endswith(SKIP_FILES):
				return name
		return None


def _context(lines, i):
	"""(line number, context text) from the 'l.NN ...' lines after an error, or (None, '')."""
	for j in range(i + 1, min(i + 14, len(lines))):
		m = LNUM_RE.match(lines[j])
		if m:
			before = m.group("ctx").rstrip()
			after = lines[j + 1].strip() if j + 1 < len(lines) else ""
			ctx = before
			if after:
				ctx = "%s ... %s" % (before, after) if before else after
			return int(m.group("line")), ctx.strip()
		if j > i + 1 and (FILE_LINE_RE.match(lines[j]) or BANG_RE.match(lines[j])):
			break
	return None, ""


def _message(lines, i, first):
	msg = [first.strip()]
	for j in range(i + 1, min(i + 4, len(lines))):
		ln = lines[j]
		if not ln.startswith(" ") or not ln.strip() or ln.strip().startswith(("...", "<", "l.")):
			break
		if msg[-1].endswith(".") and not ln.strip()[0].islower():
			break
		msg.append(ln.strip())
	return " ".join(msg)


def parse_log(text, show_boxes="overfull", width=79):
	"""Problems in a LaTeX log. ``show_boxes``: 'none', 'overfull' or 'all'. ``width``: where TeX broke the lines (None: not broken)."""
	lines = unwrap(text, width) if width else text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
	issues = []
	seen = set()
	stack = _Stack()
	missing = {}  # font -> [chars]
	unicode_lines = []
	errors_seen = 0
	i = 0
	n = len(lines)
	while i < n:
		ln = lines[i]
		m = FILE_LINE_RE.match(ln)
		bang = None if m else BANG_RE.match(ln)
		if m or (bang and not ln.startswith("!  ==>")):
			first = m.group("msg") if m else bang.group("msg")
			msg = _message(lines, i, first)
			line_no, ctx = _context(lines, i)
			if m:
				fname, line_no = m.group("file"), int(m.group("line"))
			else:
				fname = stack.current_tex()
			if "Fatal error occurred" in msg or "==> Fatal error" in msg:
				i += 1
				continue
			if re.search(r"Unicode character .* not set up", msg):
				unicode_lines.append((fname, line_no, msg))
				i += 1
				continue
			if "Emergency stop" in msg and errors_seen:
				i += 1
				continue
			key = (fname, line_no, msg)
			if key not in seen:
				seen.add(key)
				# "ignored error: ...": TeX reports it and goes on as if nothing happened, so it is not an error of the document
				severity = "warning" if msg.startswith("ignored error:") else "error"
				iss = LogIssue(severity, re.sub(r"^(?:LaTeX Error|ignored error): ", "", msg), fname, line_no)
				iss.context = ctx
				if i > 1 and lines[i - 2].startswith("Runaway argument"):
					iss.context = lines[i - 1].strip()
				explain(iss)
				issues.append(iss)
				errors_seen += 1
			i += 1
			continue
		mw = WARN_RE.match(ln)
		if mw:
			pkg = mw.group(1) or mw.group(2) or ""
			parts = [mw.group("msg").strip()]
			j = i + 1
			while j < n and lines[j].strip() and (lines[j].startswith("(%s)" % pkg) if pkg else lines[j].startswith(" ")):
				parts.append(re.sub(r"^\([^)]*\)\s*", "", lines[j]).strip())
				j += 1
			msg = re.sub(r"\s+", " ", " ".join(parts)).strip()
			ml = re.search(r"on input line (\d+)", msg)
			if not re.search(r"^(Font shape|Some font shapes|Size substitutions)", msg):
				iss = LogIssue("warning", re.sub(r"\.$", "", msg) if pkg == "" else "%s (package %s)" % (msg.rstrip("."), pkg), stack.current_tex(), int(ml.group(1)) if ml else None)
				key = ("w", iss.file, iss.line, iss.message)
				if key not in seen:
					seen.add(key)
					explain(iss)
					issues.append(iss)
			stack.feed(ln)
			i = j
			continue
		mb = BOX_RE.match(ln)
		if mb:
			if show_boxes == "all" or (show_boxes == "overfull" and mb.group(1) == "Overfull"):
				iss = LogIssue("warning", "%s line (%s)" % ("Too wide" if mb.group(1) == "Overfull" else "Too loose", mb.group("what")),
					stack.current_tex(), int(mb.group("line")) if mb.group("line") else None, kind=mb.group(1).lower())
				iss.message = "%s: %s" % (ln.split(" (")[0].replace("\\", ""), mb.group("what"))
				explain(iss)
				issues.append(iss)
			i += 1
			continue
		mc = MISSING_CHAR_RE.match(ln)
		if mc:
			missing.setdefault(mc.group("font").strip(), []).append(mc.group("ch"))
			i += 1
			continue
		stack.feed(ln)
		i += 1
	if unicode_lines:
		fname, line_no, _msg = unicode_lines[0]
		chars = []
		for _f, _l, msg in unicode_lines:
			mm = re.search(r"Unicode character (.+?) \(U\+", msg)
			if mm and mm.group(1) not in chars:
				chars.append(mm.group(1))
		lines_list = sorted(set(l for _f, l, _m in unicode_lines if l))
		iss = LogIssue("error", "Unicode character %s not set up for use with LaTeX (%d place(s)%s)" % (
			" ".join(chars[:12]), len(unicode_lines), (", lines " + ", ".join(str(x) for x in lines_list[:10])) if lines_list else ""), fname, line_no)
		explain(iss)
		issues.insert(0, iss)
	for font, chars in missing.items():
		uniq = []
		for c in chars:
			if c not in uniq:
				uniq.append(c)
		iss = LogIssue("error", "The font %s has no letters for %s (%d character(s) missing in the PDF)" % (font.split(":")[0].strip("[]\""), " ".join(uniq[:15]), len(chars)), None, None, kind="font")
		explain(iss)
		issues.insert(0, iss)
	return issues


# ------------------------------------------------------------------ BibTeX, Biber, Pandoc

def parse_bib_tool(out, tool):
	issues = []
	for ln in out.splitlines():
		s = ln.strip()
		if tool == "biber":
			m = re.match(r"^(ERROR|WARN) - (.*)$", s)
			if not m:
				continue
			msg = m.group(2)
			fm = re.search(r"([^\s/\\]+\.bib)(?:_\d+\.utf8)?, line (\d+)", msg)
			iss = LogIssue("error" if m.group(1) == "ERROR" else "warning", msg, fm.group(1) if fm else None, int(fm.group(2)) if fm else None, source="biber")
		else:
			if s.startswith("Warning--"):
				iss = LogIssue("warning", s[9:], source="bibtex")
			elif re.search(r"I couldn't open|I found no|I was expecting|You're missing|illegal, I'm skipping|Repeated entry", s):
				fm = re.search(r"---line (\d+) of file (.+)$", s)
				iss = LogIssue("error", re.sub(r"---line.*$", "", s), fm.group(2).strip() if fm else None, int(fm.group(1)) if fm else None, source="bibtex")
				if "I found no" in s:
					iss.severity = "warning"
			else:
				continue
		explain(iss)
		issues.append(iss)
	return issues


PANDOC_ERR_RE = re.compile(r'Error at "([^"]+)" \(line (\d+), column (\d+)\):')
PANDOC_SKIP_RE = re.compile(r"^\[INFO\] Skipped '(.*)' at (.+?) line (\d+) column \d+")


def parse_pandoc(out):
	"""Problems reported by Pandoc: file, line and what it expected; plus lost commands."""
	issues = []
	lines = out.splitlines()
	for i, ln in enumerate(lines):
		m = PANDOC_ERR_RE.search(ln)
		if m:
			msg = []
			for x in lines[i + 1:i + 6]:
				if not x.strip() or x.strip().startswith("^"):
					break
				msg.append(x.strip())
			iss = LogIssue("error", "; ".join(msg) or "syntax error", m.group(1), int(m.group(2)), source="pandoc")
			mm = re.search(r"expecting \\end\{([A-Za-z*]+)\}", iss.message)
			if mm:
				iss.env = mm.group(1)
			explain(iss)
			issues.append(iss)
			continue
		ms = PANDOC_SKIP_RE.match(ln)
		if ms:
			cmd = ms.group(1)
			if re.match(r"^\\(?:maketitle|tableofcontents|listoffigures|listoftables|centering|raggedright|raggedleft|noindent|newpage|clearpage|pagebreak|vfill|hfill|vspace\*?\{[^}]*\}|hspace\*?\{[^}]*\}|bigskip|medskip|smallskip|par|selectfont|normalsize|small|footnotesize|large|Large|LARGE|huge|Huge|textwidth|linewidth|printbibliography|bibliographystyle\{[^}]*\}|label\{[^}]*\}|today|clearpage|phantomsection|addcontentsline.*|pagestyle\{[^}]*\}|thispagestyle\{[^}]*\}|setlength.*|setcounter.*|rowcolor.*|cellcolor.*|hline|toprule|midrule|bottomrule|cline.*|frontmatter|mainmatter|backmatter|appendix|protect|relax|nobreak|linebreak|break|setmainfont.*|setsansfont.*|setmonofont.*|newfontfamily.*|defaultfontfeatures.*|setmainlanguage.*|setotherlanguages?.*|babelfont.*|babelprovide.*|geometry.*|hypersetup.*|pagenumbering.*|linespread.*|onehalfspacing|doublespacing|singlespacing|setstretch.*|graphicspath.*|XeTeX\w*.*|newfontface.*|fancyhf.*|fancyhead.*|fancyfoot.*|lhead.*|chead.*|rhead.*|lfoot.*|cfoot.*|rfoot.*|counterwithin.*|lstset.*|sloppy|raggedbottom|flushbottom|footnotelayout.*)\b", cmd):
				continue
			iss = LogIssue("warning", "Not converted: %s" % cmd[:80], ms.group(2), int(ms.group(3)), source="pandoc")
			explain(iss)
			issues.append(iss)
			continue
		if ln.startswith("[WARNING]"):
			text = ln[9:].strip()
			if re.search(r"Could not load include file|Could not load translations|Duplicate (note|identifier)|The term \w+ has no translation|Deprecated: --mathml", text):
				continue
			iss = LogIssue("warning", text, source="pandoc")
			explain(iss)
			issues.append(iss)
	return issues


def unclosed_env_line(lines, name):
	"""Line index of the innermost \\begin{name} that has no matching \\end{name}, or None."""
	from .texparse import BEGIN_RE, END_RE, strip_comment
	stack = []
	for i, raw in enumerate(lines):
		text = strip_comment(raw)
		events = [(m.start(), "b", m.group(1)) for m in BEGIN_RE.finditer(text)]
		events += [(m.start(), "e", m.group(1)) for m in END_RE.finditer(text)]
		for _pos, typ, env in sorted(events):
			if typ == "b":
				stack.append((env, i))
			else:
				for k in range(len(stack) - 1, -1, -1):
					if stack[k][0] == env:
						del stack[k:]
						break
	for env, i in reversed(stack):
		if env == name:
			return i
	return None
