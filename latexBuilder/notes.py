# -*- coding: utf-8 -*-
"""Footnotes and endnotes of a document as a list: find them, read their text, change or delete them.

A note is \\footnote{...} or \\endnote{...} (with an optional [number]); its text may run over several lines
and hold tables, lists and other notes' commands. Braces are matched the way TeX does: \\{ and \\} are
text, and a % starts a comment to the end of the line. No wx imports.
"""

import re

NOTE_RE = re.compile(r"\\(footnote|endnote)(?![A-Za-z])\s*(\[[^\]\n]*\])?\s*\{")
KIND_NAMES = {"footnote": "Footnote", "endnote": "Endnote"}


class Note(object):
	def __init__(self, kind, start, open_brace, close_brace, line, number):
		self.kind = kind  # "footnote" or "endnote"
		self.start = start  # index of the backslash
		self.open = open_brace  # index of the {
		self.close = close_brace  # index of the matching }
		self.line = line  # 0-based line of the backslash
		self.number = number  # 1, 2, 3 ... counted separately for footnotes and endnotes

	@property
	def end(self):
		return self.close + 1

	def body(self, text):
		return text[self.open + 1:self.close]

	def name(self):
		return "%s %d" % (KIND_NAMES[self.kind], self.number)


def _comment_spans(text):
	"""(start, end) of the comments of ``text``: from an unescaped % to the end of its line."""
	out = []
	for m in re.finditer(r"(?<!\\)(?:\\\\)*%[^\n]*", text):
		i = m.group(0).index("%")
		out.append((m.start() + i, m.end()))
	return out


def match_brace(text, open_idx, comments=None):
	"""Index of the } that closes the { at ``open_idx``, or -1."""
	depth = 0
	i = open_idx
	n = len(text)
	spans = comments if comments is not None else _comment_spans(text)
	ci = 0
	while i < n:
		while ci < len(spans) and spans[ci][1] <= i:
			ci += 1
		if ci < len(spans) and spans[ci][0] <= i < spans[ci][1]:
			i = spans[ci][1]
			continue
		c = text[i]
		if c == "\\":
			i += 2
			continue
		if c == "{":
			depth += 1
		elif c == "}":
			depth -= 1
			if depth == 0:
				return i
		i += 1
	return -1


def find_notes(text):
	"""All footnotes and endnotes of ``text`` in the order they appear. A note whose braces are not closed is left out."""
	comments = _comment_spans(text)

	def in_comment(i):
		return any(a <= i < b for a, b in comments)

	notes, counts = [], {"footnote": 0, "endnote": 0}
	for m in NOTE_RE.finditer(text):
		if in_comment(m.start()):
			continue
		# \\footnote written as \\\\footnote is a line break followed by text, not a note
		k = m.start()
		slashes = 0
		while k > 0 and text[k - 1] == "\\":
			slashes += 1
			k -= 1
		if slashes % 2:
			continue
		open_idx = m.end() - 1
		close = match_brace(text, open_idx, comments)
		if close < 0:
			continue
		kind = m.group(1)
		counts[kind] += 1
		notes.append(Note(kind, m.start(), open_idx, close, text.count("\n", 0, m.start()), counts[kind]))
	# notes inside notes are found too; they keep their own numbers
	return notes


def note_at(notes, idx):
	"""The innermost note whose command or text holds the index ``idx`` (the caret may also be right after it), or None."""
	best = None
	for n in notes:
		if n.start <= idx <= n.end:
			if best is None or n.start >= best.start:
				best = n
	return best


def one_line(s, limit=0):
	s = re.sub(r"\s+", " ", s).strip()
	if limit and len(s) > limit:
		s = s[:limit - 3].rstrip() + "..."
	return s


def _strip_comments(s):
	return re.sub(r"(?<!\\)((?:\\\\)*)%[^\n]*", r"\1", s)


def context_before(text, note, words=6, notes=()):
	"""The last few words before the note, to say where it is (the text of an earlier note is left out)."""
	start = max(0, note.start - 300)
	for other in notes:
		if other is not note and other.end <= note.start:
			start = max(start, other.end)
	before = _strip_comments(text[start:note.start])
	# only the paragraph the note is in, and never the preamble
	cut = max(before.rfind("\\begin{document}"), -1)
	if cut >= 0:
		before = before[cut + len("\\begin{document}"):]
	para = list(re.finditer(r"\n[ \t]*\n", before))
	if para and before[para[-1].end():].strip():
		before = before[para[-1].end():]
	before = re.sub(r"\\(?:begin|end|label|ref|eqref|pageref|cite[a-z]*|usepackage|documentclass|input|include)\*?(?:\[[^\]]*\])?\{[^{}]*\}", " ", before)
	before = re.sub(r"\\[A-Za-z]+\*?|\\.", " ", before)
	before = re.sub(r"[{}\[\]]", " ", before)
	ws = before.split()
	return " ".join(ws[-words:])


def describe(text, note, limit=90, notes=()):
	"""'Footnote 3, line 41, after "the old manuscripts": text of the note'"""
	body = note.body(text)
	shown = one_line(_strip_comments(body), limit) or "(empty)"
	extra = []
	if re.search(r"\\begin\s*\{(?:tabular\*?|tabularx|longtable|tblr)\}", body):
		extra.append("has a table")
	ctx = context_before(text, note, notes=notes)
	where = "line %d" % (note.line + 1)
	if ctx:
		where += ", after \"%s\"" % ctx
	return "%s, %s%s: %s" % (note.name(), where, (" (" + ", ".join(extra) + ")") if extra else "", shown)


def replace_body(text, note, new_body):
	"""``text`` with the text of ``note`` replaced by ``new_body``."""
	return text[:note.open + 1] + new_body + text[note.close:]


def remove(text, note):
	"""``text`` without the note (command and text)."""
	return text[:note.start] + text[note.end:]


def note_code(kind, body):
	return "\\%s{%s}" % (kind, body)


def check_body(body):
	"""A sentence about the braces of a note's text when they do not pair up, else None."""
	probe = "{" + body + "}"
	close = match_brace(probe, 0)
	if close == len(probe) - 1:
		return None
	if close < 0:
		return "A { in the note text has no closing }. Add the } or remove the {."
	return "The note text has a } too many. Remove it, or add the { that belongs to it."
