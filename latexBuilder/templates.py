# -*- coding: utf-8 -*-
"""Ready templates for new documents and projects: books and articles in Indian languages (XeLaTeX) and
in English. A template is a set of Document Settings plus a short start of the body. No wx imports."""

from . import envdef

# the word "Introduction" in each language, used as the first heading
INTRO = {
	"English": "Introduction", "Kannada": "ಪೀಠಿಕೆ", "Sanskrit": "प्रस्तावना", "Hindi": "भूमिका", "Marathi": "प्रस्तावना",
	"Nepali": "भूमिका", "Konkani (Devanagari script)": "प्रस्तावना", "Tamil": "முன்னுரை", "Telugu": "పరిచయం",
	"Malayalam": "ആമുഖം", "Bengali": "ভূমিকা", "Assamese": "ভূমিকা", "Gujarati": "પ્રસ્તાવના",
	"Punjabi (Gurmukhi)": "ਭੂਮਿਕਾ", "Odia": "ଭୂମିକା",
}
# languages whose books usually print their own digits
NATIVE_DIGITS = ("Kannada", "Sanskrit", "Marathi")

BOOK = {"documentclass": "book", "fontsize": "12", "twoside": True, "toc": True, "maketitle": True,
	"paper": "a4paper", "margin_all": "", "margin_top": "2.5cm", "margin_bottom": "2.5cm", "margin_left": "3cm", "margin_right": "2cm",
	"spacing": "1.15", "amsmath": False, "graphicx": True, "hyperref": True, "pdf_lang": True}
ARTICLE = {"documentclass": "article", "fontsize": "12", "twoside": False, "toc": False, "maketitle": True,
	"paper": "a4paper", "margin_all": "2.5cm", "spacing": "1.15", "amsmath": True, "graphicx": True, "hyperref": True, "pdf_lang": True}

# a centred verse block for Sanskrit verses (shloka) in any book
SHLOKA = {"name": "shloka", "kind": "block", "align": "\\centering", "space": "\\medskip"}


def _indian(lang, base, others=(), verses=False):
	o = dict(base, language=lang, use_polyglossia=True, other_languages=list(others),
		native_digits=lang in NATIVE_DIGITS, digit_places=None)
	if verses:
		o["extra_preamble"] = envdef.build(SHLOKA)[0].strip()
	return o


TEMPLATES = []


def _add(key, name, opts, verses=False):
	TEMPLATES.append({"key": key, "name": name, "options": opts, "verses": verses})


_add("kn_book", "Kannada book", _indian("Kannada", BOOK))
_add("kn_sa_book", "Kannada book with Sanskrit verses", _indian("Kannada", BOOK, ["Sanskrit", "English"], verses=True), verses=True)
_add("sa_book", "Sanskrit book", _indian("Sanskrit", BOOK, [], verses=True), verses=True)
_add("sa_kn_book", "Sanskrit text with Kannada commentary", _indian("Sanskrit", BOOK, ["Kannada"], verses=True), verses=True)
_add("hi_book", "Hindi book", _indian("Hindi", BOOK, ["English"]))
_add("mr_book", "Marathi book", _indian("Marathi", BOOK))
for _l in ("Tamil", "Telugu", "Malayalam", "Bengali", "Gujarati", "Punjabi (Gurmukhi)", "Odia", "Nepali", "Konkani (Devanagari script)", "Assamese"):
	_add(_l.split(" ")[0].lower() + "_book", "%s book" % _l, _indian(_l, BOOK))
_add("kn_article", "Kannada article", _indian("Kannada", ARTICLE, ["English"]))
_add("sa_article", "Sanskrit article", _indian("Sanskrit", ARTICLE, [], verses=True), verses=True)
_add("hi_article", "Hindi article", _indian("Hindi", ARTICLE, ["English"]))
_add("en_book", "English book", dict(BOOK, language="English"))
_add("en_report", "English report or thesis", dict(BOOK, language="English", documentclass="report", twoside=False))
_add("en_article", "English article", dict(ARTICLE, language="English"))
_add("blank", "Blank: choose every setting yourself", {})

BY_KEY = dict((t["key"], t) for t in TEMPLATES)


def options(key):
	return dict(BY_KEY[key]["options"]) if key in BY_KEY else {}


def first_part(key, kind):
	"""Text of the first chapter or section file of a new project made from template ``key``."""
	t = BY_KEY.get(key) or {}
	lang = (t.get("options") or {}).get("language", "English")
	text = "\\%s{%s}\n\n" % (kind, INTRO.get(lang, "") if t.get("options") else "")
	if t.get("verses"):
		text += "\\begin{shloka}\n॥ श्रीः ॥\n\\end{shloka}\n\n"
	return text
