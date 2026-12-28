# -*- coding: utf-8 -*-
"""wx dialogs. Labels always come directly before their control so screen readers announce them."""

import copy
import os
import re
import threading

import ui
import wx

from . import builder
from . import ctxmenu
from . import logger
from . import package_options
from . import packages_catalog
from . import pagesetup
from . import pkgedit
from . import project as projmod
from . import scripts
from . import structure


def focus_dialog(dlg, widget=None, speak=None):
	"""Make sure a dialog opened from a callback really gets keyboard focus and is announced."""
	def go():
		try:
			if not dlg or not dlg.IsShown():
				return  # closed before the delay ran out
			dlg.Raise()
			try:
				import winUser
				winUser.setForegroundWindow(dlg.GetHandle())
			except Exception:
				pass
			if widget is not None:
				widget.SetFocus()
			if speak:
				ui.message(speak)
		except Exception:
			logger.exc("focus_dialog failed")
	wx.CallLater(250, go)


def unique_mnemonic(label, used):
	"""``label`` with an Alt+letter that is not in ``used`` (a set of lower-case letters, updated).

	When its own letter is taken, another letter of the label is used, the first letter of a word first;
	when every letter is taken, the label gets none."""
	m = re.search(r"&(\w)", label)
	if not m:
		return label
	ch = m.group(1).lower()
	if ch not in used:
		used.add(ch)
		return label
	plain = label.replace("&" + m.group(1), m.group(1), 1)
	cands = [x.start() for x in re.finditer(r"\b[A-Za-z]", plain)] + [i for i, c in enumerate(plain) if c.isascii() and c.isalpha()]
	pick = next((i for i in cands if plain[i].lower() not in used), None)
	if pick is None:
		return plain
	used.add(plain[pick].lower())
	return plain[:pick] + "&" + plain[pick:]


class FormDialog(wx.Dialog):
	"""Generic label + control form.

	fields: dicts with key, type (text|multiline|choice|combo|check), label, default, choices and an optional button (label, callback) placed right after the control.
	"""

	def __init__(self, parent, title, fields, intro=None, validator=None, extra_buttons=()):
		super().__init__(parent, title=title)
		used = set()

		def uniq(label):
			"""Keep each Alt+letter mnemonic only once in a dialog."""
			return unique_mnemonic(label, used)

		fields = [dict(f, label=uniq(f["label"]), **({"button": (uniq(f["button"][0]), f["button"][1])} if f.get("button") else {})) for f in fields]
		self.fields = fields
		self.ctrls = {}
		self.validator = validator
		main = wx.BoxSizer(wx.VERTICAL)
		if intro:
			main.Add(wx.StaticText(self, label=intro), 0, wx.ALL, 8)
		first = None
		for f in fields:
			typ = f.get("type", "text")
			if typ == "check":
				c = wx.CheckBox(self, label=f["label"])
				c.SetValue(bool(f.get("default")))
				main.Add(c, 0, wx.ALL, 6)
			else:
				main.Add(wx.StaticText(self, label=f["label"]), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
				if typ == "choice":
					c = wx.Choice(self, choices=list(f["choices"]))
					c.SetSelection(int(f.get("default", 0)))
				elif typ == "combo":
					c = wx.ComboBox(self, value=str(f.get("default", "")), choices=list(f["choices"]), style=wx.CB_DROPDOWN, size=(480, -1))
				elif typ == "multiline":
					c = wx.TextCtrl(self, value=f.get("default", ""), style=wx.TE_MULTILINE, size=(480, 130))
				else:
					c = wx.TextCtrl(self, value=str(f.get("default", "")), size=(480, -1))
				main.Add(c, 0, wx.EXPAND | wx.ALL, 6)
				if f.get("button"):
					label, cb = f["button"]
					b = wx.Button(self, label=label)
					b.Bind(wx.EVT_BUTTON, lambda evt, cb=cb: cb(self))
					main.Add(b, 0, wx.LEFT | wx.BOTTOM, 6)
			self.ctrls[f["key"]] = c
			if first is None:
				first = c
		if extra_buttons:
			row = wx.BoxSizer(wx.HORIZONTAL)
			for label, cb in extra_buttons:
				b = wx.Button(self, label=label)
				b.Bind(wx.EVT_BUTTON, lambda evt, cb=cb: cb(self))
				row.Add(b, 0, wx.ALL, 4)
			main.Add(row, 0, wx.ALL, 4)
		btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
		main.Add(btns, 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(main)
		self.FindWindowById(wx.ID_OK).SetDefault()
		self.Bind(wx.EVT_BUTTON, self._on_ok, id=wx.ID_OK)
		self.CentreOnScreen()
		if first is not None:
			first.SetFocus()

	def _on_ok(self, evt):
		if self.validator:
			err = self.validator(self.values())
			if err:
				wx.MessageBox(err, "Please check", wx.OK | wx.ICON_WARNING, self)
				return
		evt.Skip()

	def values(self):
		out = {}
		for f in self.fields:
			c = self.ctrls[f["key"]]
			typ = f.get("type", "text")
			if typ == "check":
				out[f["key"]] = c.GetValue()
			elif typ == "choice":
				out[f["key"]] = c.GetSelection()
			else:
				out[f["key"]] = c.GetValue()
		return out


def ask(parent, title, fields, intro=None, validator=None, extra_buttons=()):
	logger.log("dialog: %s" % title)
	dlg = FormDialog(parent, title, fields, intro, validator, extra_buttons)
	try:
		if dlg.ShowModal() == wx.ID_OK:
			return dlg.values()
		return None
	finally:
		dlg.Destroy()


class FilterListDialog(wx.Dialog):
	"""Type to filter, arrow down to move into the list, Enter to choose."""

	def __init__(self, parent, title, items, prompt="&Filter (type to narrow the list):", initial=0, extra_buttons=(), show_filter=True, ok_label=None):
		super().__init__(parent, title=title)
		self.all_items = items  # list of (text, data)
		self.shown = list(items)
		self.result = None
		main = wx.BoxSizer(wx.VERTICAL)
		self.filter = None
		if show_filter:
			main.Add(wx.StaticText(self, label=prompt), 0, wx.ALL, 6)
			self.filter = wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER)
			main.Add(self.filter, 0, wx.EXPAND | wx.ALL, 6)
			self.filter.Bind(wx.EVT_TEXT, self._on_filter)
			self.filter.Bind(wx.EVT_KEY_DOWN, self._on_filter_key)
			self.filter.Bind(wx.EVT_TEXT_ENTER, self._on_filter_enter)
		main.Add(wx.StaticText(self, label="&Items:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
		self.list = wx.ListBox(self, choices=[it[0] for it in self.shown], size=(560, 320))
		main.Add(self.list, 1, wx.EXPAND | wx.ALL, 6)
		row = None
		if extra_buttons:
			row = wx.BoxSizer(wx.HORIZONTAL)
			for label, cb in extra_buttons:
				b = wx.Button(self, label=label)
				b.Bind(wx.EVT_BUTTON, lambda evt, cb=cb: cb(self))
				row.Add(b, 0, wx.ALL, 4)
			main.Add(row, 0, wx.ALL, 4)
		main.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(main)
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self._accept())
		ctxmenu.for_list(self.list, lambda: [(self.FindWindowById(wx.ID_OK).GetLabel() + "\tEnter", self._accept, bool(self.shown))]
			+ (ctxmenu.buttons(row) if row else []))
		self.Bind(wx.EVT_BUTTON, self._on_ok, id=wx.ID_OK)
		if self.shown:
			self.list.SetSelection(min(max(initial, 0), len(self.shown) - 1))
		self.FindWindowById(wx.ID_OK).SetDefault()
		if ok_label:
			self.FindWindowById(wx.ID_OK).SetLabel(ok_label)
		self.CentreOnScreen()
		if self.filter is not None:
			self.filter.SetFocus()
		else:
			self.list.SetFocus()

	def _on_filter(self, evt):
		words = self.filter.GetValue().lower().split()
		self.shown = [it for it in self.all_items if all(w in (it[0] + " " + (it[2] if len(it) > 2 else "")).lower() for w in words)]
		self.list.Set([it[0] for it in self.shown])
		if self.shown:
			self.list.SetSelection(0)
		evt.Skip()

	def _on_filter_key(self, evt):
		if evt.GetKeyCode() == wx.WXK_DOWN and self.shown:
			self.list.SetFocus()
			if self.list.GetSelection() == wx.NOT_FOUND:
				self.list.SetSelection(0)
			return
		evt.Skip()

	def _on_filter_enter(self, evt):
		self._accept()

	def _accept(self):
		self._on_ok(None)

	def _on_ok(self, evt):
		sel = self.list.GetSelection()
		if sel == wx.NOT_FOUND and self.shown:
			sel = 0
		if sel == wx.NOT_FOUND:
			wx.Bell()
			return
		self.result = self.shown[sel][1]
		self.EndModal(wx.ID_OK)

	def selected_data(self):
		sel = self.list.GetSelection()
		if sel == wx.NOT_FOUND:
			return None
		return self.shown[sel][1]


def choose(parent, title, items, **kw):
	"""Show FilterListDialog and return chosen data or None."""
	logger.log("dialog: %s" % title)
	dlg = FilterListDialog(parent, title, items, **kw)
	try:
		if dlg.ShowModal() == wx.ID_OK:
			return dlg.result
		return None
	finally:
		dlg.Destroy()


def show_text(parent, title, text, caret_end=False):
	logger.log("dialog: %s" % title)
	dlg = wx.Dialog(parent, title=title)
	main = wx.BoxSizer(wx.VERTICAL)
	main.Add(wx.StaticText(dlg, label="&Text (read-only):"), 0, wx.ALL, 6)
	tc = wx.TextCtrl(dlg, value=text, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(720, 420))
	main.Add(tc, 1, wx.EXPAND | wx.ALL, 6)
	main.Add(dlg.CreateStdDialogButtonSizer(wx.CLOSE), 0, wx.EXPAND | wx.ALL, 8)
	dlg.SetEscapeId(wx.ID_CLOSE)
	dlg.Bind(wx.EVT_BUTTON, lambda e: dlg.EndModal(wx.ID_CLOSE), id=wx.ID_CLOSE)
	ctxmenu.for_text(tc, lambda: [("C&lose\tEsc", lambda: dlg.EndModal(wx.ID_CLOSE))])
	dlg.SetSizerAndFit(main)
	dlg.CentreOnScreen()
	tc.SetFocus()
	tc.SetInsertionPoint(tc.GetLastPosition() if caret_end else 0)
	try:
		dlg.ShowModal()
	finally:
		dlg.Destroy()


# ------------------------------------------------------------------ ready-made lists for typed values

MARGIN_CHOICES = ["", "1.5cm", "2cm", "2.5cm", "3cm", "1in", "1.25in", "1.5in"]
SMALL_DIM_CHOICES = ["", "0pt", "0.5cm", "1cm", "1.5cm", "2cm"]
PARINDENT_CHOICES = ["", "0pt", "1em", "1.5em", "2em"]
PARSKIP_CHOICES = ["", "0pt", "0.5ex", "1ex", "1em"]
SCALE_CHOICES = ["1", "0.9", "1.1", "1.2", "1.3"]
FAKEBOLD_CHOICES = ["", "1", "2", "3"]
FAKEITALIC_CHOICES = ["auto", "", "0.1", "0.2", "0.3"]
LETTERSPACE_CHOICES = ["", "1", "2", "5"]
FIRSTPAGE_CHOICES = ["", "1", "2", "3", "5", "10"]
NOTESEP_CHOICES = ["", "0.5ex", "1ex", "2ex"]
PAPERSIZE_CHOICES = ["", "15cm", "21cm", "29.7cm"]
SPACING_CHOICES = ["1", "1.15", "1.25", "1.5", "2"]
DATE_MODES = ["Today's date (changes every day)", "No date", "A date I type below"]
HF_CHOICES = ["(nothing)", "Page number", "Page x of y", "Chapter or section name", "Document title", "Author", "Date"]


def date_fields(current):
	if current == "\\today":
		mode, text = 0, ""
	elif not current:
		mode, text = 1, ""
	else:
		mode, text = 2, current
	return [
		{"key": "date_mode", "type": "choice", "label": "&Date:", "choices": DATE_MODES, "default": mode},
		{"key": "date_text", "label": "Typed date (for: A date I type below):", "default": text},
	]


def date_from_values(v):
	return ["\\today", "", v["date_text"].strip()][v["date_mode"]]


def browse_file(key, wildcard="All files (*.*)|*.*"):
	def run(dlg):
		d = wx.FileDialog(dlg, "Choose a file", wildcard=wildcard, style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
		try:
			if d.ShowModal() == wx.ID_OK:
				dlg.ctrls[key].SetValue(d.GetPath())
				ui.message(os.path.basename(d.GetPath()))
		finally:
			d.Destroy()
	return run


def browse_dir(key):
	def run(dlg):
		d = wx.DirDialog(dlg, "Choose a folder", defaultPath=dlg.ctrls[key].GetValue(), style=wx.DD_DEFAULT_STYLE)
		try:
			if d.ShowModal() == wx.ID_OK:
				dlg.ctrls[key].SetValue(d.GetPath())
				ui.message(d.GetPath())
		finally:
			d.Destroy()
	return run


# ------------------------------------------------------------------ MiKTeX and Pandoc not installed

TOOL_ACTIONS = ("install", "page", "folder", "later")


def missing_tool_text(key, has_winget, at_start=False):
	"""What the dialog says when MiKTeX (key "latex") or Pandoc (key "pandoc") was not found."""
	t = builder.TOOLS[key]
	lines = ["%s was not found on this computer. LaTeX Builder needs it for %s." % (t["name"], t["for"])]
	if at_start:
		lines.append("You can still write and edit documents without it.")
	if has_winget:
		how = "with the Windows Package Manager (winget); if that fails, LaTeX Builder downloads the official installer itself"
	else:
		how = "by downloading the official installer (%s) to your Downloads folder, checking it and running it" % (
			"about 150 MB" if key == "latex" else "about 40 MB")
	lines.append("Install now installs %s for you only, %s. It is free; installing it accepts its licence. "
		"Windows may ask for permission, and it can take several minutes. LaTeX Builder tells you when it is finished." % (t["name"], how))
	lines.append("Open the download page opens %s in your web browser, so you can download and install it yourself." % t["url"])
	lines.append("If %s is already installed in another folder, choose that %s." % (t["name"], "folder (the one with pdflatex.exe)" if key == "latex" else "program (pandoc.exe)"))
	return "\n".join(lines)


class MissingToolDialog(wx.Dialog):
	"""Offers to install MiKTeX or Pandoc, open its download page, or point to where it is."""

	def __init__(self, parent, key, has_winget, at_start=False):
		t = builder.TOOLS[key]
		super().__init__(parent, title="%s is not installed" % t["name"])
		self.action = "later"
		main = wx.BoxSizer(wx.VERTICAL)
		text = missing_tool_text(key, has_winget, at_start)
		# a read-only text box as well as the plain text: the screen reader reads the text when the dialog opens,
		# and the box lets the user read it again line by line
		main.Add(wx.StaticText(self, label=text.split("\n")[0]), 0, wx.ALL, 8)
		main.Add(wx.StaticText(self, label="&Details:"), 0, wx.LEFT | wx.RIGHT, 8)
		self.details = wx.TextCtrl(self, value=text, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(520, 150))
		main.Add(self.details, 0, wx.EXPAND | wx.ALL, 6)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.buttons = {}
		labels = [("install", "&Install now"), ("page", "&Open the download page"),
			("folder", "&Choose the folder..." if key == "latex" else "&Choose the program..."), ("later", "&Not now")]
		for action, label in labels:
			b = wx.Button(self, wx.ID_CANCEL if action == "later" else wx.ID_ANY, label=label)
			b.Bind(wx.EVT_BUTTON, lambda evt, a=action: self._pick(a))
			row.Add(b, 0, wx.ALL, 4)
			self.buttons[action] = b
		main.Add(row, 0, wx.ALL, 4)
		self.ask_again = wx.CheckBox(self, label="&Ask when LaTeX Builder starts")
		self.ask_again.SetValue(True)
		main.Add(self.ask_again, 0, wx.ALL, 8)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CANCEL)
		first = self.buttons.get("install") or self.buttons["page"]
		first.SetDefault()
		first.SetFocus()
		self.CentreOnScreen()

	def _pick(self, action):
		self.action = action
		self.EndModal(wx.ID_OK if action != "later" else wx.ID_CANCEL)


def missing_tool_dialog(parent, key, has_winget, at_start=False):
	"""Returns (action, ask_at_start): action is one of TOOL_ACTIONS."""
	logger.log("dialog: %s missing" % key)
	dlg = MissingToolDialog(parent, key, has_winget, at_start)
	try:
		dlg.ShowModal()
		return dlg.action, dlg.ask_again.GetValue()
	finally:
		dlg.Destroy()


# ------------------------------------------------------------------ fonts

RECOMMENDED_FONTS = {
	"Kannada": ["Nirmala UI", "Tunga", "Noto Serif Kannada", "Noto Sans Kannada", "Lohit Kannada", "Kedage", "Sampige", "Akshar Unicode", "Baloo Tamma 2"],
	"Devanagari": ["Nirmala UI", "Mangal", "Kokila", "Aparajita", "Utsaah", "Sanskrit Text", "Noto Serif Devanagari", "Noto Sans Devanagari",
		"Annapurna SIL", "Lohit Devanagari", "Tiro Devanagari Hindi", "Tiro Devanagari Sanskrit", "Tiro Devanagari Marathi",
		"Sahitya", "Siddhanta", "Chandas", "Shobhika", "Sarala", "Eczar", "Kalam"],
	"Tamil": ["Nirmala UI", "Latha", "Vijaya", "Noto Serif Tamil", "Noto Sans Tamil", "Lohit Tamil"],
	"Telugu": ["Nirmala UI", "Gautami", "Vani", "Noto Serif Telugu", "Noto Sans Telugu", "Lohit Telugu"],
	"Malayalam": ["Nirmala UI", "Kartika", "Noto Serif Malayalam", "Noto Sans Malayalam", "Lohit Malayalam", "Rachana", "Meera", "Manjari"],
	"Bengali": ["Nirmala UI", "Vrinda", "Shonar Bangla", "Noto Serif Bengali", "Noto Sans Bengali", "Lohit Bengali"],
	"Gujarati": ["Nirmala UI", "Shruti", "Noto Serif Gujarati", "Noto Sans Gujarati", "Lohit Gujarati"],
	"Gurmukhi": ["Nirmala UI", "Raavi", "Noto Serif Gurmukhi", "Noto Sans Gurmukhi", "Lohit Gurmukhi"],
	"Oriya": ["Nirmala UI", "Kalinga", "Noto Sans Oriya", "Lohit Odia"],
	"Arabic": ["Urdu Typesetting", "Noto Nastaliq Urdu", "Jameel Noori Nastaleeq", "Arial", "Times New Roman", "Segoe UI"],
}


def installed_fonts():
	try:
		names = wx.FontEnumerator().GetFacenames()
	except Exception:
		names = []
	found = {n for n in names if n and not n.startswith("@")}
	# fonts installed "for this user only" show in Windows' list only after the next sign-in: add them from the registry
	have = set(n.lower() for n in found)
	for n in scripts.registry_font_families(user_only=True):
		if n.lower() not in have:
			found.add(n)
			have.add(n.lower())
	return sorted(found, key=lambda x: x.lower())


def choose_font(parent, script, current=""):
	"""Let the user pick an installed font. Returns the name, "" for 'language default', or None if cancelled."""
	fonts = installed_fonts()
	lower = dict((f.lower(), f) for f in fonts)
	rec = []
	for name in RECOMMENDED_FONTS.get(script or "", []):
		if name.lower() in lower:
			rec.append(lower[name.lower()])
	items = [("Use the default font of the language (clear this box)", "")]
	def told(n):
		note = pagesetup.font_note(n)
		return ("; " + note) if note else ""
	for n in rec:
		items.append(("%s (suggested for %s%s)" % (n, script, told(n)), n))
	items += [((n + " (" + told(n)[2:] + ")") if told(n) else n, n) for n in fonts if n not in rec]
	initial = 0
	for i, (_t, d) in enumerate(items):
		if current and d.lower() == current.lower():
			initial = i
			break
	return choose(parent, "Choose a font (%d installed fonts found)" % len(fonts), items, prompt="&Type part of the font name:", initial=initial)


def _hf_latex(text, o):
	"""LaTeX for one header or footer position and the extra package it needs (or None)."""
	t = text.strip()
	if t in ("", "(nothing)"):
		return "", None
	if t == "Page number":
		return "\\thepage", None
	if t == "Page x of y":
		return "\\thepage\\ / \\pageref{LastPage}", "lastpage"
	if t == "Chapter or section name":
		return "\\nouppercase{\\leftmark}", None
	if t == "Document title":
		return o.get("title", ""), None
	if t == "Author":
		return o.get("author", ""), None
	if t == "Date":
		return (o.get("date") or "\\today"), None
	return t, None


def header_footer_code(parent, opts=None):
	"""Ask for header and footer contents (choose from a list or type) and return preamble code, or None."""
	o = projmod.normalize_options(opts or {})
	positions = (("hl", "Header, &left:", "(nothing)"), ("hc", "Header, &centre:", "(nothing)"), ("hr", "Header, &right:", "(nothing)"),
		("fl", "Footer, l&eft:", "(nothing)"), ("fc", "Footer, c&entre:", "Page number"), ("fr", "Footer, r&ight:", "(nothing)"))
	fields = [{"key": k, "type": "combo", "choices": HF_CHOICES, "label": lab, "default": d} for k, lab, d in positions]
	fields.append({"key": "rule", "type": "check", "label": "Draw a &line under the header", "default": True})
	v = ask(parent, "Header and footer", fields, intro="Choose from the list, or type your own text.")
	if v is None:
		return None
	lines = ["\\usepackage{fancyhdr}", "\\pagestyle{fancy}", "\\fancyhf{}"]
	needs = []
	for key, cmd in (("hl", "\\fancyhead[L]"), ("hc", "\\fancyhead[C]"), ("hr", "\\fancyhead[R]"),
					("fl", "\\fancyfoot[L]"), ("fc", "\\fancyfoot[C]"), ("fr", "\\fancyfoot[R]")):
		text, pkg = _hf_latex(v[key], o)
		if text:
			lines.append("%s{%s}" % (cmd, text))
		if pkg and pkg not in needs:
			needs.append(pkg)
	lines.append("\\renewcommand{\\headrulewidth}{%s}" % ("0.4pt" if v["rule"] else "0pt"))
	for pkg in needs:
		lines.insert(0, "\\usepackage{%s}" % pkg)
	return "\n".join(lines) + "\n"


THEMES = [
	("default", "System default colours", None, None),
	("white_on_black", "White text on black", (255, 255, 255), (0, 0, 0)),
	("yellow_on_black", "Yellow text on black", (255, 255, 0), (0, 0, 0)),
	("green_on_black", "Green text on black", (0, 255, 0), (0, 0, 0)),
	("black_on_yellow", "Black text on yellow", (0, 0, 0), (255, 255, 0)),
	("black_on_white", "Black text on white", (0, 0, 0), (255, 255, 255)),
]


# ------------------------------------------------------------------ tabbed forms

def _uniq_factory(reserved=()):
	"""Mnemonics for one tab; ``reserved`` labels (such as the OK button) keep theirs."""
	used = set()
	for r in reserved:
		m = re.search(r"&(\w)", r or "")
		if m:
			used.add(m.group(1).lower())

	def uniq(label):
		return unique_mnemonic(label, used)
	return uniq


class TabbedFormDialog(wx.Dialog):
	"""Settings on tabs. pages: list of (tab title, fields); fields as in FormDialog, plus type 'button'
	(label, callback(dialog)) and 'info' (a line of read-only text). Ctrl+Tab moves between the tabs."""

	def __init__(self, parent, title, pages, validator=None, ok_label=None):
		super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.ctrls = {}
		self.fields = []
		self.validator = validator
		main = wx.BoxSizer(wx.VERTICAL)
		self.book = wx.Notebook(self)
		self.first = []
		for ptitle, fields in pages:
			page = wx.ScrolledWindow(self.book, style=wx.TAB_TRAVERSAL | wx.VSCROLL)
			page.SetScrollRate(0, 20)
			ps = wx.BoxSizer(wx.VERTICAL)
			uniq = _uniq_factory([ok_label])
			first = None
			for f in fields:
				f = dict(f, label=uniq(f.get("label", "")))
				typ = f.get("type", "text")
				if typ == "info":
					ps.Add(wx.StaticText(page, label=f["label"]), 0, wx.ALL, 6)
					continue
				if typ == "button":
					b = wx.Button(page, label=f["label"])
					b.Bind(wx.EVT_BUTTON, lambda evt, cb=f["callback"]: cb(self))
					ps.Add(b, 0, wx.ALL, 6)
					first = first or b
					continue
				if typ == "check":
					c = wx.CheckBox(page, label=f["label"])
					c.SetValue(bool(f.get("default")))
					ps.Add(c, 0, wx.ALL, 6)
				else:
					ps.Add(wx.StaticText(page, label=f["label"]), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
					if typ == "choice":
						c = wx.Choice(page, choices=list(f["choices"]))
						c.SetSelection(max(0, min(int(f.get("default", 0)), len(f["choices"]) - 1)))
					elif typ == "combo":
						c = wx.ComboBox(page, value=str(f.get("default", "")), choices=list(f["choices"]), style=wx.CB_DROPDOWN, size=(460, -1))
					elif typ == "checklist":
						# one list: arrow keys move, Space ticks; a screen reader says checked or not checked
						# the state is also part of the item text, because not every screen reader reads the box
						names = list(f["choices"])
						chosen = set(f.get("default") or [])
						c = wx.CheckListBox(page, choices=[n + (", ticked" if n in chosen else "") for n in names], size=(460, 170))
						c.lb_names = names
						ctxmenu.for_ticks(c)
						for i, name in enumerate(names):
							if name in chosen:
								c.Check(i, True)
						if names:
							c.SetSelection(0)

						def toggled(e, c=c):
							i = e.GetInt()
							on = c.IsChecked(i)
							c.SetString(i, c.lb_names[i] + (", ticked" if on else ""))
							c.Check(i, on)
							c.SetSelection(i)
							ui.message("ticked" if on else "not ticked")

						c.Bind(wx.EVT_CHECKLISTBOX, toggled)
					elif typ == "multiline":
						c = wx.TextCtrl(page, value=f.get("default", ""), style=wx.TE_MULTILINE, size=(460, 120))
					else:
						c = wx.TextCtrl(page, value=str(f.get("default", "")), size=(460, -1))
					ps.Add(c, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
					if f.get("button"):
						blabel, cb = f["button"]
						b = wx.Button(page, label=uniq(blabel))
						b.Bind(wx.EVT_BUTTON, lambda evt, cb=cb: cb(self))
						ps.Add(b, 0, wx.LEFT | wx.BOTTOM, 6)
				self.ctrls[f["key"]] = c
				self.fields.append(f)
				first = first or c
				if f.get("on_change") and typ == "choice":
					c.Bind(wx.EVT_CHOICE, lambda evt, cb=f["on_change"]: (cb(self), evt.Skip()))
			page.SetSizer(ps)
			page.FitInside()
			best = ps.GetMinSize()
			page.SetMinSize((max(500, best.width + 30), min(480, best.height + 10)))
			self.book.AddPage(page, ptitle)
			self.first.append(first)
		main.Add(self.book, 1, wx.EXPAND | wx.ALL, 6)
		btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
		main.Add(btns, 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizerAndFit(main)
		ok = self.FindWindowById(wx.ID_OK)
		if ok_label:
			ok.SetLabel(ok_label)
		ok.SetDefault()
		self.Bind(wx.EVT_BUTTON, self._on_ok, id=wx.ID_OK)
		self.CentreOnScreen()
		if self.first and self.first[0] is not None:
			self.first[0].SetFocus()

	def _on_ok(self, evt):
		if self.validator:
			if getattr(self.validator, "wants_dialog", False):
				err = self.validator(self.values(), self)
			else:
				err = self.validator(self.values())
			if err:
				wx.MessageBox(err, "Please check", wx.OK | wx.ICON_WARNING, self)
				return
		evt.Skip()

	def values(self):
		out = {}
		for f in self.fields:
			c = self.ctrls[f["key"]]
			typ = f.get("type", "text")
			if typ == "checklist":
				out[f["key"]] = [c.lb_names[i] for i in c.GetCheckedItems()]
			else:
				out[f["key"]] = c.GetSelection() if typ == "choice" else c.GetValue()
		return out

	def show_page(self, title):
		"""Open on the tab named ``title`` (and focus its first control)."""
		for i in range(self.book.GetPageCount()):
			if self.book.GetPageText(i) == title:
				self.book.SetSelection(i)
				if self.first[i] is not None:
					self.first[i].SetFocus()
				return True
		return False


def ask_tabs(parent, title, pages, validator=None, ok_label=None, page=None):
	logger.log("dialog: %s" % title)
	dlg = TabbedFormDialog(parent, title, pages, validator, ok_label)
	if page:
		dlg.show_page(page)
	try:
		if dlg.ShowModal() == wx.ID_OK:
			return dlg.values()
		return None
	finally:
		dlg.Destroy()


def confirm_text(parent, title, intro, text, ok_label="&Apply"):
	"""Show text to review with OK and Cancel. Returns True for OK."""
	logger.log("dialog: %s" % title)
	dlg = wx.Dialog(parent, title=title)
	main = wx.BoxSizer(wx.VERTICAL)
	main.Add(wx.StaticText(dlg, label=intro), 0, wx.ALL, 6)
	tc = wx.TextCtrl(dlg, value=text, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(700, 380))
	main.Add(tc, 1, wx.EXPAND | wx.ALL, 6)
	btns = dlg.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
	main.Add(btns, 0, wx.EXPAND | wx.ALL, 8)
	dlg.FindWindowById(wx.ID_OK).SetLabel(ok_label)
	ctxmenu.for_text(tc)
	dlg.SetSizerAndFit(main)
	dlg.CentreOnScreen()
	tc.SetFocus()
	try:
		return dlg.ShowModal() == wx.ID_OK
	finally:
		dlg.Destroy()


# ------------------------------------------------------------------ document settings (the preamble)

def _idx(lst, val):
	return lst.index(val) if val in lst else 0


def _script_of(lang_name):
	return projmod.LANG_BY_NAME.get(lang_name, projmod.LANG_INFO[0])[1]


def _choice_field(key, label, pairs, current):
	keys = [k for k, _l in pairs]
	return {"key": key, "type": "choice", "label": label, "choices": [l for _k, l in pairs], "default": keys.index(current) if current in keys else 0}


def _pick_font_button(field, script_from=None, fixed_script=None):
	def run(dlg):
		script = fixed_script
		if script_from:
			script = _script_of(projmod.LANGUAGES[dlg.ctrls[script_from].GetSelection()])
		r = choose_font(dlg, script, dlg.ctrls[field].GetValue())
		if r is not None:
			dlg.ctrls[field].SetValue(r)
			ui.message(r or "default font")
	return run


def _browse_logo(dlg):
	d = wx.FileDialog(dlg, "Choose a logo picture", wildcard="Pictures (*.png;*.jpg;*.jpeg;*.pdf)|*.png;*.jpg;*.jpeg;*.pdf|All files (*.*)|*.*", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
	try:
		if d.ShowModal() == wx.ID_OK:
			dlg.ctrls["tp_logo"].SetValue(d.GetPath())
			ui.message(os.path.basename(d.GetPath()))
	finally:
		d.Destroy()


def page_title(w):
	"""Title, author and date, then the design of the title page."""
	tp = dict((f["key"], f) for f in page_titlepage(w)[1])
	return ("Title Page", [
		{"key": "title", "label": "&Title:", "default": w["title"]},
		tp["tp_subtitle"],
		{"key": "author", "label": "&Author:", "default": w["author"]},
		tp["tp_institution"], tp["tp_department"],
	] + date_fields(w["date"]) + [
		{"key": "maketitle", "type": "check", "label": "&Print the title at the start", "default": w["maketitle"]},
		tp["tp_extra"], tp["tp_logo"], tp["titlepage_template"],
	])


def apply_title(w, v):
	w["title"], w["author"] = v["title"].strip(), v["author"].strip()
	w["date"] = date_from_values(v)
	w["maketitle"] = bool(v["maketitle"])
	apply_titlepage(w, v)

def _sync_other_languages(dlg):
	"""Leave the main language out of the list of other languages, keeping what is ticked."""
	from . import indic
	main = projmod.LANGUAGES[dlg.ctrls["language"].GetSelection()]
	lb = dlg.ctrls["other_languages"]
	ticked = set(lb.lb_names[i] for i in lb.GetCheckedItems())
	names = [n for n in indic.NAMES if n != main]
	lb.Clear()
	lb.lb_names = names
	for n in names:
		lb.Append(n + (", ticked" if n in ticked else ""))
	for i, n in enumerate(names):
		if n in ticked:
			lb.Check(i, True)
	if names:
		lb.SetSelection(0)


def page_language(w):
	from . import indic
	return ("Language", [
		{"key": "language", "type": "choice", "label": "Main &language:", "choices": projmod.LANGUAGES, "default": _idx(projmod.LANGUAGES, w["language"]),
			"on_change": _sync_other_languages},
		{"key": "other_languages", "type": "checklist", "choices": [n for n in indic.NAMES if n != w["language"]], "default": w["other_languages"],
			"label": "&Other languages in the text (Space ticks):"},
		{"key": "use_polyglossia", "type": "check", "label": "&Hyphenation and headings in the main language (polyglossia)", "default": w["use_polyglossia"]},
		{"key": "digits_mode", "type": "choice", "label": "&Numbers:", "choices": DIGIT_MODES, "default": _digits_mode(w)},
		{"key": "digit_places", "type": "checklist", "choices": [l for _k, l, _c in scripts.DIGIT_PLACES],
			"default": [l for k, l, _c in scripts.DIGIT_PLACES if k in (w["digit_places"] or [])] if _digits_mode(w) == 2 else [],
			"label": "Places with native digits, when chosen a&bove (Space ticks):"},
		{"key": "pdf_lang", "type": "check", "label": "Mark the &PDF language (for screen readers)", "default": w["pdf_lang"]},
	])


def apply_language(w, v):
	w["language"] = projmod.LANGUAGES[v["language"]]
	w["other_languages"] = [n for n in v["other_languages"] if n != w["language"]]
	w["use_polyglossia"], w["pdf_lang"] = bool(v["use_polyglossia"]), bool(v["pdf_lang"])
	mode = v["digits_mode"]
	if mode == 1:
		w["native_digits"], w["digit_places"] = True, list(scripts.PLACE_KEYS)
	elif mode == 2:
		chosen = [k for k, l, _c in scripts.DIGIT_PLACES if l in v["digit_places"]]
		w["native_digits"], w["digit_places"] = bool(chosen), chosen
	else:
		w["native_digits"] = False


DIGIT_MODES = ["Western digits everywhere (1, 2, 3)", "Native digits of the main language everywhere",
	"Native digits only in the places ticked below"]


def _digits_mode(w):
	if not w.get("native_digits"):
		return 0
	places = w.get("digit_places")
	if places is None or all(k in places for k in scripts.PLACE_KEYS):
		return 1
	return 2


def _other_fonts_button(w):
	"""Fonts for the scripts of the other languages: only the scripts that are ticked are asked for."""
	def run(dlg):
		from . import indic
		probe = {"language": projmod.LANGUAGES[dlg.ctrls["language"].GetSelection()],
			"other_languages": [dlg.ctrls["other_languages"].lb_names[i] for i in dlg.ctrls["other_languages"].GetCheckedItems()]}
		need = indic.other_scripts(probe)
		if not need:
			wx.MessageBox("The other languages use the same script, so the main font is used.",
				"Fonts for Other Scripts", wx.OK | wx.ICON_INFORMATION, dlg)
			return
		fonts = installed_fonts()
		lower = dict((f.lower(), f) for f in fonts)
		fields = []
		for sc in need:
			sugg = [lower[x.lower()] for x in RECOMMENDED_FONTS.get(sc, []) if x.lower() in lower]
			fields.append({"key": sc, "type": "combo", "choices": [""] + sugg, "default": (w.get("other_fonts") or {}).get(sc, ""),
				"label": "Font for &%s text (empty = automatic):" % sc, "button": ("Choose a font for %s..." % sc, _pick_font_button(sc, fixed_script=sc))})
		v = ask(dlg, "Fonts for Other Scripts", fields, intro="Text in these scripts switches to its font by itself.")
		if v is None:
			return
		w["other_fonts"] = dict((sc, v[sc].strip()) for sc in need if v[sc].strip())
		ui.message("Fonts set for %s" % ", ".join(need))
	return run


def _font_advice_button(w):
	def run(dlg):
		o = _dialog_options(dlg, w)
		show_text(dlg, "Font and Size Advice", pagesetup.font_advice(o, installed_fonts(), RECOMMENDED_FONTS))
	return run


def page_fonts(w):
	sizes = [pagesetup.FONT_SIZE_LABELS.get(n, n + " points") for n in projmod.FONT_SIZES]
	return ("Fonts", [
		{"key": "fontsize", "type": "choice", "label": "Text si&ze:", "choices": sizes, "default": _idx(projmod.FONT_SIZES, w["fontsize"])},
		{"key": "_font_advice", "type": "button", "label": "Font and size &advice...", "callback": _font_advice_button(w)},
		{"key": "mainfont", "label": "Main &font (empty = the language's usual font):", "default": w["mainfont"], "button": ("C&hoose main font...", _pick_font_button("mainfont", "language"))},
		{"key": "font_scale", "type": "combo", "choices": SCALE_CHOICES, "label": "Font sc&ale (1 = normal; 1.1 makes only the font 10 per cent larger):", "default": w["font_scale"]},
		{"key": "_other_fonts", "type": "button", "label": "Fonts for &other scripts...", "callback": _other_fonts_button(w)},
		{"key": "sansfont", "label": "&Sans-serif font, for \\textsf (empty = automatic):", "default": w["sansfont"], "button": ("Choose sans-serif font...", _pick_font_button("sansfont", "language"))},
		{"key": "monofont", "label": "&Monospace font, for \\texttt and code (empty = automatic):", "default": w["monofont"], "button": ("Choose monospace font...", _pick_font_button("monofont"))},
		{"type": "info", "label": "Fine tuning (usually left as it is):"},
		{"key": "fake_italic", "type": "combo", "choices": FAKEITALIC_CHOICES, "label": "Fake &italic (auto = only for fonts without italic; empty = off):", "default": w["fake_italic"]},
		{"key": "fake_bold", "type": "combo", "choices": FAKEBOLD_CHOICES, "label": "Fake &bold (empty = off):", "default": w["fake_bold"]},
		{"key": "letterspace", "type": "combo", "choices": LETTERSPACE_CHOICES, "label": "Letter s&pacing (empty = normal):", "default": w["letterspace"]},
		{"key": "bold_font", "label": "Bold font (empty = automatic):", "default": w["bold_font"]},
		{"key": "italic_font", "label": "Italic font (empty = automatic):", "default": w["italic_font"]},
		{"key": "bolditalic_font", "label": "Bold italic font (empty = automatic):", "default": w["bolditalic_font"]},
		{"key": "legacy_fonts", "type": "check", "label": "pdfLaTeX font packages (English only)", "default": w["legacy_fonts"]},
	])


def apply_fonts(w, v):
	w["fontsize"] = projmod.FONT_SIZES[v["fontsize"]]
	for k in ("mainfont", "sansfont", "monofont", "font_scale", "fake_bold", "fake_italic", "letterspace", "bold_font", "italic_font", "bolditalic_font"):
		w[k] = v[k].strip()
	w["font_scale"] = w["font_scale"] or "1"
	w["legacy_fonts"] = bool(v["legacy_fonts"])


def _sync_twoside(dlg):
	"""Books are printed on both sides, articles and reports on one: follow the class when it changes."""
	book = projmod.CLASSES[dlg.ctrls["documentclass"].GetSelection()] == "book"
	c = dlg.ctrls["twoside"]
	if c.GetValue() != book:
		c.SetValue(book)
		ui.message("Two-sided printing %s" % ("ticked, as usual for books" if book else "not ticked"))


def _dialog_options(dlg, w):
	"""The settings as they stand in the open Document Settings window."""
	o = copy.deepcopy(w)
	v = dlg.values()
	for _mk, ap in DOC_PAGES:
		try:
			ap(o, v)
		except (KeyError, IndexError, ValueError, TypeError, AttributeError):
			pass
	return projmod.normalize_options(o)


def _describe_page_button(w):
	def run(dlg):
		show_text(dlg, "This Page in Words", pagesetup.describe_page(_dialog_options(dlg, w)))
	return run


def _set_ctrl(dlg, key, value):
	c = dlg.ctrls.get(key)
	if c is None:
		return
	lists = {"paper": projmod.PAPERS, "orientation": projmod.ORIENTATIONS, "fontsize": projmod.FONT_SIZES, "documentclass": projmod.CLASSES}
	if key in lists:
		c.SetSelection(_idx(lists[key], value))
	else:
		c.SetValue(value)


def _fill_preset(dlg):
	label, vals = pagesetup.PRESETS[dlg.ctrls["_preset"].GetSelection()]
	if not vals:
		ui.message("Nothing changed")
		return
	for k, val in vals.items():
		_set_ctrl(dlg, k, val)
	_set_ctrl(dlg, "use_geometry", True)
	wx.MessageBox("Filled in: %s.\n\nThe paper%s is set on this tab and the margins on the Margins tab. "
		"Describe this page tells what it gives. Nothing is saved until you press OK." % (label, " and two-sided printing" if "twoside" in vals else ""),
		"Page Setup", wx.OK | wx.ICON_INFORMATION, dlg)


def page_page(w):
	"""The kind of document, the paper and the columns; the ready-made page setups last."""
	return ("Page", [
		{"key": "documentclass", "type": "choice", "label": "&Kind of document:", "choices": [pagesetup.CLASS_LABELS[c] for c in projmod.CLASSES],
			"default": _idx(projmod.CLASSES, w["documentclass"]), "on_change": _sync_twoside},
		{"key": "twoside", "type": "check", "label": "&Two-sided printing (left and right pages mirror each other; usual for books)", "default": w["twoside"]},
		{"key": "paper", "type": "choice", "label": "&Paper size:", "choices": [projmod.PAPER_LABELS[p] for p in projmod.PAPERS], "default": _idx(projmod.PAPERS, w["paper"])},
		{"key": "paper_width", "type": "combo", "choices": PAPERSIZE_CHOICES, "label": "Custom paper &width (only for Custom size; empty = 21cm):", "default": w["paper_width"]},
		{"key": "paper_height", "type": "combo", "choices": PAPERSIZE_CHOICES, "label": "Custom paper &height (only for Custom size; empty = 29.7cm):", "default": w["paper_height"]},
		{"key": "orientation", "type": "choice", "label": "&Orientation:", "choices": ["Portrait: higher than wide (usual)", "Landscape: wider than high (wide tables)"], "default": _idx(projmod.ORIENTATIONS, w["orientation"])},
		{"key": "columns", "type": "choice", "label": "&Columns of text:", "choices": ["One column", "Two columns (journals, dictionaries)"], "default": 1 if str(w["columns"]) == "2" else 0},
		{"key": "columnsep", "type": "combo", "choices": SMALL_DIM_CHOICES, "label": "Space &between the two columns (empty = 0.35cm):", "default": w["columnsep"]},
		{"key": "columnrule", "type": "check", "label": "&Line between the two columns", "default": w["columnrule"]},
		{"key": "use_geometry", "type": "check", "label": "&Use the paper size and margins set here (geometry package; untick only to keep LaTeX's own wide margins)", "default": w["use_geometry"]},
		{"key": "_describe", "type": "button", "label": "&Describe this page...", "callback": _describe_page_button(w)},
		{"key": "_preset", "type": "choice", "label": "&Ready-made page setup (choose one, then press Fill in):", "choices": [l for l, _v in pagesetup.PRESETS], "default": 0,
			"button": ("F&ill in this page setup", _fill_preset)},
	])


def apply_page(w, v):
	w["documentclass"] = projmod.CLASSES[v["documentclass"]]
	w["twoside"] = bool(v["twoside"])
	w["columns"] = "2" if v["columns"] == 1 else "1"
	w["columnsep"] = v["columnsep"].strip()
	w["columnrule"] = bool(v["columnrule"])
	w["use_geometry"] = bool(v["use_geometry"])
	w["paper"] = projmod.PAPERS[v["paper"]]
	w["paper_width"], w["paper_height"] = v["paper_width"].strip(), v["paper_height"].strip()
	w["orientation"] = projmod.ORIENTATIONS[v["orientation"]]


def page_margins(w):
	return ("Margins", [
		{"type": "info", "label": "Margins are the empty space around the text. 2.5cm on every side is usual; a bound thesis often has 3.5 to 4cm on the left."},
		{"key": "margin_all", "type": "combo", "choices": MARGIN_CHOICES, "label": "&All sides (the boxes below change single sides):", "default": w["margin_all"]},
		{"key": "margin_top", "type": "combo", "choices": MARGIN_CHOICES, "label": "&Top (empty = as All sides):", "default": w["margin_top"]},
		{"key": "margin_bottom", "type": "combo", "choices": MARGIN_CHOICES, "label": "&Bottom (empty = as All sides):", "default": w["margin_bottom"]},
		{"key": "margin_left", "type": "combo", "choices": MARGIN_CHOICES, "label": "&Left, or inner (next to the binding) when two-sided (empty = as All sides):", "default": w["margin_left"]},
		{"key": "margin_right", "type": "combo", "choices": MARGIN_CHOICES, "label": "&Right, or outer when two-sided (empty = as All sides):", "default": w["margin_right"]},
		{"key": "bindingoffset", "type": "combo", "choices": SMALL_DIM_CHOICES, "label": "Extra space for the b&inding, added to the left or inner margin (empty = none):", "default": w["bindingoffset"]},
		{"key": "headsep", "type": "combo", "choices": SMALL_DIM_CHOICES, "label": "Space from the &header to the text (empty = normal):", "default": w["headsep"]},
		{"key": "footskip", "type": "combo", "choices": SMALL_DIM_CHOICES, "label": "Space from the text to the &footer and page number (empty = normal):", "default": w["footskip"]},
		{"key": "_describe2", "type": "button", "label": "D&escribe this page...", "callback": _describe_page_button(w)},
		{"type": "info", "label": "Type a length with its unit: 2.5cm, 25mm or 1in. A number alone counts as cm."},
	])


def apply_margins(w, v):
	for k in ("margin_all", "margin_top", "margin_bottom", "margin_left", "margin_right", "bindingoffset", "headsep", "footskip"):
		w[k] = v[k].strip()


def page_layout(w):
	return ("Text Layout", [
		{"key": "spacing", "type": "combo", "choices": SPACING_CHOICES, "label": "Line &spacing (1 = single; 1.5 is usual for a thesis; 2 = double):", "default": str(w["spacing"])},
		{"key": "parindent", "type": "combo", "choices": PARINDENT_CHOICES, "label": "First-line &indent of paragraphs (empty = normal, about 1.5 letters; 0pt = none):", "default": w["parindent"]},
		{"key": "parskip", "type": "combo", "choices": PARSKIP_CHOICES, "label": "Space &between paragraphs (empty = none; 1ex is about half a line):", "default": w["parskip"]},
	])


def apply_layout(w, v):
	w["spacing"] = v["spacing"].strip() or "1"
	w["parindent"], w["parskip"] = v["parindent"].strip(), v["parskip"].strip()


def page_titlepage(w):
	return ("Title Page", [
		_choice_field("titlepage_template", "&Design:", projmod.TITLEPAGE_TEMPLATES, w["titlepage_template"]),
		{"key": "tp_subtitle", "label": "&Subtitle:", "default": w["tp_subtitle"]},
		{"key": "tp_institution", "label": "&Institution or publisher:", "default": w["tp_institution"]},
		{"key": "tp_department", "label": "De&partment or series:", "default": w["tp_department"]},
		{"key": "tp_extra", "type": "multiline", "label": "E&xtra lines:", "default": w["tp_extra"]},
		{"key": "tp_logo", "label": "&Logo picture:", "default": w["tp_logo"], "button": ("&Browse for logo...", _browse_logo)},
	])


def apply_titlepage(w, v):
	w["titlepage_template"] = projmod.TITLEPAGE_TEMPLATES[v["titlepage_template"]][0]
	for k in ("tp_subtitle", "tp_institution", "tp_department", "tp_logo"):
		w[k] = v[k].strip()
	w["tp_extra"] = v["tp_extra"]


def _note_keys_hint():
	from . import snippets
	keys = getattr(snippets, "USER_SHORTCUTS", {})
	return ("To write or change the footnote at the cursor: %s. To list, read, change and delete all notes: %s. Both are in the Insert menu, Notes."
		% (keys.get("noteedit") or "Write or Change Footnote", keys.get("noteslist") or "Footnotes and Endnotes List"))


def page_footnotes(w):
	return ("Footnotes", [
		{"type": "info", "label": _note_keys_hint()},
		_choice_field("fn_numbering", "&Numbering:", projmod.FN_NUMBERINGS, w["fn_numbering"]),
		_choice_field("fn_style", "Number &style:", projmod.NOTE_STYLES, w["fn_style"]),
		_choice_field("fn_size", "Text si&ze (points for %s-point text):" % w["fontsize"], pagesetup.note_size_labels(w["fontsize"]), w["fn_size"]),
		{"key": "fn_font", "label": "&Font (empty = text font):", "default": w["fn_font"], "button": ("Choose footnote font...", _pick_font_button("fn_font"))},
		_choice_field("fn_layout", "&Layout:", projmod.FN_LAYOUTS, w["fn_layout"]),
		{"key": "fn_sep", "type": "combo", "choices": NOTESEP_CHOICES, "label": "Space between &footnotes (empty = normal):", "default": w["fn_sep"]},
		{"key": "fn_rule", "type": "check", "label": "&Rule above the footnotes", "default": w["fn_rule"]},
		{"key": "fn_bottom", "type": "check", "label": "Always at the &bottom of the page", "default": w["fn_bottom"]},
	])


def apply_footnotes(w, v):
	w["fn_numbering"] = projmod.FN_NUMBERINGS[v["fn_numbering"]][0]
	w["fn_style"] = projmod.NOTE_STYLES[v["fn_style"]][0]
	w["fn_size"] = projmod.NOTE_SIZES[v["fn_size"]][0]
	w["fn_font"] = v["fn_font"].strip()
	w["fn_layout"] = projmod.FN_LAYOUTS[v["fn_layout"]][0]
	w["fn_rule"], w["fn_bottom"] = bool(v["fn_rule"]), bool(v["fn_bottom"])
	w["fn_sep"] = v["fn_sep"].strip()


def page_endnotes(w):
	return ("Endnotes", [
		{"key": "en_use", "type": "check", "label": "&Turn footnotes into endnotes", "default": w["en_use"]},
		_choice_field("en_numbering", "&Numbering:", projmod.EN_NUMBERINGS, w["en_numbering"]),
		_choice_field("en_style", "Number &style:", projmod.EN_STYLES, w["en_style"]),
		_choice_field("en_size", "Text si&ze (points for %s-point text):" % w["fontsize"], pagesetup.note_size_labels(w["fontsize"]), w["en_size"]),
		{"key": "en_title", "label": "&Heading of the endnotes (empty = Notes):", "default": w["en_title"]},
		{"key": "en_auto", "type": "check", "label": "Print the endnotes &automatically at the end", "default": w["en_auto"]},
	])


def apply_endnotes(w, v):
	w["en_use"] = bool(v["en_use"])
	w["en_title"] = v["en_title"].strip()
	w["en_size"] = projmod.NOTE_SIZES[v["en_size"]][0]
	w["en_style"] = projmod.EN_STYLES[v["en_style"]][0]
	w["en_numbering"] = projmod.EN_NUMBERINGS[v["en_numbering"]][0]
	w["en_auto"] = bool(v["en_auto"])


def _add_header_footer(w):
	def run(dlg):
		code = header_footer_code(dlg, _dialog_options(dlg, w))
		if code:
			c = dlg.ctrls["extra_preamble"]
			cur = c.GetValue()
			c.SetValue(cur + ("\n" if cur and not cur.endswith("\n") else "") + code)
			wx.MessageBox("The header and footer lines were added to Extra preamble lines on the Packages tab.", "Header and Footer", wx.OK | wx.ICON_INFORMATION, dlg)
	return run


def page_packages(w):
	return ("Packages", [
		{"key": "amsmath", "type": "check", "label": "&Math (amsmath, amssymb)", "default": w["amsmath"]},
		{"key": "graphicx", "type": "check", "label": "&Pictures (graphicx)", "default": w["graphicx"]},
		{"key": "hyperref", "type": "check", "label": "&Links and PDF bookmarks (hyperref)", "default": w["hyperref"]},
		{"key": "extra_preamble", "type": "multiline", "label": "E&xtra preamble lines (your own \\usepackage, \\newcommand, \\input{...} of your macro files):", "default": w["extra_preamble"]},
	])


def apply_packages(w, v):
	for k in ("amsmath", "graphicx", "hyperref"):
		w[k] = bool(v[k])
	w["extra_preamble"] = v["extra_preamble"]


def page_numbers(w):
	styles = [l for _k, l in structure.PAGE_STYLES]
	keys = [k for k, _l in structure.PAGE_STYLES]
	return ("Page Numbers", [
		{"key": "fm_numbering", "type": "choice", "label": "&Front matter (title, introduction, contents; books only):", "choices": styles, "default": _idx(keys, w["fm_numbering"])},
		{"key": "pagenumbering", "type": "choice", "label": "&Main matter (the whole document when there is no front matter):", "choices": [projmod.PAGE_NUMBERING_LABELS[p] for p in projmod.PAGE_NUMBERINGS], "default": _idx(projmod.PAGE_NUMBERINGS, w["pagenumbering"])},
		{"key": "firstpage", "type": "combo", "choices": FIRSTPAGE_CHOICES, "label": "F&irst page number of the main matter (empty = 1):", "default": w["firstpage"]},
		{"key": "_hf", "type": "button", "label": "&Header and footer...", "callback": _add_header_footer(w)},
	])


def apply_numbers(w, v):
	w["fm_numbering"] = structure.PAGE_STYLES[v["fm_numbering"]][0]
	w["pagenumbering"] = projmod.PAGE_NUMBERINGS[v["pagenumbering"]]
	w["firstpage"] = v["firstpage"].strip()


def page_contents(w):
	depths = [l for _k, l in structure.DEPTHS]
	keys = [k for k, _l in structure.DEPTHS]
	return ("Contents", [
		{"key": "toc", "type": "check", "label": "Table of &contents", "default": w["toc"]},
		{"key": "contents_title", "label": "&Name of the contents (empty = the language's word):", "default": w["contents_title"]},
		{"key": "tocdepth", "type": "choice", "label": "&Headings in the contents:", "choices": depths, "default": _idx(keys, w["tocdepth"])},
		{"key": "toc_chapter_word", "type": "check", "label": "Show the chapter &word in the contents (as Chapter 1)", "default": w["toc_chapter_word"]},
		{"key": "toc_section_word", "type": "check", "label": "Show the &section word in the contents (set on the Chapters tab)", "default": w["toc_section_word"]},
		{"key": "lof", "type": "check", "label": "List of &figures", "default": w["lof"]},
		{"key": "lot", "type": "check", "label": "List of &tables", "default": w["lot"]},
	])


def apply_contents(w, v):
	w["toc"] = bool(v["toc"])
	w["contents_title"] = v["contents_title"].strip()
	w["tocdepth"] = structure.DEPTHS[v["tocdepth"]][0]
	for k in ("toc_chapter_word", "toc_section_word", "lof", "lot"):
		w[k] = bool(v[k])


def page_chapters(w):
	depths = [l for _k, l in structure.DEPTHS]
	keys = [k for k, _l in structure.DEPTHS]
	return ("Chapters", [
		{"key": "chapter_name", "label": "&Chapter word (for example ಅಧ್ಯಾಯ or प्रकरणम्; empty = the language's word):", "default": w["chapter_name"]},
		_choice_field("chapter_style", "Chapter &heading:", structure.CHAPTER_STYLES, w["chapter_style"]),
		{"key": "section_name", "label": "&Section word before the number (empty = number only):", "default": w["section_name"]},
		{"key": "subsection_name", "label": "S&ubsection word before the number (empty = number only):", "default": w["subsection_name"]},
		{"key": "secnumdepth", "type": "choice", "label": "&Numbered headings:", "choices": depths, "default": _idx(keys, w["secnumdepth"])},
	])


def apply_chapters(w, v):
	for k in ("chapter_name", "section_name", "subsection_name"):
		w[k] = v[k].strip()
	w["chapter_style"] = structure.CHAPTER_STYLES[v["chapter_style"]][0]
	w["secnumdepth"] = structure.DEPTHS[v["secnumdepth"]][0]


def page_verses(w):
	return ("Verses and Quotations", [
		_choice_field("verse_align", "&Verses (\\begin{verse}):", structure.VERSE_ALIGNS, w["verse_align"]),
		_choice_field("verse_style", "Verse &style:", structure.TEXT_STYLES, w["verse_style"]),
		_choice_field("verse_size", "Verse si&ze:", structure.TEXT_SIZES, w["verse_size"]),
		_choice_field("quote_style", "&Quotations (quote, quotation) style:", structure.TEXT_STYLES, w["quote_style"]),
		_choice_field("quote_size", "Quotation s&ize:", structure.TEXT_SIZES, w["quote_size"]),
	])


def apply_verses(w, v):
	w["verse_align"] = structure.VERSE_ALIGNS[v["verse_align"]][0]
	w["verse_style"] = structure.TEXT_STYLES[v["verse_style"]][0]
	w["verse_size"] = structure.TEXT_SIZES[v["verse_size"]][0]
	w["quote_style"] = structure.TEXT_STYLES[v["quote_style"]][0]
	w["quote_size"] = structure.TEXT_SIZES[v["quote_size"]][0]


def page_tables(w):
	labels = [l for _p, l in structure.TABLE_PACKAGES]
	return ("Tables", [
		{"key": "table_packages", "type": "checklist", "label": "&Table packages to load (Space ticks):", "choices": labels,
			"default": [l for p, l in structure.TABLE_PACKAGES if p in w["table_packages"]]},
		{"key": "row_spacing", "type": "combo", "choices": structure.ROW_SPACINGS, "label": "&Row spacing in tables (empty = normal; 1.4 gives room for vowel signs):", "default": w["row_spacing"]},
	])


def apply_tables(w, v):
	w["table_packages"] = [p for p, l in structure.TABLE_PACKAGES if l in v["table_packages"]]
	w["row_spacing"] = v["row_spacing"].strip()


# the tabs of Document Settings, in the order a book is set up (the user's instruction of 28/11): the language and fonts,
# the page, its numbers and margins, the text, the title page, contents and chapters, the notes, verses and
# quotations, tables, and packages last
DOC_PAGES = [
	(page_language, apply_language), (page_fonts, apply_fonts),
	(page_page, apply_page), (page_numbers, apply_numbers), (page_margins, apply_margins), (page_layout, apply_layout),
	(page_title, apply_title), (page_contents, apply_contents), (page_chapters, apply_chapters),
	(page_footnotes, apply_footnotes), (page_endnotes, apply_endnotes),
	(page_verses, apply_verses), (page_tables, apply_tables), (page_packages, apply_packages),
]

def ask_import_settings(parent, name, count):
	"""Asked once when a main file with a preamble of its own is opened. True = open Document Settings with them."""
	return wx.MessageBox(
		"%s has %d preamble line(s) of its own. Read them into Document Settings?\n\n"
		"Yes opens Document Settings with these settings; after Apply they are kept in Macros/Settings.tex and the main file "
		"stays short. No leaves the file as it is (Project, Document Settings can still do it later)." % (name, count),
		"Read the settings?", wx.YES_NO | wx.ICON_QUESTION, parent) == wx.YES


LENGTH_FIELDS = (("margin_all", "All sides (Margins tab)"), ("margin_top", "Top margin"), ("margin_bottom", "Bottom margin"),
	("margin_left", "Left margin"), ("margin_right", "Right margin"), ("bindingoffset", "Space for the binding (Margins tab)"),
	("headsep", "Space from the header (Margins tab)"), ("footskip", "Space to the footer (Margins tab)"),
	("paper_width", "Custom paper width (Page tab)"), ("paper_height", "Custom paper height (Page tab)"),
	("columnsep", "Space between the columns (Page tab)"))


def doc_settings_problem(v, w=None, dlg=None):
	"""A sentence about a value that cannot work, or None. With the settings ``w`` and the dialog ``dlg``,
	margins larger than the paper are found too."""
	for key, what in LENGTH_FIELDS:
		val = str(v.get(key, "")).strip()
		if val and "\\" not in val:
			err = pagesetup.length_problem(val, what)
			if err:
				return err
	if w is not None and dlg is not None:
		_lines, problems = pagesetup.page_summary(_dialog_options(dlg, w))
		for p in problems:
			if "larger than the paper" in p or "not a length" in p:
				return p
	def num(s):
		try:
			return float(str(s).strip())
		except ValueError:
			return None
	fi = str(v.get("fake_italic", "")).strip()
	if fi not in ("", "auto") and (num(fi) is None or not -0.5 <= num(fi) <= 0.5):
		return "Fake italic (Fonts tab): use auto, leave it empty, or type a slant from 0.1 to 0.5 (0.2 is usual)."
	fb = str(v.get("fake_bold", "")).strip()
	if fb and (num(fb) is None or not 0 < num(fb) <= 5):
		return "Fake bold (Fonts tab): leave it empty or type a number from 0.5 to 5 (1.5 to 2 is usual)."
	ls = str(v.get("letterspace", "")).strip()
	if ls and num(ls) is None:
		return "Letter spacing (Fonts tab): type a number such as 2, or leave it empty."
	for key, what in (("font_scale", "Font scale (Fonts tab)"), ("spacing", "Line spacing (Text Layout tab)")):
		val = str(v.get(key, "")).strip()
		if val and (num(val) is None or num(val) <= 0):
			return "%s: type a number such as 1 or 1.5." % what
	return None


def document_settings(parent, opts, title="Document Settings", extra_pages=(), ok_label=None, page=None):
	"""All settings of a document on tabs. Returns (options, values of extra pages) or None.
	``page``: the title of the tab to open first, for example "Language"."""
	w = projmod.normalize_options(opts)
	pages = list(extra_pages) + [mk(w) for mk, _ap in DOC_PAGES]
	def check(vals, dlg=None):
		return doc_settings_problem(vals, w, dlg)
	check.wants_dialog = True
	v = ask_tabs(parent, title, pages, validator=check, ok_label=ok_label, page=page)
	if v is None:
		return None
	for _mk, ap in DOC_PAGES:
		ap(w, v)
	return w, v


def titlepage_form(parent, opts):
	"""Title, author, date and the design. Returns updated options or None."""
	w = projmod.normalize_options(opts)
	text = ("Text", [{"key": "title", "label": "&Title:", "default": w["title"]}, {"key": "author", "label": "&Author:", "default": w["author"]}] + date_fields(w["date"]))
	v = ask_tabs(parent, "Title Page", [text, page_titlepage(w)], ok_label="&Insert")
	if v is None:
		return None
	w["title"], w["author"], w["date"] = v["title"].strip(), v["author"].strip(), date_from_values(v)
	apply_titlepage(w, v)
	return w


def notes_form(parent, opts):
	w = projmod.normalize_options(opts)
	v = ask_tabs(parent, "Footnote and Endnote Settings", [page_footnotes(w), page_endnotes(w)])
	if v is None:
		return None
	apply_footnotes(w, v)
	apply_endnotes(w, v)
	return w


# ------------------------------------------------------------------ tables and notes

TABLE_LINES = ["grid", "booktabs", "none"]
TABLE_ALIGNS = ["c", "l", "r", "X"]


def ask_table(parent, allow_long=True, allow_caption=True):
	"""Ask for the shape of a table. Returns (code with snippets.CURSOR in the first cell, packages, rows, columns) or None."""
	from . import snippets

	def check(v):
		try:
			r, c = int(v["rows"]), int(v["cols"])
		except ValueError:
			return "Rows and columns must be numbers."
		if not (1 <= r <= 100 and 1 <= c <= 20):
			return "Use 1 to 100 rows and 1 to 20 columns."
		return None
	fields = [
		{"key": "rows", "label": "&Rows:", "default": "3"},
		{"key": "cols", "label": "&Columns:", "default": "3"},
		{"key": "header", "type": "check", "label": "First row is a &header", "default": True},
		{"key": "lines", "type": "choice", "label": "&Lines:", "choices": ["Around every cell", "Book style, above and below (booktabs)", "None"], "default": 0},
		{"key": "align", "type": "choice", "label": "Column &alignment:", "choices": ["Centred", "Left", "Right", "Wrap long text to the page width (tabularx)"], "default": 0},
	]
	if allow_long:
		fields.append({"key": "long", "type": "check", "label": "Continues over &pages (longtable)", "default": False})
	if allow_caption:
		fields += [{"key": "caption", "label": "Ca&ption (empty = none):", "default": ""},
			{"key": "label", "label": "Lab&el for references:", "default": ""}]
	v = ask(parent, "Table", fields, validator=check)
	if v is None:
		return None
	code, pkgs = snippets.table_code(int(v["rows"]), int(v["cols"]), v["header"], TABLE_LINES[v["lines"]], TABLE_ALIGNS[v["align"]],
		bool(v.get("long")), v.get("caption", "").strip(), v.get("label", "").strip())
	return code, pkgs, v["rows"], v["cols"]


NOTE_KINDS = [("footnote", "Footnote (at the bottom of the page)"), ("endnote", "Endnote (collected at the end)")]


def note_text_dialog(parent, body="", kind="footnote", title=None, choose_kind=False):
	"""Write or change the text of a footnote in a box of its own. Returns (kind, text, packages) or None.

	The text can run over several lines (Enter starts a new line; Tab moves to the buttons) and can hold a table."""
	from . import notes, snippets
	pkgs = []

	def add_table(dlg):
		# a table in a note is never a float and cannot continue over pages
		r = ask_table(dlg, allow_long=False, allow_caption=False)
		if r is None:
			return
		code, more, rows, cols = r
		code = code.replace("\\begin{center}\n", "").replace("\n\\end{center}", "")
		tc = dlg.ctrls["body"]
		pos = tc.GetInsertionPoint()
		before = tc.GetRange(0, pos)
		if before and not before.endswith("\n"):
			code = "\n" + code
		first = code.index(snippets.CURSOR)
		code = code.replace(snippets.CURSOR, "")
		tc.WriteText(code)
		tc.SetInsertionPoint(pos + first)
		for p in more:
			if p not in pkgs:
				pkgs.append(p)
		tc.SetFocus()
		ui.message("Table with %s rows and %s columns inserted in the note; the cursor is in the first cell" % (rows, cols))

	fields = []
	if choose_kind:
		fields.append({"key": "kind", "type": "choice", "label": "&Kind of note:", "choices": [l for _k, l in NOTE_KINDS], "default": 1 if kind == "endnote" else 0})
	fields.append({"key": "body", "type": "multiline", "label": "Note &text (Enter starts a new line, Tab moves on):", "default": body,
		"button": ("Insert a &table in the note...", add_table)})
	v = ask(parent, title or "Footnote", fields, validator=lambda v: notes.check_body(v["body"]))
	if v is None:
		return None
	k = NOTE_KINDS[v["kind"]][0] if choose_kind else kind
	text = v["body"].replace("\r\n", "\n").replace("\r", "\n").strip("\n")
	return k, text, pkgs


class NotesDialog(wx.Dialog):
	"""Every footnote and endnote of a document in one list: read, change, go to, add or delete.

	``host`` gives get_text(), set_text(new_text, caret_index, label) and goto(index), and add_packages(list)."""

	def __init__(self, parent, host, caret=0):
		super().__init__(parent, title="Footnotes and Endnotes", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.host = host
		self.caret = caret
		main = wx.BoxSizer(wx.VERTICAL)
		self.count = wx.StaticText(self, label="")
		main.Add(self.count, 0, wx.ALL, 6)
		main.Add(wx.StaticText(self, label="&Footnotes and endnotes in this document (Enter changes the text):"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
		self.list = wx.ListBox(self, size=(640, 300))
		main.Add(self.list, 1, wx.EXPAND | wx.ALL, 6)
		row = wx.BoxSizer(wx.HORIZONTAL)
		for label, cb in (("&Change text...", self.on_edit), ("&Go to", self.on_goto), ("&New note at the cursor...", self.on_new),
				("&Delete...", self.on_delete), ("C&lose", lambda e: self.EndModal(wx.ID_CANCEL))):
			b = wx.Button(self, label=label)
			b.Bind(wx.EVT_BUTTON, cb)
			row.Add(b, 0, wx.ALL, 4)
		main.Add(row, 0, wx.ALL, 4)
		self.SetSizerAndFit(main)
		self.SetEscapeId(wx.ID_CANCEL)
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_edit)
		ctxmenu.for_list(self.list, lambda: ctxmenu.buttons(row))
		self.list.Bind(wx.EVT_KEY_DOWN, self._on_key)
		self.refresh(select_caret=True)
		self.CentreOnScreen()
		self.list.SetFocus()

	def _on_key(self, evt):
		k = evt.GetKeyCode()
		if k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
			self.on_edit(None)
		elif k == wx.WXK_DELETE:
			self.on_delete(None)
		else:
			evt.Skip()

	def refresh(self, select_caret=False, keep=None):
		from . import notes
		text = self.host.get_text()
		self.notes = notes.find_notes(text)
		self.list.Set([notes.describe(text, n, notes=self.notes) for n in self.notes] or ["(no footnotes or endnotes yet: New note at the cursor adds one)"])
		fn = sum(1 for n in self.notes if n.kind == "footnote")
		self.count.SetLabel("%d footnote(s) and %d endnote(s)." % (fn, len(self.notes) - fn))
		sel = 0
		if select_caret and self.notes:
			at = notes.note_at(self.notes, self.caret)
			if at is not None:
				sel = self.notes.index(at)
			else:
				after = [i for i, n in enumerate(self.notes) if n.start >= self.caret]
				sel = after[0] if after else len(self.notes) - 1
		elif keep is not None and self.notes:
			sel = max(0, min(keep, len(self.notes) - 1))
		self.list.SetSelection(sel)

	def _current(self):
		i = self.list.GetSelection()
		if not self.notes or i == wx.NOT_FOUND:
			wx.Bell()
			ui.message("No note is selected")
			return None, None
		return i, self.notes[i]

	def on_edit(self, evt):
		from . import notes
		i, n = self._current()
		if n is None:
			return
		text = self.host.get_text()
		r = note_text_dialog(self, n.body(text), n.kind, title="Change %s" % n.name())
		if r is None:
			return
		_k, body, pkgs = r
		self.host.set_text(notes.replace_body(text, n, body), n.open + 1, "%s changed" % n.name())
		self.host.add_packages(pkgs)
		self.refresh(keep=i)
		self.list.SetFocus()

	def on_goto(self, evt):
		i, n = self._current()
		if n is None:
			return
		self.host.goto(n.open + 1)
		self.EndModal(wx.ID_OK)

	def on_new(self, evt):
		from . import notes
		r = note_text_dialog(self, "", "footnote", title="New Note at the Cursor", choose_kind=True)
		if r is None:
			return
		kind, body, pkgs = r
		text = self.host.get_text()
		at = max(0, min(self.caret, len(text)))
		code = notes.note_code(kind, body)
		self.host.set_text(text[:at] + code + text[at:], at + len(code), "%s inserted" % kind.capitalize())
		self.host.add_packages(pkgs + ([("endnotes", "")] if kind == "endnote" else []))
		self.caret = at
		self.refresh(select_caret=True)
		self.list.SetFocus()

	def on_delete(self, evt):
		from . import notes
		i, n = self._current()
		if n is None:
			return
		text = self.host.get_text()
		if wx.MessageBox("Delete %s and its text?\n\n%s" % (n.name(), notes.one_line(n.body(text), 300)), "Delete Note",
				wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self) != wx.YES:
			return
		self.host.set_text(notes.remove(text, n), n.start, "%s deleted. Control+Z in the editor brings it back" % n.name())
		self.refresh(keep=i)
		self.list.SetFocus()


# ------------------------------------------------------------------ an environment of the user's own

def new_environment_dialog(parent, preamble=""):
	"""Ask for a new environment. ``preamble``: the text of the main file. Returns (spec, insert_now, replace) or None."""
	from . import envdef, scripts
	defined = envdef.defined_environments(preamble)
	pk_labels = [l for _p, l in envdef.EXTRA_PACKAGES]

	def lab(pairs):
		return [l for _k, l in pairs]

	pages = [
		("Environment", [
			{"key": "name", "label": "&Name (letters only, used as \\begin{name}):", "default": ""},
			{"key": "kind", "type": "choice", "label": "&Kind:", "choices": lab(envdef.KINDS), "default": 0},
			{"key": "word", "label": "&Title word shown at the start (empty = none):", "default": ""},
			{"key": "ask_title", "type": "check", "label": "&Ask for a title each time it is used", "default": False},
			{"key": "insert_now", "type": "check", "label": "&Insert it at the cursor now", "default": True},
		]),
		("Format", [
			{"key": "style", "type": "choice", "label": "&Style:", "choices": lab(envdef.STYLES), "default": 0},
			{"key": "size", "type": "choice", "label": "Si&ze:", "choices": lab(envdef.SIZES), "default": 0},
			{"key": "align", "type": "choice", "label": "&Alignment:", "choices": lab(envdef.ALIGNS), "default": 0},
			{"key": "indent", "type": "choice", "label": "&Indent:", "choices": lab(envdef.INDENTS), "default": 0},
			{"key": "space", "type": "choice", "label": "Space a&bove and below:", "choices": lab(envdef.SPACES), "default": 0},
			{"key": "spacing", "type": "choice", "label": "&Line spacing:", "choices": lab(envdef.SPACINGS), "default": 0},
			{"key": "colour", "type": "choice", "label": "&Colour (of the text; of the frame for a box):", "choices": lab(envdef.COLOURS), "default": 0},
			{"key": "font", "label": "&Font (empty = text font; needs XeLaTeX):", "default": "", "button": ("C&hoose font...", _pick_font_button("font"))},
			{"key": "script", "type": "choice", "label": "Sc&ript of the font:", "choices": ["None"] + [s[0] for s in scripts.SCRIPTS], "default": 0},
		]),
		("Numbered Block", [
			{"key": "numbering", "type": "choice", "label": "&Numbering:", "choices": lab(envdef.NUMBERINGS), "default": 0},
			{"key": "theorem_style", "type": "choice", "label": "&Look:", "choices": lab(envdef.THEOREM_STYLES), "default": 1},
		]),
		("Own Code", [
			{"key": "begin", "type": "multiline", "label": "Code at the &beginning (#1 = the title):", "default": ""},
			{"key": "end", "type": "multiline", "label": "Code at the &end:", "default": ""},
		]),
		("Packages", [
			{"key": "packages", "type": "checklist", "label": "&Extra packages (Space ticks; needed ones are added anyway):", "choices": pk_labels, "default": []},
			{"key": "more", "label": "&More packages (names, separated by commas):", "default": ""},
		]),
	]

	def check(v):
		name = v["name"].strip()
		err = envdef.name_problem(name, preamble)
		if err:
			return err
		kind = envdef.KINDS[v["kind"]][0]
		if kind == "own" and not v["begin"].strip() and not v["end"].strip():
			return "Type the code for the beginning or the end on the Own Code tab."
		for p in re.split(r"[,\s]+", v["more"].strip()):
			if p and not re.match(r"^[A-Za-z0-9-]+$", p):
				return "%s is not a package name." % p
		return None

	v = ask_tabs(parent, "New Environment", pages, validator=check, ok_label="&Create")
	if v is None:
		return None
	name = v["name"].strip()
	replace = False
	if name in defined:
		if wx.MessageBox("The environment %s is already defined in the preamble. Replace it?" % name, "New Environment", wx.YES_NO | wx.ICON_QUESTION, parent) != wx.YES:
			return None
		replace = True
	chosen = [p for p, l in envdef.EXTRA_PACKAGES if l in v["packages"]]
	chosen += [p for p in re.split(r"[,\s]+", v["more"].strip()) if p and p not in chosen]
	si = v["script"]
	spec = {
		"name": name, "kind": envdef.KINDS[v["kind"]][0], "word": v["word"].strip(), "ask_title": bool(v["ask_title"]),
		"style": envdef.STYLES[v["style"]][0], "size": envdef.SIZES[v["size"]][0], "align": envdef.ALIGNS[v["align"]][0],
		"indent": envdef.INDENTS[v["indent"]][0], "space": envdef.SPACES[v["space"]][0], "spacing": envdef.SPACINGS[v["spacing"]][0],
		"colour": envdef.COLOURS[v["colour"]][0], "font": v["font"].strip(),
		"script": scripts.SCRIPTS[si - 1][1] if si > 0 else "",
		"numbering": envdef.NUMBERINGS[v["numbering"]][0], "theorem_style": envdef.THEOREM_STYLES[v["theorem_style"]][0],
		"begin": v["begin"], "end": v["end"], "packages": chosen,
	}
	return spec, bool(v["insert_now"]), replace


# ------------------------------------------------------------------ global preferences

def preferences_dialog(frame):
	"""All global settings on tabs. Returns True when they were changed."""
	cfg = frame.plugin.cfg
	keys = [t[0] for t in THEMES]

	def pick_editor_font(dlg):
		r = choose_font(dlg, None, dlg.ctrls["editor_font_face"].GetValue())
		if r is not None:
			dlg.ctrls["editor_font_face"].SetValue(r)
			ui.message(r or "system default font")

	def shortcuts(dlg):
		d = CommandsDialog(frame, allow_run=False)
		try:
			d.ShowModal()
		finally:
			d.Destroy()

	# languages and fonts of a document are set in Project, Document settings, not here
	boxes = ["none", "overfull", "all"]
	pages = [
		("General", [
			{"key": "project_open", "type": "choice", "label": "When a &project is opened:", "choices": ["Open its main file", "Show the project files"], "default": 0 if cfg.get("project_open", "main") == "main" else 1},
			{"key": "remember_position", "type": "check", "label": "Remember the &cursor position", "default": cfg.get("remember_position", True)},
			{"key": "reopen_session", "type": "check", "label": "&Reopen the last session", "default": cfg.get("reopen_session", False)},
			{"key": "ask_import", "type": "check", "label": "Offer to read the settings of main files &made elsewhere", "default": cfg.get("ask_import", True)},
			{"key": "autosave_seconds", "label": "&Safety copy every (seconds, 0 = off):", "default": str(cfg.get("autosave_seconds", 15))},
		]),		("Editor", [
			{"key": "word_wrap", "type": "check", "label": "&Word wrap", "default": cfg.get("word_wrap", True)},
			{"key": "editor_font_face", "label": "&Font (empty = system default):", "default": cfg.get("editor_font_face", ""), "button": ("C&hoose font...", pick_editor_font)},
			{"key": "editor_font_size", "type": "combo", "choices": ["10", "12", "14", "16", "18", "20", "24", "28", "36"], "label": "Font &size:", "default": str(cfg.get("editor_font_size", 12))},
			{"key": "theme", "type": "choice", "label": "&Colours:", "choices": [t[1] for t in THEMES], "default": keys.index(cfg.get("theme", "default")) if cfg.get("theme", "default") in keys else 0},
		]),		("Speech and Sounds", [
			{"key": "confirm", "type": "choice", "label": "After &inserting, say:", "choices": ["What was inserted", "Only the name", "Nothing"], "default": {"full": 0, "short": 1, "none": 2}.get(cfg.get("confirm", "full"), 0)},
			{"key": "beeps", "type": "check", "label": "&Tones when a build starts and ends", "default": cfg.get("beeps", True)},
			{"key": "reminders", "type": "check", "label": "Say \"Still building\" every 15 &seconds", "default": cfg.get("reminders", True)},
			{"key": "whole_letters", "type": "check", "label": "Move by &whole letters in Indian scripts and say them whole (ಕಾ, ಕ್ಷ)", "default": cfg.get("whole_letters", True)},
		]),		("Keyboard", [
			{"key": "_keys", "type": "button", "label": "&Change keyboard shortcuts...", "callback": shortcuts},
		]),		("Build", [
			{"key": "latex_dir", "label": "LaTeX program &folder (empty = automatic):", "default": cfg.get("latex_dir", ""), "button": ("&Browse...", browse_dir("latex_dir"))},
			{"key": "aux_folder", "label": "&Auxiliary files folder (empty = next to the file):", "default": cfg.get("aux_folder", "build")},
			{"key": "passes", "type": "choice", "label": "Minimum LaTeX &passes:", "choices": ["1", "2", "3", "4"], "default": max(0, min(3, int(cfg.get("passes", 2)) - 1))},
			{"key": "timeout", "label": "&Time limit per run (seconds):", "default": str(cfg.get("timeout", 600))},
			{"key": "auto_install", "type": "check", "label": "Install &missing packages", "default": cfg.get("auto_install", True)},
			{"key": "run_bib", "type": "check", "label": "Run Bi&ber or BibTeX when needed", "default": cfg.get("run_bib", True)},
			{"key": "run_index", "type": "check", "label": "Run Make&Index when needed", "default": cfg.get("run_index", True)},
			{"key": "auto_fonts", "type": "check", "label": "Automatic fo&nt for Indian text without a font", "default": cfg.get("auto_fonts", True)},
			{"key": "check_first", "type": "check", "label": "&Check before each build", "default": cfg.get("check_first", False)},
			{"key": "box_warnings", "type": "choice", "label": "&Line width warnings:", "choices": ["None", "Too wide", "Too wide and too loose"], "default": _idx(boxes, cfg.get("box_warnings", "overfull"))},
			{"key": "ask_missing_tools", "type": "check", "label": "&Offer to install MiKTeX or Pandoc when they are missing", "default": cfg.get("ask_missing_tools", True)},
		]),
		("Word and Pandoc", [
			{"key": "pandoc_path", "label": "&Pandoc program (empty = automatic):", "default": cfg.get("pandoc_path", ""), "button": ("&Browse...", browse_file("pandoc_path", "Programs (*.exe)|*.exe|All files (*.*)|*.*"))},
			{"key": "csl_path", "label": "Citation &style .csl (empty = automatic):", "default": cfg.get("csl_path", ""), "button": ("Browse for st&yle...", browse_file("csl_path", "Citation styles (*.csl)|*.csl|All files (*.*)|*.*"))},
			{"key": "references_title", "label": "&References heading (empty = automatic):", "default": cfg.get("references_title", "")},
			{"key": "reference_docx", "label": "&Word template .docx (empty = plain Word styles):", "default": cfg.get("reference_docx", ""), "button": ("Browse for &template...", browse_file("reference_docx", "Word files (*.docx)|*.docx|All files (*.*)|*.*"))},
			{"key": "word_numbering", "type": "check", "label": "&Number the headings", "default": cfg.get("word_numbering", True)},
			{"key": "pandoc_extra", "label": "E&xtra Pandoc options:", "default": cfg.get("pandoc_extra", "")},
		]),	]

	def check(v):
		for key, lo, hi, what in (("autosave_seconds", 0, 3600, "The safety copy interval"), ("timeout", 30, 7200, "The time limit"), ("editor_font_size", 8, 72, "The font size")):
			t = str(v[key]).strip()
			if not t.isdigit() or not (lo <= int(t) <= hi):
				return "%s must be a number from %d to %d." % (what, lo, hi)
		return None

	v = ask_tabs(frame, "Preferences", pages, validator=check)
	if v is None:
		return False
	cfg["project_open"] = "main" if v["project_open"] == 0 else "files"
	for k in ("remember_position", "reopen_session", "ask_import", "word_wrap", "auto_install", "run_bib", "run_index", "check_first", "auto_fonts", "word_numbering", "beeps", "reminders", "whole_letters", "ask_missing_tools"):
		cfg[k] = bool(v[k])
	for k in ("autosave_seconds", "editor_font_size", "timeout"):
		cfg[k] = int(str(v[k]).strip())
	for k in ("editor_font_face", "latex_dir", "pandoc_path", "csl_path", "references_title", "reference_docx", "pandoc_extra"):
		cfg[k] = str(v[k]).strip()
	cfg["aux_folder"] = v["aux_folder"].strip().strip("/\\")
	cfg["theme"] = keys[v["theme"]]
	cfg["passes"] = v["passes"] + 1
	cfg["box_warnings"] = boxes[v["box_warnings"]]
	cfg["confirm"] = ["full", "short", "none"][v["confirm"]]
	return True


# ------------------------------------------------------------------ build dialog

def build_dialog(parent, targets, last):
	"""targets: list of (label, path). Returns dict(fmt, target, engine, open_after) or None."""
	fmts = [f[1] for f in builder.FORMATS]
	fields = [
		{"key": "fmt", "type": "choice", "label": "Output &format:", "choices": fmts, "default": min(last.get("fmt", 0), len(fmts) - 1)},
		{"key": "target", "type": "choice", "label": "&What to build:", "choices": [t[0] for t in targets], "default": 0},
		{"key": "engine", "type": "choice", "label": "LaTeX &engine (PDF only):", "choices": ["Automatic", "pdfLaTeX", "XeLaTeX (Indian languages)", "LuaLaTeX"], "default": min(int(last.get("engine", 0)), 3)},
		{"key": "open_after", "type": "check", "label": "&Open the result when finished", "default": last.get("open_after", True)},
	]
	return ask(parent, "Build", fields)


# ------------------------------------------------------------------ problems

class ProblemsDialog(wx.Dialog):
	"""Errors and warnings: a list, the explanation of the selected one, and Go to."""

	def __init__(self, frame, title, issues, details, log_text=None):
		super().__init__(frame, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
		self.issues = issues
		self.details = details
		self.result = None
		self.shown = list(range(len(issues)))
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label="&Filter:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
		self.filter = wx.TextCtrl(self)
		main.Add(self.filter, 0, wx.EXPAND | wx.ALL, 6)
		main.Add(wx.StaticText(self, label="&Errors and warnings:"), 0, wx.LEFT | wx.RIGHT, 6)
		self.list = wx.ListBox(self, size=(760, 220))
		main.Add(self.list, 1, wx.EXPAND | wx.ALL, 6)
		main.Add(wx.StaticText(self, label="E&xplanation:"), 0, wx.LEFT | wx.RIGHT, 6)
		self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(760, 150))
		main.Add(self.text, 1, wx.EXPAND | wx.ALL, 6)
		row = wx.BoxSizer(wx.HORIZONTAL)
		self.go = wx.Button(self, wx.ID_OK, label="&Go to")
		row.Add(self.go, 0, wx.ALL, 4)
		b = wx.Button(self, label="&Copy")
		b.Bind(wx.EVT_BUTTON, self.on_copy)
		row.Add(b, 0, wx.ALL, 4)
		if log_text:
			b = wx.Button(self, label="Full &log")
			b.Bind(wx.EVT_BUTTON, lambda e: show_text(self, "Build log", log_text()))
			row.Add(b, 0, wx.ALL, 4)
		close = wx.Button(self, wx.ID_CANCEL, label="Close")
		row.Add(close, 0, wx.ALL, 4)
		main.Add(row, 0, wx.ALL, 4)
		self.SetSizerAndFit(main)
		self.go.SetDefault()
		self.SetEscapeId(wx.ID_CANCEL)
		self.Bind(wx.EVT_BUTTON, self.on_go, id=wx.ID_OK)
		self.list.Bind(wx.EVT_LISTBOX, lambda e: self.update())
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_go)
		ctxmenu.for_list(self.list, lambda: ctxmenu.buttons(row))
		ctxmenu.for_text(self.text, lambda: ctxmenu.buttons(row))
		self.filter.Bind(wx.EVT_TEXT, lambda e: self.refresh())
		self.filter.Bind(wx.EVT_KEY_DOWN, self._filter_key)
		self.refresh()
		self.CentreOnScreen()
		focus_dialog(self, self.list)

	def _label(self, i):
		return "%d. %s" % (i + 1, self.issues[i].describe(*self.details("names", self.issues[i])))

	def refresh(self):
		words = self.filter.GetValue().lower().split()
		self.shown = [i for i in range(len(self.issues)) if all(w in self._label(i).lower() for w in words)]
		self.list.Set([self._label(i) for i in self.shown])
		if self.shown:
			self.list.SetSelection(0)
		self.update()

	def _filter_key(self, evt):
		if evt.GetKeyCode() == wx.WXK_DOWN and self.shown:
			self.list.SetFocus()
			return
		evt.Skip()

	def current(self):
		i = self.list.GetSelection()
		return self.issues[self.shown[i]] if i != wx.NOT_FOUND and i < len(self.shown) else None

	def update(self):
		iss = self.current()
		self.text.SetValue(self.details("text", iss) if iss else "")

	def on_copy(self, evt):
		iss = self.current()
		if iss and wx.TheClipboard.Open():
			try:
				wx.TheClipboard.SetData(wx.TextDataObject(self.details("text", iss)))
			finally:
				wx.TheClipboard.Close()
			ui.message("Copied")

	def on_go(self, evt):
		iss = self.current()
		if iss is None:
			wx.Bell()
			return
		self.result = iss
		self.EndModal(wx.ID_OK)


# ------------------------------------------------------------------ small forms

def _safe_name(name):
	return "".join("_" if c in '<>:"/\\|?*' else c for c in name).strip()


def new_project_dialog(parent, default_folder, opts):
	"""Name, folder and all document settings of a new project. Returns (name, folder, chapters, options) or None."""
	w = projmod.normalize_options(opts)

	def browse(dlg):
		d = wx.DirDialog(dlg, "Folder for the project", defaultPath=dlg.ctrls["folder"].GetValue(), style=wx.DD_DEFAULT_STYLE)
		try:
			if d.ShowModal() == wx.ID_OK:
				dlg.ctrls["folder"].SetValue(d.GetPath())
				ui.message(d.GetPath())
		finally:
			d.Destroy()

	first = ("Project", [
		{"key": "name", "label": "Project &name (the main file is named after it):", "default": "My document"},
		{"key": "folder", "label": "&Folder:", "default": default_folder, "button": ("&Browse...", browse)},
		{"key": "subfolder", "type": "check", "label": "Make a &new folder with the project name", "default": True},
		{"key": "chapters", "type": "check", "label": "Start with a separate &file for the first chapter or section", "default": True},
		{"key": "matter", "type": "check", "label": "Front matter, main matter and back matter (&books)", "default": w["matter"]},
		_choice_field("preface", "&Introduction:", structure.PREFACE_PLACES, w["preface"]),
		{"key": "preface_title", "label": "Title of the in&troduction (empty = the language's word):", "default": w["preface_title"]},
	])
	pages = [first] + [mk(w) for mk, _ap in DOC_PAGES]

	def check(v, dlg=None):
		name = v["name"].strip()
		if not name or _safe_name(name) != name:
			return "Please type a project name without the characters < > : \" / \\ | ? *"
		if not os.path.isdir(v["folder"].strip()):
			return "The folder does not exist. Type an existing folder or use Browse."
		return doc_settings_problem(v, w, dlg)
	check.wants_dialog = True

	v = ask_tabs(parent, "New Project", pages, validator=check, ok_label="&Create")
	if v is None:
		return None
	for _mk, ap in DOC_PAGES:
		ap(w, v)
	w["matter"] = bool(v["matter"])
	w["preface"] = structure.PREFACE_PLACES[v["preface"]][0]
	w["preface_title"] = v["preface_title"].strip()
	folder = v["folder"].strip()
	if v["subfolder"]:
		folder = os.path.join(folder, v["name"].strip())
	return v["name"].strip(), folder, bool(v["chapters"]), w


def editor_font_dialog(parent, face, size):
	"""Returns (face, size) or None."""
	def pick(dlg):
		r = choose_font(dlg, None, dlg.ctrls["face"].GetValue())
		if r is not None:
			dlg.ctrls["face"].SetValue(r)
			ui.message(r or "system default font")

	def check(v):
		if not v["size"].strip().isdigit() or not (8 <= int(v["size"]) <= 72):
			return "The size must be a number from 8 to 72."
		return None

	fields = [
		{"key": "face", "label": "&Font (empty = system default):", "default": face, "button": ("C&hoose font...", pick)},
		{"key": "size", "label": "&Size (8 to 72):", "default": str(size)},
	]
	v = ask(parent, "Editor font", fields, validator=check)
	if v is None:
		return None
	return v["face"].strip(), int(v["size"])


# ------------------------------------------------------------------ keyboard shortcuts

def accel_key(text):
	"""(flags, keycode) of an accelerator string, or None if it is not valid."""
	text = (text or "").strip()
	if not text:
		return None
	e = wx.AcceleratorEntry()
	try:
		ok = e.FromString(text)
	except Exception:
		ok = False
	if not ok:
		return None
	return (e.GetFlags() & (wx.ACCEL_CTRL | wx.ACCEL_ALT | wx.ACCEL_SHIFT), e.GetKeyCode())


def accel_problem(text):
	"""Return a message if the shortcut cannot be used, else None."""
	k = accel_key(text)
	if k is None:
		return "That is not a valid shortcut. Use words like Ctrl+Shift+X, Alt+Down or F7."
	flags, code = k
	is_fkey = wx.WXK_F1 <= code <= wx.WXK_F24
	if not (flags & (wx.ACCEL_CTRL | wx.ACCEL_ALT)) and not is_fkey:
		return "A shortcut needs Ctrl or Alt (or must be a function key), otherwise it would block typing."
	reserved = [(wx.ACCEL_CTRL, ord(c)) for c in "CXVA"]
	if k in reserved:
		return "Ctrl+C, Ctrl+X, Ctrl+V and Ctrl+A are reserved for copy, cut, paste and select all."
	return None


class CommandsDialog(wx.Dialog):
	"""Every command with its keyboard shortcut in one window: run a command, change, remove or reset shortcuts."""

	def __init__(self, frame, allow_run=True):
		super().__init__(frame, title="Commands and keyboard shortcuts")
		self.frame = frame
		self.allow_run = allow_run
		self.run_key = None
		self.shown = []
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label="&Filter (type part of a command name or a shortcut):"), 0, wx.ALL, 6)
		self.filter = wx.TextCtrl(self)
		main.Add(self.filter, 0, wx.EXPAND | wx.ALL, 6)
		main.Add(wx.StaticText(self, label="Comman&ds and their shortcuts:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)
		self.list = wx.ListBox(self, size=(720, 320))
		main.Add(self.list, 1, wx.EXPAND | wx.ALL, 6)
		grid = wx.GridSizer(0, 3, 4, 4)
		specs = []
		if allow_run:
			specs.append(("&Run command", self.on_run))
		specs += [("&Change shortcut...", self.on_change), ("Re&move shortcut", self.on_remove), ("Reset &this command", self.on_reset), ("Reset &all to defaults", self.on_reset_all)]
		self.run_button = None
		for label, handler in specs:
			b = wx.Button(self, label=label)
			b.Bind(wx.EVT_BUTTON, handler)
			grid.Add(b, 0, wx.EXPAND)
			if handler == self.on_run:
				self.run_button = b
		main.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
		main.Add(self.CreateStdDialogButtonSizer(wx.CLOSE), 0, wx.EXPAND | wx.ALL, 8)
		if self.run_button:
			self.run_button.SetDefault()
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE), id=wx.ID_CLOSE)
		self.filter.Bind(wx.EVT_TEXT, lambda e: self.refresh())
		self.filter.Bind(wx.EVT_KEY_DOWN, self._on_filter_key)
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_run if allow_run else self.on_change)
		ctxmenu.for_list(self.list, lambda: ctxmenu.buttons(grid))
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		self.refresh()
		logger.log("dialog: commands and shortcuts")
		focus_dialog(self, self.filter, "Commands and keyboard shortcuts")

	def _on_filter_key(self, evt):
		if evt.GetKeyCode() == wx.WXK_DOWN and self.shown:
			self.list.SetFocus()
			return
		evt.Skip()

	def _text(self, key):
		acc = self.frame.effective(key)
		return "%s: %s" % (self.frame.command_labels[key], acc if acc else "no shortcut")

	def refresh(self, keep=None):
		words = self.filter.GetValue().lower().split()
		self.shown = [k for k in self.frame.command_order if all(w in self._text(k).lower() for w in words)]
		self.list.Set([self._text(k) for k in self.shown])
		if self.shown:
			self.list.SetSelection(self.shown.index(keep) if keep in self.shown else 0)

	def _current(self):
		i = self.list.GetSelection()
		return self.shown[i] if i != wx.NOT_FOUND and i < len(self.shown) else None

	def on_run(self, evt):
		key = self._current()
		if key is None:
			return
		self.run_key = key
		self.EndModal(wx.ID_OK)

	def on_change(self, evt):
		key = self._current()
		if key is None:
			return
		label = self.frame.command_labels[key]
		v = ask(self, "Change shortcut", [{"key": "s", "label": "New shortcut for %s (for example Ctrl+Shift+X, Alt+Down or F7):" % label, "default": self.frame.effective(key)}],
			validator=lambda v: accel_problem(v["s"]))
		if v is None:
			return
		new = v["s"].strip()
		nk = accel_key(new)
		for other in self.frame.command_order:
			if other != key and accel_key(self.frame.effective(other)) == nk:
				if wx.MessageBox("%s is already used by %s. Move it to %s?" % (new, self.frame.command_labels[other], label), "Shortcut in use", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
					return
				self.frame.set_shortcut(other, "")
		self.frame.set_shortcut(key, new)
		self.refresh(key)
		self.list.SetFocus()
		ui.message("%s now has the shortcut %s" % (label, new))

	def on_remove(self, evt):
		key = self._current()
		if key is None:
			return
		self.frame.set_shortcut(key, "")
		self.refresh(key)
		self.list.SetFocus()
		ui.message("Shortcut removed")

	def on_reset(self, evt):
		key = self._current()
		if key is None:
			return
		default = self.frame.defaults.get(key, "")
		nk = accel_key(default)
		if nk is not None:
			for other in self.frame.command_order:
				if other != key and accel_key(self.frame.effective(other)) == nk:
					self.frame.set_shortcut(other, "")
		self.frame.set_shortcut(key, None)
		self.refresh(key)
		self.list.SetFocus()
		ui.message("Reset to %s" % (default or "no shortcut"))

	def on_reset_all(self, evt):
		if wx.MessageBox("Reset every shortcut to its default?", "Keyboard shortcuts", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		self.frame.reset_shortcuts()
		self.refresh()
		self.list.SetFocus()
		ui.message("All shortcuts reset")


# ------------------------------------------------------------------ user manual

def manual_dir():
	return os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual")


def manual_sections(md):
	"""Split the markdown manual into (level, title, body) sections."""
	secs = []
	cur = None
	for ln in md.split("\n"):
		m = re.match(r"^(#{1,3})\s+(.*)$", ln)
		if m:
			if cur:
				secs.append(cur)
			cur = [len(m.group(1)), m.group(2).strip(), []]
		elif cur:
			cur[2].append(ln)
	if cur:
		secs.append(cur)
	out = []
	for level, title, body in secs:
		text = "\n".join(body).strip()
		text = re.sub(r"\*\*|`", "", text)
		out.append((level, title, text))
	return out


class ManualDialog(wx.Dialog):
	"""The user manual as a tree of sections with the text of the selected section beside it."""

	def __init__(self, parent):
		super().__init__(parent, title="User manual")
		path = os.path.join(manual_dir(), "manual.md")
		try:
			with open(path, encoding="utf-8") as fh:
				md = fh.read()
		except OSError:
			md = "# Manual\n\n## The user manual file was not found\n\nExpected at %s" % path
		self.sections = [x for x in manual_sections(md) if x[0] >= 2]
		self.items = []
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label="&Search the manual (Enter finds the next match):"), 0, wx.ALL, 6)
		self.search = wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER)
		main.Add(self.search, 0, wx.EXPAND | wx.ALL, 6)
		body = wx.BoxSizer(wx.HORIZONTAL)
		left = wx.BoxSizer(wx.VERTICAL)
		left.Add(wx.StaticText(self, label="&Contents:"), 0, wx.BOTTOM, 4)
		self.tree = wx.TreeCtrl(self, style=wx.TR_HIDE_ROOT | wx.TR_HAS_BUTTONS | wx.TR_LINES_AT_ROOT | wx.TR_SINGLE, size=(330, 430))
		left.Add(self.tree, 1, wx.EXPAND)
		right = wx.BoxSizer(wx.VERTICAL)
		right.Add(wx.StaticText(self, label="Section &text:"), 0, wx.BOTTOM, 4)
		self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(560, 430))
		right.Add(self.text, 1, wx.EXPAND)
		body.Add(left, 0, wx.EXPAND | wx.RIGHT, 8)
		body.Add(right, 1, wx.EXPAND)
		main.Add(body, 1, wx.EXPAND | wx.ALL, 6)
		main.Add(self.CreateStdDialogButtonSizer(wx.CLOSE), 0, wx.EXPAND | wx.ALL, 8)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE), id=wx.ID_CLOSE)
		root = self.tree.AddRoot("Manual")
		parent_item = root
		for i, (level, title, _text) in enumerate(self.sections):
			item = self.tree.AppendItem(root if level == 2 else parent_item, title)
			self.tree.SetItemData(item, i)
			self.items.append(item)
			if level == 2:
				parent_item = item
		self.tree.Bind(wx.EVT_TREE_SEL_CHANGED, self.on_select)
		self.tree.Bind(wx.EVT_TREE_ITEM_ACTIVATED, lambda e: self.text.SetFocus())
		self.search.Bind(wx.EVT_TEXT_ENTER, self.on_search)
		ctxmenu.bind(self.tree, lambda: [("&Read This Section\tEnter", self.text.SetFocus),
			("&Copy This Section", lambda: ctxmenu.copy(self.text.GetValue())), ("&Search the Manual", self.search.SetFocus)])
		ctxmenu.for_text(self.text, lambda: [("Back to the C&ontents", self.tree.SetFocus), ("Search the &Manual", self.search.SetFocus)])
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		if self.items:
			self.tree.SelectItem(self.items[0])
		logger.log("dialog: user manual")
		focus_dialog(self, self.tree, "User manual. Use the arrow keys in the contents, Tab to read the text.")

	def on_select(self, evt):
		# Windows sends a last selection event while the window is being destroyed
		if not self or not self.tree or self.IsBeingDeleted() or not evt.GetItem().IsOk():
			return
		i = self.tree.GetItemData(evt.GetItem())
		if i is None:
			return
		level, title, text = self.sections[i]
		self.text.SetValue("%s\n\n%s" % (title, text or "See the sections inside this one."))
		self.text.SetInsertionPoint(0)

	def on_search(self, evt):
		needle = self.search.GetValue().strip().lower()
		if not needle:
			return
		cur = self.tree.GetItemData(self.tree.GetSelection()) if self.tree.GetSelection().IsOk() else -1
		n = len(self.sections)
		for step in range(1, n + 1):
			j = (cur + step) % n
			level, title, text = self.sections[j]
			if needle in title.lower() or needle in text.lower():
				self.tree.SelectItem(self.items[j])
				self.tree.EnsureVisible(self.items[j])
				ui.message("Found in %s" % title)
				return
		ui.message("Not found: %s" % needle)


def show_manual(parent):
	dlg = ManualDialog(parent)
	try:
		dlg.ShowModal()
	finally:
		dlg.Destroy()


# ------------------------------------------------------------------ package manager

def package_options_dialog(parent, name, current, loaded=False):
	"""Let the user pick the options of package ``name`` from lists. ``current``: the options in the
	document now. Returns the new option list, or None if cancelled."""
	specs = package_options.specs(name)
	values, other = package_options.read_options(name, list(current))
	fields = []
	if loaded:
		fields.append({"type": "info", "label": "%s is loaded now%s. Your choices change that line." % (name, (" with " + pkgedit.join_options(current)) if current else " without options")})
	else:
		fields.append({"type": "info", "label": "%s is not loaded yet. OK adds it to the preamble with these options." % name})
	for i, (sp, v) in enumerate(zip(specs, values)):
		key = "o%d" % i
		if sp[0] == "flag":
			fields.append({"key": key, "type": "check", "label": "%s (%s)" % (sp[2], sp[1]), "default": v})
		elif sp[0] == "choice":
			fields.append({"key": key, "type": "choice", "label": sp[1] + ":", "choices": [lab + (" (%s)" % w if w else "") for w, lab in sp[2]], "default": v})
		else:
			fields.append({"key": key, "type": "combo", "label": "%s (%s=):" % (sp[2], sp[1]), "choices": list(sp[3]), "default": v})
	if not specs:
		fields.append({"type": "info", "label": "No options in the list. Type them below if needed."})
	fields.append({"key": "other", "label": "&Other options, separated by commas:", "default": ", ".join(other)})
	hint = package_options.SETUP_HINTS.get(name)
	if hint:
		fields.append({"type": "info", "label": hint})
	v = ask_tabs(parent, "Options of the package %s" % name, [("Options of %s" % name, fields)], ok_label="&OK")
	if v is None:
		return None
	vals = [v["o%d" % i] for i in range(len(specs))]
	return package_options.write_options(name, vals, pkgedit.split_options(v["other"]))


class PackageManagerDialog(wx.Dialog):
	"""List of LaTeX packages: add \\usepackage lines, check what is installed, install and update."""

	def __init__(self, frame):
		super().__init__(frame, title="LaTeX packages")
		self.frame = frame
		self.cfg = frame.plugin.cfg
		self.info = builder.package_system(self.cfg)
		self.uses = frame.package_uses()
		self.used = list(self.uses.keys())
		self.status = {}
		self.mpm = None
		self.busy = False
		self.alive = True
		self.last_log = ""
		self.views = ["Common LaTeX packages", "Packages used in this document or project", "Only installed packages", "Only packages that are not installed"]
		if self.info["mpm"]:
			self.views.append("All MiKTeX packages (names only)")
		main = wx.BoxSizer(wx.VERTICAL)
		main.Add(wx.StaticText(self, label="&Show:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
		self.view = wx.Choice(self, choices=self.views)
		self.view.SetSelection(0)
		main.Add(self.view, 0, wx.EXPAND | wx.ALL, 6)
		main.Add(wx.StaticText(self, label="&Filter (type part of a name or description):"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
		self.filter = wx.TextCtrl(self)
		main.Add(self.filter, 0, wx.EXPAND | wx.ALL, 6)
		main.Add(wx.StaticText(self, label="&Packages:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 8)
		self.list = wx.ListBox(self, size=(760, 300))
		main.Add(self.list, 1, wx.EXPAND | wx.ALL, 6)
		grid = wx.GridSizer(0, 3, 4, 4)
		self.buttons = {}
		for key, label, handler in (
			("add", "&Add to document", self.on_add),
			("opts", "Add or change &options...", self.on_add_options),
			("remove", "Re&move from document", self.on_remove),
			("byname", "Add a package by &name...", self.on_by_name),
			("install", "&Install", self.on_install),
			("details", "&Details", self.on_details),
			("update", "&Update all packages", self.on_update),
			("refresh", "&Refresh status", self.on_refresh),
		):
			b = wx.Button(self, label=label)
			b.Bind(wx.EVT_BUTTON, handler)
			grid.Add(b, 0, wx.EXPAND)
			self.buttons[key] = b
		main.Add(grid, 0, wx.EXPAND | wx.ALL, 6)
		main.Add(self.CreateStdDialogButtonSizer(wx.CLOSE), 0, wx.EXPAND | wx.ALL, 8)
		self.buttons["add"].SetDefault()
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_BUTTON, self.on_close, id=wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self.on_close)
		self.view.Bind(wx.EVT_CHOICE, self.on_view)
		self.filter.Bind(wx.EVT_TEXT, lambda e: self.refresh())
		self.filter.Bind(wx.EVT_KEY_DOWN, self._filter_key)
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_add)
		ctxmenu.for_list(self.list, lambda: ctxmenu.buttons(grid))
		self.SetSizerAndFit(main)
		self.CentreOnScreen()
		self.refresh()
		logger.log("dialog: LaTeX packages (%s)" % (self.info["kind"] or "no TeX system found"))
		focus_dialog(self, self.list, "LaTeX packages. Checking which are installed.")
		self.start_status_check()

	def on_close(self, evt):
		self.alive = False
		self.EndModal(wx.ID_CLOSE)

	def _filter_key(self, evt):
		if evt.GetKeyCode() == wx.WXK_DOWN:
			self.list.SetFocus()
			return
		evt.Skip()

	# ---- data
	def _status_text(self, name):
		st = self.status.get(name)
		return "installed" if st else ("not installed" if st is False else "status unknown")

	def _use_text(self, name):
		u = self.uses.get(name)
		if u is None:
			return ""
		return ", in use%s (line %d)" % ((" with " + pkgedit.join_options(u.options)) if u.options else "", u.line + 1)

	def _reload_uses(self):
		self.uses = self.frame.package_uses()
		self.used = list(self.uses.keys())

	def _entries(self):
		mode = self.view.GetSelection()
		words = self.filter.GetValue().lower().split()
		out = []
		if self.views[mode].startswith("All MiKTeX"):
			for name, inst in (self.mpm or []):
				text = "%s, %s" % (name, "installed" if inst else ("not installed" if inst is False else "status unknown"))
				if all(w in text.lower() for w in words):
					out.append((text, name))
			return out
		cat = list(packages_catalog.CATALOG)
		known = set(n for n, _c, _d in cat)
		for u in self.used:
			if u not in known:
				cat.append((u, "Used in your document", "Not in the common list"))
		for name, category, desc in cat:
			in_use = name in self.used
			st = self.status.get(name)
			if mode == 1 and not in_use:
				continue
			if mode == 2 and not st:
				continue
			if mode == 3 and st is not False:
				continue
			text = "%s: %s. %s. %s%s" % (name, desc, category, self._status_text(name), self._use_text(name))
			if all(w in text.lower() for w in words):
				out.append((text, name))
		return out

	def refresh(self, keep=None):
		self.entries = self._entries()
		self.list.Set([t for t, _n in self.entries])
		if self.entries:
			idx = [n for _t, n in self.entries].index(keep) if keep in [n for _t, n in self.entries] else 0
			self.list.SetSelection(idx)

	def current(self):
		i = self.list.GetSelection()
		return self.entries[i][1] if i != wx.NOT_FOUND and i < len(self.entries) else None

	def on_view(self, evt):
		if self.views[self.view.GetSelection()].startswith("All MiKTeX") and self.mpm is None:
			self.run_bg("Loading the list of all MiKTeX packages. This can take a minute.",
				lambda: builder.mpm_package_list(self.cfg, self.info),
				self._mpm_loaded)
			return
		self.refresh()
		ui.message("%d packages shown" % len(self.entries))

	def _mpm_loaded(self, result):
		self.mpm = result or []
		for n, inst in self.mpm:
			if inst is not None:
				self.status[n] = inst
		self.refresh()
		ui.message("%d MiKTeX packages loaded" % len(self.mpm))

	# ---- background work
	def run_bg(self, start_message, func, done):
		if self.busy:
			ui.message("Please wait, another operation is still running")
			return
		self.busy = True
		ui.message(start_message)
		logger.log("packages: %s" % start_message)

		def worker():
			try:
				result = func()
			except Exception:
				logger.exc("package operation failed")
				result = None
			wx.CallAfter(self._finish, done, result)

		threading.Thread(target=worker, daemon=True).start()

	def _finish(self, done, result):
		self.busy = False
		if not self.alive:
			return
		try:
			done(result)
		except Exception:
			logger.exc("package operation callback failed")

	def start_status_check(self):
		names = [n for n, _c, _d in packages_catalog.CATALOG] + [u for u in self.used if u not in packages_catalog.BY_NAME]

		def done(found):
			if found is None:
				ui.message("The installed packages cannot be checked because kpsewhich was not found.")
				return
			for n in names:
				self.status[n] = n.lower() in found
			self.refresh(self.current())
			ui.message("Installed packages checked: %d of %d are installed." % (sum(1 for n in names if self.status.get(n)), len(names)))

		self.run_bg("Checking which packages are installed.", lambda: builder.installed_styles(names, self.cfg, self.info), done)

	def on_refresh(self, evt):
		self._reload_uses()
		self.start_status_check()

	# ---- actions
	def _in_all_view(self):
		return self.views[self.view.GetSelection()].startswith("All MiKTeX")

	def on_add(self, evt):
		name = self.current()
		if not name:
			return
		if self._in_all_view():
			ui.message("In this view only Install is available. Use the common packages list to add a use package line.")
			return
		ui.message(self.frame.add_package(name, ""))
		self._reload_uses()
		self.refresh(name)

	def on_add_options(self, evt):
		name = self.current()
		if not name or self._in_all_view():
			return
		self._choose_options(name)

	def _choose_options(self, name):
		u = self.uses.get(name)
		opts = package_options_dialog(self, name, u.options if u else [], loaded=u is not None)
		if opts is None:
			return
		ui.message(self.frame.set_package(name, opts))
		self._reload_uses()
		self.refresh(name)

	def on_remove(self, evt):
		name = self.current()
		if not name or self._in_all_view():
			return
		if name not in self.uses:
			ui.message("%s is not loaded in this document" % name)
			return
		if wx.MessageBox("Remove the loading of %s from the preamble? Ctrl+Z in the editor brings it back." % name, "Remove package", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		ui.message(self.frame.remove_package(name))
		self._reload_uses()
		self.refresh(name)

	def on_by_name(self, evt):
		v = ask(self, "Add a package by name", [{"key": "n", "label": "Package &name (for example tikz or titlesec):", "default": ""}],
			validator=lambda v: None if re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*$", v["n"].strip()) else "Type the name of one package, made of letters, digits, - and . only.")
		if v is None:
			return
		self._choose_options(v["n"].strip())

	def on_install(self, evt):
		name = self.current()
		if not name:
			return
		if not self.info["kind"]:
			ui.message("No LaTeX system was found. Install MiKTeX first.")
			return
		mpm_mode = self._in_all_view()

		def done(result):
			ok, log = result if result else (False, "The installation failed.")
			logger.log("install %s: ok=%s" % (name, ok))
			self.status[name] = True if ok else self.status.get(name)
			self.refresh(name)
			ui.message("%s is installed." % name if ok else "%s could not be installed. Choose Details to read the output." % name)
			self.last_log = log

		self.run_bg("Installing %s. This may take a while." % name, lambda: builder.install_package(name, self.cfg, mpm_mode, self.info), done)

	def on_details(self, evt):
		name = self.current()
		if not name:
			return
		cat = packages_catalog.BY_NAME.get(name)
		lines = ["Package: %s" % name]
		if cat:
			lines += ["What it does: %s" % cat[2], "Group: %s" % cat[1]]
		lines.append("Status: %s" % self._status_text(name))
		u = self.uses.get(name)
		lines.append("In use in this document or project: %s" % (("yes, line %d: %s" % (u.line + 1, pkgedit.command(name, u.options))) if u else "no"))
		if package_options.has_options(name):
			lines.append("Options you can choose from a list: %s" % ", ".join(sp[1] if sp[0] != "choice" else sp[1].lower() for sp in package_options.specs(name)))
		if name in package_options.SETUP_HINTS:
			lines.append(package_options.SETUP_HINTS[name])
		lines.append("")
		lines.append("To use it, choose Add to document. A line \\usepackage{%s} is added to the preamble. Add or change options lets you pick its options from lists." % name)
		if self.status.get(name) is False:
			lines.append("It is not installed. MiKTeX installs missing packages automatically the first time you build, or choose Install now.")
		log = self.last_log
		if log:
			lines += ["", "Output of the last installation:", log[-3000:]]
		show_text(self, "Package %s" % name, "\n".join(lines))

	def on_update(self, evt):
		if not self.info["kind"]:
			ui.message("No LaTeX system was found.")
			return
		if wx.MessageBox("Update all installed packages? This can take several minutes and needs an internet connection.", "Update packages", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return

		def done(result):
			ok, log = result if result else (False, "The update failed.")
			self.last_log = log
			ui.message("Packages updated." if ok else "The update reported a problem. Choose Details to read the output.")
			self.start_status_check()

		self.run_bg("Updating all packages. Please wait.", lambda: builder.update_packages(self.cfg, self.info), done)


