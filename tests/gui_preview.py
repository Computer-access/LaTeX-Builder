# -*- coding: utf-8 -*-
"""Page Preview and Check Installation: the installation check does not stop the window; the preview builds the PDF
when there is none, shows its pages and their text, and Update writes the page setup and builds again.
Builds a tiny three-page document twice with pdflatex."""
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_pv")
WORK = os.path.join(HERE, "lbpreview")
for d in (SANDBOX, WORK):
	shutil.rmtree(d, ignore_errors=True)
	os.makedirs(d)
os.environ["APPDATA"] = SANDBOX
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)
os.chdir(APP)
import wx  # noqa
import ui  # noqa
import app  # noqa
from latexBuilder import builder, dialogs, editor, logger, preview  # noqa

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = preview.ui.message = lambda t, *a, **k: spoken.append(str(t))
fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what, flush=True)
	if not c:
		fails.append(what)


def pump(cond, seconds):
	end = time.time() + seconds
	while time.time() < end and not cond():
		wx.GetApp().Yield(True)  # SafeYield would disable the window, as if a dialog were open
		time.sleep(0.05)
	return cond()


# ---- pieces without the window
check(preview.first_words("one two three", 2) == "one two ...", "first words of a page")
o = {"paper": "a4paper", "margin_all": "2.5cm", "use_geometry": False}
q = preview.quick_options(o, {"margin_all": "3cm"})
check(q["margin_all"] == "3cm" and q["use_geometry"], "a margin change turns the page size on")
q = preview.quick_options(o, {"margin_all": "2.5cm", "fontsize": "12"})
check(not q["use_geometry"], "the text size alone leaves the page size as it was")

wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
frame.Show()
frame.plugin.cfg["check_first"] = False
wx.SafeYield()

# ---- Check Installation answers at once and shows the report when it is ready
shown = []
real_show_text = dialogs.show_text
dialogs.show_text = lambda parent, title, text, caret_end=False: shown.append((title, text))
t0 = time.time()
frame.on_installation(None)
check(time.time() - t0 < 0.5, "Check Installation returns at once (%.2f s)" % (time.time() - t0))
frame.on_installation(None)
check(spoken[-1].startswith("Still checking"), "a second press while checking says so")
check(pump(lambda: shown, 60), "the installation report opens when it is ready %r" % spoken[-2:])
check(shown and shown[0][0] == "Installation" and "pdflatex" in shown[0][1], "the report lists the programs")
check(shown and "Unknown option" not in shown[0][1], "makeindex is not asked for a version it does not have")
dialogs.show_text = real_show_text

# ---- a document of three pages
main = os.path.join(WORK, "book.tex")
with open(main, "w", encoding="utf-8") as f:
	f.write("\\documentclass[12pt]{article}\n\\usepackage[a4paper,margin=2.5cm]{geometry}\n\\begin{document}\nFirst page\n\\newpage\nSecond page\n\\newpage\nThird page\n\\end{document}\n")
frame.open_path(main)
wx.SafeYield()
check(frame._preview_pdf() is None, "no PDF yet")

opened = []
real_show = preview.show
preview.show = lambda parent, ed, pdf, opts, note="": (opened.append((pdf, opts, note)), wx.ID_CLOSE)[1]
frame.on_page_preview()
check(frame.building, "with no PDF the preview builds it first")
check(pump(lambda: opened, 180), "the preview opens after the build")
pdf = opened[0][0] if opened else ""
check(os.path.isfile(pdf), "the PDF exists: %s" % pdf)
check(frame._preview_pdf() == pdf, "the PDF is found again")
check(not frame._preview_stale(pdf), "the PDF is up to date")
frame.tc.AppendText("\n% changed")
check(frame._preview_stale(pdf), "after a change the pages are older than the text")
frame.on_page_preview()
check(len(opened) == 2 and "older" in opened[1][2], "the preview says the pages are old: %r" % (opened[-1][2] if opened else ""))
preview.show = real_show

# ---- the window itself
dlg = preview.PreviewDialog(frame, frame, pdf, opened[0][1])
dlg.Show()
check(pump(lambda: dlg.proc is None and len(dlg.grid.files) == 3 and dlg.texts_ready, 60), "three page pictures are drawn (%d)" % len(dlg.grid.files))
check(any(x.startswith("Page Preview. 3 pages") for x in spoken), "the preview says how many pages")
check(dlg.list.GetCount() == 3 and dlg.list.GetString(1).startswith("Page 2 of 3: Second"), "the list of pages: %r" % dlg.list.GetString(1))
dlg.list.SetSelection(2)
dlg._list_select(None)
check("Third" in dlg.text.GetValue() and dlg.grid.selected == 2, "choosing page 3 shows its text and marks its picture")
dlg._grid_select(0)
check(dlg.list.GetSelection() == 0 and "First" in dlg.text.GetValue(), "a click on a picture chooses it in the list")
dlg._grid_activate(0)
check(dlg.grid.per_row == 1, "a double click shows one page large")
dlg._grid_activate(0)
check(dlg.grid.per_row == 4, "and again the pages side by side")
check("page" in dlg.status.GetLabel(), "the line above the pages says how many: %r" % dlg.status.GetLabel())

# access keys
labels = []
for w in [dlg] + list(dlg.GetChildren()) + [c for b in dlg.GetChildren() if isinstance(b, wx.StaticBox) for c in b.GetChildren()]:
	if isinstance(w, (wx.StaticText, wx.Button, wx.CheckBox)):
		labels.append(w.GetLabel())
keys = [m.group(1).lower() for l in labels for m in [re.search(r"&(\w)", l)] if m]
check(len(keys) == len(set(keys)) and len(keys) >= 20, "access keys are unique (%d): %s" % (len(keys), "".join(sorted(keys))))

# wrong values are refused before anything is written
dlg.c["margin_all"].SetValue("40cm")
check(dlg.problem() and "larger than the paper" in dlg.problem(), "margins larger than the paper are refused: %r" % dlg.problem())
dlg.c["margin_all"].SetValue("abc")
check(bool(dlg.problem()), "a margin that is not a length is refused")
# a ready-made setup fills in the boxes
dlg.preset.SetSelection([l for l, _v in preview.pagesetup.PRESETS].index(next(l for l, _v in preview.pagesetup.PRESETS if l.startswith("Large print"))))
dlg._fill(None)
check(dlg.c["fontsize"].GetStringSelection() == "17" and dlg.c["margin_all"].GetValue() == "2cm", "Large print fills in 17 points and 2 cm")

# Update writes the page setup and builds again
dlg.c["fontsize"].SetSelection(preview.projmod.FONT_SIZES.index("11"))
dlg.c["margin_all"].SetValue("4cm")
dlg._update(None)
check(dlg.updating and frame.building, "Update builds again")
check(pump(lambda: not dlg.updating, 180), "the build ends")
texts = []
for root, _d, files in os.walk(WORK):
	for n in files:
		if n.endswith(".tex"):
			with open(os.path.join(root, n), encoding="utf-8") as f:
				texts.append(f.read())
allt = "\n".join(texts)
check("4cm" in allt and "11pt" in allt, "the new margins and text size are written into the document")
check(pump(lambda: dlg.proc is None and len(dlg.grid.files) == 3 and dlg.texts_ready, 60), "the new pages are drawn")
check(any(s.startswith("Pages updated: 3 pages") for s in spoken), "the update is spoken: %r" % spoken[-3:])
folders = list(dlg.folders)
dlg.cleanup()
dlg.Destroy()
check(pump(lambda: all(not os.path.exists(f) for f in folders), 5), "the page pictures are deleted when the preview closes")

check("build:page preview (see the pages and change the page setup)..." in frame.handlers, "Page Preview is in the Build menu")
check(frame.effective("build:page preview (see the pages and change the page setup)...") == "Shift+F7", "Page Preview is Shift+F7")

for d in frame.docs:
	d.modified = False
frame.tc.DiscardEdits()
frame.Destroy()
wx.SafeYield()
print("FAILED: %d" % len(fails) if fails else "ALL OK")
