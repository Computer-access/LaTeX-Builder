# -*- coding: utf-8 -*-
"""Focus and second start: files from a second start open in the running window (also after a dialog
closes), and coming back to the window puts the focus in the editor or the workspace list."""
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_focus")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
sys.path.insert(0, os.path.dirname(HERE))

import wx  # noqa: E402
import app  # noqa: E402
from latexBuilder import editor  # noqa: E402

spoken = []
editor.ui.message = lambda text, *a, **k: spoken.append(str(text))
wxapp = wx.App(False)
host = app.Host()
frame = editor.EditorFrame(host)
frame.Show()
frame.IsActive = lambda: True  # no window manager in a test run
work = tempfile.mkdtemp(prefix="lbfocus", dir=HERE)
a = os.path.join(work, "a.tex")
io.open(a, "w", encoding="utf-8").write("\\documentclass{article}\n\\begin{document}\nA\n\\end{document}\n")
fails = []


def check(cond, what):
	if not cond:
		fails.append(what)


def pump(n=20):
	for _ in range(n):
		wx.SafeYield()


# a second start with a file
frame.open_from_elsewhere([a])
pump()
check(len(frame.docs) == 1 and editor.same(frame.docs[0].path, a), "file from a second start not opened")
# a second start without files
spoken.clear()
frame.open_from_elsewhere([])
check("LaTeX Builder is already open" in spoken, "no message for a second start without files")
# while a dialog is open (window disabled) the file waits
b = os.path.join(work, "b.tex")
io.open(b, "w", encoding="utf-8").write("B\n")
frame.Disable()
frame.open_from_elsewhere([b])
pump()
check(len(frame.docs) == 1, "file opened while a dialog was open")
frame.Enable()
wx.CallLater(1500, wxapp.ExitMainLoop)
wxapp.MainLoop()  # the waiting file opens from a timer
check(len(frame.docs) == 2, "waiting file not opened after the dialog closed")
# focus restore: editor visible, focus on the bare frame
frame._show(0, announce=False)
frame.SetFocus()
frame._restore_focus()
check(wx.Window.FindFocus() is frame.tc, "focus not back in the editor, but on %r" % wx.Window.FindFocus())
# focus restore: workspace visible
frame.show_workspace(announce=False)
frame.SetFocus()
frame._restore_focus()
check(wx.Window.FindFocus() is frame.workspace.list, "focus not back in the workspace list")
# focus on a visible control is left alone
btn = [bt for bt, _w in frame.workspace.buttons if bt.IsShown()][0]
btn.SetFocus()
frame._restore_focus()
check(wx.Window.FindFocus() is btn, "focus taken from a visible button")
for d in frame.docs:
	d.modified = False
frame.tc.DiscardEdits()
frame.Destroy()
wxapp.Destroy()
shutil.rmtree(work, ignore_errors=True)
shutil.rmtree(SANDBOX, ignore_errors=True)
print("\n".join("FAIL: " + f for f in fails))
print("RESULT:", "ALL OK" if not fails else "%d failure(s)" % len(fails))
