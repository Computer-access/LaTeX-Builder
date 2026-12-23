# -*- coding: utf-8 -*-
"""The editor ideas taken from AccessWord: whole Indian letters on Left/Right and Backspace, Alt+Down/Up repeating
the last kind of jump, the Elements list; and installing MiKTeX or Pandoc without winget (nothing is downloaded:
the download and the installer are replaced)."""
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_el")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)
os.chdir(APP)
import wx  # noqa
import ui  # noqa
import app  # noqa
from latexBuilder import builder, dialogs, editor, letters, logger, texparse  # noqa

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda t, *a, **k: spoken.append(str(t))
fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what, flush=True)
	if not c:
		fails.append(what)


# ---- letters, without the window
t = "ಕಾರ್ಯ ಕ್ಷೇತ್ರ ab"
check(letters.letter_end(t, 0) == 2, "ಕಾ is one letter")
check(letters.letter_end(t, 2) == 5, "ರ್ಯ is one letter (conjunct)")
check(letters.letter_start(t, 4) == 2, "start of ರ್ಯ")
check(letters.arrow(t, 0, True) == (2, "ರ್ಯ"), "Right from ಕಾ goes to ರ್ಯ and says it: %r" % (letters.arrow(t, 0, True),))
check(letters.arrow(t, 2, False) == (0, "ಕಾ"), "Left goes back to ಕಾ and says it")
check(letters.arrow("ab", 0, True) is None, "plain letters are left to the editor")
check(letters.arrow("ಕಾ\nx", 2, True) is None, "line ends are left to the editor")
check(letters.backspace("ಕಾ", 2) == "ಆ", "Backspace in ಕಾ: %r" % letters.backspace("ಕಾ", 2))
check(letters.backspace("ರ್ಯ", 3) == "ಯ", "Backspace in ರ್ಯ")
check(letters.backspace("ಕಂ", 2) == "ಅಂ", "Backspace in ಕಂ")
check(letters.backspace("कि", 2) == "इ", "Backspace in कि (Devanagari)")
check(letters.backspace("ab", 2) is None, "Backspace in plain text says nothing")
check(letters.sign_word("\u0ccd") == "halant", "virama is halant")

# ---- the kinds of jumps
lines = ["\\begin{table}[h]", "x \\includegraphics[width=1cm]{a}", "\\begin{verse}", "\\begin{longtable}{ll}", "% \\begin{table}"]
check(texparse.find_kind_lines(lines, "table") == [0, 3], "tables found")
check(texparse.find_kind_lines(lines, "figure") == [1], "figures found")
check(texparse.find_kind_lines(lines, "verse") == [2], "verses found")

# ---- winget package list (no network)
yaml = """PackageIdentifier: MiKTeX.MiKTeX
InstallerType: exe
Installers:
- Architecture: x64
  Scope: user
  InstallerUrl: https://miktex.org/download/x/basic-miktex-1.0-x64.exe
  InstallerSha256: AB12
  InstallerSwitches:
    Custom: --private
- Architecture: x64
  Scope: machine
  InstallerUrl: https://miktex.org/download/x/basic-miktex-1.0-x64.exe
  InstallerSha256: AB12
ManifestType: installer
"""
inst = builder.parse_installers(yaml)
check(len(inst) == 2 and inst[0]["InstallerType"] == "exe" and inst[0]["InstallerSha256"] == "AB12", "installer list read: %s" % inst)
check(builder.pick_installer("latex", inst)["Scope"] == "user", "the installer for this user only is chosen")
bad = [dict(inst[0], InstallerUrl="https://example.com/basic-miktex.exe")]
check(builder.pick_installer("latex", bad) is None, "a download from another site is refused")
check(builder.install_args("latex", "a.exe") == ["a.exe", "--unattended", "--private"], "MiKTeX for this user, no questions")
check(builder.install_args("pandoc", "p.msi")[:4] == ["msiexec", "/i", "p.msi", "/passive"], "Pandoc msi with progress only")

# a wrong SHA-256 is not run
real_latest, real_dl, real_popen = builder.latest_installer, builder.download_file, builder.subprocess.Popen
ran = []
builder.latest_installer = lambda key: ("9.9", "https://github.com/jgm/pandoc/releases/download/9.9/p.msi", "aa")
builder.download_file = lambda url, dest, job=None, progress=None: "bb"
builder.subprocess.Popen = lambda *a, **k: ran.append(a)
ok, log = builder.direct_install("pandoc")
check(not ok and "SHA-256 differs" in log and not ran, "a file that does not match is not run")


class FakeProc(object):
	returncode = 0

	def communicate(self, timeout=None):
		return b"done", b""


builder.download_file = lambda url, dest, job=None, progress=None: "aa"
builder.subprocess.Popen = lambda args, **k: (ran.append(args), FakeProc())[1]
steps = []
ok, log = builder.direct_install("pandoc", progress=lambda d, t: steps.append(d))
check(ok and ran and ran[-1][0] == "msiexec" and -1 in steps, "matching file is installed: %s" % log)

# ---- the window
wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
frame.Show()
frame.new_doc("\\section{One}\nಕಾರ್ಯ\n\\begin{table}\nx\n\\end{table}\n\\section{Two}\n\\begin{table}\ny\n\\end{table}\n", announce=False)
wx.SafeYield()


class Key(object):
	def __init__(self, code, shift=False):
		self.code, self.shift, self.skipped = code, shift, False

	def GetKeyCode(self):
		return self.code

	def ControlDown(self):
		return False

	def AltDown(self):
		return False

	def ShiftDown(self):
		return self.shift

	def MetaDown(self):
		return False

	def Skip(self):
		self.skipped = True


frame._goto_line(1)
start = frame.tc.GetInsertionPoint()
spoken[:] = []
k = Key(wx.WXK_RIGHT)
frame._on_editor_key(k)
check(not k.skipped and frame.tc.GetInsertionPoint() == start + 2 and spoken[-1:] == ["ರ್ಯ"], "Right over ಕಾ says ರ್ಯ (%r)" % spoken)
k = Key(wx.WXK_RIGHT, shift=True)
frame._on_editor_key(k)
check(k.skipped, "Shift+Right is left to the editor")
frame.plugin.cfg["whole_letters"] = False
k = Key(wx.WXK_LEFT)
frame._on_editor_key(k)
check(k.skipped, "turned off in Preferences: Left is left to the editor")
frame.plugin.cfg["whole_letters"] = True

# NVDA refused TOM (nvdatom): it says whole letters itself, the app only moves; Backspace waits for its caret timeout
check(frame.tc._tom_guard is not None, "the editor has the TOM guard")
frame.tc._tom_guard.hidden = True
frame._goto_line(1)
start = frame.tc.GetInsertionPoint()
spoken[:] = []
frame._on_editor_key(Key(wx.WXK_RIGHT))
check(frame.tc.GetInsertionPoint() == start + 2 and not spoken, "NVDA reading letters: Right moves over ka and the app says nothing (%r)" % spoken)
k = Key(wx.WXK_BACK)
frame._on_editor_key(k)
check(not k.skipped and frame.tc.GetRange(start, start + 2) == "\u0c95\u0cbe" and not spoken, "NVDA reading letters: Backspace waits")
t0 = time.time()
while getattr(frame, "_backspace_wait", None) and time.time() - t0 < 2:
	wx.GetApp().Yield(True)
	time.sleep(0.005)
waited = (time.time() - t0) * 1000
check(frame.tc.GetRange(start, start + 2) == "\u0c95\u0cb0" and spoken[-1:] == ["\u0c86"] and 100 <= waited < 600,
	  "NVDA reading letters: the sign goes after %d ms and aa is said (%r %r)" % (waited, spoken, frame.tc.GetRange(start, start + 6)))
frame.tc.Undo()
frame.tc.SetInsertionPoint(start + 2)
spoken[:] = []
frame._on_editor_key(Key(wx.WXK_BACK))
frame._on_editor_key(Key(wx.WXK_END))
check(not frame._backspace_wait and frame.tc.GetRange(start, start + 2) == "\u0c95\u0cb0" and spoken[:1] == ["\u0c86"],
	  "NVDA reading letters: the next key removes the waiting sign first (%r)" % spoken)
frame.tc._tom_guard.hidden = False

# Alt+Down repeats the last kind of jump
frame._goto_line(0)
spoken[:] = []
frame.nav_same_kind(False)
check(spoken and spoken[-1].startswith("Section 2") or "Two" in spoken[-1], "Alt+Down at first: next heading (%r)" % spoken[-1:])
frame._goto_line(0)
frame.nav_kind("table", False)
check(frame._cur_line() == 2, "Next Table")
frame.nav_same_kind(False)
check(frame._cur_line() == 6, "Alt+Down then goes to the next table (line %d)" % (frame._cur_line() + 1))
frame.nav_same_kind(True)
check(frame._cur_line() == 2, "Alt+Up goes back to the table before")

# Elements list
got = []
real_choose = dialogs.choose
dialogs.choose = lambda parent, title, items, **k: (got.append(items), items[-1][1])[1]
frame.on_elements(None)
names = [i[0].split(":")[0] for i in got[0]]
check(names == ["Heading", "Table", "Heading", "Table"], "Elements list in line order: %s" % names)
check(frame.nav_last == "table" and frame._cur_line() == 6, "going to a table from the list makes Alt+Down go to tables")
dialogs.choose = real_choose

# menu
for key in ("navigate:elements list...", "navigate:next heading", "navigate:next heading only"):
	check(key in frame.handlers, "menu command %s" % key)
check(frame.effective("navigate:next heading") == "Alt+Down", "Alt+Down kept")

# installing without winget
real_winget = builder.winget_exe
builder.winget_exe = lambda: ""
calls = []
builder.direct_install = lambda key, job=None, progress=None: (calls.append(key), (False, "no network"))[1]
done = []
frame._install_done = lambda key, ok, log: done.append((key, ok, log))
frame.install_tool("pandoc")
for _ in range(40):
	wx.SafeYield()
	time.sleep(0.05)
	if done:
		break
check(calls == ["pandoc"] and done and not done[0][1], "without winget the installer is downloaded: %s" % done)

builder.winget_exe = lambda: "winget.exe"
builder.winget_install = lambda key, job=None: (False, "winget failed")
calls[:] = []
done[:] = []
frame.install_tool("latex")
for _ in range(40):
	wx.SafeYield()
	time.sleep(0.05)
	if done:
		break
check(calls == ["latex"] and "winget failed" in done[0][2], "when winget fails the installer is downloaded")

builder.winget_exe = real_winget
builder.latest_installer, builder.download_file, builder.subprocess.Popen = real_latest, real_dl, real_popen
for d in frame.docs:
	d.modified = False
frame.tc.DiscardEdits()
frame.Destroy()
shutil.rmtree(SANDBOX, ignore_errors=True)
print("FAILED: %d" % len(fails) if fails else "ALL OK")
