# -*- coding: utf-8 -*-
"""Run every menu command in every life-cycle state; every dialog answers Cancel. Reports commands that fail."""
import io
import os
import shutil
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_lc")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
sys.path.insert(0, APP)
os.chdir(APP)

import wx  # noqa: E402
import ui  # noqa: E402
import app  # noqa: E402
from latexBuilder import dialogs, editor, logger  # noqa: E402

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda text, *a, **k: spoken.append(str(text))
failures = []
orig_exc = logger.exc


def rec_exc(msg=""):
	failures.append((STATE[0], msg, traceback.format_exc()))
	orig_exc(msg)


logger.exc = editor.logger.exc = rec_exc
# every modal answer is Cancel / No
for _c in (wx.Dialog, wx.FileDialog, wx.DirDialog, wx.FontDialog, wx.ColourDialog, wx.TextEntryDialog, wx.SingleChoiceDialog, wx.MessageDialog):
	_c.ShowModal = lambda self: wx.ID_CANCEL
wx.GetTextFromUser = lambda *a, **k: ""
wx.MessageBox = lambda *a, **k: wx.NO
editor.wx.MessageBox = dialogs.wx.MessageBox = wx.MessageBox
os.startfile = lambda *a, **k: None
STATE = ["start"]

work = tempfile.mkdtemp(prefix="lblc", dir=HERE)
main = os.path.join(work, "book.tex")
io.open(main, "w", encoding="utf-8", newline="\n").write("% !TEX program = xelatex\n\\documentclass{book}\n\\usepackage{fontspec}\n\\setmainfont[Script=Kannada]{Nirmala UI}\n\\begin{document}\n\\chapter{ಒಂದು}\n\\input{ch1}\n\\end{document}\n")
part = os.path.join(work, "ch1.tex")
io.open(part, "w", encoding="utf-8", newline="\n").write("\\section{ಪಠ್ಯ}\nText $x$ \\footnote{n} \\label{a} \\ref{a}\n")
plain = os.path.join(work, "notes.tex")
io.open(plain, "w", encoding="utf-8", newline="\n").write("Just text, no preamble.\n")
outside = os.path.join(tempfile.mkdtemp(prefix="lbout", dir=HERE), "other.tex")
io.open(outside, "w", encoding="utf-8", newline="\n").write("\\documentclass{article}\n\\begin{document}\nHi\n\\end{document}\n")

wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
frame.CreateStatusBar()
# the Page Preview builds when there is no PDF yet: gui_preview.py tests it
SKIP = {"file:exit", "build:build pdf now", "build:build word document now", "build:build again",
	"build:page preview (see the pages and change the page setup)..."}


def close_all():
	for d in frame.docs:
		d.modified = False
	try:
		frame.tc.DiscardEdits()
	except Exception:
		pass
	frame.on_close_all(None)
	if frame.project:
		frame.on_project_close(None)
	for d in frame.docs:
		d.modified = False


STATES = [
	("nothing open", lambda: None),
	("plain file, no preamble", lambda: frame.open_path(plain)),
	("main file, no project", lambda: frame.open_path(outside)),
	("project, workspace only", lambda: frame.set_project(main, announce=False)),
	("project, part file open", lambda: (frame.set_project(main, announce=False), frame.open_path(part))),
	("project + file from outside", lambda: (frame.set_project(main, announce=False), frame.open_path(outside))),
	("new untitled document", lambda: frame.new_doc("", announce=False)),
]
SLOW = {"tools:check the installation (latex, pandoc, fonts)", "tools:update all packages...", "insert:packages"}


def run_all(state, setup):
	STATE[0] = state
	n = 0
	for key in list(frame.command_order):
		if key in SKIP or (key in SLOW and state != "nothing open"):
			continue
		close_all()
		setup()
		h = frame.handlers.get(key)
		open(os.path.join(HERE, "lc_progress.txt"), "w").write(state + " | " + key)
		try:
			h(None)
		except Exception:
			failures.append((state, key, traceback.format_exc()))
		n += 1
		wx.SafeYield()
	print("%-28s %d commands" % (state, n), flush=True)


try:
	for state, setup in STATES:
		run_all(state, setup)
except Exception:
	failures.append(("driver", "", traceback.format_exc()))
seen = set()
for state, what, tb in failures:
	sig = (what, tb.strip().splitlines()[-1])
	if sig in seen:
		continue
	seen.add(sig)
	print("\n### FAIL in %s: %s\n%s" % (state, what, "\n".join(tb.strip().splitlines()[-6:])))
close_all()
frame.Destroy()
wxapp.Destroy()
print("RESULT:", "ALL OK" if not failures else "%d failure(s)" % len(seen))
