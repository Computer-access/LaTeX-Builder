# -*- coding: utf-8 -*-
"""Options of common packages, so they can be chosen from lists instead of typed. Pure data.

Each package has a list of option specifications:
  ("flag", word, label)                     a word that is present or not (a check box)
  ("choice", label, [(word, label), ...])   at most one word of the group; the first entry is "" (default)
  ("value", key, label, [suggestions])      key=value; the value is chosen from the list or typed
Anything else the user had in the line is kept in "Other options".
"""

LENGTHS = ["", "1cm", "1.5cm", "2cm", "2.5cm", "3cm", "1in"]
COLOURS = ["", "black", "blue", "red", "teal", "magenta", "cyan", "violet", "olive", "darkgray"]
PAPERS = [("", "Default paper"), ("a4paper", "A4"), ("a5paper", "A5"), ("b5paper", "B5"), ("a3paper", "A3"),
	("letterpaper", "US Letter"), ("legalpaper", "US Legal"), ("executivepaper", "Executive")]

OPTIONS = {
	"geometry": [
		("choice", "Paper size", PAPERS),
		("flag", "landscape", "Landscape pages"),
		("value", "margin", "All margins", LENGTHS),
		("value", "top", "Top margin", LENGTHS),
		("value", "bottom", "Bottom margin", LENGTHS),
		("value", "left", "Left margin (inner when two-sided)", LENGTHS),
		("value", "right", "Right margin (outer when two-sided)", LENGTHS),
		("value", "inner", "Inner margin (two-sided)", LENGTHS),
		("value", "outer", "Outer margin (two-sided)", LENGTHS),
		("value", "bindingoffset", "Binding offset", ["", "0.5cm", "1cm"]),
		("value", "headsep", "Space between header and text", ["", "0.5cm", "1cm"]),
		("value", "footskip", "Space between text and footer", ["", "1cm", "1.5cm"]),
		("value", "paperwidth", "Custom paper width", ["", "15cm", "17cm", "21cm"]),
		("value", "paperheight", "Custom paper height", ["", "23cm", "24cm", "29.7cm"]),
		("flag", "includeheadfoot", "Margins include the header and footer"),
		("flag", "showframe", "Show the text area frame (for testing)"),
	],
	"hyperref": [
		("flag", "hidelinks", "Links look like normal text (no colour, no boxes)"),
		("flag", "colorlinks", "Coloured link text instead of boxes"),
		("value", "linkcolor", "Colour of links inside the document", COLOURS),
		("value", "urlcolor", "Colour of web links", COLOURS),
		("value", "citecolor", "Colour of citations", COLOURS),
		("flag", "bookmarks", "PDF bookmarks (the outline)"),
		("flag", "bookmarksnumbered", "Numbers in the PDF bookmarks"),
		("flag", "bookmarksopen", "Bookmarks open when the PDF opens"),
		("value", "pdfencoding", "Encoding of bookmarks (auto is best for Indian languages)", ["", "auto", "unicode"]),
		("flag", "unicode", "Unicode bookmarks (Indian scripts in the outline)"),
		("value", "pdftitle", "PDF title", [""]),
		("value", "pdfauthor", "PDF author", [""]),
		("value", "pdflang", "Language of the PDF", ["", "kn-IN", "sa-IN", "hi-IN", "mr-IN", "ta-IN", "te-IN", "ml-IN", "en-US", "en-GB"]),
		("flag", "breaklinks", "Allow links to break across lines"),
	],
	"babel": [
		("flag", "english", "English"),
		("flag", "british", "British English"),
		("flag", "american", "American English"),
		("flag", "sanskrit", "Sanskrit"),
		("flag", "hindi", "Hindi"),
		("flag", "kannada", "Kannada"),
		("flag", "marathi", "Marathi"),
		("flag", "tamil", "Tamil"),
		("flag", "telugu", "Telugu"),
		("flag", "malayalam", "Malayalam"),
		("flag", "bengali", "Bengali"),
		("flag", "gujarati", "Gujarati"),
		("flag", "french", "French"),
		("flag", "german", "German"),
		("value", "main", "Main language", ["", "english", "kannada", "sanskrit", "hindi", "marathi"]),
		("value", "provide", "Load languages on demand (provide=*)", ["", "*"]),
	],
	"fontenc": [
		("choice", "Encoding", [("", "Default (OT1)"), ("T1", "T1: accented Latin letters (pdfLaTeX only)"), ("T2A", "T2A: Cyrillic"), ("LGR", "LGR: Greek")]),
	],
	"inputenc": [
		("choice", "Encoding of your .tex file", [("", "Default (UTF-8 in recent LaTeX)"), ("utf8", "UTF-8"), ("latin1", "Latin-1")]),
	],
	"xcolor": [
		("flag", "dvipsnames", "Extra colour names such as ForestGreen"),
		("flag", "svgnames", "Web colour names such as DarkBlue"),
		("flag", "x11names", "X11 colour names"),
		("flag", "table", "Coloured table rows and cells (loads colortbl)"),
	],
	"graphicx": [
		("flag", "draft", "Draft: show frames instead of pictures (faster)"),
		("flag", "final", "Final: always show the pictures"),
	],
	"amsmath": [
		("flag", "fleqn", "Equations left aligned"),
		("choice", "Equation numbers", [("", "Default (right)"), ("leqno", "On the left"), ("reqno", "On the right")]),
		("flag", "intlimits", "Limits above and below integrals"),
		("flag", "sumlimits", "Limits above and below sums"),
	],
	"setspace": [
		("choice", "Line spacing", [("", "Single (change it later with commands)"), ("onehalfspacing", "One and a half"), ("doublespacing", "Double")]),
		("flag", "nodisplayskipstretch", "Do not stretch the space around equations"),
	],
	"footmisc": [
		("flag", "perpage", "Restart footnote numbers on every page"),
		("choice", "Footnote marks", [("", "Numbers"), ("symbol", "Symbols"), ("symbol*", "Symbols, numbers after nine")]),
		("choice", "Layout", [("", "Standard"), ("hang", "Hanging: lines indented under the text"), ("flushmargin", "Flush with the margin")]),
		("flag", "bottom", "Footnotes always at the bottom of the page"),
		("flag", "norule", "No rule above the footnotes"),
		("flag", "multiple", "Several marks in a row separated by commas"),
		("flag", "para", "Short footnotes run together in one paragraph"),
	],
	"enumitem": [
		("flag", "shortlabels", "Short labels such as [a)] or [i.]"),
		("flag", "inline", "In-line lists (enumerate*, itemize*)"),
	],
	"caption": [
		("value", "font", "Caption font", ["", "small", "footnotesize", "it", "sf"]),
		("value", "labelfont", "Font of 'Figure 1'", ["", "bf", "it", "sc", "sf"]),
		("value", "justification", "Caption alignment", ["", "centering", "justified", "raggedright"]),
		("value", "labelsep", "Separator after the number", ["", "colon", "period", "space", "endash", "newline"]),
		("value", "skip", "Space between caption and object", ["", "5pt", "10pt"]),
		("flag", "singlelinecheck=false", "Do not centre one-line captions"),
	],
	"subcaption": [
		("value", "labelformat", "Sub-caption labels", ["", "parens", "simple", "brace"]),
	],
	"natbib": [
		("choice", "Citation style", [("", "Author-year"), ("numbers", "Numbers"), ("super", "Superscript numbers")]),
		("choice", "Brackets", [("", "Default"), ("round", "Round ( )"), ("square", "Square [ ]"), ("curly", "Curly { }")]),
		("flag", "sort&compress", "Sort and compress numbers such as [1-4]"),
		("flag", "sort", "Sort the citations"),
		("choice", "Separator", [("", "Default"), ("comma", "Comma"), ("semicolon", "Semicolon")]),
	],
	"biblatex": [
		("value", "backend", "Program that sorts the bibliography", ["", "biber", "bibtex"]),
		("value", "style", "Citation and bibliography style", ["", "numeric", "numeric-comp", "authoryear", "authortitle", "alphabetic", "ieee", "apa", "chicago-authordate", "verbose"]),
		("value", "sorting", "Sort order", ["", "nyt", "nty", "ynt", "none"]),
		("value", "maxbibnames", "Most authors shown in the bibliography", ["", "3", "5", "99"]),
		("value", "maxcitenames", "Most authors shown in a citation", ["", "1", "2", "3"]),
		("flag", "backref", "Page numbers where each item is cited"),
	],
	"csquotes": [
		("value", "autostyle", "Quotation marks follow the language", ["", "true", "false", "once"]),
	],
	"microtype": [
		("value", "protrusion", "Margin kerning", ["", "true", "false"]),
		("value", "expansion", "Font expansion (pdfLaTeX)", ["", "true", "false"]),
		("flag", "final", "Also active in draft mode"),
	],
	"ulem": [
		("flag", "normalem", "Keep \\emph as italic (recommended)"),
	],
	"titlesec": [
		("choice", "Heading size", [("", "Default"), ("big", "Big"), ("medium", "Medium"), ("small", "Small"), ("tiny", "Tiny")]),
		("choice", "Heading alignment", [("", "Default"), ("raggedright", "Left"), ("center", "Centred"), ("raggedleft", "Right")]),
		("flag", "compact", "Less space around headings"),
		("flag", "explicit", "Title text available as #1 in \\titleformat"),
		("choice", "Heading font", [("", "Default (bold)"), ("rm", "Roman"), ("sf", "Sans-serif"), ("tt", "Typewriter")]),
	],
	"tocloft": [
		("flag", "titles", "Keep the normal titles of the lists"),
		("flag", "subfigure", "Support for sub-figures"),
	],
	"parskip": [
		("value", "skip", "Space between paragraphs", ["", "0.5\\baselineskip", "1ex", "6pt", "10pt"]),
		("value", "indent", "First-line indent as well", ["", "0pt", "1em", "1.5em"]),
	],
	"multicol": [],
	"fancyhdr": [],
	"appendix": [
		("flag", "toc", "'Appendices' heading in the table of contents"),
		("flag", "page", "'Appendices' page before them"),
		("flag", "title", "Word 'Appendix' before each title"),
		("flag", "titletoc", "Word 'Appendix' in the table of contents"),
		("flag", "header", "Word 'Appendix' in the page header"),
	],
	"cleveref": [
		("flag", "capitalise", "Capital letters: Figure 3"),
		("flag", "nameinlink", "The name is part of the link"),
		("flag", "noabbrev", "No abbreviations: Equation, not Eq."),
	],
	"url": [
		("flag", "hyphens", "Break web addresses at hyphens too"),
		("flag", "spaces", "Allow spaces in addresses"),
	],
	"listings": [],
	"float": [],
	"longtable": [],
	"booktabs": [],
	"tabularx": [],
	"lastpage": [],
	"endnotes": [],
	"draftwatermark": [
		("value", "text", "Watermark text", ["", "DRAFT", "CONFIDENTIAL"]),
		("value", "scale", "Size", ["", "1", "2", "3"]),
		("value", "color", "Colour", ["", "gray!20", "red!20"]),
		("flag", "firstpageonly", "Only on the first page"),
	],
	"polyglossia": [],
	"fontspec": [
		("flag", "no-math", "Do not change the mathematics fonts"),
	],
	"tcolorbox": [
		("flag", "most", "Load most libraries (breakable boxes, shadows and more)"),
	],
	"siunitx": [
		("value", "output-decimal-marker", "Decimal marker", ["", ".", "{,}"]),
		("value", "per-mode", "How units are divided", ["", "symbol", "fraction", "power"]),
	],
	"datetime2": [
		("value", "useregional", "Use the date style of the language", ["", "text", "numeric"]),
	],
	"indentfirst": [],
	"ragged2e": [
		("flag", "document", "Justify the whole document with ragged2e"),
	],
	"verse": [
		("flag", "loose", "Loose spacing between lines"),
	],
	"todonotes": [
		("flag", "disable", "Hide all to-do notes"),
		("flag", "colorinlistoftodos", "Colours in the list of to-dos"),
		("value", "color", "Note colour", ["", "yellow", "orange!30", "green!30"]),
	],
	"imakeidx": [
		("flag", "makeindex", "Run MakeIndex automatically"),
		("flag", "xindy", "Use xindy"),
		("flag", "splitindex", "Several indexes"),
	],
	"glossaries": [
		("flag", "acronym", "Separate list of acronyms"),
		("flag", "toc", "Glossary in the table of contents"),
		("flag", "nonumberlist", "No page numbers in the glossary"),
	],
	"pdfpages": [],
	"wrapfig": [],
	"rotating": [],
	"adjustbox": [
		("flag", "export", "Use adjustbox keys in \\includegraphics"),
	],
}

# What a package needs after it is loaded, shown in the options dialog.
SETUP_HINTS = {
	"fancyhdr": "After loading: \\pagestyle{fancy}, \\fancyhead[...]{...} and \\fancyfoot[...]{...}. Insert, Notes, Header and Footer writes them for you.",
	"polyglossia": "After loading: \\setmainlanguage{kannada} and \\setotherlanguage{sanskrit}. Project, Document Settings, Language and Fonts write this for you.",
	"fontspec": "After loading: \\setmainfont[Script=Kannada]{Nirmala UI}. Project, Document Settings, Language and Fonts write this for you.",
	"multicol": "Use \\begin{multicols}{2} ... \\end{multicols}.",
	"listings": "Use \\begin{lstlisting} ... \\end{lstlisting}, and \\lstset{...} for the settings.",
	"float": "Use [H] after \\begin{figure} to keep a figure exactly here.",
	"longtable": "Use \\begin{longtable}{...} instead of tabular for tables longer than a page.",
	"booktabs": "Use \\toprule, \\midrule and \\bottomrule instead of \\hline.",
	"tabularx": "Use \\begin{tabularx}{\\textwidth}{lX} with X columns that fill the width.",
	"lastpage": "\\pageref{LastPage} prints the number of the last page.",
	"endnotes": "\\endnote{...} makes an endnote; \\theendnotes prints them.",
	"hyperref": "Load it after the other packages. \\hypersetup{...} changes the settings later.",
	"geometry": "\\geometry{...} changes the settings later in the preamble.",
	"biblatex": "After loading: \\addbibresource{file.bib}; print with \\printbibliography.",
	"indentfirst": "Indents the first paragraph after every heading. It has no options.",
}


def specs(name):
	return OPTIONS.get(name) or []


def has_options(name):
	return bool(OPTIONS.get(name))


def _key(opt):
	return opt.split("=", 1)[0].strip()


def read_options(name, current):
	"""Spread the current option words of ``name`` over its specifications.

	Returns (values, other): values[i] is True/False for a flag, the chosen index for a choice,
	the value text for a value; ``other`` lists the options no specification covers.
	"""
	values = []
	used = set()
	for sp in specs(name):
		if sp[0] == "flag":
			hit = [i for i, o in enumerate(current) if o == sp[1] or (o == sp[1] + "=true")]
			values.append(bool(hit))
			used.update(hit)
		elif sp[0] == "choice":
			idx = 0
			for i, o in enumerate(current):
				for k, (word, _label) in enumerate(sp[2]):
					if word and o == word:
						idx = k
						used.add(i)
			values.append(idx)
		else:
			val = ""
			for i, o in enumerate(current):
				if "=" in o and _key(o) == sp[1]:
					val = o.split("=", 1)[1].strip()
					if val.startswith("{") and val.endswith("}") and sp[1] not in ("output-decimal-marker",):
						val = val[1:-1]
					used.add(i)
			values.append(val)
	other = [o for i, o in enumerate(current) if i not in used]
	return values, other


def write_options(name, values, other):
	"""The option list from dialog values (in the order of the specifications), then the others."""
	out = []
	for sp, v in zip(specs(name), values):
		if sp[0] == "flag":
			if v:
				out.append(sp[1])
		elif sp[0] == "choice":
			word = sp[2][v][0] if 0 <= v < len(sp[2]) else ""
			if word:
				out.append(word)
		else:
			v = (v or "").strip()
			if v:
				if ("," in v or "=" in v or " " in v) and not (v.startswith("{") and v.endswith("}")):
					v = "{%s}" % v
				out.append("%s=%s" % (sp[1], v))
	for o in other:
		o = o.strip()
		if o and o not in out:
			out.append(o)
	return out
