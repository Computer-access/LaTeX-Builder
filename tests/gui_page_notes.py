# -*- coding: utf-8 -*-
"""Document Settings: tab order, mnemonics on each tab, ready-made page setups, the page description, font advice and
the checks on lengths; the footnote list and the footnote box; footnote tables in the Word file."""
import io
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_pn")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)
os.chdir(APP)
import wx  # noqa
import ui  # noqa
import app  # noqa
from latexBuilder import dialogs, editor, importer, logger, notes, pagesetup, pandocprep, project as P, snippets  # noqa

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda t, *a, **k: spoken.append(str(t))
boxes = []
dialogs.wx.MessageBox = lambda msg, *a, **k: (boxes.append(msg), wx.OK)[1]
shown = []
dialogs.show_text = lambda parent, title, text, caret_end=False: shown.append((title, text))
fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what, flush=True)
	if not c:
		fails.append(what)


wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)

# ---- the settings window
w = P.normalize_options({"documentclass": "report", "fontsize": "12"})
pages = [mk(w) for mk, _ap in dialogs.DOC_PAGES]
titles = [t for t, _f in pages]
check(titles == ["Language", "Fonts", "Page", "Page Numbers", "Margins", "Text Layout", "Title Page", "Contents",
	"Chapters", "Footnotes", "Endnotes", "Verses and Quotations", "Tables", "Packages"], "tab order: " + ", ".join(titles))
page_keys = [f.get("key") for f in dict(pages)["Page"]]
check(page_keys[0] == "documentclass" and page_keys[-1] == "_preset", "Page tab: kind of document first, ready-made setups last: %s" % page_keys)
check([f.get("key") for f in dict(pages)["Title Page"]][-1] == "titlepage_template", "Title Page tab: the design last")
dlg = dialogs.TabbedFormDialog(frame, "Document Settings", pages, ok_label="OK")
for i in range(dlg.book.GetPageCount()):
	page = dlg.book.GetPage(i)
	keys = []
	for c in page.GetChildren():
		m = re.search(r"&(\w)", c.GetLabel() if hasattr(c, "GetLabel") else "")
		if m and not isinstance(c, wx.StaticText) or (m and isinstance(c, wx.StaticText) and c.GetLabel().endswith(":")):
			keys.append(m.group(1).lower())
	dup = sorted(set(k for k in keys if keys.count(k) > 1))
	check(not dup, "no repeated access key on %s %s" % (dlg.book.GetPageText(i), dup))

# untouched values give back the same settings
o = dialogs._dialog_options(dlg, w)
check(P.build_preamble(o) == P.build_preamble(w), "opening and closing the window changes nothing")

# class follows two-sided printing
dlg.ctrls["documentclass"].SetSelection(P.CLASSES.index("book"))
dialogs._sync_twoside(dlg)
check(dlg.ctrls["twoside"].GetValue(), "choosing book ticks two-sided printing")
dlg.ctrls["documentclass"].SetSelection(P.CLASSES.index("article"))
dialogs._sync_twoside(dlg)
check(not dlg.ctrls["twoside"].GetValue(), "choosing article unticks it")

# ready-made page setups fill the boxes on several tabs
for i, (label, vals) in enumerate(pagesetup.PRESETS):
	dlg.ctrls["_preset"].SetSelection(i)
	dialogs._fill_preset(dlg)
	if not vals:
		continue
	o = dialogs._dialog_options(dlg, w)
	ok = all(str(o[k]) == str(v) or (k == "spacing" and float(o[k]) == float(v)) for k, v in vals.items())
	check(ok, "preset fills its settings: " + label[:40])
	lines, problems = pagesetup.page_summary(o)
	check(lines and not [p for p in problems if "larger" in p], "preset gives a usable page: " + label[:40])
	pre = P.build_preamble(o)
	check("\\usepackage[" in pre and "geometry" in pre, "preset writes geometry")

dlg.ctrls["_preset"].SetSelection(1)
dialogs._fill_preset(dlg)
dialogs._describe_page_button(w)(dlg)
check(shown and "Text area: 15 cm wide" in shown[-1][1], "Describe this page tells the text area of the thesis setup")
dialogs._font_advice_button(w)(dlg)
check(shown and shown[-1][0] == "Font and Size Advice" and "Text size" in shown[-1][1], "font advice opens")

# checks on typed lengths
v = dlg.values()
check(dialogs.doc_settings_problem(v, w, dlg) is None, "the thesis setup passes the checks")
dlg.ctrls["margin_left"].SetValue("2,5cm")
check("not a length" in (dialogs.doc_settings_problem(dlg.values(), w, dlg) or ""), "2,5cm is caught")
dlg.ctrls["margin_left"].SetValue("12cm")
dlg.ctrls["margin_right"].SetValue("12cm")
check("larger than the paper" in (dialogs.doc_settings_problem(dlg.values(), w, dlg) or ""), "margins wider than the paper are caught")
dlg.ctrls["margin_left"].SetValue("0.1\\paperwidth")
dlg.ctrls["margin_right"].SetValue("")
check(dialogs.doc_settings_problem(dlg.values(), w, dlg) is None, "a length with a command is let through")
dlg.Destroy()

# footnote size labels follow the text size
check(pagesetup.note_size_labels("12")[0][1].startswith("Default: small, 10 points"), "footnote size names the points")

# ---- book: one-sided or two-sided survives reading back
for two in (True, False):
	o = P.normalize_options({"documentclass": "book", "twoside": two})
	pre = P.build_preamble(o)
	back = importer.options_from_text(pre + "\n\\begin{document}\nx\n\\end{document}\n", "b.tex").options
	check(back["twoside"] == two and P.build_preamble(back) == pre, "book with two-sided %s reads back the same" % two)
back = importer.options_from_text("\\documentclass[12pt]{book}\n\\begin{document}\nx\n\\end{document}\n", "b.tex").options
check(back["twoside"], "a book without oneside reads as two-sided")

# ---- notes
text = "A\\footnote{one}. B\\footnote{two with a table \\begin{tabular}{|c|}x\\end{tabular}}. % \\footnote{gone}\nC\\endnote{three}."
ns = notes.find_notes(text)
check([n.kind for n in ns] == ["footnote", "footnote", "endnote"] and [n.number for n in ns] == [1, 2, 1], "notes are found and numbered")
check("has a table" in notes.describe(text, ns[1], notes=ns), "a note with a table says so")
check(notes.check_body("a {b") is not None and notes.check_body("a {b}") is None, "unbalanced braces are caught")
check(notes.note_at(ns, ns[1].open + 3) is ns[1], "the note at the cursor is found")

# ---- the footnote commands in the editor
work = tempfile.mkdtemp(prefix="lbpn", dir=HERE)
doc = os.path.join(work, "doc.tex")
io.open(doc, "w", encoding="utf-8", newline="\n").write(
	"\\documentclass{article}\n\\begin{document}\nFirst\\footnote{old text}. Second.\n\\end{document}\n")
try:
	accs = {}
	for k in frame.command_order:
		a = frame.effective(k)
		if a:
			accs.setdefault(a, []).append(frame.command_labels[k])
	dup = dict((a, l) for a, l in accs.items() if len(l) > 1)
	check(not dup, "no shortcut used twice %s" % dup)
	check(frame.effective("insert:noteedit") == "Alt+Shift+F8" and frame.effective("insert:noteslist") == "Alt+F8", "note shortcuts Alt+Shift+F8 and Alt+F8")

	frame.open_path(doc)
	t = frame._text()
	frame._set_sel_idx(t.index("old") + 2)
	seen = {}

	def fake_note(parent, body="", kind="footnote", title=None, choose_kind=False):
		seen["body"], seen["title"] = body, title
		return kind, "new text with a table\n\\begin{tabular}{|c|}\n\\hline\nx\\\\\n\\hline\n\\end{tabular}", [("array", "")]
	dialogs.note_text_dialog = fake_note
	frame.act_noteedit(snippets.BY_KEY["noteedit"])
	t = frame._text()
	check(seen.get("body") == "old text" and seen.get("title") == "Change Footnote 1", "the box shows the note at the cursor: %r" % seen)
	check("\\footnote{new text with a table\n\\begin{tabular}" in t and "old text" not in t, "the note text is replaced")
	check("\\usepackage{array}" in t, "the table's package is added")

	# a new footnote where the cursor is in no note
	t = frame._text()
	frame._set_sel_idx(t.index("Second") + 6)
	dialogs.note_text_dialog = lambda parent, body="", kind="footnote", title=None, choose_kind=False: ("footnote", "second note", [])
	frame.act_noteedit(snippets.BY_KEY["noteedit"])
	check("Second\\footnote{second note}." in frame._text(), "a new footnote is written at the cursor")

	# the list of notes
	host_ = frame._notes_host()
	nd = dialogs.NotesDialog(frame, host_, caret=frame._text().index("second note"))
	check(nd.list.GetCount() == 2 and nd.list.GetSelection() == 1, "the list shows both notes and selects the one at the cursor")
	check("has a table" in nd.list.GetString(0) and nd.list.GetString(0).startswith("Footnote 1, line 4, after \"First\" (has a table)"), "the list line: " + nd.list.GetString(0))
	dialogs.note_text_dialog = lambda parent, body="", kind="footnote", title=None, choose_kind=False: (kind, "changed in the list", [])
	nd.list.SetSelection(1)
	nd.on_edit(None)
	check("\\footnote{changed in the list}" in frame._text(), "Change text in the list changes the note")
	dialogs.wx.MessageBox = lambda *a, **k: (boxes.append("Q"), wx.YES)[1]
	nd.list.SetSelection(1)
	nd.on_delete(None)
	check("changed in the list" not in frame._text() and nd.list.GetCount() == 1, "Delete removes the note")
	nd.Destroy()
finally:
	shutil.rmtree(work, ignore_errors=True)

# ---- tables in footnotes reach the Word file whole
fixed = pandocprep.patch_notes('<w:footnote w:id="1"><w:p/><w:tbl></w:tbl></w:footnote><w:footnote w:id="2"><w:p/></w:footnote>')
check(fixed.count("<w:tbl></w:tbl><w:p>") == 1, "a paragraph follows a table that ends a note")

frame.Destroy()
shutil.rmtree(SANDBOX, ignore_errors=True)
print("FAILED: %d" % len(fails) if fails else "ALL OK")
sys.exit(1 if fails else 0)
