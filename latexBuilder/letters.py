# -*- coding: utf-8 -*-
"""Whole letters of Indian scripts. No wx imports.

In Indian scripts one letter as read is often several code points: a consonant with its vowel sign (ಕಾ),
a conjunct (ಕ್ಷ, ನ್ನ, ष्टा). The screen reader reads only the first code point of such a letter (ಕ for ಕಾ),
so the editor moves over whole letters and speaks them whole, as AccessWord does.
"""

import unicodedata

ZWJ, ZWNJ = "‍", "‌"


def _virama(c):
	return unicodedata.combining(c) == 9


def _indic(c):
	return "ऀ" <= c <= "෿" or "꣠" <= c <= "ꣿ" or "᳐" <= c <= "᳿"


def joins(prev, c):
	"""True when ``c`` belongs to the same letter as the character before it, ``prev``."""
	if not prev or not c or c in "\n\r\t" or prev in "\n\r\t":
		return False
	if c in (ZWJ, ZWNJ):
		return True
	if unicodedata.category(c) in ("Mn", "Mc", "Me"):
		return True
	if prev in (ZWJ, ZWNJ):
		return _indic(c)
	# a consonant after a virama makes a conjunct (ಕ್ + ಷ = ಕ್ಷ)
	return _virama(prev) and _indic(c) and unicodedata.category(c) == "Lo"


def letter_start(t, i):
	"""Start of the letter that has the character t[i]."""
	while 0 < i < len(t) and joins(t[i - 1], t[i]):
		i -= 1
	return i


def letter_end(t, i):
	"""End (exclusive) of the letter that starts at or has t[i]."""
	n = len(t)
	if i >= n:
		return n
	i += 1
	while i < n and joins(t[i - 1], t[i]):
		i += 1
	return i


def sign_word(c):
	"""A sign said so that it can be heard alone: a vowel sign as its vowel (ಾ as ಆ, ि as इ), anusvara and
	visarga after ಅ (ಅಂ, ಅಃ), the virama as "halant". The Indian script blocks (U+0900 to U+0DFF) share one
	layout, 0x80 each."""
	o = ord(c)
	if o < 0x0900 or o > 0x0DFF:
		return c
	off = o & 0x7F
	base = o - off
	if 0x3E <= off <= 0x4C and off != 0x44:
		return chr(base + off - 0x38)
	if off == 0x44:
		return chr(base + 0x60)
	if off == 0x62:
		return chr(base + 0x0C)
	if off == 0x63:
		return chr(base + 0x61)
	if 0x01 <= off <= 0x03:
		return chr(base + 0x05) + c
	if off == 0x4D:
		return "halant"
	if off == 0x3C:
		return "nukta"
	return c


def arrow(t, c, right):
	"""Left or Right at the caret ``c`` of the text ``t``. Returns (new caret, letter to speak) or None when the
	key is best left to the editor and the screen reader (letters of one code point, line ends, the text ends)."""
	n = len(t)
	if right:
		if c >= n:
			return None
		nc = letter_end(t, c)
	else:
		if c <= 0:
			return None
		nc = letter_start(t, c - 1)
	end = letter_end(t, nc) if nc < n else nc
	if any(ch in "\n\r" for ch in t[min(c, nc):max(c, end)]):
		return None
	whole = end - nc > 1
	if not whole and abs(nc - c) == 1:
		return None
	return nc, (t[nc:end] if whole else "")


def backspace(t, c):
	"""Backspace at the caret ``c`` inside a letter of several code points removes only the last code point,
	as Word does, so a vowel sign can be corrected without typing the consonant again. Returns what to say
	("ಆ removed, ಕ") or None when the letter has only one code point."""
	if c < 2 or c > len(t):
		return None
	s = letter_start(t, c - 1)
	if c - s < 2:
		return None
	if any(ch in "\n\r" for ch in t[s:c]):
		return None
	return "%s removed, %s" % (sign_word(t[c - 1]), t[s:c - 1])
