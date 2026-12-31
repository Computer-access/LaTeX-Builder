# -*- coding: utf-8 -*-
"""The menus of the Applications key, Shift+F10 and the right click: opens each one with real keys and clicks,
reads its lines and its place, and chooses some."""
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_menus")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import menuprobe  # noqa: E402

menuprobe.orLeaveOut()

import wx  # noqa: E402
import app  # noqa: E402
from latexBuilder import ctxmenu, dialogs, editor  # noqa: E402

spoken, copied, fails = [], [], []
editor.ui.message = lambda text, *a, **k: spoken.append(str(text))
ctxmenu.copy = copied.append
wxapp = wx.App(False)
frame = editor.EditorFrame(app.Host())
frame.Show()
work = tempfile.mkdtemp(prefix="lbmenu", dir=HERE)
path = os.path.join(work, "a.tex")
io.open(path, "w", encoding="utf-8").write(
	"\\documentclass{article}\n\\begin{document}\n\\section{One}\nText.\\footnote{first} More.\\footnote{second}\n\\end{document}\n")


def check(cond, what):
	print(("ok   " if cond else "FAIL ") + what, flush=True)
	if not cond:
		fails.append(what)


class Host:
	"""What the footnote window asks of the editor."""
	text = io.open(path, encoding="utf-8").read()

	def get_text(self):
		return self.text


def steps():
	yield 1.0
	wx.TheClipboard.Open()
	wx.TheClipboard.SetData(wx.TextDataObject("text to paste"))
	wx.TheClipboard.Close()
	frame.Raise()
	three = menuprobe.threeWays
	yield from three(check, "workspace", frame.workspace.list, ["Open", "New document", "Open file"])
	frame.open_from_elsewhere([path])
	yield 0.8
	tc = frame.tc
	tc.SetInsertionPoint(tc.GetValue().replace("\r\n", "\n").index("Text."))
	yield from three(check, "text", tc, ["Paste", "Select All", "Go to Definition", "Toggle Comment", "Insert", "Read Line",
		"Current Position", "Check Document", "Build"])
	menu = yield from menuprobe.openMenu("apps")
	insert = next((sub for t, _on, sub in menu.lines if menuprobe.clean(t) == "Insert"), None)
	check(insert and len(insert) >= 9 and all(sub for _t, _on, sub in insert[:9]), "Insert has its groups: %r" % (insert and len(insert)))
	tc.SelectAll()
	menu = yield from menuprobe.openMenu("shift+f10")
	check(menu is not None and menu.has("Cut", "Copy"), "with a selection, Cut and Copy: %r" % menu)
	tc.SetInsertionPoint(tc.GetValue().replace("\r\n", "\n").index("Text."))
	before = tc.GetValue()
	yield from menuprobe.openMenu("apps", choose="Toggle Comment")
	yield 0.2
	check(tc.GetValue() != before and "%" in tc.GetValue(), "Toggle Comment in the menu comments the line")
	frame.show_workspace()
	yield 0.3
	yield from three(check, "workspace with a recent file", frame.workspace.list, ["Open", "Remove from list", "Copy This Line"])

	dlg = dialogs.NotesDialog(frame, Host())
	dlg.Show()
	yield 0.4
	yield from three(check, "footnotes", dlg.list, ["Change text", "Go to", "New note", "Delete", "Copy This Line"])
	yield from menuprobe.openMenu("click", dlg.list.ClientToScreen(wx.Point(30, 26)))
	check(dlg.list.GetSelection() == 1, "a right click selects the line under the pointer")
	yield from menuprobe.openMenu("apps", choose="Copy This Line")
	check(copied and "second" in copied[-1], "Copy This Line: %r" % copied[-1:])
	dlg.Destroy()

	dlg = dialogs.CommandsDialog(frame)
	dlg.Show()
	yield 0.4
	yield from three(check, "commands", dlg.list, ["Run command", "Change shortcut", "Copy This Line"])
	dlg.Destroy()

	dlg = dialogs.FilterListDialog(frame, "Choose", [("one", 1), ("two", 2), ("three", 3)])
	dlg.Show()
	yield 0.4
	yield from three(check, "a list to choose from", dlg.list, ["OK", "Copy This Line", "Copy All the Lines"])
	dlg.Destroy()

	dlg = dialogs.ManualDialog(frame)
	dlg.Show()
	yield 0.5
	yield from three(check, "manual, contents", dlg.tree, ["Read This Section", "Search the Manual"])
	yield from three(check, "manual, text", dlg.text, ["Copy All the Text", "Select All", "Back to the Contents"])
	dlg.Destroy()


def done(error):
	if error:
		print(error, flush=True)
		fails.append("stopped with an error")
	shutil.rmtree(work, ignore_errors=True)
	shutil.rmtree(SANDBOX, ignore_errors=True)
	print("FAILED: %d" % len(fails) if fails else "ALL OK", flush=True)
	os._exit(1 if fails else 0)


wx.CallLater(200, lambda: menuprobe.run(steps(), done))
wx.CallLater(240000, lambda: done("the time ran out"))
wxapp.MainLoop()
