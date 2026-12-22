# -*- coding: utf-8 -*-
"""MiKTeX or Pandoc not installed: the build says which program is missing, the dialog offers to install it, to open its
download page or to choose where it is, and the startup question can be turned off. winget itself is not run."""
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_mt")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)
os.chdir(APP)
import wx  # noqa
import ui  # noqa
import app  # noqa
from latexBuilder import builder, dialogs, editor, logger  # noqa

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda t, *a, **k: spoken.append(str(t))
fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what, flush=True)
	if not c:
		fails.append(what)


wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
check(frame.plugin.cfg.get("ask_missing_tools") is True, "asking is on by default")

# ---- the build result names the missing program
nowhere = tempfile.mkdtemp(prefix="lbmt", dir=HERE)
real_which = shutil.which
builder.shutil.which = lambda name, *a, **k: None
real_dirs = builder._candidate_dirs
builder._candidate_dirs = lambda name: []
cfg = {"latex_dir": nowhere, "pandoc_path": ""}
check(builder.missing_tools(cfg) == ["latex", "pandoc"], "both programs missing: %s" % builder.missing_tools(cfg))
doc = os.path.join(nowhere, "a.tex")
with open(doc, "w") as f:
	f.write("\\documentclass{article}\n\\begin{document}\nx\n\\end{document}\n")
r = builder.BuildResult() if hasattr(builder, "BuildResult") else None
check(r is not None and r.missing == "", "BuildResult has 'missing'")
check(builder.winget_exe() == "" or os.name == "nt", "no winget outside Windows")
# never run the real winget here: it would uninstall and reinstall the Pandoc of this computer
real_winget_exe = builder.winget_exe
builder.winget_exe = lambda: ""
ok, log = builder.winget_install("pandoc")
builder.winget_exe = real_winget_exe
check(not ok and "winget" in log, "install without winget says so: " + log)

# ---- the dialog text and buttons
t = dialogs.missing_tool_text("latex", True, at_start=True)
check("MiKTeX was not found" in t and "licence" in t and "https://miktex.org/download" in t and "without it" in t, "MiKTeX text")
t = dialogs.missing_tool_text("pandoc", False)
check("Downloads folder" in t and "pandoc.org" in t, "Pandoc text without winget")
for key, can in (("latex", True), ("pandoc", False)):
	d = dialogs.MissingToolDialog(frame, key, can, at_start=True)
	labels = [c.GetLabel() for c in d.GetChildren() if isinstance(c, (wx.Button, wx.CheckBox))]
	letters = [re.search(r"&(\w)", l).group(1).lower() for l in labels if "&" in l]
	check(len(letters) == len(set(letters)), "%s dialog access keys differ: %s" % (key, labels))
	check("&Install now" in labels, "%s dialog: Install now also without winget (LaTeX Builder downloads it)" % key)
	check(d.ask_again.GetValue(), "%s dialog: ask at start ticked" % key)
	d.Destroy()

# ---- what the editor does with each choice
answers = []
dialogs.missing_tool_dialog = lambda parent, key, can, at_start=False: answers.pop(0)
opened = []
editor.wx.LaunchDefaultBrowser = lambda url: opened.append(url)
installs = []
frame.install_tool = lambda key: installs.append(key)
frame.plugin.cfg["latex_dir"] = nowhere
frame.plugin.cfg["pandoc_path"] = ""

answers[:] = [("page", True)]
frame.offer_missing_tools()
check(opened == ["https://miktex.org/download"] and not answers, "download page opened, then it stops")

answers[:] = [("later", True), ("install", True)]
frame.offer_missing_tools()
check(installs == ["pandoc"], "Not now for MiKTeX, then Install for Pandoc")

answers[:] = [("later", False)]
frame.offer_missing_tools(at_start=True)
check(frame.plugin.cfg["ask_missing_tools"] is False and not answers, "unticking stops the question at start")

# choose a folder that has the program
bindir = tempfile.mkdtemp(prefix="lbbin", dir=HERE)
exe = os.path.join(bindir, "pdflatex.exe" if os.name == "nt" else "pdflatex")
with open(exe, "w") as f:
	f.write("#!/bin/sh\n")
os.chmod(exe, 0o755)


class FakeDirDialog(object):
	def __init__(self, *a, **k):
		pass

	def ShowModal(self):
		return wx.ID_OK

	def GetPath(self):
		return bindir

	def Destroy(self):
		pass


real_dd = editor.wx.DirDialog
editor.wx.DirDialog = FakeDirDialog
answers[:] = [("folder", True)]
frame.offer_missing_tool("latex")
check(frame.plugin.cfg["latex_dir"] == bindir and builder.tool_found("latex", frame.plugin.cfg), "chosen folder saved")
check(any("MiKTeX found" in s for s in spoken), "says it was found")
editor.wx.DirDialog = real_dd

# the end of an install
shown = []
dialogs.show_text = lambda parent, title, text, caret_end=False: shown.append((title, text))
frame.IsActive = lambda: True
frame._install_done("latex", True, "Successfully installed")
check(any("MiKTeX is installed" in s for s in spoken), "found after install")
frame._install_done("pandoc", False, "No package found")
check(shown and "could not be installed" in shown[-1][1] and "pandoc.org" in shown[-1][1], "failure shows the log and the page")

# a failed build offers the dialog
res = builder.BuildResult()
res.message = "Pandoc was not found."
res.missing = "pandoc"
offered = []
frame.offer_missing_tool = lambda key, at_start=False: offered.append(key)
frame.building = True
frame._build_done(res, {})
for _ in range(5):
	wx.SafeYield()
	time.sleep(0.05)
check(offered == ["pandoc"], "a build without Pandoc offers to install it")

# the Preferences check box and the menu command
check("tools:install miktex or pandoc when missing..." in frame.handlers, "Tools menu command")

builder.shutil.which = real_which
builder._candidate_dirs = real_dirs
shutil.rmtree(nowhere, ignore_errors=True)
shutil.rmtree(bindir, ignore_errors=True)
shutil.rmtree(SANDBOX, ignore_errors=True)
frame.Destroy()
print("FAILED: %d" % len(fails) if fails else "ALL OK")
