# -*- coding: utf-8 -*-
"""Find, add, change and remove \\usepackage lines in a preamble. No wx imports.

Lines typed by hand are understood as well as the ones LaTeX Builder writes: spaces anywhere,
options spread over several lines, several packages in one command, \\RequirePackage, comments
and a date after the name. When a package is already loaded, its options are changed in the
line that loads it instead of adding a second line.
"""

import re

CMD_RE = re.compile(
	r"\\(?P<cmd>usepackage|RequirePackage)\s*(?:\[(?P<opt>[^\]]*)\])?\s*\{(?P<names>[^{}]*)\}(?P<date>[ \t]*\[[^\]\n]*\])?")
BEGIN_RE = re.compile(r"^[ \t]*\\begin\s*\{document\}", re.M)

# packages that must be loaded after hyperref, and the ones that hyperref itself must follow
AFTER_HYPERREF = ("cleveref", "hypcap", "bookmark", "autonum", "glossaries", "glossaries-extra", "hyperxmp", "doi")
LAST_GROUP = ("hyperref",) + AFTER_HYPERREF


def mask_comments(text):
	"""``text`` with every comment replaced by spaces (same length and line breaks), so positions stay valid."""
	out = []
	for ln in text.split("\n"):
		i, cut = 0, -1
		while i < len(ln):
			c = ln[i]
			if c == "\\":
				i += 2
				continue
			if c == "%":
				cut = i
				break
			i += 1
		out.append(ln if cut < 0 else ln[:cut] + " " * (len(ln) - cut))
	return "\n".join(out)


# first line of the settings file that a new project brings in with \input{Macros/Macros}: the whole file is preamble
SETTINGS_MARK = "% LaTeX Builder settings file"


def is_settings_file(text):
	return (text or "").lstrip("﻿").startswith(SETTINGS_MARK)


def preamble_end(text):
	"""Index where \\begin{document} starts (the end of a settings file), or None."""
	m = BEGIN_RE.search(mask_comments(text))
	if m:
		return m.start()
	return len(text) if is_settings_file(text) else None


def split_options(opt):
	"""'a, b={x,y} ,c' -> ['a', 'b={x,y}', 'c'] (empty parts dropped)."""
	parts, depth, cur = [], 0, []
	for ch in opt or "":
		if ch == "{":
			depth += 1
		elif ch == "}":
			depth -= 1
		if ch == "," and depth <= 0:
			parts.append("".join(cur))
			cur = []
		else:
			cur.append(ch)
	parts.append("".join(cur))
	return [re.sub(r"\s+", " ", p).strip() for p in parts if p.strip()]


def join_options(opts):
	return ",".join(o.strip() for o in opts if o and o.strip())


def option_key(opt):
	"""'margin=2cm' -> 'margin'; 'draft' -> 'draft'."""
	return opt.split("=", 1)[0].strip()


class PackageUse(object):
	"""One package loaded in the preamble."""

	__slots__ = ("name", "options", "cmd", "start", "end", "names", "line", "date")

	def __init__(self, name, options, cmd, start, end, names, line, date):
		self.name = name
		self.options = options  # list of strings
		self.cmd = cmd  # usepackage or RequirePackage
		self.start = start  # index of the backslash of the command
		self.end = end  # index after the command (and its date, if any)
		self.names = names  # every package name of the command
		self.line = line  # 0-based line of the command
		self.date = date

	def describe(self):
		return "%s%s, line %d" % (self.name, (" with options " + join_options(self.options)) if self.options else "", self.line + 1)


def find_packages(text, whole=False):
	"""Every package loaded in the preamble of ``text`` (the whole text when there is no \\begin{document}
	or ``whole`` is True), in order: list of PackageUse."""
	masked = mask_comments(text)
	stop = len(text)
	if not whole:
		m = BEGIN_RE.search(masked)
		if m:
			stop = m.start()
	out = []
	for m in CMD_RE.finditer(masked, 0, stop):
		names = [n.strip() for n in m.group("names").split(",") if n.strip()]
		opts = split_options(m.group("opt") or "")
		line = masked.count("\n", 0, m.start())
		for n in names:
			out.append(PackageUse(n, list(opts), m.group("cmd"), m.start(), m.end(), names, line, (m.group("date") or "").strip()))
	return out


def used_names(text, whole=False):
	seen = []
	for p in find_packages(text, whole):
		if p.name not in seen:
			seen.append(p.name)
	return seen


def find(text, name):
	"""The first PackageUse of ``name``, or None."""
	for p in find_packages(text):
		if p.name == name:
			return p
	return None


def _line_bounds(text, start, end):
	ls = text.rfind("\n", 0, start) + 1
	le = text.find("\n", end)
	le = len(text) if le < 0 else le
	return ls, le


def insertion_point(text, name):
	"""Index (at the start of a line) where a new \\usepackage{name} line belongs, or None without \\begin{document}."""
	stop = preamble_end(text)
	if stop is None:
		return None
	pk = find_packages(text)
	if name in AFTER_HYPERREF:
		hy = [p for p in pk if p.name == "hyperref"]
		if hy:
			after = [p for p in pk if p.name in AFTER_HYPERREF and p.start > hy[-1].start]
			last = after[-1] if after else hy[-1]
			le = _line_bounds(text, last.start, last.end)[1]
			return min(le + 1, stop)
		return stop
	if name != "hyperref":
		late = [p for p in pk if p.name in LAST_GROUP]
		if late:
			return _line_bounds(text, late[0].start, late[0].end)[0]
	others = [p for p in pk if p.name not in LAST_GROUP]
	if others:
		le = _line_bounds(text, others[-1].start, others[-1].end)[1]
		return min(le + 1, stop)
	m = re.search(r"\\documentclass\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}[^\n]*\n", mask_comments(text)[:stop])
	if m:
		return m.end()
	return stop


def command(name, options, cmd="usepackage", date=""):
	opt = join_options(options) if isinstance(options, (list, tuple)) else (options or "").strip()
	return "\\%s%s{%s}%s" % (cmd, "[%s]" % opt if opt else "", name, date)


def set_package(text, name, options=None, merge=False):
	"""Load package ``name`` with ``options`` (a list or a string).

	If it is loaded already, its options are replaced (or, with ``merge``, the new ones are added and
	options with the same key are changed). Returns (new text, what) where what is 'added',
	'changed', 'same', or None when the text has no \\begin{document}.
	"""
	if isinstance(options, str):
		options = split_options(options)
	options = [o for o in (options or []) if o.strip()]
	cur = find(text, name)
	if cur is None:
		at = insertion_point(text, name)
		if at is None:
			return text, None
		line = command(name, options) + "\n"
		if at > 0 and text[at - 1] != "\n":
			line = "\n" + line
		return text[:at] + line + text[at:], "added"
	if merge:
		new = list(cur.options)
		for o in options:
			k = option_key(o)
			for i, old in enumerate(new):
				if option_key(old) == k:
					new[i] = o
					break
			else:
				new.append(o)
		options = new
	if [option_key(o) + "=" + o for o in options] == [option_key(o) + "=" + o for o in cur.options]:
		return text, "same"
	if len(cur.names) == 1:
		return text[:cur.start] + command(name, options, cur.cmd, cur.date) + text[cur.end:], "changed"
	# several packages in one command: take this one out and give it its own line below
	rest = [n for n in cur.names if n != name]
	old_opts = join_options(cur.options)
	first = "\\%s%s{%s}%s" % (cur.cmd, "[%s]" % old_opts if old_opts else "", ",".join(rest), cur.date)
	_ls, le = _line_bounds(text, cur.start, cur.end)
	new_text = text[:cur.start] + first + text[cur.end:le] + "\n" + command(name, options, cur.cmd) + text[le:]
	return new_text, "changed"


def remove_package(text, name):
	"""Text without the loading of ``name`` (other packages of the same command are kept), or None if it is not loaded."""
	cur = find(text, name)
	if cur is None:
		return None
	if len(cur.names) > 1:
		rest = [n for n in cur.names if n != name]
		opts = join_options(cur.options)
		return text[:cur.start] + "\\%s%s{%s}%s" % (cur.cmd, "[%s]" % opts if opts else "", ",".join(rest), cur.date) + text[cur.end:]
	ls, le = _line_bounds(text, cur.start, cur.end)
	before, after = text[ls:cur.start], text[cur.end:le]
	if not before.strip() and not mask_comments(after).strip():
		return text[:ls] + text[min(le + 1, len(text)):]
	return text[:cur.start] + text[cur.end:]


def insert_preamble_code(text, code, before=None):
	"""Insert ``code`` (lines) into the preamble: before the first of ``before`` package names that is
	loaded, else before \\begin{document}. Returns the new text or None."""
	stop = preamble_end(text)
	if stop is None:
		return None
	at = stop
	if before:
		pk = [p for p in find_packages(text) if p.name in before]
		if pk:
			at = _line_bounds(text, pk[0].start, pk[0].end)[0]
	if not code.endswith("\n"):
		code += "\n"
	return text[:at] + code + text[at:]
