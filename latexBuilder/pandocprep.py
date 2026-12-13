# -*- coding: utf-8 -*-
"""Word, OpenDocument, HTML and other formats with Pandoc, prepared for the document at hand.

Plain ``pandoc -i doc.tex -o doc.docx`` loses citations, equation numbers, page breaks, parts that
are brought in with \\input, and pictures named without an extension. Here the document is read
first: its parts are joined, its structure is examined, the few constructs that Pandoc cannot read
are rewritten, and the Pandoc options are chosen to match (table of contents, numbered headings,
citations with the right style, language, fonts, resource folders). The report of what was found
and which options were used is part of the build log. No wx imports.
"""

import os
import re
import zipfile

from . import lint
from . import project as projmod
from . import scripts

MARK_PAGE = "LBPAGEBREAK"
MARK_REFS = "LBREFSHERE"

LUA_FILTER = r'''-- LaTeX Builder: alignment, page breaks, bibliography place, equation numbers and cross-references
local stringify = pandoc.utils.stringify
local word = {center = "LB Center", flushright = "LB Right", flushleft = "LB Left", justify = "LB Justify", raggedleft = "LB Right", raggedright = "LB Left"}
local css = {center = "center", flushright = "right", flushleft = "left", justify = "justify", raggedleft = "right", raggedright = "left"}

function Div(el)
  for _, c in ipairs(el.classes) do
    if word[c] then
      if FORMAT:match("html") or FORMAT:match("epub") then
        el.attributes["style"] = "text-align: " .. css[c]
      elseif FORMAT:match("docx") then
        el.attributes["custom-style"] = word[c]
      end
      return el
    end
  end
end

local function meta(doc, key)
  local v = doc.meta[key]
  if v == nil then return "" end
  return stringify(v)
end

local function pagebreak()
  if FORMAT:match("docx") then
    return pandoc.RawBlock("openxml", '<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
  elseif FORMAT:match("html") or FORMAT:match("epub") then
    return pandoc.RawBlock("html", '<div style="page-break-after: always; break-after: page;"></div>')
  end
  return nil
end

function Pandoc(doc)
  if not doc.walk then return nil end
  local chapters = meta(doc, "lb-chapters") == "true"
  local cite_keys = meta(doc, "lb-cite-keys") == "true"
  local refs_title = meta(doc, "lb-refs-title")
  local eqnum, kinds = {}, {}
  local chap, k = 0, 0

  local function number(m)
    if m.mathtype ~= "DisplayMath" then return nil end
    local t = m.text
    t = t:gsub("\\nonumber", ""):gsub("\\notag", "")
    t = t:gsub("\\tag%*?%s*{([^}]*)}", function(x) return "\\qquad(" .. x .. ")" end)
    local _, nlabels = t:gsub("\\label%s*{", "")
    local rows = t:find("\\\\") ~= nil
    local tail = ""
    t = t:gsub("\\label%s*{([^}]*)}", function(key)
      k = k + 1
      local num = tostring(k)
      if chapters and chap > 0 then num = chap .. "." .. k end
      eqnum[key] = num
      kinds[key] = "equation"
      if nlabels == 1 and not rows then
        tail = "\\qquad(" .. num .. ")"
        return ""
      end
      return "\\qquad(" .. num .. ")"
    end)
    m.text = t .. tail
    return m
  end

  local fignum, tabnum = {}, {}
  local nfig, ntab = 0, 0
  local figname = meta(doc, "lb-figure-name")
  local tabname = meta(doc, "lb-table-name")
  if figname == "" then figname = "Figure" end
  if tabname == "" then tabname = "Table" end
  local function num(n)
    if chapters and chap > 0 then return chap .. "." .. n end
    return tostring(n)
  end
  local function prefix(caption, text)
    if caption == nil or caption.long == nil then return end
    local first = caption.long[1]
    if first and (first.t == "Plain" or first.t == "Para") then
      table.insert(first.content, 1, pandoc.Space())
      table.insert(first.content, 1, pandoc.Str(text .. ":"))
    end
  end
  local function number_table(t)
    ntab = ntab + 1
    local n = num(ntab)
    if t.identifier and t.identifier ~= "" then tabnum[t.identifier] = n; kinds[t.identifier] = "table" end
    prefix(t.caption, tabname .. " " .. n)
    return t
  end

  local collect = {
    Math = number,
    Header = function(h) if h.identifier ~= "" then kinds[h.identifier] = "section" end end,
    Div = function(d)
      if d.identifier == "" then return nil end
      for _, b in ipairs(d.content) do
        if b.t == "Table" and ntab > 0 then tabnum[d.identifier] = num(ntab); kinds[d.identifier] = "table" end
      end
    end,
    Table = function(t) return number_table(t) end,
    Figure = function(f)
      nfig = nfig + 1
      local n = num(nfig)
      if f.identifier ~= "" then fignum[f.identifier] = n; kinds[f.identifier] = "figure" end
      prefix(f.caption, figname .. " " .. n)
      return f
    end,
  }
  for i, b in ipairs(doc.blocks) do
    if b.t == "Header" and b.level == 1 and not b.classes:includes("unnumbered") then
      chap = chap + 1
      if chapters then k = 0 end
    end
    local wrapped = pandoc.Div({b}):walk(collect)
    doc.blocks[i] = wrapped.content[1]
  end

  local names = {figure = "Figure", table = "Table", section = "Section", equation = "Equation"}
  local short = {figure = "fig.", table = "table", section = "section", equation = "eq."}

  local function refs_blocks()
    local out = {}
    if refs_title ~= "" then
      table.insert(out, pandoc.Header(1, {pandoc.Str(refs_title)}, pandoc.Attr("", {"unnumbered"})))
    end
    table.insert(out, pandoc.Div({}, pandoc.Attr("refs")))
    return out
  end

  local function split(el)
    local has = false
    for _, x in ipairs(el.content) do
      if x.t == "Str" and (x.text == "LBPAGEBREAK" or x.text == "LBREFSHERE") then has = true break end
    end
    if not has then return nil end
    local out, cur = {}, {}
    local function blank(x) return x.t == "Space" or x.t == "SoftBreak" or x.t == "LineBreak" end
    local function flush()
      while #cur > 0 and blank(cur[1]) do table.remove(cur, 1) end
      while #cur > 0 and blank(cur[#cur]) do table.remove(cur) end
      if #cur > 0 then table.insert(out, pandoc.Para(cur)) end
      cur = {}
    end
    for _, x in ipairs(el.content) do
      if x.t == "Str" and x.text == "LBPAGEBREAK" then
        flush()
        local pb = pagebreak()
        if pb then table.insert(out, pb) end
      elseif x.t == "Str" and x.text == "LBREFSHERE" then
        flush()
        for _, b in ipairs(refs_blocks()) do table.insert(out, b) end
      else
        table.insert(cur, x)
      end
    end
    flush()
    return out
  end

  local fix = {
    Link = function(el)
      local rtype = el.attributes["reference-type"]
      local key = el.attributes["reference"]
      if not rtype or not key then return nil end
      local txt = stringify(el.content)
      local num = eqnum[key]
      if num then
        if rtype == "eqref" then el.content = {pandoc.Str("(" .. num .. ")")}
        elseif rtype == "autoref" or rtype == "Cref" then el.content = {pandoc.Str("Equation"), pandoc.Space(), pandoc.Str("(" .. num .. ")")}
        elseif rtype == "cref" then el.content = {pandoc.Str("eq."), pandoc.Space(), pandoc.Str("(" .. num .. ")")}
        else el.content = {pandoc.Str(num)} end
        return el
      end
      if txt:match("^%[.*%]$") then
        el.content = {pandoc.Str("??")}
        return el
      end
      local kind = kinds[key]
      local own = fignum[key] or tabnum[key]
      if own then el.content = {pandoc.Str(own)} end
      if kind and (rtype == "autoref" or rtype == "cref" or rtype == "Cref") then
        local nm = names[kind]
        if rtype == "cref" then nm = short[kind] end
        table.insert(el.content, 1, pandoc.Space())
        table.insert(el.content, 1, pandoc.Str(nm))
        return el
      end
    end,
    Cite = function(el)
      if not cite_keys then return nil end
      local keys = {}
      for _, c in ipairs(el.citations) do table.insert(keys, c.id) end
      return pandoc.Str("[" .. table.concat(keys, "; ") .. "]")
    end,
    Para = split,
    Plain = split,
  }
  return doc:walk(fix)
end
'''

MACROS = r"""\newcommand{\endnote}[1]{\footnote{#1}}
\newcommand{\theendnotes}{}
\newcommand{\printendnotes}{}
"""

NUMERIC_CSL = r"""<?xml version="1.0" encoding="utf-8"?>
<style xmlns="http://purl.org/net/xbiblio/csl" class="in-text" version="1.0" demote-non-dropping-particle="sort-only">
  <info>
    <title>LaTeX Builder numeric</title>
    <id>http://latexbuilder.local/numeric</id>
    <updated>2026-01-01T00:00:00+00:00</updated>
  </info>
  <macro name="author">
    <names variable="author">
      <name initialize-with=". " delimiter=", " and="text" delimiter-precedes-last="never"/>
      <substitute><names variable="editor"/></substitute>
    </names>
  </macro>
  <macro name="year">
    <choose>
      <if variable="issued"><date variable="issued"><date-part name="year"/></date></if>
      <else><text term="no date" form="short"/></else>
    </choose>
  </macro>
  <citation collapse="citation-number">
    <sort><key variable="citation-number"/></sort>
    <layout prefix="[" suffix="]" delimiter=", ">
      <group delimiter=", ">
        <text variable="citation-number"/>
        <group delimiter=" "><label variable="locator" form="short"/><text variable="locator"/></group>
      </group>
    </layout>
  </citation>
  <bibliography entry-spacing="0" second-field-align="flush">
    <layout suffix=".">
      <text variable="citation-number" prefix="[" suffix="] "/>
      <group delimiter=", ">
        <text macro="author"/>
        <text variable="title" quotes="true"/>
        <text variable="container-title" font-style="italic"/>
        <text variable="publisher"/>
        <group delimiter=" "><text term="volume" form="short"/><text variable="volume"/></group>
        <group delimiter=" "><label variable="page" form="short"/><text variable="page"/></group>
        <text macro="year"/>
      </group>
    </layout>
  </bibliography>
</style>
"""

NUMERIC_STYLES = ("plain", "unsrt", "abbrv", "ieeetr", "ieeetran", "siam", "acm", "ama", "vancouver", "unsrtnat", "plainnat", "abbrvnat", "numeric", "ieee", "nature", "science", "phys", "chem-acs", "trad-plain", "trad-unsrt")


# ------------------------------------------------------------------ joining the parts

def flatten(main_path, read=projmod.read_text_file, max_depth=12, root=None):
	"""The main file with every \\input / \\include / \\subfile replaced by the file's text.

	Returns (text, linemap, notes); linemap[i] is (path, line) of line i+1 of the text.
	"""
	root = root or os.path.dirname(os.path.abspath(main_path))
	out, linemap, notes = [], [], []
	rx = re.compile(r"\\(input|include|subfile)\s*\{([^{}]+)\}")

	def emit(text, path, line):
		out.append(text)
		linemap.append((path, line))

	def walk(path, depth, stack):
		try:
			text = read(path)
		except (IOError, OSError):
			notes.append("File not found: %s" % path)
			return
		if depth > 0:
			pre, body, off = projmod.split_document(text)
			if pre is not None:
				text = body
				start = off
			else:
				start = 0
		else:
			start = 0
		here = os.path.dirname(path)
		for i, raw in enumerate(text.split("\n"), start + 1):
			code = projmod._code(raw)
			m = rx.search(code)
			if not m or depth >= max_depth or any(c in m.group(2) for c in "\\#"):
				emit(raw, path, i)
				continue
			kind, name = m.group(1), m.group(2)
			target = projmod.resolve_tex(here if kind == "subfile" else root, name)
			if os.path.normcase(target) in stack or not os.path.isfile(target):
				if not os.path.isfile(target):
					notes.append("%s line %d: the file %s was not found" % (os.path.basename(path), i, name))
				emit(raw, path, i)
				continue
			before, after = raw[:m.start()], raw[m.end():]
			if before.strip():
				emit(before, path, i)
			if kind == "include":
				emit(" %s " % MARK_PAGE, path, i)
			walk(target, depth + 1, stack | {os.path.normcase(target)})
			if after.strip():
				emit(after, path, i)

	walk(os.path.abspath(main_path), 0, {os.path.normcase(os.path.abspath(main_path))})
	return "\n".join(out), linemap, notes


# ------------------------------------------------------------------ examining the document

class Features(object):
	def __init__(self):
		self.docclass = "article"
		self.chapters = False
		self.toc = False
		self.tocdepth = None
		self.numbered = False
		self.tables = 0
		self.figures = 0
		self.images = []
		self.math = 0
		self.labels = 0
		self.refs = 0
		self.cites = 0
		self.bib_files = []
		self.thebibliography = False
		self.bib_style = ""
		self.biblatex_style = ""
		self.refs_place = False
		self.notes = 0
		self.endnotes = 0
		self.page_breaks = 0
		self.scripts = {}
		self.lang = ""
		self.main_font = ""
		self.title = ""
		self.macros = 0
		self.refname = ""
		self.figure_name = ""
		self.table_name = ""
		self.gpaths = []

	def numeric_citations(self):
		st = (self.bib_style or self.biblatex_style).lower()
		return any(st == s or st.startswith(s) for s in NUMERIC_STYLES) or self.biblatex_style.lower().startswith(("numeric", "ieee", "nature", "phys"))

	def summary(self):
		out = []
		out.append("Document class %s%s" % (self.docclass, ", chapters" if self.chapters else ""))
		parts = []
		for n, label in ((self.tables, "table"), (self.figures, "figure"), (self.math, "displayed formula"), (self.cites, "citation"),
						(self.labels, "label"), (self.refs, "cross-reference"), (self.notes, "footnote"), (self.endnotes, "endnote"), (self.page_breaks, "page break")):
			if n:
				parts.append("%d %s%s" % (n, label, "" if n == 1 else "s"))
		if parts:
			out.append(", ".join(parts))
		if self.bib_files:
			out.append("Bibliography: %s%s" % (", ".join(os.path.basename(b) for b in self.bib_files), (", style " + (self.bib_style or self.biblatex_style)) if (self.bib_style or self.biblatex_style) else ""))
		elif self.thebibliography:
			out.append("Bibliography: a thebibliography list in the document")
		if self.scripts:
			out.append("Scripts: %s" % scripts.describe(self.scripts))
		return out


def analyze(text, preamble, read=projmod.read_text_file, entries=()):
	f = Features()
	code = "\n".join(projmod._code(l) for l in text.split("\n"))
	m = re.search(r"\\documentclass\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}", code)
	if m:
		f.docclass = m.group(1).strip()
	f.chapters = f.docclass in ("report", "book", "memoir", "scrbook", "scrreprt", "extreport", "extbook") or "\\chapter" in code
	f.toc = "\\tableofcontents" in code
	m = re.search(r"\\setcounter\s*\{tocdepth\}\s*\{(-?\d+)\}", code)
	if m:
		f.tocdepth = int(m.group(1))
	f.numbered = bool(re.search(r"\\(?:chapter|section|subsection|subsubsection)\s*(?:\[[^\]]*\])?\s*\{", code))
	f.tables = len(re.findall(r"\\begin\s*\{(?:tabular\*?|tabularx|tabulary|longtable|xltabular|tblr|longtblr)\}", code))
	f.figures = len(re.findall(r"\\begin\s*\{figure\*?\}", code))
	f.images = re.findall(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}", code)
	f.math = len(re.findall(r"\\begin\s*\{(?:equation|align|gather|multline|eqnarray|flalign)\*?\}|\\\[|\$\$", code))
	f.labels = len(re.findall(r"\\label\s*\{", code))
	f.refs = len(re.findall(r"\\(?:ref|eqref|autoref|cref|Cref|pageref|vref)\s*\{", code))
	f.cites = len(lint.CITE_RE.findall(code))
	f.notes = len(re.findall(r"\\footnote\s*(?:\[[^\]]*\])?\s*\{", code))
	f.endnotes = len(re.findall(r"\\endnote\s*\{", code))
	f.page_breaks = len(re.findall(r"\\(?:newpage|clearpage|cleardoublepage|pagebreak)\b", code))
	f.thebibliography = "\\begin{thebibliography}" in code
	m = re.search(r"\\bibliographystyle\s*\{([^}]*)\}", code)
	if m:
		f.bib_style = m.group(1).strip()
	m = re.search(r"\\usepackage\s*\[([^\]]*)\]\s*\{biblatex\}", code)
	if m:
		mm = re.search(r"(?:^|,)\s*(?:style|citestyle)\s*=\s*([\w-]+)", m.group(1))
		f.biblatex_style = mm.group(1) if mm else "numeric"
	elif re.search(r"\\usepackage\s*\{biblatex\}", code):
		f.biblatex_style = "numeric"
	f.refs_place = bool(re.search(r"\\printbibliography|\\bibliography\s*\{", code))
	f.bib_files = [e.path for e in entries if e.kind == "bib" and e.exists]
	f.scripts = scripts.count(text)
	f.lang = scripts.language_code(preamble, f.scripts)
	mf = scripts.main_font(preamble)
	if mf:
		f.main_font = mf[1]
	m = re.search(r"\\title\s*(?:\[[^\]]*\])?\s*\{([^{}]*)\}", code)
	if m:
		f.title = m.group(1).strip()
	f.macros = len(re.findall(r"\\(?:new|renew|provide)command|\\def\\", preamble))
	m = re.search(r"\\renewcommand\s*\{?\\(?:refname|bibname)\}?\s*\{([^{}]*)\}", code)
	if m:
		f.refname = m.group(1).strip()
	for attr, cmd in (("figure_name", "figurename"), ("table_name", "tablename")):
		m = re.search(r"\\renewcommand\s*\{?\\%s\}?\s*\{([^{}]*)\}" % cmd, code)
		if m:
			setattr(f, attr, m.group(1).strip())
	f.gpaths = lint.graphics_paths(code)
	return f


# ------------------------------------------------------------------ rewriting what Pandoc cannot read

def _cite_numbers(text):
	keys = []
	for m in re.finditer(r"\\bibitem\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}", text):
		k = m.group(1).strip()
		if k not in keys:
			keys.append(k)
	return dict((k, i + 1) for i, k in enumerate(keys))


def _auto_equation_labels(text):
	"""Give every numbered equation without a label a label, so its number is shown like in the PDF."""
	count = [0]

	def label():
		count[0] += 1
		return "\\label{lbeq:auto:%d}" % count[0]

	def single(m):
		body = m.group(2)
		if re.search(r"\\label\s*\{|\\nonumber|\\notag", body):
			return m.group(0)
		return "\\begin{%s}%s%s\\end{%s}" % (m.group(1), label(), body, m.group(1))

	text = re.sub(r"\\begin\{(equation|multline)\}(.*?)\\end\{\1\}", single, text, flags=re.S)

	def rows(m):
		body = m.group(2)
		parts = re.split(r"(\\\\(?:\[[^\]]*\])?)", body)
		out = []
		for i in range(0, len(parts), 2):
			row = parts[i]
			sep = parts[i + 1] if i + 1 < len(parts) else ""
			if row.strip() and not re.search(r"\\label\s*\{|\\nonumber|\\notag|\\tag\b", row):
				row = row.rstrip(" ") + " " + label() if not row.endswith("\n") else row[:-1] + " " + label() + "\n"
			out.append(row + sep)
		return "\\begin{%s}%s\\end{%s}" % (m.group(1), "".join(out), m.group(1))

	text = re.sub(r"\\begin\{(align|gather|eqnarray|flalign)\}(.*?)\\end\{\1\}", rows, text, flags=re.S)
	return text, count[0]


def rewrite(text, f, root, fmt_key, cfg, has_bib):
	"""Line-preserving rewrites. Returns (text, report lines, cite_keys_mode)."""
	report = []
	# the language set-up block and the digit code are TeX programs (fonts are read by analyze before this);
	# Pandoc cannot run them and stops with "Loop encountered in expanding macro lb@stop". Lines stay, emptied.
	def _blank(m):
		return "\n" * m.group(0).count("\n")
	text = projmod.INDIC_BLOCK_RE.sub(_blank, text)
	text = scripts.DIGIT_CODE_RE.sub(_blank, text)
	text = re.sub(r"^[ \t]*\\def\\lb@stop\{\\lb@stop\}[ \t]*$", "", text, flags=re.M)
	# "Turn footnotes into endnotes" (\let\footnote=\endnote) and the \endnote of MACROS would call each other
	# for ever ("Loop encountered in expanding macro footnote"): the notes stay footnotes in Word
	text, k = re.subn(r"\\let\s*\\footnote\s*=?\s*\\endnote(?![A-Za-z])", " ", text)
	if k:
		report.append("Endnotes are kept as footnotes (Word files made by Pandoc have no endnotes)")
	# digit commands: plain numbers become native digits, anything else keeps its text
	for script, cmd in scripts.DIGIT_COMMANDS.items():
		zero = scripts.DIGIT_ZERO[script]

		def native(m, zero=zero):
			arg = m.group(1).strip()
			if re.match(r"^\d+$", arg):
				return "".join(chr(zero + int(c)) for c in arg)
			return arg
		text = re.sub(r"\\%s(?![A-Za-z])\s*\{([^{}]*)\}" % cmd, native, text)
	# page breaks
	n = 0
	if fmt_key in ("docx", "html", "epub"):
		text, n = re.subn(r"\\(?:newpage|clearpage|cleardoublepage|pagebreak)\b(?:\[\d\])?", " %s " % MARK_PAGE, text)
		if n:
			report.append("%d page break(s) kept" % n)
	# bibliography place
	if has_bib or f.thebibliography is False:
		text = re.sub(r"\\printbibliography\s*(?:\[[^\]]*\])?", " %s " % MARK_REFS, text)
		text = re.sub(r"\\bibliography\s*\{[^{}]*\}", " %s " % MARK_REFS, text)
	text = re.sub(r"\\bibliographystyle\s*\{[^{}]*\}", " ", text)
	text = re.sub(r"\\addbibresource\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}", " ", text)
	cite_keys = False
	# a thebibliography list: number the items and the citations ourselves
	if f.thebibliography and not has_bib:
		nums = _cite_numbers(text)
		title = f.refname or ("Bibliography" if f.chapters else "References")

		def cite(m):
			keys = [k.strip() for k in m.group(3).split(",")]
			note = (m.group(2) or m.group(1) or "").strip("[] ")
			labels = ", ".join(str(nums.get(k, "?")) for k in keys)
			return "[%s%s]" % (labels, (", " + note) if note else "")

		text = re.sub(r"\\(?:cite|citep|citet|parencite|autocite)\*?\s*(\[[^\]]*\])?\s*(\[[^\]]*\])?\s*\{([^{}]+)\}", cite, text)
		text = re.sub(r"\\begin\s*\{thebibliography\}\s*\{[^{}]*\}", "\\\\section*{%s}" % title, text)
		text = re.sub(r"\\end\s*\{thebibliography\}", " ", text)
		text = re.sub(r"\\bibitem\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}", lambda m: "\\par\\noindent{}[%s]~" % nums.get(m.group(1).strip(), "?"), text)
		report.append("The thebibliography list was numbered (%d entries) and its citations replaced by the numbers" % len(nums))
	elif f.cites and not has_bib:
		cite_keys = True
		report.append("No .bib file was found, so citations show their keys")
	# numbered equations
	if f.math:
		text, k = _auto_equation_labels(text)
		if k:
			report.append("%d numbered equation(s) without a label were given their number" % k)
	# pictures named without an extension, or in a \graphicspath folder
	fixed = []

	def pic(m):
		name = m.group(2).strip()
		found = lint.find_image(root, name, f.gpaths)
		if not found:
			return m.group(0)
		if fmt_key in ("docx", "odt", "html", "epub") and found.lower().endswith((".pdf", ".eps")):
			for ext in (".png", ".jpg", ".jpeg"):
				alt = os.path.splitext(found)[0] + ext
				if os.path.isfile(alt):
					found = alt
					break
		rel = os.path.relpath(found, root).replace("\\", "/")
		if rel != name:
			fixed.append(name)
		return "\\includegraphics%s{%s}" % (m.group(1) or "", rel)

	text = re.sub(r"\\includegraphics\s*(\[[^\]]*\])?\s*\{([^{}]+)\}", pic, text)
	if fixed:
		report.append("%d picture name(s) completed with their folder or extension" % len(fixed))
	# commands that only change the look in LaTeX
	text = re.sub(r"\\(?:rowcolor|cellcolor)\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}", " ", text)
	text = re.sub(r"\\rowcolors\s*\{[^{}]*\}\s*\{[^{}]*\}\s*\{[^{}]*\}", " ", text)
	text = re.sub(r"\\(?:resizebox|scalebox)\s*\{[^{}]*\}\s*(?:\{[^{}]*\}\s*)?(?=\{)", "", text)
	return text, report, cite_keys


# ------------------------------------------------------------------ Word file improvements

def _attrs(tag):
	return dict(re.findall(r'(w:[A-Za-z]+)="([^"]*)"', tag))


def _rfonts(tag, latin, indic):
	a = _attrs(tag)
	if latin:
		for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme"):
			a.pop(k, None)
		a["w:ascii"] = a["w:hAnsi"] = a["w:eastAsia"] = latin
	if indic:
		a.pop("w:cstheme", None)
		a["w:cs"] = indic
	esc = lambda v: v.replace("&", "&amp;").replace('"', "&quot;")
	return "<w:rFonts %s/>" % " ".join('%s="%s"' % (k, esc(v)) for k, v in a.items())


def patch_styles(xml, latin="", indic="", size="", bidi_lang=""):
	for sid, jc in (("LBCenter", "center"), ("LBRight", "right"), ("LBLeft", "left"), ("LBJustify", "both")):
		xml = re.sub(r'(<w:style [^>]*w:styleId="%s"[^>]*>.*?<w:qFormat\s*/>)' % sid,
			lambda m, jc=jc: m.group(1) + '<w:pPr><w:jc w:val="%s"/></w:pPr>' % jc, xml, count=1, flags=re.S)
	if latin or indic:
		xml = re.sub(r"<w:rFonts\b[^>]*/>", lambda m: _rfonts(m.group(0), latin, indic), xml)
	if size:
		half = str(int(size) * 2)
		xml = re.sub(r"(<w:rPrDefault>.*?)<w:sz w:val=\"\d+\"\s*/>(.*?)<w:szCs w:val=\"\d+\"\s*/>",
			lambda m: '%s<w:sz w:val="%s"/>%s<w:szCs w:val="%s"/>' % (m.group(1), half, m.group(2), half), xml, count=1, flags=re.S)
	if bidi_lang:
		def lang(m):
			tag = m.group(0)
			if "w:bidi=" in tag:
				return re.sub(r'w:bidi="[^"]*"', 'w:bidi="%s"' % bidi_lang, tag)
			return tag.replace("<w:lang ", '<w:lang w:bidi="%s" ' % bidi_lang, 1)
		xml = re.sub(r"<w:lang\b[^>]*/>", lang, xml)
	return xml


NOTE_PARA = '<w:p><w:pPr><w:pStyle w:val="FootnoteText"/></w:pPr></w:p>'


def patch_notes(xml):
	"""Tables in footnotes: a note that ends with a table gets an empty note paragraph after it (without one Word
	and LibreOffice drop or damage the table), and the text in the cells gets the size of the note text."""
	xml = re.sub(r"(</w:tbl>)(\s*</w:(?:footnote|endnote)>)", lambda m: m.group(1) + NOTE_PARA + m.group(2), xml)
	return re.sub(r'<w:pStyle w:val="Compact"\s*/>', '<w:pStyle w:val="FootnoteText"/>', xml)


def docx_postprocess(path, latin="", indic="", size="", bidi_lang="", update_fields=False):
	tmp = path + ".tmp"
	with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
		for item in zin.infolist():
			data = zin.read(item.filename)
			if item.filename == "word/styles.xml":
				data = patch_styles(data.decode("utf-8"), latin, indic, size, bidi_lang).encode("utf-8")
			elif item.filename in ("word/footnotes.xml", "word/endnotes.xml"):
				data = patch_notes(data.decode("utf-8")).encode("utf-8")
			elif item.filename == "word/settings.xml" and update_fields:
				x = data.decode("utf-8")
				if "w:updateFields" not in x:
					x = re.sub(r"(<w:settings\b[^>]*>)", r'\1<w:updateFields w:val="true"/>', x, count=1)
				data = x.encode("utf-8")
			zout.writestr(item, data)
	os.replace(tmp, path)


# ------------------------------------------------------------------ the options

def choose_options(f, fmt_key, writer, cfg, ver, has_bib, cite_keys, csl, root):
	"""(arguments, metadata, report lines) for Pandoc."""
	args, report = [], []
	meta = {}
	w = writer
	args += ["-t", w]
	if f.tables or f.figures:
		report.append("Figure and table captions numbered, and references to them filled in")
	if f.toc:
		args.append("--toc")
		if f.tocdepth is not None:
			depth = max(1, min(6, f.tocdepth + (1 if f.chapters else 0)))
			args.append("--toc-depth=%d" % depth)
		report.append("Table of contents (--toc)")
	if f.numbered and cfg.get("word_numbering", True) and fmt_key in ("docx", "odt", "html", "epub", "rtf"):
		args.append("--number-sections")
		report.append("Numbered headings (--number-sections)")
	if f.chapters:
		meta["lb-chapters"] = "true"
		if fmt_key == "epub":
			args.append("--split-level=1" if ver >= (3, 0) else "--epub-chapter-level=1")
	if has_bib and f.cites:
		args.append("--citeproc")
		for b in f.bib_files:
			args.append("--bibliography=" + b)
		if csl:
			args.append("--csl=" + csl)
		args += ["-M", "link-citations=true"]
		title = f.refname or (cfg.get("references_title") or "").strip() or ("Bibliography" if f.chapters else "References")
		if f.refs_place:
			meta["lb-refs-title"] = title
		else:
			args += ["-M", "reference-section-title=" + title]
		report.append("Citations formatted from %s%s (--citeproc)" % (", ".join(os.path.basename(b) for b in f.bib_files), (" with the style " + os.path.basename(csl)) if csl else ""))
	if cite_keys:
		meta["lb-cite-keys"] = "true"
	if f.figure_name:
		meta["lb-figure-name"] = f.figure_name
	if f.table_name:
		meta["lb-table-name"] = f.table_name
	if f.lang and fmt_key in ("html", "epub", "odt"):
		args += ["-M", "lang=" + f.lang]
		report.append("Language %s" % f.lang)
	elif fmt_key == "docx" and f.lang and not f.scripts:
		args += ["-M", "lang=" + f.lang]
	dirs = [root] + [os.path.normpath(os.path.join(root, g)) for g in f.gpaths]
	args.append("--resource-path=" + os.pathsep.join(dirs))
	ref = cfg.get("reference_docx", "")
	if fmt_key == "docx" and ref and os.path.isfile(ref):
		args.append("--reference-doc=" + ref)
		report.append("Word template %s" % os.path.basename(ref))
	if fmt_key == "html":
		args.append("--embed-resources" if ver >= (2, 19) else "--self-contained")
		args.append("--mathml")
	if fmt_key == "epub":
		args.append("--mathml")
		if not f.title:
			args += ["-M", "title=" + os.path.basename(root)]
	for k, v in meta.items():
		args += ["-M", "%s=%s" % (k, v)]
	return args, report
