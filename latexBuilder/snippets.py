# -*- coding: utf-8 -*-
"""Catalogue of everything the user can insert quickly. Pure data, no GUI."""

from . import pkgedit

CURSOR = "\u2038"  # marks where the caret ends up (replaced by the selection if there is one)


class Snippet(object):
	def __init__(self, key, category, label, tpl="", block=False, pkgs=(), action=None, shortcut=None):
		self.key = key
		self.category = category
		self.label = label
		self.tpl = tpl
		self.block = block
		self.pkgs = pkgs  # tuples (name, options)
		self.action = action  # name of special handler in the editor
		self.shortcut = shortcut


H = "Sectioning"
F = "Format text"
L = "Lists and quotations"
N = "Notes"
D = "Page and document"
R = "References and links"
T = "Tables and figures"
M = "Mathematics"
A = "Alignment"
TOP = "(top level of the Insert menu)"
TOOLS = "(Tools menu)"

CATEGORIES = [H, F, A, L, N, D, R, T, M]  # the submenus of the Insert menu, in order


def _head(key, name, label, shortcut=None, star=False):
	star_s = "*" if star else ""
	return Snippet(key, H, label, "\\%s%s{%s}\n" % (name, star_s, CURSOR), block=True, shortcut=shortcut)


SNIPPETS = [
	# ---- headings
	_head("part", "part", "Part", None),
	_head("chapter", "chapter", "Chapter", "Ctrl+Shift+1"),
	_head("section", "section", "Section", "Ctrl+1"),
	_head("subsection", "subsection", "Subsection", "Ctrl+2"),
	_head("subsubsection", "subsubsection", "Subsubsection", "Ctrl+3"),
	_head("paragraph", "paragraph", "Paragraph", "Ctrl+4"),
	_head("subparagraph", "subparagraph", "Subparagraph"),
	_head("chapter_star", "chapter", "Chapter (Unnumbered)", star=True),
	_head("section_star", "section", "Section (Unnumbered)", star=True),
	_head("subsection_star", "subsection", "Subsection (Unnumbered)", star=True),
	_head("subsubsection_star", "subsubsection", "Subsubsection (Unnumbered)", star=True),

	# ---- text formatting (inline)
	Snippet("bold", F, "Bold", "\\textbf{%s}" % CURSOR, shortcut="Ctrl+B"),
	Snippet("italic", F, "Italic", "\\textit{%s}" % CURSOR, shortcut="Ctrl+I"),
	Snippet("underline", F, "Underline", "\\underline{%s}" % CURSOR, shortcut="Ctrl+U"),
	Snippet("emph", F, "Emphasis", "\\emph{%s}" % CURSOR, shortcut="Ctrl+Shift+I"),
	Snippet("mono", F, "Monospace", "\\texttt{%s}" % CURSOR, shortcut="Ctrl+Shift+T"),
	Snippet("smallcaps", F, "Small Caps", "\\textsc{%s}" % CURSOR),
	Snippet("colour", F, "Coloured Text", "\\textcolor{blue}{%s}" % CURSOR, pkgs=(("xcolor", ""),)),
	Snippet("strike", F, "Strikethrough", "\\sout{%s}" % CURSOR, pkgs=(("ulem", "normalem"),)),
	Snippet("super", F, "Superscript", "\\textsuperscript{%s}" % CURSOR),
	Snippet("sub", F, "Subscript", "\\textsubscript{%s}" % CURSOR),
	Snippet("small", F, "Small Text", "{\\small %s}" % CURSOR),
	Snippet("large", F, "Large Text", "{\\large %s}" % CURSOR),
	Snippet("Large", F, "Larger Text", "{\\Large %s}" % CURSOR),
	Snippet("huge", F, "Huge Text", "{\\huge %s}" % CURSOR),
	Snippet("quote_text", F, "Quotation Marks", "``%s''" % CURSOR),
	Snippet("linebreak", F, "Line Break", " \\\\\n", shortcut="Shift+Enter"),

	# ---- alignment
	Snippet("flushleft", A, "Left Aligned", "\\begin{flushleft}\n%s\n\\end{flushleft}\n" % CURSOR, block=True, shortcut="Ctrl+L"),
	Snippet("center", A, "Centred", "\\begin{center}\n%s\n\\end{center}\n" % CURSOR, block=True, shortcut="Ctrl+E"),
	Snippet("flushright", A, "Right Aligned", "\\begin{flushright}\n%s\n\\end{flushright}\n" % CURSOR, block=True, shortcut="Ctrl+R"),
	Snippet("justify", A, "Justified", "\\begin{justify}\n%s\n\\end{justify}\n" % CURSOR, block=True, pkgs=(("ragged2e", ""),), shortcut="Ctrl+J"),
	Snippet("align_left_par", A, "Left Align Paragraph", "{\\raggedright %s\\par}" % CURSOR),
	Snippet("align_center_par", A, "Centre Paragraph", "{\\centering %s\\par}" % CURSOR),
	Snippet("align_right_par", A, "Right Align Paragraph", "{\\raggedleft %s\\par}" % CURSOR),
	Snippet("indent", A, "Indent", "\\hspace*{1.5em}"),
	Snippet("noindent", A, "No Indent", "\\noindent "),
	Snippet("twocols", A, "Two Columns", "\\begin{multicols}{2}\n%s\n\\end{multicols}\n" % CURSOR, block=True, pkgs=(("multicol", ""),)),

	# ---- lists and blocks
	Snippet("itemize", L, "Bulleted List", "\\begin{itemize}\n\t\\item %s\n\\end{itemize}\n" % CURSOR, block=True, shortcut="Ctrl+Shift+B"),
	Snippet("enumerate", L, "Numbered List", "\\begin{enumerate}\n\t\\item %s\n\\end{enumerate}\n" % CURSOR, block=True, shortcut="Ctrl+Shift+N"),
	Snippet("description", L, "Description List", "\\begin{description}\n\t\\item[%s] \n\\end{description}\n" % CURSOR, block=True),
	Snippet("item", L, "List Item", "\\item %s" % CURSOR, block=True, shortcut="Ctrl+Shift+L"),
	Snippet("quote", L, "Quote", "\\begin{quote}\n%s\n\\end{quote}\n" % CURSOR, block=True, shortcut="Ctrl+Shift+Q"),
	Snippet("quotation", L, "Quotation", "\\begin{quotation}\n%s\n\\end{quotation}\n" % CURSOR, block=True),
	Snippet("verbatim", L, "Verbatim", "\\begin{verbatim}\n%s\n\\end{verbatim}\n" % CURSOR, block=True),
	Snippet("listing", L, "Program Listing", "\\begin{lstlisting}\n%s\n\\end{lstlisting}\n" % CURSOR, block=True, pkgs=(("listings", ""),)),
	Snippet("box", L, "Framed Box", "\\begin{tcolorbox}\n%s\n\\end{tcolorbox}\n" % CURSOR, block=True, pkgs=(("tcolorbox", ""),)),
	Snippet("abstract", L, "Abstract", "\\begin{abstract}\n%s\n\\end{abstract}\n" % CURSOR, block=True),

	# ---- notes, poem, header/footer
	Snippet("footnote", N, "Footnote", "\\footnote{%s}" % CURSOR, shortcut="Ctrl+Shift+F"),
	Snippet("endnote", N, "Endnote", "\\endnote{%s}" % CURSOR, pkgs=(("endnotes", ""),), shortcut="Ctrl+Shift+E"),
	Snippet("noteedit", N, "Write or Change Footnote...", action="noteedit"),
	Snippet("noteslist", N, "Footnotes and Endnotes List...", action="noteslist"),
	Snippet("theendnotes", N, "Print Endnotes", "\\theendnotes\n", block=True, pkgs=(("endnotes", ""),)),
	Snippet("marginnote", N, "Margin Note", "\\marginpar{%s}" % CURSOR),
	Snippet("poem", N, "Verse (Poem)", action="poem", shortcut="Ctrl+Shift+V"),
	Snippet("headerfooter", N, "Header and Footer...", action="headerfooter", shortcut="Ctrl+Shift+H"),
	Snippet("notesetup", TOP, "Footnote and Endnote Settings...", action="notesetup"),
	Snippet("pagenumber", N, "Page Number", "\\thepage"),

	# ---- document parts
	Snippet("titlepage", TOP, "Title Page...", action="titlepage", shortcut="Ctrl+7"),
	Snippet("toc", D, "Table of Contents", "\\tableofcontents\n", block=True, shortcut="Ctrl+5"),
	Snippet("lof", D, "List of Figures", "\\listoffigures\n", block=True),
	Snippet("lot", D, "List of Tables", "\\listoftables\n", block=True),
	Snippet("newpage", D, "New Page", "\\newpage\n", block=True, shortcut="Ctrl+6"),
	Snippet("clearpage", D, "Clear Page", "\\clearpage\n", block=True),
	Snippet("appendix", D, "Appendix", "\\appendix\n", block=True),
	Snippet("landscape", D, "Landscape Pages", "\\begin{landscape}\n%s\n\\end{landscape}\n" % CURSOR, block=True, pkgs=(("pdflscape", ""),)),
	Snippet("vspace", D, "Vertical Space", "\\vspace{%s1em}\n" % CURSOR, block=True),
	Snippet("hfill", D, "Horizontal Fill", "\\hfill "),
	Snippet("linespacing", D, "Line Spacing", "\\setstretch{%s1.5}\n" % CURSOR, block=True, pkgs=(("setspace", ""),)),
	Snippet("comment", D, "Comment", "%% %s" % CURSOR, block=True, shortcut="Ctrl+Q"),
	Snippet("packages", TOOLS, "Packages...", action="packages", shortcut="Ctrl+Shift+U"),
	Snippet("input", D, "Include File...", action="input"),

	# ---- references, links, images, tables
	Snippet("label", R, "Label", "\\label{%s}" % CURSOR, shortcut="Ctrl+Shift+J"),
	Snippet("ref", R, "Reference", "\\ref{%s}" % CURSOR, shortcut="Ctrl+Shift+R"),
	Snippet("pageref", R, "Page Reference", "\\pageref{%s}" % CURSOR),
	Snippet("cite", R, "Citation", "\\cite{%s}" % CURSOR, shortcut="Ctrl+Shift+X"),
	Snippet("bibliography", R, "Bibliography", "\\begin{thebibliography}{99}\n\\bibitem{%s} \n\\end{thebibliography}\n" % CURSOR, block=True),
	Snippet("hyperlink", R, "Hyperlink...", action="hyperlink", pkgs=(("hyperref", ""),), shortcut="Ctrl+Shift+K"),
	Snippet("url", R, "URL", "\\url{%s}" % CURSOR, pkgs=(("hyperref", ""),)),
	Snippet("image", T, "Figure...", action="image", pkgs=(("graphicx", ""),), shortcut="Ctrl+Shift+G"),
	Snippet("table", T, "Table...", action="table", shortcut="Ctrl+Shift+A"),

	# ---- mathematics
	Snippet("math_inline", M, "Inline Math", "$%s$" % CURSOR, shortcut="Ctrl+Shift+M"),
	Snippet("math_display", M, "Display Math", "\\[\n%s\n\\]\n" % CURSOR, block=True, shortcut="Ctrl+Shift+D"),
	Snippet("equation", M, "Numbered Equation", "\\begin{equation}\n%s\n\\end{equation}\n" % CURSOR, block=True),
	Snippet("align", M, "Aligned Equations", "\\begin{align}\n%s &= \n\\end{align}\n" % CURSOR, block=True, pkgs=(("amsmath", ""),)),
	Snippet("matrix", M, "Matrix", "\\begin{pmatrix}\n%s & \\\\\n & \n\\end{pmatrix}" % CURSOR, pkgs=(("amsmath", ""),)),
	Snippet("cases", M, "Cases", "\\begin{cases}\n%s & \\text{if } \\\\\n & \\text{otherwise}\n\\end{cases}" % CURSOR, pkgs=(("amsmath", ""),)),
	Snippet("frac", M, "Fraction", "\\frac{%s}{}" % CURSOR),
	Snippet("sqrt", M, "Square Root", "\\sqrt{%s}" % CURSOR),
	Snippet("msub", M, "Subscript", "_{%s}" % CURSOR),
	Snippet("msup", M, "Superscript (Power)", "^{%s}" % CURSOR),
	Snippet("symbols", M, "Symbols...", action="symbols", shortcut="Ctrl+Shift+Y"),
]

BY_KEY = dict((s.key, s) for s in SNIPPETS)

SYMBOLS = [
	("alpha", "\\alpha"), ("beta", "\\beta"), ("gamma", "\\gamma"), ("delta", "\\delta"),
	("epsilon", "\\epsilon"), ("zeta", "\\zeta"), ("eta", "\\eta"), ("theta", "\\theta"),
	("iota", "\\iota"), ("kappa", "\\kappa"), ("lambda", "\\lambda"), ("mu", "\\mu"),
	("nu", "\\nu"), ("xi", "\\xi"), ("pi", "\\pi"), ("rho", "\\rho"), ("sigma", "\\sigma"),
	("tau", "\\tau"), ("upsilon", "\\upsilon"), ("phi", "\\phi"), ("chi", "\\chi"),
	("psi", "\\psi"), ("omega", "\\omega"),
	("capital Gamma", "\\Gamma"), ("capital Delta", "\\Delta"), ("capital Theta", "\\Theta"),
	("capital Lambda", "\\Lambda"), ("capital Pi", "\\Pi"), ("capital Sigma", "\\Sigma"),
	("capital Phi", "\\Phi"), ("capital Psi", "\\Psi"), ("capital Omega", "\\Omega"),
	("plus or minus", "\\pm"), ("minus or plus", "\\mp"), ("times", "\\times"), ("divide", "\\div"),
	("dot product", "\\cdot"), ("not equal", "\\neq"), ("approximately equal", "\\approx"),
	("less than or equal", "\\leq"), ("greater than or equal", "\\geq"),
	("much less than", "\\ll"), ("much greater than", "\\gg"), ("equivalent", "\\equiv"),
	("proportional to", "\\propto"), ("infinity", "\\infty"), ("partial derivative", "\\partial"),
	("nabla", "\\nabla"), ("sum", "\\sum"), ("product", "\\prod"), ("integral", "\\int"),
	("double integral", "\\iint"), ("contour integral", "\\oint"), ("limit", "\\lim"),
	("element of", "\\in"), ("not element of", "\\notin"), ("subset", "\\subset"),
	("subset or equal", "\\subseteq"), ("union", "\\cup"), ("intersection", "\\cap"),
	("empty set", "\\emptyset"), ("for all", "\\forall"), ("there exists", "\\exists"),
	("implies", "\\Rightarrow"), ("if and only if", "\\Leftrightarrow"),
	("right arrow", "\\rightarrow"), ("left arrow", "\\leftarrow"), ("maps to", "\\mapsto"),
	("therefore", "\\therefore"), ("because", "\\because"), ("degree", "^{\\circ}"),
	("dots (low)", "\\ldots"), ("dots (centered)", "\\cdots"), ("angle", "\\angle"),
	("perpendicular", "\\perp"), ("parallel", "\\parallel"), ("square root", "\\sqrt{}"),
	("bar over", "\\overline{}"), ("vector", "\\vec{}"), ("hat", "\\hat{}"),
	("section sign", "\\S"), ("paragraph sign", "\\P"), ("copyright", "\\copyright"),
	("dagger", "\\dagger"), ("bullet", "\\textbullet"), ("ellipsis", "\\dots"),
	("en dash", "--"), ("em dash", "---"),
]


def table_code(rows, cols, header=True, lines="grid", align="c", long=False, caption="", label=""):
	"""LaTeX for a table and the packages it needs: (code with CURSOR in the first cell, [(package, options)]).

	lines: grid, booktabs or none; align: c, l, r or X (wrap long text to the page width)."""
	pkgs = []
	if lines == "booktabs":
		pkgs.append(("booktabs", ""))
	if align == "X":
		if long:
			# tabularx cannot break over pages: wrapping columns of equal width instead
			pkgs.append(("array", ""))
			col = ">{\\raggedright\\arraybackslash}p{%.2f\\linewidth}" % (0.9 / cols)
		else:
			pkgs.append(("tabularx", ""))
			col = ">{\\raggedright\\arraybackslash}X"
			pkgs.append(("array", ""))
	else:
		col = align
	if long:
		pkgs.append(("longtable", ""))
	grid = lines == "grid"
	spec = ("|" + "|".join([col] * cols) + "|") if grid else "".join([col] * cols)
	top, mid, bottom = {"grid": ("\\hline", "\\hline", ""), "booktabs": ("\\toprule", "\\midrule", "\\bottomrule"), "none": ("", "", "")}[lines]

	def row(r):
		cells = []
		for c in range(cols):
			cur = CURSOR if (r == 0 and c == 0) else ""
			cells.append(("\\textbf{%s}" % cur) if (r == 0 and header) else cur)
		end = " \\\\" + (" \\hline" if grid else "")
		return " & ".join(cells) + end

	body_rows = [row(r) for r in range(rows)]
	head = []
	if header and rows:
		head = [body_rows.pop(0)]
		if not grid and mid:
			head.append(mid)
	out = []
	if long:
		out.append("\\begin{longtable}{%s}" % spec)
		if caption:
			out.append("\\caption{%s}%s \\\\" % (caption, ("\\label{%s}" % label) if label else ""))
		if top:
			out.append(top)
		if head:
			out += head + ["\\endhead"]
		if bottom:
			out += [bottom, "\\endlastfoot"]
		out += body_rows
		out.append("\\end{longtable}")
		return "\n".join(out) + "\n", pkgs
	if align == "X":
		out.append("\\begin{tabularx}{\\linewidth}{%s}" % spec)
	else:
		out.append("\\begin{tabular}{%s}" % spec)
	if top:
		out.append(top)
	out += head + body_rows
	if bottom:
		out.append(bottom)
	out.append("\\end{tabularx}" if align == "X" else "\\end{tabular}")
	body = "\n".join(out)
	if caption:
		lab = "\n\\label{%s}" % label if label else ""
		body = "\\begin{table}[htbp]\n\\centering\n\\caption{%s}%s\n%s\n\\end{table}" % (caption, lab, body)
	else:
		body = "\\begin{center}\n%s\n\\end{center}" % body
	return body + "\n", pkgs


def package_insertion(text, name, options=""):
	"""Return (index, string) to insert so that package ``name`` is loaded, or None.

	None means the package is already loaded (also when the line was typed by hand, with spaces or
	options over several lines) or the text has no ``\\begin{document}``.
	"""
	if name in pkgedit.used_names(text):
		return None
	at = pkgedit.insertion_point(text, name)
	if at is None:
		return None
	line = pkgedit.command(name, options) + "\n"
	if at > 0 and text[at - 1] != "\n":
		line = "\n" + line
	return at, line


def used_packages(text):
	"""Names of packages loaded by \\usepackage or \\RequirePackage in ``text`` (its preamble when it has one)."""
	return pkgedit.used_names(text)


# Keyboard shortcuts chosen by the user, by snippet key; conflicts in the original list were resolved.
USER_SHORTCUTS = {
	"bold": "Ctrl+B", "itemize": "Ctrl+Shift+B", "center": "Ctrl+E", "chapter": "Ctrl+Shift+2", "cite": "Ctrl+Shift+X",
	"description": "Ctrl+Shift+K", "emph": "Ctrl+Shift+I", "endnote": "Ctrl+Shift+E", "footnote": "Ctrl+Shift+F",
	"notesetup": "Ctrl+Shift+F8", "noteedit": "Alt+Shift+F8", "noteslist": "Alt+F8", "huge": "Ctrl+Shift+H", "hyperlink": "Ctrl+Shift+Y", "image": "Ctrl+Shift+P",
	"input": "Alt+Shift+I", "math_inline": "Ctrl+Shift+M", "italic": "Ctrl+I", "justify": "Ctrl+J", "packages": "Ctrl+Shift+U",
	"label": "Ctrl+Shift+J", "Large": "Ctrl+Shift+/", "large": "Ctrl+Shift+.", "flushleft": "Ctrl+L", "linebreak": "Ctrl+\\",
	"mono": "Ctrl+Shift+W", "item": "Ctrl+Shift+L", "newpage": "Alt+Shift+N", "noindent": "Alt+Shift+J",
	"enumerate": "Ctrl+Shift+N", "paragraph": "Ctrl+4", "part": "Ctrl+Shift+1", "poem": "Ctrl+Shift+V",
	"quote_text": "Ctrl+Shift+Q", "quote": "Ctrl+Shift+`", "ref": "Ctrl+Shift+R", "flushright": "Ctrl+R", "section": "Ctrl+1",
	"smallcaps": "Ctrl+Shift+A", "small": "Ctrl+Shift+,", "subsection": "Ctrl+2", "subsubsection": "Ctrl+3",
	"symbols": "Ctrl+Shift+G", "toc": "Alt+Shift+T", "table": "Ctrl+Shift+T", "titlepage": "Alt+Shift+H", "underline": "Ctrl+U",
}

for _s in SNIPPETS:
	_s.shortcut = USER_SHORTCUTS.get(_s.key)