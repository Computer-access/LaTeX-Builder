# -*- coding: utf-8 -*-
"""The accessible LaTeX editor window.

When documents are open, the window shows the text of the current one in an ordinary edit field.
When none is open, or the user asks for it, it shows the workspace: the files of the open project,
or the recent files and projects. A project is a main .tex file (the one with \\documentclass).
"""

import os
import re
import sys
import threading
import time
import traceback
import uuid

import tones
import ui
import wx

from . import builder
from . import ctxmenu
from . import dialogs
from . import envdef
from . import importer
from . import indic
from . import letters
from . import lint
from . import notes as notesmod
from . import nvdatom
from . import logger
from . import pkgedit
from . import preview
from . import project as projmod
from . import recovery
from . import snippets
from . import structure
from . import templates
from . import texparse
from .snippets import CURSOR

from .version import VERSION  # the number is in latexBuilder\version.txt
WILDCARD = "TeX files (*.tex)|*.tex|All files (*.*)|*.*"
OPEN_WILDCARD = "TeX and related files (*.tex;*.bib;*.sty;*.cls;*.ltx)|*.tex;*.bib;*.sty;*.cls;*.ltx|All files (*.*)|*.*"
PROJ_WILDCARD = "Main .tex file, or a project of LaTeX Builder 1 (*.tex;*.texproj)|*.tex;*.texproj|All files (*.*)|*.*"
MAX_RECENT = 15

MENU_NAMES = {
	snippets.H: "&Sectioning",
	snippets.F: "Text &Formatting",
	snippets.A: "&Alignment",
	snippets.L: "&Lists and Quotations",
	snippets.N: "&Notes",
	snippets.D: "&Page and Document",
	snippets.R: "&References and Links",
	snippets.T: "Tables and Fi&gures",
	snippets.M: "&Mathematics",
}

ENVIRONMENTS = ["itemize", "enumerate", "description", "center", "flushleft", "flushright", "quote", "quotation", "verse",
	"verbatim", "abstract", "figure", "table", "tabular", "tabularx", "longtable", "equation", "equation*", "align", "align*",
	"gather", "multline", "minipage", "theorem", "lemma", "definition", "example", "remark", "proof", "lstlisting", "tcolorbox",
	"spacing", "titlepage", "thebibliography", "multicols", "landscape", "justify", "comment"]


def assign_mnemonics(labels):
	"""Give every label without an & an Alt+letter mnemonic that no other label in the list uses."""
	used = set()
	for l in labels:
		m = re.search(r"&(\w)", l)
		if m:
			used.add(m.group(1).lower())
	out = []
	for l in labels:
		if "&" in l:
			out.append(l)
			continue
		cands = [m.start() for m in re.finditer(r"\b[A-Za-z]", l)] + [i for i, c in enumerate(l) if c.isalpha()]
		pick = next((i for i in cands if l[i].lower() not in used), None)
		if pick is None:
			out.append(l)
			continue
		used.add(l[pick].lower())
		out.append(l[:pick] + "&" + l[pick:])
	return out


THEMES = dialogs.THEMES

TEXT_SYMBOLS = {"\\S", "\\P", "\\copyright", "\\textbullet", "\\dots", "--", "---"}


class Doc(object):
	def __init__(self, path=None, text="", modified=False):
		self.path = path
		self.text = text
		self.modified = modified
		self.caret = 0
		self.uid = uuid.uuid4().hex
		self.auto_text = None

	def name(self):
		return os.path.basename(self.path) if self.path else "Untitled"


class MainProject(object):
	"""The open project: a main .tex file."""

	def __init__(self, path):
		self.path = os.path.normpath(os.path.abspath(path))
		self.name = os.path.splitext(os.path.basename(self.path))[0]
		self.folder = os.path.dirname(self.path)


def same(a, b):
	return bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


# ------------------------------------------------------------------ the workspace panel

class Workspace(wx.Panel):
	"""Shown instead of the editor when no document is open (or on request)."""

	def __init__(self, frame):
		super().__init__(frame)
		self.frame = frame
		self.items = []  # (kind, data)
		s = wx.BoxSizer(wx.VERTICAL)
		self.title = wx.StaticText(self, label="")
		s.Add(self.title, 0, wx.ALL, 8)
		s.Add(wx.StaticText(self, label="Workspace:"), 0, wx.LEFT | wx.RIGHT, 8)
		self.list = wx.ListBox(self, size=(700, 300))
		s.Add(self.list, 1, wx.EXPAND | wx.ALL, 8)
		self.grid = wx.GridSizer(0, 4, 4, 4)
		self.buttons = []
		f = frame
		for label, handler, when in (
			("&Open", lambda e: f.ws_open(), "all"),
			("New &document", f.on_new, "all"),
			("New from te&mplate...", lambda e: f.act_newdoc(None), "all"),
			("Open fi&le...", f.on_open, "all"),
			("Open pro&ject...", f.on_project_open, "all"),
			("Ne&w project...", f.on_project_new, "none"),
			("&Remove from list", lambda e: f.ws_remove(), "none"),
			("&Add existing file...", f.on_project_add_existing, "project"),
			("Add ne&w file...", f.on_project_new_part, "project"),
			("&Remove from project", lambda e: f.ws_remove(), "project"),
			("Move up (Ctrl+Up)", lambda e: f.ws_move(-1), "project"),
			("Move down (Ctrl+Down)", lambda e: f.ws_move(1), "project"),
			("Build (F5)", lambda e: f.cmd_build(), "project"),
			("Check (F4)", lambda e: f.check_document(), "project"),
			("Document &settings...", f.on_doc_settings, "project"),
			("&Close project", f.on_project_close, "project"),
		):
			b = wx.Button(self, label=label)
			b.Bind(wx.EVT_BUTTON, lambda e, h=handler: f._guard(h, e))
			self.grid.Add(b, 0, wx.EXPAND)
			self.buttons.append((b, when))
		s.Add(self.grid, 0, wx.EXPAND | wx.ALL, 8)
		self.SetSizer(s)
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: f._guard(lambda _e: f.ws_open(), e))
		self.list.Bind(wx.EVT_KEY_DOWN, self.on_key)
		ctxmenu.for_list(self.list, lambda: ctxmenu.buttons(self.grid))

	def on_key(self, evt):
		k = evt.GetKeyCode()
		f = self.frame
		if k in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
			f._guard(lambda _e: f.ws_open(), None)
		elif k == wx.WXK_DELETE:
			f._guard(lambda _e: f.ws_remove(), None)
		elif k == wx.WXK_ESCAPE and f.docs:
			f._show(max(0, f.cur))
		elif evt.ControlDown() and k in (wx.WXK_UP, wx.WXK_DOWN) and f.project:
			f._guard(lambda _e: f.ws_move(-1 if k == wx.WXK_UP else 1), None)
		else:
			evt.Skip()

	def refresh(self, select=None):
		f = self.frame
		mode = "project" if f.project else "none"
		for b, when in self.buttons:
			b.Show(when == "all" or when == mode)
		self.items = []
		if f.project:
			entries = projmod.scan(f.project.path, f.read_text)
			for e in entries:
				self.items.append(("entry", e))
			n = len([e for e in entries if e.kind != "bib"])
			missing = len([e for e in entries if not e.exists])
			self.title.SetLabel("Project %s: %d file(s)%s. Main file %s." % (f.project.name, n, (", %d missing" % missing) if missing else "", f.project.path))
			labels = [e.label(f.project.folder) for e in entries]
		else:
			cfg = f.plugin.cfg
			for p in cfg.get("recent_projects", []):
				self.items.append(("project", p))
			for p in cfg.get("recent_files", []):
				self.items.append(("file", p))
			labels = []
			for kind, p in self.items:
				state = "" if os.path.exists(p) else ", not found"
				if kind == "project":
					labels.append("Project %s (%s%s)" % (os.path.splitext(os.path.basename(p))[0], os.path.dirname(p), state))
				else:
					labels.append("%s (%s%s)" % (os.path.basename(p), os.path.dirname(p), state))
			opened = len(f.docs)
			self.title.SetLabel("No project is open. %s" % (("%d document(s) are open; Escape returns to the editor. " % opened) if opened else "") +
				("Recent projects and files:" if self.items else "Press Ctrl+N for a new document or Ctrl+O to open one."))
		self.list.Set(labels)
		if labels:
			self.list.SetSelection(max(0, min(select or 0, len(labels) - 1)))
		self.Layout()

	def selected(self):
		i = self.list.GetSelection()
		if i == wx.NOT_FOUND or i >= len(self.items):
			return None, None
		return self.items[i]


# ------------------------------------------------------------------ the window

class EditorFrame(wx.Frame):
	def __init__(self, plugin):
		super().__init__(None, title="LaTeX Builder", size=(980, 720))
		self.plugin = plugin
		self.docs = []
		self.cur = -1
		self.project = None
		self.last_result = None
		self.last_output = None
		self.preview_dialog = None
		self.problems = []
		self.problems_title = ""
		self.building = False
		self.installing = ""  # "latex" or "pandoc" while winget installs it
		self.job = None
		self._tick = None
		self.find_text = ""
		self.find_case = False
		self._title_modified = False
		self._menus_dirty = False
		self._err_index = None
		self._pkg_busy = False
		self.command_labels = {}
		self.command_order = []
		self.defaults = {}
		self.handlers = {}
		self.timer = None
		self.ws_visible = True
		self._wrap_applied = bool(plugin.cfg.get("word_wrap", True))
		self._positions_dirty = False
		self._pending_open = []
		self._pending_note = False
		self.workspace = Workspace(self)
		self.tc = self._create_tc()
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(self.workspace, 1, wx.EXPAND)
		sizer.Add(self.tc, 1, wx.EXPAND)
		self.SetSizer(sizer)
		self.tc.Hide()
		self._build_menus()
		self.Bind(wx.EVT_MENU, self._flush_backspace_evt)  # bound last, so it runs first: a menu key ends a waiting Backspace
		self.Bind(wx.EVT_CLOSE, self._on_close)
		self.Bind(wx.EVT_ACTIVATE, self._on_activate)
		self._start_timer()
		self.CentreOnScreen()
		self.workspace.refresh()

	# ------------------------------------------------------------------ text control
	def _create_tc(self):
		style = wx.TE_MULTILINE | wx.TE_RICH2 | wx.TE_PROCESS_TAB | wx.TE_NOHIDESEL
		if not self.plugin.cfg.get("word_wrap", True):
			style |= wx.HSCROLL  # a horizontal scroll bar switches wrapping off
		tc = wx.TextCtrl(self, style=style)
		if sys.platform == "win32":
			tc.SetMaxLength(0)  # no 64 KB limit in the rich edit control
		tc.Bind(wx.EVT_TEXT, self._on_text)
		tc.Bind(wx.EVT_KEY_DOWN, self._on_editor_key)
		tc.Bind(wx.EVT_LEFT_DOWN, self._flush_backspace_evt)
		tc.Bind(wx.EVT_KILL_FOCUS, self._flush_backspace_evt)
		ctxmenu.bind(tc, self._editor_menu)
		tc._tom_guard = nvdatom.TomGuard(tc.GetHandle()) if self.plugin.cfg.get("whole_letters", True) else None
		return tc

	def _editor_menu(self):
		"""The menu of the Applications key, Shift+F10 and right click in the text: cut, copy and paste, and the
		commands about the place of the cursor, with their shortcuts."""
		self._flush_backspace()
		tc = self.tc
		start, end = tc.GetSelection()
		some = start != end

		def cmd(key):
			label = self.command_labels[key]
			return self._menu_entry(key, label.split(": ", 1)[1])

		insert = []
		for cat in snippets.CATEGORIES:
			title = "Insert " + MENU_NAMES[cat].replace("&", "") + ": "
			insert.append((MENU_NAMES[cat], [cmd(k) for k in self.command_order if self.command_labels[k].startswith(title)]))
		return [("Cu&t\tCtrl+X", tc.Cut, some), ("&Copy\tCtrl+C", tc.Copy, some), ("&Paste\tCtrl+V", tc.Paste, tc.CanPaste()),
			("Select &All\tCtrl+A", tc.SelectAll), None,
			cmd("edit:go to file, label or citation at the cursor"), cmd("edit:go to matching begin or end"),
			cmd("edit:select current environment"), cmd("edit:comment or uncomment lines (%)"), None,
			("&Insert", insert + [None, cmd("edit:insert environment...")]), None,
			cmd("view:read line as plain text"), cmd("view:read paragraph as plain text"), cmd("navigate:announce where i am"),
			cmd("navigate:elements list..."), None,
			cmd("build:check the document (without building)"), cmd("build:problems: errors and warnings"), cmd("build:build...")]

	def _menu_entry(self, key, label):
		acc = self.effective(key)
		return (label + ("\t" + acc if acc else ""), self.handlers[key])

	def _nvda_reads_letters(self):
		"""True when NVDA was refused TOM and so says whole letters itself (nvdatom)."""
		g = getattr(self.tc, "_tom_guard", None)
		return bool(g and g.hidden)

	# ------------------------------------------------------------------ whole letters (as in AccessWord)
	def _line_around(self):
		"""(text of the caret's line near the caret, caret offset in it, position of its first character) or None."""
		a, b = self.tc.GetSelection()
		if a != b:
			return None
		p = self.tc.GetInsertionPoint()
		last = self.tc.GetLastPosition()
		lo, hi = max(0, p - 40), min(last, p + 40)
		s = self.tc.GetRange(lo, hi)
		k = len(self.tc.GetRange(lo, p))
		i0 = s.rfind("\n", 0, k) + 1
		i1 = s.find("\n", k)
		if i1 < 0:
			i1 = len(s)
		return s[i0:i1], k - i0, p - (k - i0)

	def _on_editor_key(self, evt):
		code = evt.GetKeyCode()
		plain = not (evt.ControlDown() or evt.AltDown() or evt.ShiftDown() or evt.MetaDown())
		if getattr(self, "_backspace_passing", False):
			evt.Skip()  # the Backspace sent by _flush_backspace goes to the control itself
			return
		self._flush_backspace()
		try:
			if plain and code in (wx.WXK_LEFT, wx.WXK_RIGHT) and self.plugin.cfg.get("whole_letters", True):
				got = self._line_around()
				r = letters.arrow(got[0], got[1], code == wx.WXK_RIGHT) if got else None
				if r is not None:
					nc, say = r
					self.tc.SetInsertionPoint(got[2] + nc)
					if say and not self._nvda_reads_letters():
						ui.message(say)
					return
			if code == wx.WXK_BACK and not (evt.ControlDown() or evt.AltDown()) and self.plugin.cfg.get("whole_letters", True):
				got = self._line_around()
				say = letters.backspace(got[0], got[1]) if got else None
				if say and self._nvda_reads_letters():
					# NVDA would say the whole letter as removed; it says nothing when the caret has not
					# moved before its caret timeout, so the sign is removed just after that.
					p = self.tc.GetInsertionPoint()
					timer = threading.Timer(nvdatom.caret_timeout_ms() / 1000.0, lambda: wx.CallAfter(self._flush_backspace))
					timer.daemon = True
					self._backspace_wait = (p, say, timer)
					timer.start()
					return
				if say:
					wx.CallAfter(self._said_after_backspace, self.tc.GetInsertionPoint(), say)
		except Exception:
			logger.exc("whole letters")
		evt.Skip()

	def _flush_backspace(self):
		"""Removes the sign of a Backspace waiting for NVDA's caret timeout and says it."""
		w = getattr(self, "_backspace_wait", None)
		if not w:
			return
		self._backspace_wait = None
		p, say, later = w
		try:
			later.cancel()
			if self.tc.GetInsertionPoint() == p and p > 0:
				# a key, not Remove: the rich edit widens a selection inside a letter to the whole letter
				self._backspace_passing = True
				try:
					nvdatom.send_backspace(self.tc.GetHandle())
				finally:
					self._backspace_passing = False
				if self.tc.GetInsertionPoint() == p - 1:
					ui.message(say)
		except Exception:
			logger.exc("backspace in a letter")

	def _flush_backspace_evt(self, evt):
		self._flush_backspace()
		evt.Skip()

	def _said_after_backspace(self, p, say):
		try:
			if self.tc.GetInsertionPoint() == p - 1:
				ui.message(say)
		except Exception:
			pass

	def on_toggle_wrap(self, evt):
		self.set_wrap(not self.plugin.cfg.get("word_wrap", True))

	def set_wrap(self, value, announce=True):
		cfg = self.plugin.cfg
		cfg["word_wrap"] = bool(value)
		self.plugin.save_cfg()
		if self._wrap_applied == bool(value):
			return
		self._wrap_applied = bool(value)
		self._store()
		idx = self.cur
		old = self.tc
		self.tc = self._create_tc()
		sizer = self.GetSizer()
		sizer.Replace(old, self.tc)
		old.Destroy()
		self.cur = -1  # the new control is empty: do not store it over the document
		if idx >= 0 and not self.ws_visible:
			self._show(idx, announce=False)
		else:
			self.tc.Hide()
			if idx >= 0:
				self.cur = idx
				self.tc.ChangeValue(self.docs[idx].text)
				if self.docs[idx].modified:
					self.tc.MarkDirty()
		sizer.Layout()
		if announce:
			ui.message("Word wrap on." if value else "Word wrap off.")

	def focus_main(self):
		if self.ws_visible or self.cur < 0:
			self.workspace.list.SetFocus()
		else:
			self.tc.SetFocus()

	# ------------------------------------------------------------------ keeping the focus
	def _on_activate(self, evt):
		"""Coming back to the window (Alt+Tab, closing the PDF viewer or another program): the keyboard
		focus must be in the editor or the workspace list, not on the bare window or a hidden control."""
		evt.Skip()
		if evt.GetActive():
			wx.CallAfter(self._restore_focus)

	def _restore_focus(self):
		try:
			if not self or not self.IsActive() or not self.IsEnabled():
				return
			f = wx.Window.FindFocus()
			w = f
			while w is not None:
				if w is self:
					if f is not self and f.IsShownOnScreen():
						return  # already in a visible control of this window
					break
				if isinstance(w, wx.TopLevelWindow):
					return  # a dialog of ours has it
				w = w.GetParent()
			self.focus_main()
		except RuntimeError:
			pass  # the window is being closed

	def _bring_to_front(self):
		target = self
		for w in wx.GetTopLevelWindows():
			if isinstance(w, wx.Dialog) and w.IsShown() and w.IsModal():
				target = w
		try:
			if self.IsIconized():
				self.Iconize(False)
			self.Show()
			target.Raise()
			if sys.platform == "win32":
				import ctypes
				ctypes.windll.user32.SetForegroundWindow(target.GetHandle())
		except Exception:
			logger.exc("could not bring the window to the front")

	def open_from_elsewhere(self, paths):
		"""Files from a second start of the program (for example Open with in Explorer): open them here."""
		if not self:
			return
		logger.log("files from a second start: %s" % ", ".join(paths))
		self._pending_open.extend(paths)
		self._bring_to_front()
		if not paths:
			if self.IsEnabled():
				self.focus_main()
			ui.message("LaTeX Builder is already open")
			return
		self._open_pending()

	def _open_pending(self):
		if not self or not self._pending_open:
			return
		if not self.IsEnabled():
			# a dialog of this window is open: the files open when it is closed
			if not self._pending_note:
				self._pending_note = True
				ui.message("A dialog of LaTeX Builder is open. %s opens when you close it." % os.path.basename(self._pending_open[0]))
			wx.CallLater(700, self._open_pending)
			return
		self._pending_note = False
		paths, self._pending_open = self._pending_open, []
		for p in paths:
			try:
				if p.lower().endswith(".texproj"):
					self.load_legacy(p)
				else:
					self.open_path(p)
			except Exception:
				logger.exc("could not open %s" % p)
		self.focus_main()

	# ------------------------------------------------------------------ workspace and editor
	def show_workspace(self, announce=True, select=None):
		self._store()
		self.ws_visible = True
		self.tc.Hide()
		self.workspace.Show()
		self.workspace.refresh(select)
		self.Layout()
		self._update_title()
		self.workspace.list.SetFocus()
		if announce:
			if self.project:
				ui.message("Workspace. Project %s. %s" % (self.project.name, "Enter opens a file, Delete removes it from the project, Escape returns to the editor." if self.docs else "Enter opens a file."))
			else:
				ui.message("Workspace. %s" % ("Recent projects and files. Enter opens." if self.workspace.items else "No document is open. Ctrl+N makes a new one, Ctrl+O opens one."))

	def _show_editor(self):
		if self.ws_visible:
			self.ws_visible = False
			self.workspace.Hide()
			self.tc.Show()
			self.Layout()

	def on_workspace(self, evt):
		if self.ws_visible and self.docs:
			self._show(max(0, self.cur))
		else:
			self.show_workspace()

	def ws_open(self):
		kind, data = self.workspace.selected()
		if kind is None:
			ui.message("The list is empty")
			return
		if kind == "entry":
			if not data.exists:
				if data.kind != "bib" and wx.MessageBox("%s does not exist. Create it?" % data.path, "Workspace", wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES:
					os.makedirs(os.path.dirname(data.path), exist_ok=True)
					projmod.write_text_file(data.path, "")
				else:
					return
			self.open_path(data.path)
		elif kind == "project":
			if os.path.isfile(data):
				self.set_project(data)
			else:
				ui.message("This project was not found")
		else:
			if os.path.isfile(data):
				self.open_path(data)
			else:
				ui.message("This file was not found")

	def ws_remove(self):
		kind, data = self.workspace.selected()
		if kind is None:
			return
		idx = self.workspace.list.GetSelection()
		if kind == "entry":
			if data.kind == "main":
				ui.message("This is the main file. Use Close project instead")
				return
			if data.kind == "bib":
				ui.message("Bibliography files are removed by editing their \\bibliography or \\addbibresource line")
				return
			if wx.MessageBox("Remove the line that brings in %s from %s? The file itself is kept." % (data.name, os.path.basename(data.parent)),
					"Remove from project", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
				return
			ok = self._edit_text(data.parent, lambda t: projmod.remove_line_command(t, data.line, data.name))
			ui.message("%s removed from the project" % data.name if ok else "The line could not be found; edit %s by hand" % os.path.basename(data.parent))
		else:
			key = "recent_projects" if kind == "project" else "recent_files"
			lst = [p for p in self.plugin.cfg.get(key, []) if not same(p, data)]
			self.plugin.cfg[key] = lst
			self.plugin.save_cfg()
			ui.message("Removed from the list")
		self.workspace.refresh(idx)

	def ws_move(self, delta):
		kind, data = self.workspace.selected()
		if kind != "entry" or data.kind in ("main", "bib"):
			ui.message("Choose a part file to move")
			return
		sibs = [e for k, e in self.workspace.items if k == "entry" and e.kind not in ("main", "bib") and same(e.parent, data.parent)]
		i = next((k for k, e in enumerate(sibs) if same(e.path, data.path)), None)
		j = (i or 0) + delta
		if i is None or j < 0 or j >= len(sibs):
			ui.message("Cannot move further")
			return
		other = sibs[j]
		if other.line == data.line:
			ui.message("Both files are named on the same line; edit the line by hand")
			return
		self._edit_text(data.parent, lambda t: projmod.swap_lines(t, data.line, other.line))
		self.workspace.refresh()
		for n, (k, e) in enumerate(self.workspace.items):
			if k == "entry" and same(e.path, data.path):
				self.workspace.list.SetSelection(n)
		ui.message("%s moved %s" % (os.path.basename(data.path), "up" if delta < 0 else "down"))

	# ------------------------------------------------------------------ menus
	def effective(self, key):
		ov = self.plugin.cfg.get("shortcuts", {})
		if key in ov:
			return ov[key]
		acc = self.defaults.get(key, "")
		if acc and ov:
			# a shortcut the user gave to another command wins over a default (defaults change between versions)
			k = dialogs.accel_key(acc)
			if k is not None and any(other != key and v and dialogs.accel_key(v) == k for other, v in ov.items()):
				return ""
		return acc

	def set_shortcut(self, key, value):
		"""value: new accelerator text, "" for none, None to restore the default."""
		ov = self.plugin.cfg.setdefault("shortcuts", {})
		if value is None:
			ov.pop(key, None)
		else:
			ov[key] = value
		self._menus_dirty = True
		self.plugin.save_cfg()

	def reset_shortcuts(self):
		self.plugin.cfg["shortcuts"] = {}
		self._menus_dirty = True
		self.plugin.save_cfg()

	def on_commands(self, evt):
		dlg = dialogs.CommandsDialog(self)
		key = None
		try:
			dlg.ShowModal()
			key = dlg.run_key
		finally:
			dlg.Destroy()
		self._refresh_menus_if_needed()
		self.focus_main()
		if key and key in self.handlers:
			wx.CallAfter(self.handlers[key], None)

	def _refresh_menus_if_needed(self):
		if self._menus_dirty:
			self._menus_dirty = False
			self._build_menus()

	def rebuild_menus(self):
		self._build_menus()

	def _guard(self, handler, evt, name="command"):
		try:
			return handler(evt)
		except Exception:
			logger.exc("failed: %s" % name)
			ui.message("An error occurred. See Help, View Log.")

	def _item(self, menu, menu_title, label, handler, accel=None, key=None, doc=False):
		plain = label.replace("&", "")
		key = key or ("%s:%s" % (menu_title.replace("&", ""), plain)).lower()
		self.defaults[key] = accel or ""
		acc = self.effective(key)
		text = label if not acc else "%s\t%s" % (label, acc)
		item = menu.Append(wx.ID_ANY, text)
		full = "%s: %s" % (menu_title.replace("&", ""), plain)

		def safe(evt=None, h=handler, name=full, short=plain, needs=doc):
			try:
				logger.log("command: %s" % name)
				if needs:
					if self.cur < 0:
						ui.message("No document is open. Press Ctrl+N for a new document or Ctrl+O to open one.")
						return None
					if self.ws_visible:
						self._show(self.cur, announce=False)
				return h(evt)
			except Exception:
				logger.exc("command failed: %s" % name)
				ui.message("An error occurred in %s. See Help, View Log." % short)

		self.Bind(wx.EVT_MENU, safe, item)
		self.handlers[key] = safe
		self.command_labels[key] = full
		self.command_order.append(key)
		return item

	def _build_menus(self):
		self.command_labels, self.command_order, self.defaults, self.handlers = {}, [], {}, {}
		addon = getattr(self.plugin, "is_addon", True)
		mb = wx.MenuBar()

		# ---- File (names in the style of TeXstudio and other editors; key= keeps the shortcut of the old name)
		m = wx.Menu(); t = "&File"
		self._item(m, t, "&New", self.on_new, "Ctrl+N", key="file:new document")
		self._item(m, t, "New from &Template...", lambda e: self.act_newdoc(None), key="file:new document from template...")
		self._item(m, t, "&Open...", self.on_open, "Ctrl+O")
		self._item(m, t, "Open &Recent...", self.on_recent, "Ctrl+Shift+F12", key="file:recent files and projects...")
		self._item(m, t, "&Save", self.on_save, "Ctrl+S", doc=True)
		self._item(m, t, "Save &As...", self.on_save_as, "Ctrl+Shift+S", doc=True)
		self._item(m, t, "Save A&ll", self.on_save_all, "Alt+Shift+S", key="file:save all documents")
		self._item(m, t, "&Close", self.on_close_doc, "Ctrl+F4", key="file:close document", doc=True)
		self._item(m, t, "Close All", self.on_close_all, key="file:close all documents")
		m.AppendSeparator()
		self._item(m, t, "Next Doc&ument", lambda e: self.cycle_doc(1), "Ctrl+Tab")
		self._item(m, t, "&Previous Document", lambda e: self.cycle_doc(-1), "Ctrl+Shift+Tab")
		self._item(m, t, "&Document List...", self.on_doc_list, "Ctrl+Shift+D", key="file:open documents list...")
		self._item(m, t, "&Workspace", self.on_workspace, "Ctrl+F12", key="file:workspace (editor or file list)")
		m.AppendSeparator()
		self._item(m, t, "E&xit", lambda e: self.Close(), "Ctrl+Q")
		mb.Append(m, t)

		# ---- Edit
		m = wx.Menu(); t = "&Edit"
		self._item(m, t, "&Undo", lambda e: self.tc.Undo(), "Ctrl+Z", doc=True)
		self._item(m, t, "&Redo", self.on_redo, "Ctrl+Shift+Z", doc=True)
		m.AppendSeparator()
		self._item(m, t, "&Find...", self.on_find, "Ctrl+F", doc=True)
		self._item(m, t, "Find &Next", lambda e: self.find_again(False), "F3", doc=True)
		self._item(m, t, "Find Pre&vious", lambda e: self.find_again(True), "Shift+F3", doc=True)
		self._item(m, t, "Repl&ace...", self.on_replace, "Ctrl+H", doc=True)
		self._item(m, t, "Find in Pro&ject...", self.on_find_in_project, "Ctrl+Shift+F3", key="edit:find in all project files...")
		self._item(m, t, "&Go to Line...", self.on_goto, "Ctrl+G", doc=True)
		m.AppendSeparator()
		self._item(m, t, "&Toggle Comment", self.on_toggle_comment, "Ctrl+5", key="edit:comment or uncomment lines (%)", doc=True)
		self._item(m, t, "&Indent", lambda e: self.indent_lines(1), "Alt+Shift+Right", key="edit:indent lines", doc=True)
		self._item(m, t, "Unindent", lambda e: self.indent_lines(-1), "Alt+Shift+Left", key="edit:unindent lines", doc=True)
		self._item(m, t, "Go to &Matching Begin/End", self.on_match_env, "Ctrl+]", key="edit:go to matching begin or end", doc=True)
		self._item(m, t, "Select &Environment", self.on_select_env, "Ctrl+Shift+]", key="edit:select current environment", doc=True)
		self._item(m, t, "C&lose Environment", self.on_close_env, "Alt+Shift+E", key="edit:close the open environment", doc=True)
		self._item(m, t, "Go to &Definition", self.on_goto_definition, "F12", key="edit:go to file, label or citation at the cursor", doc=True)
		m.AppendSeparator()
		self._item(m, t, "&Command List...", self.on_commands, "Ctrl+Shift+C")
		mb.Append(m, t)

		# ---- Insert
		insert = wx.Menu(); t = "&Insert"
		by_cat = {}
		for sn in snippets.SNIPPETS:
			by_cat.setdefault(sn.category, []).append(sn)
		for cat in snippets.CATEGORIES:
			sub = wx.Menu()
			items = by_cat.get(cat, [])
			labels = [x.label for x in items]
			if cat == snippets.R:
				labels += ["Reference from List...", "Citation from List..."]
			mn = assign_mnemonics(labels)
			for sn, label in zip(items, mn):
				self._item(sub, "Insert " + MENU_NAMES[cat], label, lambda e, sn=sn: self.run_snippet(sn), sn.shortcut, key="insert:" + sn.key, doc=True)
			if cat == snippets.R:
				self._item(sub, "Insert " + MENU_NAMES[cat], mn[-2], self.on_insert_ref, "Alt+Shift+R", key="insert:reflist", doc=True)
				self._item(sub, "Insert " + MENU_NAMES[cat], mn[-1], self.on_insert_cite, "Alt+Shift+C", key="insert:citelist", doc=True)
			insert.AppendSubMenu(sub, MENU_NAMES[cat])
		insert.AppendSeparator()
		self._item(insert, t, "&Environment...", self.on_insert_env, "Alt+Shift+B", key="edit:insert environment...", doc=True)
		self._item(insert, t, "Ne&w Environment...", self.on_new_environment, "Alt+Shift+V", key="insert:new environment", doc=True)
		tp, ns = snippets.BY_KEY["titlepage"], snippets.BY_KEY["notesetup"]
		self._item(insert, t, "&Title Page...", lambda e: self.act_titlepage(None), tp.shortcut, key="insert:titlepage", doc=True)
		self._item(insert, t, "F&ootnote and Endnote Settings...", lambda e: self.act_notesetup(None), ns.shortcut, key="insert:notesetup", doc=True)
		mb.Append(insert, t)

		# ---- Navigate
		m = wx.Menu(); t = "&Navigate"
		# where am I and the lists first, then the jumps; Alt+Down/Up repeat the last kind of jump (as in AccessWord)
		nav = [
			("&Current Position", self.on_announce, "F2", "navigate:announce where i am"),
			("&Elements List...", self.on_elements, "Alt+F7", "navigate:elements list..."),
			("Document &Structure...", self.on_structure, None, "navigate:document structure list..."),
			("Labels...", self.on_labels, None, "navigate:labels list..."),
			None,
			("Next of the Same &Kind", lambda e: self.nav_same_kind(False), "Alt+Down", "navigate:next heading"),
			("Previous of the Same Kind", lambda e: self.nav_same_kind(True), "Alt+Up", "navigate:previous heading"),
			None,
			("&Next Heading", lambda e: self.nav_heading(False), None, "navigate:next heading only"),
			("&Previous Heading", lambda e: self.nav_heading(True), None, "navigate:previous heading only"),
			("Next Heading at Same &Level", lambda e: self.nav_heading(False, True), "Alt+Shift+Down", "navigate:next heading, same or higher level"),
			("Previous Heading at Same Level", lambda e: self.nav_heading(True, True), "Alt+Shift+Up", "navigate:previous heading, same or higher level"),
			("Next N&ote", lambda e: self.nav_kind("footnote", False), "F8", "navigate:next footnote or endnote"),
			("Previous Note", lambda e: self.nav_kind("footnote", True), "Shift+F8", "navigate:previous footnote or endnote"),
			("Next &Table", lambda e: self.nav_kind("table", False), None),
			("Previous Table", lambda e: self.nav_kind("table", True), None),
			("Next &Figure", lambda e: self.nav_kind("figure", False), None),
			("Previous Figure", lambda e: self.nav_kind("figure", True), None),
			("Next &Verse or Quotation", lambda e: self.nav_kind("verse", False), None),
			("Previous Verse or Quotation", lambda e: self.nav_kind("verse", True), None),
			("Next Envi&ronment", lambda e: self.nav_kind("environment", False), "F9", "navigate:next environment"),
			("Previous Environment", lambda e: self.nav_kind("environment", True), "Shift+F9", "navigate:previous environment"),
			("Next &Math", lambda e: self.nav_kind("math", False), None, "navigate:next math"),
			("Previous Math", lambda e: self.nav_kind("math", True), None, "navigate:previous math"),
			("Next Comment", lambda e: self.nav_kind("comment", False), None, "navigate:next comment"),
			("Previous Comment", lambda e: self.nav_kind("comment", True), None, "navigate:previous comment"),
		]
		labels = assign_mnemonics([x[0] for x in nav if x])
		for entry in nav:
			if entry is None:
				m.AppendSeparator()
				continue
			lab = labels.pop(0)
			self._item(m, t, lab, entry[1], entry[2], key=entry[3] if len(entry) > 3 else None, doc=True)
		mb.Append(m, t)

		# ---- View
		m = wx.Menu(); t = "&View"
		self._item(m, t, "Zoom &In", lambda e: self._zoom(2), "Alt+PgUp", key="view:increase text size")
		self._item(m, t, "Zoom &Out", lambda e: self._zoom(-2), "Alt+PgDn", key="view:decrease text size")
		self._item(m, t, "&Reset Zoom", lambda e: self._zoom(0), "Ctrl+0", key="view:reset text size")
		self._item(m, t, "&Word Wrap", self.on_toggle_wrap, key="view:toggle word wrap")
		self._item(m, t, "Editor &Font...", self.on_editor_font)
		self._item(m, t, "&Colour Theme...", self.on_theme)
		m.AppendSeparator()
		self._item(m, t, "Document S&tatistics", self.on_statistics, "Ctrl+F3", doc=True)
		self._item(m, t, "Read S&ection", self.on_read_section, "Ctrl+F8", key="view:read selection or section as plain text", doc=True)
		self._item(m, t, "Read &Paragraph", self.on_read_paragraph, "Ctrl+F9", key="view:read paragraph as plain text", doc=True)
		self._item(m, t, "Read &Line", self.on_read_line, "Ctrl+F7", key="view:read line as plain text", doc=True)
		mb.Append(m, t)

		# ---- Project
		m = wx.Menu(); t = "&Project"
		self._item(m, t, "&New Project...", self.on_project_new, "Alt+Shift+O")
		self._item(m, t, "&Open Project...", self.on_project_open, "Ctrl+Shift+O", key="project:open project (its main .tex file)...")
		self._item(m, t, "Open &Last Project", self.on_project_last, "Alt+Shift+L")
		self._item(m, t, "&Close Project", self.on_project_close, "Alt+Shift+Q")
		m.AppendSeparator()
		self._item(m, t, "Set as &Main Document", self.on_project_use_current, "Alt+Shift+U", key="project:use this document as the project", doc=True)
		self._item(m, t, "Open Main Doc&ument", self.on_project_open_main, "Alt+Shift+M", key="project:open project main file")
		self._item(m, t, "Project &Files", lambda e: self.show_workspace() if self._need_project() else None, "Alt+Shift+F", key="project:project files (workspace)")
		self._item(m, t, "Add Current &Document", self.on_project_add_current, "Alt+Shift+A", key="project:add this document to the project", doc=True)
		self._item(m, t, "Add &Existing File...", self.on_project_add_existing, key="project:add existing file to the project...")
		self._item(m, t, "Add Ne&w File...", self.on_project_new_part, "Alt+Shift+W", key="project:add new file to the project...")
		m.AppendSeparator()
		self._item(m, t, "Document &Settings...", self.on_doc_settings, "Alt+Shift+P", key="project:document settings (preamble)...")
		self._item(m, t, "&Import Old Project (.texproj)...", self.on_convert_legacy, key="project:convert a latex builder 1 project (.texproj)...")
		mb.Append(m, t)

		# ---- Build
		m = wx.Menu(); t = "&Build"
		self._item(m, t, "&Build...", lambda e: self.cmd_build(), "F5")
		self._item(m, t, "&Repeat Last Build", lambda e: self.rebuild_last(), "Shift+F5", key="build:build again")
		self._item(m, t, "Build &PDF", lambda e: self.build_now("pdf"), "Ctrl+F5", key="build:build pdf now")
		self._item(m, t, "Build &Word Document", lambda e: self.build_now("docx"), "Alt+F5", key="build:build word document now")
		self._item(m, t, "S&top Build", lambda e: self.stop_build(), "Ctrl+Shift+F5", key="build:stop the build")
		m.AppendSeparator()
		self._item(m, t, "&Check Document", lambda e: self.check_document(), "F4", key="build:check the document (without building)")
		self._item(m, t, "&Errors and Warnings", lambda e: self.cmd_errors(), "F6", key="build:problems: errors and warnings")
		self._item(m, t, "&Next Error", lambda e: self.nav_error(1), "Alt+F6", key="build:next problem")
		self._item(m, t, "Pre&vious Error", lambda e: self.nav_error(-1), "Alt+Shift+F6", key="build:previous problem")
		self._item(m, t, "View &Log", lambda e: self.cmd_log(), "Shift+F6", key="build:view full build log")
		m.AppendSeparator()
		self._item(m, t, "&Open Output", lambda e: self.open_output(), "F7", key="build:open the result")
		self._item(m, t, "Page Pre&view...", lambda e: self.on_page_preview(), "Shift+F7", key="build:page preview (see the pages and change the page setup)...")
		self._item(m, t, "Open Output &Folder", lambda e: self.open_output_folder(), key="build:open the folder of the result")
		self._item(m, t, "Clean Au&xiliary Files...", lambda e: self.clean_aux())
		mb.Append(m, t)

		# ---- Tools
		m = wx.Menu(); t = "&Tools"
		self._item(m, t, "&Package Manager...", lambda e: self.act_packages(None), snippets.BY_KEY["packages"].shortcut, key="insert:packages")
		self._item(m, t, "&Update Packages...", lambda e: self.update_all_packages(), key="tools:update all packages...")
		self._item(m, t, "Check &Installation", self.on_installation, key="tools:check the installation (latex, pandoc, fonts)")
		self._item(m, t, "&Get MiKTeX or Pandoc...", lambda e: self.offer_missing_tools(), key="tools:install miktex or pandoc when missing...")
		m.AppendSeparator()
		self._item(m, t, "P&references...", self.on_global_preferences, "Alt+Shift+G")
		mb.Append(m, t)

		# ---- Help
		m = wx.Menu(); t = "&Help"
		self._item(m, t, "User &Manual", self.on_manual, "F1")
		self._item(m, t, "&Keyboard Shortcuts...", self.on_commands, "Ctrl+F1")
		m.AppendSeparator()
		self._item(m, t, "&View Log...", self.on_view_log, "Shift+F1", key="help:view program log...")
		self._item(m, t, "&Copy Log", self.on_copy_log, key="help:copy program log")
		if addon:
			self._item(m, t, "&Screen Reader Log...", self.on_nvda_log, key="help:view screen reader log entries...")
		self._item(m, t, "&Open Log Folder", self.on_open_log_folder)
		self._item(m, t, "Cl&ear Log", self.on_clear_log, key="help:clear program log")
		m.AppendSeparator()
		self._item(m, t, "&About LaTeX Builder", self.on_about, key="help:about")
		mb.Append(m, t)
		old = self.GetMenuBar()
		self.SetMenuBar(mb)
		if old is not None and old is not mb:
			try:
				old.Destroy()
			except Exception:
				pass
		self._block_rich_edit_shortcuts()
		try:
			for k in self.command_order:
				acc = self.effective(k)
				if acc and dialogs.accel_key(acc) is None:
					logger.log("shortcut not understood by Windows: %s for %s" % (acc, self.command_labels[k]))
		except Exception:
			pass

	def _block_rich_edit_shortcuts(self):
		"""Rich edit controls react to Ctrl+E/L/R/J as paragraph alignment; ignore those keys."""
		used = set()
		for k in self.command_order:
			try:
				used.add(dialogs.accel_key(self.effective(k)))
			except Exception:
				pass
		entries = []
		for key in ("E", "L", "R", "J"):
			if (wx.ACCEL_CTRL, ord(key)) in used:
				continue
			i = wx.NewIdRef().GetId()
			self.Bind(wx.EVT_MENU, lambda e: None, id=i)
			entries.append(wx.AcceleratorEntry(wx.ACCEL_CTRL, ord(key), i))
		self.SetAcceleratorTable(wx.AcceleratorTable(entries))

	def on_redo(self, evt=None):
		"""Redo. wxPython's Redo does nothing in a rich edit control, so ask the control itself."""
		if sys.platform == "win32":
			import ctypes
			EM_CANREDO, EM_REDO = 0x0455, 0x0454
			h = self.tc.GetHandle()
			if not ctypes.windll.user32.SendMessageW(h, EM_CANREDO, 0, 0):
				ui.message("Nothing to redo")
				return
			ctypes.windll.user32.SendMessageW(h, EM_REDO, 0, 0)
			self.tc.MarkDirty()
			self._update_title()
		else:
			self.tc.Redo()

	# ------------------------------------------------------------------ position helpers
	def _text(self):
		return self.tc.GetValue()

	def _pos_to_idx(self, pos):
		return len(self.tc.GetRange(0, pos))

	def _idx_to_pos(self, idx):
		last = self.tc.GetLastPosition()
		pos = max(0, min(idx, last))
		for _ in range(6):
			cur = len(self.tc.GetRange(0, pos))
			if cur == idx:
				break
			pos = max(0, min(pos + (idx - cur), last))
		return pos

	def _cur_index(self):
		return self._pos_to_idx(self.tc.GetInsertionPoint())

	def _sel_text(self):
		return self.tc.GetStringSelection().replace("\r\n", "\n").replace("\r", "\n")

	def _sel_idx(self):
		a, b = self.tc.GetSelection()
		return self._pos_to_idx(a), self._pos_to_idx(b)

	def _set_sel_idx(self, a, b=None):
		if b is None:
			b = a
		self.tc.SetSelection(self._idx_to_pos(a), self._idx_to_pos(b))
		self.tc.ShowPosition(self._idx_to_pos(b))

	def _cur_line(self, text=None):
		text = self._text() if text is None else text
		return text.count("\n", 0, self._cur_index())

	def _line_start(self, text, line):
		lines = text.split("\n")
		line = max(0, min(line, len(lines) - 1))
		return sum(len(l) + 1 for l in lines[:line])

	def _goto_line(self, line):
		text = self._text()
		lines = text.split("\n")
		line = max(0, min(line, len(lines) - 1))
		self._set_sel_idx(self._line_start(text, line))
		self.tc.SetFocus()
		return lines[line]

	def _insert_at_idx(self, idx, text):
		"""Insert ``text`` at an index (e.g. in the preamble) keeping selection/caret."""
		a, b = self._sel_idx()
		pos = self._idx_to_pos(idx)
		self.tc.Replace(pos, pos, text)
		shift = len(text)
		a2 = a + shift if a >= idx else a
		b2 = b + shift if b >= idx else b
		self._set_sel_idx(a2, b2)

	def _replace_range(self, a, b, text, select=True):
		pa, pb = self._idx_to_pos(a), self._idx_to_pos(b)
		# select and write: one step for Undo (Replace would make two, the first leaving the text deleted)
		if not text:
			if pb > pa:
				self.tc.Remove(pa, pb)  # writing nothing over a selection does not delete it everywhere
			self._set_sel_idx(a)
			return
		self.tc.SetSelection(pa, pb)
		self.tc.WriteText(text)
		if select:
			self._set_sel_idx(a, a + len(text))

	# ------------------------------------------------------------------ title / state
	def _store(self):
		if self.cur < 0 or self.cur >= len(self.docs):
			return
		d = self.docs[self.cur]
		d.text = self.tc.GetValue()
		d.caret = self._cur_index()
		d.modified = self.tc.IsModified()
		self._note_position(d)

	def _note_position(self, d):
		cfg = self.plugin.cfg
		if not d.path or not cfg.get("remember_position", True):
			return
		pos = cfg.setdefault("positions", {})
		key = os.path.normcase(os.path.normpath(d.path))
		if pos.get(key) != d.caret:
			pos.pop(key, None)
			pos[key] = d.caret
			while len(pos) > 300:
				pos.pop(next(iter(pos)))
			self._positions_dirty = True

	def _saved_caret(self, path, length):
		if not self.plugin.cfg.get("remember_position", True):
			return 0
		v = self.plugin.cfg.get("positions", {}).get(os.path.normcase(os.path.normpath(path)), 0)
		try:
			return max(0, min(int(v), length))
		except (TypeError, ValueError):
			return 0

	def _flush_state(self):
		cfg = self.plugin.cfg
		files = [d.path for d in self.docs if d.path]
		session = {"files": files, "current": self.docs[self.cur].path if 0 <= self.cur < len(self.docs) else "",
			"project": self.project.path if self.project else ""}
		if session != cfg.get("session") or self._positions_dirty:
			cfg["session"] = session
			self._positions_dirty = False
			self.plugin.save_cfg()

	def _update_title(self):
		parts = []
		if self.cur >= 0 and not self.ws_visible:
			d = self.docs[self.cur]
			mod = self.tc.IsModified()
			self._title_modified = mod
			parts.append(d.name() + (" (modified)" if mod else ""))
		else:
			parts.append("Workspace")
		if self.project:
			parts.append("Project " + self.project.name)
		parts.append("LaTeX Builder")
		self.SetTitle(" - ".join(parts))

	def _on_text(self, evt):
		if self.tc.IsModified() != self._title_modified:
			self._update_title()
		evt.Skip()

	def _show(self, idx, announce=True):
		self._store()
		self.cur = idx
		d = self.docs[idx]
		self._show_editor()
		self.tc.ChangeValue(d.text)
		self.tc.EmptyUndoBuffer()
		self._apply_view(preserve=False)
		self.tc.DiscardEdits()
		if d.modified:
			self.tc.MarkDirty()
		self._set_sel_idx(min(d.caret, len(d.text)))
		self._update_title()
		self.tc.SetFocus()
		if announce:
			ui.message("%s, document %d of %d" % (d.name(), idx + 1, len(self.docs)))

	def read_text(self, path):
		"""Text of ``path``: from the editor when it is open there, otherwise from the disk."""
		self._store()
		for d in self.docs:
			if d.path and same(d.path, path):
				return d.text
		return projmod.read_text_file(path)

	def open_texts(self):
		self._store()
		return dict((d.path, d.text) for d in self.docs if d.path)

	def _edit_text(self, path, fn):
		"""Change a file with ``fn(text) -> new text or None``: in the editor if it is open, else on disk."""
		self._store()
		for i, d in enumerate(self.docs):
			if d.path and same(d.path, path):
				new = fn(d.text)
				if new is None:
					return False
				if i == self.cur:
					caret = self._cur_index()
					self.tc.ChangeValue(new)
					self.tc.MarkDirty()
					self._set_sel_idx(min(caret, len(new)))
					self._store()
				else:
					d.text, d.modified = new, True
				self._update_title()
				return True
		try:
			text = projmod.read_text_file(path)
		except (IOError, OSError):
			return False
		new = fn(text)
		if new is None:
			return False
		projmod.write_text_file(path, new)
		return True

	def _add_recent(self, key, path):
		if not path:
			return
		cfg = self.plugin.cfg
		lst = [p for p in cfg.get(key, []) if not same(p, path)]
		lst.insert(0, os.path.normpath(path))
		cfg[key] = lst[:MAX_RECENT]
		self.plugin.save_cfg()

	# ------------------------------------------------------------------ documents
	def new_doc(self, text="", path=None, announce=True, caret=0):
		self._store()
		self.docs.append(Doc(path, text, False))
		self.docs[-1].caret = caret
		self._show(len(self.docs) - 1, announce)

	def on_new(self, evt):
		self.new_doc("")
		ui.message("New document")

	def on_open(self, evt):
		start = self.project.folder if self.project else (os.path.dirname(self.docs[self.cur].path) if self.cur >= 0 and self.docs[self.cur].path else "")
		dlg = wx.FileDialog(self, "Open", defaultDir=start, wildcard=OPEN_WILDCARD, style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return
			paths = dlg.GetPaths()
		finally:
			dlg.Destroy()
		for p in paths:
			self.open_path(p)

	def on_recent(self, evt):
		cfg = self.plugin.cfg
		items = [("Project %s (%s)" % (os.path.splitext(os.path.basename(p))[0], os.path.dirname(p)), ("project", p)) for p in cfg.get("recent_projects", [])]
		items += [("%s (%s)" % (os.path.basename(p), os.path.dirname(p)), ("file", p)) for p in cfg.get("recent_files", [])]
		if not items:
			ui.message("There are no recent files yet")
			return
		r = dialogs.choose(self, "Recent files and projects", items)
		if r is None:
			return
		kind, p = r
		if not os.path.isfile(p):
			ui.message("%s was not found" % p)
			return
		if kind == "project":
			self.set_project(p)
		else:
			self.open_path(p)

	def open_path(self, path, quiet=False):
		path = os.path.normpath(os.path.abspath(path))
		if path.lower().endswith(".texproj"):
			self.load_legacy(path)
			return None
		for i, d in enumerate(self.docs):
			if d.path and same(d.path, path):
				if i != self.cur or self.ws_visible:
					self._show(i, announce=not quiet)
				return i
		try:
			text = projmod.read_text_file(path)
		except (IOError, OSError) as exc:
			wx.MessageBox("Could not open %s\n%s" % (path, exc), "Open", wx.OK | wx.ICON_ERROR, self)
			return None
		caret = self._saved_caret(path, len(text))
		where = ""
		if caret > 0:
			where = ", cursor at line %d" % (text.count("\n", 0, caret) + 1)
		# replace an untouched empty untitled document
		if len(self.docs) == 1 and not self.docs[0].path and self.cur == 0 and not self.tc.IsModified() and not self.tc.GetValue():
			self.docs[0] = Doc(path, text, False)
			self.docs[0].caret = caret
			self.cur = -1
			self._show(0, announce=False)
		else:
			self.new_doc(text, path, announce=False, caret=caret)
		self._add_recent("recent_files", path)
		if not quiet:
			ui.message("%s opened, %d lines%s" % (os.path.basename(path), text.count("\n") + 1, where))
			wx.CallAfter(self._offer_import, path)
		return self.cur

	def _offer_import(self, path):
		"""A main file with a preamble of its own (not written by LaTeX Builder): ask once whether to read its settings."""
		cfg = self.plugin.cfg
		if not cfg.get("ask_import", True):
			return
		key = os.path.normcase(os.path.abspath(path))
		asked = cfg.setdefault("import_asked", [])
		if key in asked:
			return
		try:
			text = self.read_text(path)
		except (IOError, OSError):
			return
		pre = projmod.split_document(text)[0] if projmod.is_main_text(text) else None
		if pre is None or projmod.settings_file(path, text, self.read_text):
			return
		code = [l for l in pre.split("\n") if projmod._code(l).strip() and not projmod._code(l).strip().startswith("\\documentclass")]
		if len(code) < 2:
			return
		asked.append(key)
		del asked[:-300]
		self.plugin.save_cfg()
		if dialogs.ask_import_settings(self, os.path.basename(path), len(code)):
			for i, d in enumerate(self.docs):
				if d.path and same(d.path, path) and i != self.cur:
					self._show(i, announce=False)
			self.on_doc_settings(None)

	def save_doc(self, idx=None):
		"""Save document ``idx`` (default: current). Returns False if cancelled/failed."""
		if idx is None:
			idx = self.cur
		if idx < 0:
			return False
		if idx == self.cur:
			self._store()
		d = self.docs[idx]
		if not d.path:
			return self.save_doc_as(idx)
		try:
			projmod.write_text_file(d.path, d.text)
		except (IOError, OSError) as exc:
			wx.MessageBox("Could not save %s\n%s" % (d.path, exc), "Save", wx.OK | wx.ICON_ERROR, self)
			return False
		d.modified = False
		recovery.remove(self.plugin.cfg_dir(), d.uid)
		if idx == self.cur:
			self.tc.DiscardEdits()
			self._update_title()
		return True

	def save_doc_as(self, idx=None):
		if idx is None:
			idx = self.cur
		if idx == self.cur:
			self._store()
		d = self.docs[idx]
		start = os.path.dirname(d.path) if d.path else (self.project.folder if self.project else "")
		dlg = wx.FileDialog(self, "Save as", defaultDir=start, defaultFile=(d.name() if d.path else "document.tex"), wildcard=WILDCARD, style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return False
			path = dlg.GetPath()
		finally:
			dlg.Destroy()
		if not os.path.splitext(path)[1]:
			path += ".tex"
		d.path = os.path.normpath(path)
		ok = self.save_doc(idx)
		if ok:
			self._add_recent("recent_files", d.path)
			self._update_title()
		return ok

	def on_save(self, evt):
		if self.save_doc():
			ui.message("Saved %s" % self.docs[self.cur].name())

	def on_save_as(self, evt):
		if self.save_doc_as():
			ui.message("Saved as %s" % self.docs[self.cur].name())

	def on_save_all(self, evt):
		self._store()
		n = 0
		for i, d in enumerate(self.docs):
			if d.modified:
				if not self.save_doc(i):
					return
				n += 1
		ui.message("%d document(s) saved" % n if n else "Nothing to save")

	def _confirm_close(self, idx):
		"""Ask to save if modified. Returns False if the user cancelled."""
		d = self.docs[idx]
		if idx == self.cur:
			self._store()
		if not d.modified:
			return True
		dlg = wx.MessageDialog(self, "Save changes to %s?" % d.name(), "LaTeX Builder", wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
		dlg.SetYesNoCancelLabels("&Save", "&Don't save", "&Cancel")
		try:
			r = dlg.ShowModal()
		finally:
			dlg.Destroy()
		if r == wx.ID_CANCEL:
			return False
		if r == wx.ID_YES:
			return self.save_doc(idx)
		return True

	def close_doc(self, idx, announce=True):
		"""Close document ``idx`` (after asking to save). Returns False if cancelled."""
		if not self._confirm_close(idx):
			return False
		name = self.docs[idx].name()
		recovery.remove(self.plugin.cfg_dir(), self.docs[idx].uid)
		self._store()
		was_current = idx == self.cur
		del self.docs[idx]
		if not self.docs:
			self.cur = -1
			self.tc.ChangeValue("")
			self.tc.DiscardEdits()
			self.show_workspace(announce=False)
			if announce:
				ui.message("%s closed. No document is open; this is the workspace." % name)
			return True
		if was_current:
			self.cur = -1
			self._show(min(idx, len(self.docs) - 1), announce=False)
			if announce:
				ui.message("%s closed. Now in %s" % (name, self.docs[self.cur].name()))
		elif idx < self.cur:
			self.cur -= 1
		return True

	def on_close_doc(self, evt):
		if self.cur >= 0:
			self.close_doc(self.cur)

	def on_close_all(self, evt):
		self._store()
		while self.docs:
			if not self.close_doc(len(self.docs) - 1, announce=False):
				return
		ui.message("All documents closed")

	def cycle_doc(self, delta):
		if not self.docs:
			ui.message("No document is open")
			return
		if len(self.docs) < 2 and not self.ws_visible:
			ui.message("Only one document is open")
			return
		self._show((self.cur + delta) % len(self.docs) if not self.ws_visible else max(0, self.cur))

	def on_doc_list(self, evt):
		if not self.docs:
			ui.message("No document is open")
			return
		self._store()
		items = [("%d. %s%s" % (i + 1, d.name(), " (modified)" if d.modified else ""), i) for i, d in enumerate(self.docs)]
		r = dialogs.choose(self, "Open documents", items, initial=max(0, self.cur), show_filter=False)
		if r is not None:
			self._show(r)

	def _on_close(self, evt):
		self._store()
		for i in range(len(self.docs)):
			if not self._confirm_close(i):
				if evt.CanVeto():
					evt.Veto()
					return
		self._flush_state()
		if self.job:
			self.job.cancel()
		if self._tick:
			self._tick.Stop()
		if self.timer:
			self.timer.Stop()
		for d in self.docs:
			recovery.remove(self.plugin.cfg_dir(), d.uid)
		self.plugin.frame_closed()
		self.Destroy()

	# ------------------------------------------------------------------ inserting
	def _ensure_packages(self, pkgs):
		added = []
		if pkgs:
			path, text, _current = self.package_target()
			if path and pkgedit.is_settings_file(text or ""):
				for name, opts in pkgs:
					if name not in pkgedit.used_names(self.read_text(path)):
						self.set_package(name, opts)
						added.append("%s (in %s)" % (name, os.path.basename(path)))
				return added
		for name, opts in pkgs:
			res = snippets.package_insertion(self._text(), name, opts)
			if res:
				self._insert_at_idx(res[0], res[1])
				added.append(name)
			elif self.project and not re.search(r"^[ \t]*\\begin\{document\}", self._text(), re.M):
				if self._add_to_main_preamble(name, opts):
					added.append(name + " (in the main file)")
		return added

	def _insert_text(self, text, back=0, block=False, label="", pkgs=()):
		tc = self.tc
		added = self._ensure_packages(pkgs)
		if block:
			start, _end = tc.GetSelection()
			idx = self._pos_to_idx(start)
			end_idx = self._pos_to_idx(_end)
			val = self._text()
			if text.endswith("\n") and (end_idx >= len(val) or val[end_idx] == "\n"):
				text = text[:-1]
				back = max(0, back - 1)
			if idx > 0 and val[idx - 1] != "\n":
				text = "\n" + text
		tc.WriteText(text)
		if back:
			idx = self._cur_index() - back
			self._set_sel_idx(idx)
		level = self.plugin.cfg.get("confirm", "full")
		if level == "none":
			msg = ""
		elif level == "short":
			msg = label.split(". ")[0]
		else:
			msg = label
			if added:
				msg += ". Added package " + ", ".join(added) + " to the preamble"
		if msg:
			ui.message(msg)

	def insert_template(self, tpl, block=False, pkgs=(), label=""):
		sel = self._sel_text()
		if block:
			sel = sel.strip("\r\n")
		if CURSOR in tpl:
			before, after = tpl.split(CURSOR, 1)
		else:
			before, after = tpl, ""
		if sel:
			self._insert_text(before + sel + after, back=len(after), block=block, label=label + " applied to selection", pkgs=pkgs)
		else:
			self._insert_text(before + after, back=len(after), block=block, label=label + " inserted", pkgs=pkgs)

	def run_snippet(self, snip):
		if snip.action:
			getattr(self, "act_" + snip.action)(snip)
		else:
			self.insert_template(snip.tpl, snip.block, snip.pkgs, snip.label.rstrip("."))

	def _doc_dir(self):
		if self.project:
			return self.project.folder
		d = self.docs[self.cur] if self.cur >= 0 else None
		return os.path.dirname(d.path) if d and d.path else ""

	def _rel_name(self, path, drop_tex=False):
		base = self._doc_dir()
		rel = path
		if base:
			try:
				rel = os.path.relpath(path, base)
			except ValueError:
				rel = path
		rel = rel.replace("\\", "/")
		if drop_tex and rel.lower().endswith(".tex"):
			rel = rel[:-4]
		return rel

	# --- special insert actions
	def act_poem(self, snip):
		sel = self._sel_text()
		if sel.strip():
			body = texparse.poem_from_lines(sel)
			self._insert_text("\\begin{verse}\n%s\n\\end{verse}\n" % body, block=True, label="Poem created from the selected lines")
		else:
			self._insert_text("\\begin{verse}\n\n\\end{verse}\n", back=len("\n\\end{verse}\n"), block=True,
				label="Poem inserted")

	def act_headerfooter(self, snip):
		code = dialogs.header_footer_code(self, {})
		if not code:
			return
		path, text, _c = self.package_target()
		if path and pkgedit.is_settings_file(text or "") and self.edit_preamble(lambda t: pkgedit.insert_preamble_code(t, code, before=pkgedit.LAST_GROUP)):
			ui.message("Header and footer code added to %s" % os.path.basename(path))
			return
		m = re.search(r"^[ \t]*\\begin\{document\}", self._text(), re.M)
		if m:
			self._insert_at_idx(m.start(), code)
			ui.message("Header and footer code added to the preamble")
		elif self.project and self._edit_text(self.project.path, lambda t: _insert_before_begin(t, code)):
			ui.message("Header and footer code added to the preamble of the main file %s" % os.path.basename(self.project.path))
		else:
			self._insert_text(code, block=True, label="Header and footer code inserted here. Move it above begin document")

	def act_titlepage(self, snip):
		w = dialogs.titlepage_form(self, {})
		if w is None:
			return
		code = projmod.titlepage_code(w)
		if code is None:
			code = "\\title{%s}\n\\author{%s}\n\\date{%s}\n\\maketitle\n" % (w["title"], w["author"], w["date"])
		pkgs = (("graphicx", ""),) if w["tp_logo"].strip() and "includegraphics" in code else ()
		self._insert_text(code, block=True, label="Title page inserted", pkgs=pkgs)

	def act_notesetup(self, snip):
		# the notes are part of the document settings: change them there, so nothing is written twice
		if self._settings_target()[1] is not None:
			self.on_doc_settings(None, page="Footnotes")
			return
		w = dialogs.notes_form(self, {})
		if w is None:
			return
		lines = projmod.notes_preamble(w, projmod.needs_xelatex(w))
		if not lines:
			ui.message("These are the default settings, so nothing was added")
			return
		code = "\n".join(lines) + "\n"
		m = re.search(r"^[ \t]*\\begin\{document\}", self._text(), re.M)
		if m:
			self._insert_at_idx(m.start(), code)
			ui.message("Footnote and endnote settings added to the preamble")
		elif self.project and self._edit_text(self.project.path, lambda t: _insert_before_begin(t, code)):
			ui.message("Footnote and endnote settings added to the preamble of the main file")
		else:
			self._insert_text(code, block=True, label="Footnote and endnote settings inserted here. Move them above begin document")

	def act_input(self, snip):
		dlg = wx.FileDialog(self, "Choose the .tex file to include", defaultDir=self._doc_dir(), wildcard=WILDCARD, style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return
			path = dlg.GetPath()
		finally:
			dlg.Destroy()
		self._insert_text("\\input{%s}\n" % self._rel_name(path, drop_tex=True), block=True, label="Include command inserted for %s" % os.path.basename(path))

	def choose_template(self, title):
		"""Ask for a template. Returns its key or None."""
		items = [(t["name"], t["key"]) for t in templates.TEMPLATES]
		last = self.plugin.cfg.get("last_template", "kn_book")
		initial = next((i for i, (_n, k) in enumerate(items) if k == last), 0)
		key = dialogs.choose(self, title, items, prompt="&Template (type to filter):", initial=initial)
		if key:
			self.plugin.cfg["last_template"] = key
			self.plugin.save_cfg()
		return key

	def _template_options(self, key):
		if key == "blank" or not templates.options(key):
			return self.plugin.cfg.get("default_options") or {}
		return templates.options(key)

	def act_newdoc(self, snip):
		key = self.choose_template("New from Template")
		if not key:
			return
		r = dialogs.document_settings(self, self._template_options(key), "New from Template: %s" % templates.BY_KEY[key]["name"], ok_label="&Create")
		if r is None:
			return
		opts, _v = r
		text = projmod.build_skeleton(opts)
		kind = "chapter" if opts["documentclass"] in ("report", "book") else "section"
		head = "\\%s{}\n" % kind
		at = text.rfind(head)
		if at >= 0:
			first = templates.first_part(key, kind)
			text = text[:at] + first + text[at + len(head):]
		self.new_doc(text, announce=False)
		text = self._text()
		b = text.find("\\begin{document}")
		i = text.find("\\%s{" % kind, b)
		if i >= 0:
			j = text.find("}", i)
			self._set_sel_idx(i + len(kind) + 2, j)
		ui.message("New document created from the template %s" % templates.BY_KEY[key]["name"])

	def act_hyperlink(self, snip):
		sel = self._sel_text()
		v = dialogs.ask(self, "Hyperlink", [
			{"key": "url", "label": "Web address (&URL):", "default": "https://"},
			{"key": "text", "label": "Link &text:", "default": sel},
		], validator=lambda v: "Please type the web address." if not v["url"].strip() else None)
		if v is None:
			return
		url = v["url"].strip().replace("%", "\\%").replace("#", "\\#")
		text = v["text"].strip() or v["url"].strip()
		self._insert_text("\\href{%s}{%s}" % (url, text), label="Hyperlink inserted", pkgs=snip.pkgs)

	def act_image(self, snip):
		dlg = wx.FileDialog(self, "Choose the picture", defaultDir=self._doc_dir(), wildcard="Pictures (*.png;*.jpg;*.jpeg;*.pdf)|*.png;*.jpg;*.jpeg;*.pdf|All files (*.*)|*.*", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return
			path = dlg.GetPath()
		finally:
			dlg.Destroy()
		widths = [("Full text width", "\\textwidth"), ("80 percent of the width", "0.8\\textwidth"), ("50 percent of the width", "0.5\\textwidth"), ("30 percent of the width", "0.3\\textwidth"), ("Original size", "")]
		v = dialogs.ask(self, "Picture", [
			{"key": "width", "type": "choice", "label": "&Width:", "choices": [w[0] for w in widths], "default": 1},
			{"key": "caption", "label": "&Caption (empty = none):", "default": ""},
			{"key": "label", "label": "&Label for references:", "default": ""},
		])
		if v is None:
			return
		w = widths[v["width"]][1]
		opt = "[width=%s]" % w if w else ""
		inc = "\\includegraphics%s{%s}" % (opt, self._rel_name(path))
		cap = v["caption"].strip()
		if cap:
			lines = ["\\begin{figure}[htbp]", "\t\\centering", "\t" + inc, "\t\\caption{%s}" % cap]
			if v["label"].strip():
				lines.append("\t\\label{%s}" % v["label"].strip())
			lines.append("\\end{figure}")
		else:
			lines = ["\\begin{center}", "\t" + inc, "\\end{center}"]
		self._insert_text("\n".join(lines) + "\n", block=True, label="Picture inserted", pkgs=snip.pkgs)

	def act_table(self, snip):
		r = dialogs.ask_table(self)
		if r is None:
			return
		code, pkgs, rows, cols = r
		before, after = code.split(CURSOR, 1)
		self._insert_text(before + after, back=len(after), block=True, pkgs=pkgs,
			label="Table inserted, %s rows, %s columns" % (rows, cols))

	# --- footnotes and endnotes in a box of their own
	def _notes_host(self):
		ed = self

		class Host(object):
			def get_text(self):
				return ed._text()

			def set_text(self, new, caret, label):
				ed._replace_doc_text(new)
				ed._set_sel_idx(caret)
				ui.message(label)

			def goto(self, idx):
				ed._set_sel_idx(idx)
				ed.tc.SetFocus()
				ui.message("Line %d, in the note" % (ed._cur_line() + 1))

			def add_packages(self, pkgs):
				added = ed._ensure_packages(pkgs)
				if added:
					ui.message("Added package " + ", ".join(added) + " to the preamble")
		return Host()

	def act_noteslist(self, snip):
		dlg = dialogs.NotesDialog(self, self._notes_host(), caret=self._cur_index())
		try:
			dlg.ShowModal()
		finally:
			dlg.Destroy()

	def act_noteedit(self, snip):
		"""Change the note the cursor is in, or write a new footnote at the cursor, in a box of its own."""
		text = self._text()
		idx = self._cur_index()
		n = notesmod.note_at(notesmod.find_notes(text), idx)
		if n is None:
			r = dialogs.note_text_dialog(self, "", "footnote", title="New Footnote at the Cursor")
			if r is None:
				return
			kind, body, pkgs = r
			code = notesmod.note_code(kind, body)
			self._replace_range(idx, idx, code, select=False)
			self._set_sel_idx(idx + len(code))
			added = self._ensure_packages(pkgs)
			ui.message("Footnote inserted" + ((". Added package " + ", ".join(added)) if added else ""))
			return
		r = dialogs.note_text_dialog(self, n.body(text), n.kind, title="Change %s" % n.name())
		if r is None:
			return
		_k, body, pkgs = r
		self._replace_range(n.open + 1, n.close, body, select=False)
		self._set_sel_idx(n.open + 1 + len(body) + 1)
		added = self._ensure_packages(pkgs)
		ui.message("%s changed" % n.name() + ((". Added package " + ", ".join(added)) if added else ""))

	def act_symbols(self, snip):
		items = [("%s  (%s)" % (n, t), t) for n, t in snippets.SYMBOLS]
		r = dialogs.choose(self, "Symbols and Greek letters", items, prompt="&Type the name, for example alpha or integral:")
		if r is None:
			return
		text = self._text()
		idx = self._cur_index()
		before = text[:idx].replace("\\$", "")
		in_math = before.count("$") % 2 == 1
		if not in_math:
			envs = texparse.open_environments(text.split("\n"), self._cur_line(text))
			in_math = any(e.rstrip("*") in ("equation", "align", "gather", "multline", "eqnarray", "math", "displaymath") for e in envs)
		if not in_math and before.rfind("\\[") > before.rfind("\\]"):
			in_math = True
		wrap = (not in_math) and r not in TEXT_SYMBOLS
		code = "$%s$" % r if wrap else r
		back = 0
		if r.endswith("{}"):
			back = 1 + (1 if wrap else 0)
		pkgs = (("amssymb", ""),) if r in ("\\therefore", "\\because") else ((("amsmath", ""),) if r == "\\iint" else ())
		self._insert_text(code, back=back, label="Inserted %s" % r, pkgs=pkgs)

	# --- references and citations from lists
	def _project_files(self):
		"""Paths of the .tex files to search: the project, else the current document."""
		if self.project:
			return projmod.tex_files(self.project.path, self.read_text)
		d = self.docs[self.cur] if self.cur >= 0 else None
		if d and d.path and projmod.is_main_text(d.text):
			return projmod.tex_files(d.path, self.read_text)
		return [d.path] if d and d.path else []

	def _all_labels(self):
		out = []
		files = self._project_files()
		if not files and self.cur >= 0:
			files = [None]
		for p in files:
			text = self.read_text(p) if p else self._text()
			lines = text.split("\n")
			heads = texparse.find_headings(lines)
			for key, ln in lint.labels_in(text):
				h = texparse.heading_at(heads, ln - 1)
				near = lines[ln - 1].strip()
				cap = re.search(r"\\caption\s*\{([^{}]*)\}", "\n".join(lines[max(0, ln - 4):ln + 2]))
				what = ("caption: " + cap.group(1)) if cap else ("under " + h.label()) if h else near[:60]
				out.append((key, p, ln, what))
		return out

	def on_insert_ref(self, evt):
		labels = self._all_labels()
		if not labels:
			ui.message("No labels were found. Insert one with Ctrl+Shift+J.")
			return
		items = [("%s (%s; %s line %d)" % (k, what, os.path.basename(p) if p else "this document", ln), k) for k, p, ln, what in labels]
		key = dialogs.choose(self, "Reference to a label", items, prompt="&Type part of the label:")
		if key is None:
			return
		cmd = "\\eqref" if key.startswith(("eq:", "eq.", "eqn")) else "\\ref"
		self._insert_text("%s{%s}" % (cmd, key), label="Reference to %s inserted" % key, pkgs=(("amsmath", ""),) if cmd == "\\eqref" else ())

	def _bib_files(self):
		main = self.project.path if self.project else (self.docs[self.cur].path if self.cur >= 0 else None)
		if not main:
			return []
		return [e.path for e in projmod.scan(main, self.read_text) if e.kind == "bib" and e.exists]

	def on_insert_cite(self, evt):
		entries = []
		for b in self._bib_files():
			entries += [(k, typ, au, yr, ti, os.path.basename(b)) for k, typ, au, yr, ti, _ln in lint.bib_entries(b, self.read_text)]
		if not entries:
			keys = []
			for p in self._project_files():
				keys += lint.bibitems_in(self.read_text(p))
			entries = [(k, "", "", "", "", "thebibliography") for k in keys]
		if not entries:
			ui.message("No bibliography was found. Name your .bib file with \\bibliography or \\addbibresource.")
			return
		items = [("%s: %s%s%s" % (k, au or typ, (" (%s)" % yr) if yr else "", (", " + ti) if ti else ""), k) for k, typ, au, yr, ti, _src in entries]
		key = dialogs.choose(self, "Citation from the bibliography (%d entries)" % len(entries), items, prompt="&Type part of the key, author or title:")
		if key is None:
			return
		self._insert_text("\\cite{%s}" % key, label="Citation %s inserted" % key)

	# ------------------------------------------------------------------ editing tools
	def _line_span(self):
		"""(first line, last line, start index, end index) covering the selection or the current line."""
		text = self._text()
		a, b = self._sel_idx()
		if b > a and text[b - 1:b] == "\n":
			b -= 1
		start = text.rfind("\n", 0, a) + 1
		end = text.find("\n", b)
		end = len(text) if end < 0 else end
		return text.count("\n", 0, start), text.count("\n", 0, end), start, end

	def on_toggle_comment(self, evt):
		text = self._text()
		l1, l2, start, end = self._line_span()
		lines = text[start:end].split("\n")
		filled = [l for l in lines if l.strip()]
		uncomment = bool(filled) and all(l.lstrip().startswith("%") for l in filled)
		out = []
		for l in lines:
			if uncomment:
				out.append(re.sub(r"^(\s*)% ?", r"\1", l, count=1))
			else:
				out.append(("% " + l) if l.strip() else l)
		self._replace_range(start, end, "\n".join(out))
		ui.message("%s %d line(s)" % ("Uncommented" if uncomment else "Commented", l2 - l1 + 1))

	def indent_lines(self, delta):
		text = self._text()
		l1, l2, start, end = self._line_span()
		lines = text[start:end].split("\n")
		if delta > 0:
			out = ["\t" + l if l.strip() else l for l in lines]
		else:
			out = [l[1:] if l.startswith("\t") else re.sub(r"^ {1,4}", "", l) for l in lines]
		self._replace_range(start, end, "\n".join(out))
		ui.message("%s %d line(s)" % ("Indented" if delta > 0 else "Unindented", l2 - l1 + 1))

	def _env_events(self, text):
		clean = lint._blank_comments_and_verbatim(text)
		return [(m.start(), m.end(), m.group(1), m.group(2).strip()) for m in re.finditer(r"\\(begin|end)\s*\{([^{}]+)\}", clean)]

	def _match_of(self, events, k):
		_s, _e, kind, name = events[k]
		depth = 0
		rng = range(k, len(events)) if kind == "begin" else range(k, -1, -1)
		for j in rng:
			if events[j][3] != name:
				continue
			if events[j][2] == kind:
				depth += 1
			else:
				depth -= 1
				if depth == 0:
					return j
		return None

	def on_match_env(self, evt):
		text = self._text()
		idx = self._cur_index()
		line = text.count("\n", 0, idx)
		ls = self._line_start(text, line)
		le = text.find("\n", ls)
		le = len(text) if le < 0 else le
		events = self._env_events(text)
		here = [k for k, ev in enumerate(events) if ls <= ev[0] <= le]
		if not here:
			ui.message("There is no begin or end on this line")
			return
		k = here[0]
		j = self._match_of(events, k)
		if j is None:
			ui.message("\\%s{%s} has no matching %s" % (events[k][2], events[k][3], "end" if events[k][2] == "begin" else "begin"))
			return
		self._set_sel_idx(events[j][0])
		ln = text.count("\n", 0, events[j][0])
		ui.message("Line %d: %s" % (ln + 1, text.split("\n")[ln].strip()))

	def _env_around(self, text, idx):
		events = self._env_events(text)
		stack = []
		for k, (s, e, kind, name) in enumerate(events):
			if s >= idx:
				break
			if kind == "begin":
				stack.append(k)
			else:
				for q in range(len(stack) - 1, -1, -1):
					if events[stack[q]][3] == name:
						del stack[q:]
						break
		stack = [k for k in stack if events[k][3] != "document"]
		return events, stack

	def on_select_env(self, evt):
		text = self._text()
		events, stack = self._env_around(text, self._cur_index())
		if not stack:
			ui.message("The cursor is not inside an environment")
			return
		k = stack[-1]
		j = self._match_of(events, k)
		if j is None:
			ui.message("%s is not closed" % events[k][3])
			return
		self._set_sel_idx(events[k][0], events[j][1])
		ui.message("Selected environment %s, lines %d to %d" % (events[k][3], text.count("\n", 0, events[k][0]) + 1, text.count("\n", 0, events[j][0]) + 1))

	def on_close_env(self, evt):
		text = self._text()
		idx = self._cur_index()
		events, stack = self._env_around(text, idx)
		open_envs = [k for k in stack if self._match_of(events, k) is None or events[self._match_of(events, k)][0] >= idx]
		unclosed = [k for k in open_envs if self._match_of(events, k) is None]
		target = unclosed[-1] if unclosed else None
		if target is None:
			ui.message("Every environment before the cursor is closed")
			return
		name = events[target][3]
		ls = text.rfind("\n", 0, idx) + 1
		prefix = "" if not text[ls:idx].strip() else "\n"
		self._insert_text("%s\\end{%s}\n" % (prefix, name), label="\\end{%s} inserted" % name)

	def _preamble_text(self):
		_p, text, _c = self.package_target()
		return text or ""

	def edit_preamble(self, fn):
		"""Change the preamble of the main file with ``fn(text) -> new text or None``. Returns True if changed."""
		path, text, current = self.package_target()
		if text is None:
			return False
		new = fn(text)
		if new is None or new == text:
			return False
		if current:
			self._replace_doc_text(new)
			return True
		return self._edit_text(path, fn)

	def _define_environment(self, spec, replace=False):
		"""Write the definition of an environment into the preamble. Returns (ok, added packages)."""
		holder = {}

		def fn(t):
			new, added = envdef.apply(t, spec, replace)
			holder["added"] = added
			return new

		ok = self.edit_preamble(fn)
		return ok, (holder.get("added") if ok else [])

	def on_insert_env(self, evt):
		text = self._text()
		used = sorted(set(n for _s, _e, k, n in self._env_events(text) if k == "begin"))
		own = envdef.defined_environments(self._preamble_text())
		names = own + [n for n in ENVIRONMENTS if n not in own] + [n for n in used if n not in ENVIRONMENTS and n not in own]
		v = dialogs.ask(self, "Insert Environment", [{"key": "name", "type": "combo", "choices": names, "label": "Environment &name (choose or type):", "default": own[0] if own else "itemize"}],
			validator=lambda v: None if re.match(r"^[A-Za-z]+\*?$", v["name"].strip()) else "Type a name made of letters, for example itemize.")
		if v is None:
			return
		name = v["name"].strip()
		notes = []
		setup = envdef.setup_for(name, self._preamble_text())
		if setup and self._define_environment(setup)[0]:
			notes.append("defined in the preamble")
		inner = "\t\\item %s" % CURSOR if name in ("itemize", "enumerate", "description") else CURSOR
		pkgs = tuple(envdef.ENV_PACKAGES.get(name, ()))
		extra = {"multicols": "{2}", "minipage": "{\\textwidth}", "tabular": "{|c|c|}", "tabularx": "{\\textwidth}{|X|X|}",
			"longtable": "{|c|c|}", "spacing": "{1.5}", "wrapfigure": "{r}{0.4\\textwidth}", "subfigure": "{0.45\\textwidth}"}.get(name, "")
		self.insert_template("\\begin{%s}%s\n%s\n\\end{%s}\n" % (name, extra, inner, name), block=True, pkgs=pkgs,
			label="Environment %s%s" % (name, (", " + ", ".join(notes)) if notes else ""))

	def on_new_environment(self, evt):
		path, text, _c = self.package_target()
		if text is None:
			ui.message("Open a main .tex file or a project first. The new environment is written into its preamble.")
			return
		r = dialogs.new_environment_dialog(self, text)
		if r is None:
			return
		spec, insert_now, replace = r
		ok, added = self._define_environment(spec, replace)
		if not ok:
			ui.message("The environment could not be added to the preamble")
			return
		msg = "Environment %s created" % spec["name"]
		if added:
			msg += ". Added package " + ", ".join(added)
		if insert_now and self.cur >= 0:
			tpl = envdef.usage(spec, CURSOR)
			sel = self._sel_text().strip("\r\n")
			before, after = tpl.split(CURSOR, 1)
			self._insert_text(before + sel + after, back=len(after), block=True, label=msg)
		else:
			ui.message(msg)

	def on_goto_definition(self, evt):
		text = self._text()
		idx = self._cur_index()
		ls = text.rfind("\n", 0, idx) + 1
		le = text.find("\n", idx)
		le = len(text) if le < 0 else le
		line = text[ls:le]
		col = idx - ls
		best = None
		for m in re.finditer(r"\\(input|include|subfile|includegraphics|bibliography|addbibresource|ref|eqref|pageref|autoref|cref|Cref|cite\w*|parencite|textcite|label)\*?\s*(?:\[[^\]]*\]\s*)*\{([^{}]+)\}", line):
			dist = 0 if m.start() <= col <= m.end() else min(abs(col - m.start()), abs(col - m.end()))
			if best is None or dist < best[0]:
				best = (dist, m)
		if best is None:
			ui.message("There is no file name, reference or citation on this line")
			return
		m = best[1]
		cmd, arg = m.group(1), m.group(2).strip()
		base = self._doc_dir() or os.getcwd()
		if cmd in ("input", "include", "subfile"):
			target = projmod.resolve_tex(base, arg)
			if os.path.isfile(target):
				self.open_path(target)
			elif wx.MessageBox("%s does not exist. Create it?" % target, "Open file", wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES:
				os.makedirs(os.path.dirname(target), exist_ok=True)
				projmod.write_text_file(target, "")
				self.open_path(target)
			return
		if cmd == "includegraphics":
			found = lint.find_image(base, arg, lint.graphics_paths(self.read_text(self.project.path) if self.project else text))
			if not found:
				ui.message("The picture %s was not found" % arg)
				return
			try:
				os.startfile(found)
			except (OSError, AttributeError) as exc:
				ui.message("Could not open the picture: %s" % exc)
			return
		if cmd in ("bibliography", "addbibresource"):
			name = arg.split(",")[0].strip()
			target = os.path.join(base, name if name.lower().endswith(".bib") else name + ".bib")
			if os.path.isfile(target):
				self.open_path(target)
			else:
				ui.message("%s was not found" % target)
			return
		if cmd.startswith(("cite", "parencite", "textcite")):
			key = arg.split(",")[0].strip()
			for b in self._bib_files():
				for k, _t, _a, _y, _ti, ln in lint.bib_entries(b, self.read_text):
					if k == key:
						self.open_path(b)
						txt = self._goto_line(ln - 1)
						ui.message("%s line %d: %s" % (os.path.basename(b), ln, txt.strip()))
						return
			ui.message("The citation key %s is not in the bibliography" % key)
			return
		key = arg.split(",")[0].strip()
		if cmd == "label":
			ui.message("This is the label %s itself" % key)
			return
		for k, p, ln, _what in self._all_labels():
			if k == key:
				if p:
					self.open_path(p)
				txt = self._goto_line(ln - 1)
				ui.message("Label %s, line %d: %s" % (key, ln, txt.strip()))
				return
		ui.message("There is no \\label{%s}" % key)

	# ------------------------------------------------------------------ navigation
	def _describe_heading(self, h):
		name = h.kind.capitalize()
		if h.starred:
			name += " without number"
		num = (" " + h.number) if h.number else ""
		return "%s%s, %s" % (name, num, h.title or "no title yet")

	NAV_NAMES = {"footnote": "footnote or endnote", "environment": "environment", "math": "math", "comment": "comment",
		"table": "table", "figure": "figure or picture", "verse": "verse or quotation"}

	def nav_same_kind(self, backwards):
		"""Alt+Down / Alt+Up: the next or previous one of the kind last jumped to (headings until another jump), as in AccessWord."""
		kind = getattr(self, "nav_last", "heading")
		if kind in ("heading", "heading_level"):
			self.nav_heading(backwards, kind == "heading_level")
		else:
			self.nav_kind(kind, backwards)

	def nav_heading(self, backwards, same_level=False):
		self.nav_last = "heading_level" if same_level else "heading"
		text = self._text()
		lines = text.split("\n")
		heads = texparse.find_headings(lines)
		if not heads:
			ui.message("This document has no headings")
			return
		line = self._cur_line(text)
		lvl = None
		if same_level:
			h = texparse.heading_at(heads, line)
			if h is not None:
				lvl = h.level
		tgt = texparse.next_heading(heads, line, backwards, lvl)
		if tgt is None:
			ui.message("No previous heading" if backwards else "No next heading")
			return
		self._goto_line(tgt.line)
		ui.message(self._describe_heading(tgt))

	def nav_kind(self, kind, backwards):
		self.nav_last = kind
		lines = self._text().split("\n")
		found = texparse.find_kind_lines(lines, kind)
		tgt = texparse.next_in(found, self._cur_line(), backwards)
		if tgt is None:
			ui.message("No %s %s" % ("previous" if backwards else "next", self.NAV_NAMES[kind]))
			return
		txt = self._goto_line(tgt)
		ui.message("Line %d: %s" % (tgt + 1, txt.strip()))

	def on_elements(self, evt):
		"""All headings, notes, tables, figures, verses and math of the document in one list, as in AccessWord."""
		text = self._text()
		lines = text.split("\n")
		line = self._cur_line(text)
		found = [(h.line, "Heading", self._describe_heading(h)) for h in texparse.find_headings(lines)]
		for kind, name in (("footnote", "Note"), ("table", "Table"), ("figure", "Figure"), ("verse", "Verse"), ("math", "Math")):
			for n in texparse.find_kind_lines(lines, kind):
				found.append((n, name, lines[n].strip()))
		if not found:
			ui.message("No headings, notes, tables, figures, verses or math in this document")
			return
		found.sort(key=lambda x: x[0])
		items, initial = [], 0
		for i, (n, name, what) in enumerate(found):
			items.append(("%s: %s (line %d)" % (name, what[:120], n + 1), (n, name)))
			if n <= line:
				initial = i
		r = dialogs.choose(self, "Elements", items, initial=initial, prompt="&Filter (for example Table or Note):", ok_label="&Go to")
		if r is None:
			return
		n, name = r
		self.nav_last = {"Heading": "heading", "Note": "footnote", "Table": "table", "Figure": "figure", "Verse": "verse", "Math": "math"}[name]
		txt = self._goto_line(n)
		ui.message("Line %d: %s" % (n + 1, txt.strip()))

	def on_structure(self, evt):
		text = self._text()
		lines = text.split("\n")
		heads = texparse.find_headings(lines)
		if not heads:
			ui.message("This document has no headings")
			return
		cur = texparse.heading_at(heads, self._cur_line(text))
		items = []
		initial = 0
		for i, h in enumerate(heads):
			ind = "    " * max(0, h.level)
			items.append(("%s%s %s (line %d)" % (ind, h.kind.capitalize() + ("*" if h.starred else ""), h.label(), h.line + 1), h))
			if cur is h:
				initial = i
		r = dialogs.choose(self, "Document structure", items, initial=initial, prompt="&Filter headings:")
		if r is not None:
			self._goto_line(r.line)
			ui.message(self._describe_heading(r))

	def on_labels(self, evt):
		labels = self._all_labels()
		if not labels:
			ui.message("No labels were found")
			return
		items = [("%s (%s; %s line %d)" % (k, what, os.path.basename(p) if p else "this document", ln), (p, ln)) for k, p, ln, what in labels]
		r = dialogs.choose(self, "Labels", items, prompt="&Filter:", ok_label="&Go to")
		if r is None:
			return
		p, ln = r
		if p:
			self.open_path(p)
		txt = self._goto_line(ln - 1)
		ui.message("Line %d: %s" % (ln, txt.strip()))

	def on_announce(self, evt):
		text = self._text()
		lines = text.split("\n")
		line = self._cur_line(text)
		heads = texparse.find_headings(lines)
		path = texparse.heading_path(heads, line)
		envs = texparse.open_environments(lines, line)
		idx = self._cur_index()
		col = idx - (text.rfind("\n", 0, idx) + 1) + 1
		parts = ["Line %d of %d, column %d" % (line + 1, len(lines), col)]
		if path:
			parts.append("in " + ", inside ".join(reversed([self._describe_heading(h) for h in path])))
		else:
			parts.append("before the first heading")
		if envs:
			parts.append("inside environment " + ", ".join(reversed(envs)))
		ui.message(". ".join(parts))

	def on_goto(self, evt):
		total = self._text().count("\n") + 1
		v = dialogs.ask(self, "Go to line", [{"key": "n", "label": "Line number (1 to %d):" % total, "default": str(self._cur_line() + 1)}],
			validator=lambda v: None if v["n"].strip().isdigit() else "Please type a number.")
		if v is None:
			return
		txt = self._goto_line(int(v["n"]) - 1)
		ui.message("Line %s: %s" % (v["n"].strip(), txt))

	# ------------------------------------------------------------------ find / replace
	def _find(self, backwards=False):
		text = self._text()
		needle = self.find_text
		if not needle:
			ui.message("Nothing to search for. Press Control F first.")
			return
		# a regular expression, not lower(): lower() can change the length of some letters and shift the place found
		rx = re.compile(re.escape(needle), 0 if self.find_case else re.I)
		a, b = self._sel_idx()
		wrapped = False
		if backwards:
			found = [m for m in rx.finditer(text) if m.start() < a]
			if not found:
				found = list(rx.finditer(text))
				wrapped = bool(found)
			m = found[-1] if found else None
		else:
			m = rx.search(text, b)
			if m is None:
				m = rx.search(text)
				wrapped = m is not None
		if m is None:
			ui.message("Not found: %s" % needle)
			return
		i = m.start()
		self._set_sel_idx(i, m.end())
		line = text.count("\n", 0, i)
		ln = text.split("\n")[line]
		ui.message(("Search wrapped. " if wrapped else "") + "Line %d: %s" % (line + 1, ln.strip()))

	def on_find(self, evt):
		sel = self._sel_text()
		v = dialogs.ask(self, "Find", [
			{"key": "t", "label": "&Find what:", "default": sel if sel and "\n" not in sel else self.find_text},
			{"key": "case", "type": "check", "label": "&Match case", "default": self.find_case},
		])
		if v is None or not v["t"]:
			return
		self.find_text, self.find_case = v["t"], v["case"]
		self._find(False)

	def find_again(self, backwards):
		self._find(backwards)

	def on_replace(self, evt):
		sel = self._sel_text()
		v = dialogs.ask(self, "Replace", [
			{"key": "t", "label": "&Find what:", "default": sel if sel and "\n" not in sel else self.find_text},
			{"key": "r", "label": "Replace &with:", "default": ""},
			{"key": "how", "type": "choice", "label": "&Replace:", "choices": ["Every occurrence", "Only the next occurrence"], "default": 0},
			{"key": "case", "type": "check", "label": "&Match case", "default": self.find_case},
		])
		if v is None or not v["t"]:
			return
		self.find_text, self.find_case = v["t"], v["case"]
		text = self._text()
		flags = 0 if v["case"] else re.I
		rx = re.compile(re.escape(v["t"]), flags)
		if v["how"] == 1:
			start = self._sel_idx()[1]
			m = rx.search(text, start) or rx.search(text)
			if not m:
				ui.message("Not found: %s" % v["t"])
				return
			self._replace_range(m.start(), m.end(), v["r"])
			ui.message("Replaced one occurrence, line %d" % (text.count("\n", 0, m.start()) + 1))
			return
		new, n = rx.subn(lambda m: v["r"], text)
		if n:
			self._replace_doc_text(new)
		ui.message("%d replacement(s) made%s" % (n, ". Ctrl+Z undoes them" if n else ""))

	def on_find_in_project(self, evt):
		files = self._project_files()
		if not files:
			ui.message("Open a project or a saved document first")
			return
		sel = self._sel_text() if self.cur >= 0 else ""
		v = dialogs.ask(self, "Find in all project files", [
			{"key": "t", "label": "&Find what:", "default": sel if sel and "\n" not in sel else self.find_text},
			{"key": "case", "type": "check", "label": "&Match case", "default": self.find_case},
		])
		if v is None or not v["t"]:
			return
		self.find_text, self.find_case = v["t"], v["case"]
		rx = re.compile(re.escape(v["t"]), 0 if v["case"] else re.I)
		hits = []
		for p in files:
			try:
				text = self.read_text(p)
			except (IOError, OSError):
				continue
			for i, ln in enumerate(text.split("\n")):
				m = rx.search(ln)
				if m:
					hits.append(("%s line %d: %s" % (os.path.basename(p), i + 1, ln.strip()[:120]), (p, i, m.start(), m.end() - m.start())))
		if not hits:
			ui.message("Not found in %d file(s)" % len(files))
			return
		r = dialogs.choose(self, "%d place(s) in %d file(s)" % (len(hits), len(files)), hits, prompt="&Filter:", ok_label="&Go to")
		if r is None:
			return
		p, i, col, length = r
		self.open_path(p, quiet=True)
		start = self._line_start(self._text(), i) + col
		self._set_sel_idx(start, start + length)
		ui.message("%s line %d" % (os.path.basename(p), i + 1))

	# ------------------------------------------------------------------ projects
	def _need_project(self):
		if self.project:
			return True
		ui.message("No project is open. Use Project, Open Project.")
		return False

	def set_project(self, path, announce=True):
		self.project = MainProject(path)
		self.plugin.cfg["last_project"] = self.project.path
		self._add_recent("recent_projects", self.project.path)
		logger.log("project: %s" % self.project.path)
		n = len([e for e in projmod.scan(self.project.path, self.read_text) if e.kind != "bib"])
		self._update_title()
		if self.plugin.cfg.get("project_open", "main") == "main":
			self.open_path(self.project.path, quiet=True)
			if announce:
				ui.message("Project %s opened, %d file(s). The main file is open. Alt+Shift+F lists the project files." % (self.project.name, n))
		else:
			self.show_workspace(announce=False)
			if announce:
				ui.message("Project %s opened, %d file(s). Enter opens a file." % (self.project.name, n))

	def on_project_open(self, evt):
		dlg = wx.FileDialog(self, "Open project: choose its main .tex file", wildcard=PROJ_WILDCARD, style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return
			path = dlg.GetPath()
		finally:
			dlg.Destroy()
		self.open_project_path(path)

	def open_project_path(self, path):
		if path.lower().endswith(".texproj"):
			self.load_legacy(path)
			return
		try:
			text = self.read_text(path)
		except (IOError, OSError) as exc:
			wx.MessageBox("Could not read %s\n%s" % (path, exc), "Open project", wx.OK | wx.ICON_ERROR, self)
			return
		if not projmod.is_main_text(text):
			main = projmod.find_main_for(path, self.read_text)
			if main and wx.MessageBox("%s has no \\documentclass. It is part of %s. Open that as the project?" % (os.path.basename(path), os.path.basename(main)), "Open project", wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES:
				path = main
			else:
				ui.message("A project is opened by its main file, the one with \\documentclass")
				return
		self.set_project(path)

	def load_legacy(self, path):
		if wx.MessageBox("%s is a project file of LaTeX Builder 1. Projects are now simply a main .tex file. Make a main .tex file from it and open that?" % os.path.basename(path),
				"Old project", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		try:
			main, notes = projmod.convert_legacy(path)
		except Exception as exc:
			logger.exc("convert legacy project")
			wx.MessageBox("The project could not be converted\n%s" % exc, "Old project", wx.OK | wx.ICON_ERROR, self)
			return
		self.set_project(main, announce=False)
		ui.message(" ".join(notes))

	def on_convert_legacy(self, evt):
		dlg = wx.FileDialog(self, "Choose the .texproj file", wildcard="LaTeX Builder 1 projects (*.texproj)|*.texproj", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return
			path = dlg.GetPath()
		finally:
			dlg.Destroy()
		self.load_legacy(path)

	def on_project_last(self, evt):
		path = self.plugin.cfg.get("last_project")
		if not path or not os.path.isfile(path):
			ui.message("There is no last project")
			return
		self.open_project_path(path)

	def on_project_use_current(self, evt):
		d = self.docs[self.cur]
		self._store()
		if not projmod.is_main_text(d.text):
			main = projmod.find_main_for(d.path, self.read_text) if d.path else None
			if main and wx.MessageBox("This file has no \\documentclass. It is part of %s. Use that as the project?" % os.path.basename(main), "Project", wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES:
				self.set_project(main)
			else:
				ui.message("Only a main file, one with \\documentclass, can be the project")
			return
		if not d.path and not self.save_doc_as():
			return
		self.set_project(d.path)

	def on_project_close(self, evt):
		if not self._need_project():
			return
		files = set(os.path.normcase(p) for p in projmod.tex_files(self.project.path, self.read_text)) | {os.path.normcase(self.project.path)}
		mine = [i for i, d in enumerate(self.docs) if d.path and os.path.normcase(d.path) in files]
		if mine:
			dlg = wx.MessageDialog(self, "Close the %d open file(s) of the project as well?" % len(mine), "Close project", wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
			dlg.SetYesNoCancelLabels("&Close them", "&Keep them open", "Cancel")
			try:
				r = dlg.ShowModal()
			finally:
				dlg.Destroy()
			if r == wx.ID_CANCEL:
				return
			if r == wx.ID_YES:
				for i in sorted(mine, reverse=True):
					if not self.close_doc(i, announce=False):
						return
		name = self.project.name
		self.project = None
		self._flush_state()
		self._update_title()
		if not self.docs:
			self.show_workspace(announce=False)
		elif self.ws_visible:
			self.workspace.refresh()
		ui.message("Project %s closed" % name)

	def on_project_open_main(self, evt):
		if self._need_project():
			self.open_path(self.project.path)

	def _add_to_project(self, path):
		name = projmod.input_name(self.project.path, path)
		if any(same(e.path, path) for e in projmod.scan(self.project.path, self.read_text)):
			ui.message("%s is already in the project" % os.path.basename(path))
			return False
		state = {}

		def add(t):
			new, at = projmod.add_part(t, name)
			state["line"] = at
			return new

		if self._edit_text(self.project.path, add):
			ui.message("\\input{%s} added to the main file, line %d" % (name, state.get("line", 0) + 1))
			return True
		return False

	def on_project_add_current(self, evt):
		if not self._need_project():
			return
		d = self.docs[self.cur]
		if not d.path and not self.save_doc_as():
			return
		if same(d.path, self.project.path):
			ui.message("This is the main file of the project")
			return
		self._add_to_project(d.path)

	def on_project_add_existing(self, evt):
		if not self._need_project():
			return
		dlg = wx.FileDialog(self, "Add files to the project", defaultDir=self.project.folder, wildcard=WILDCARD, style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST)
		try:
			if dlg.ShowModal() != wx.ID_OK:
				return
			paths = dlg.GetPaths()
		finally:
			dlg.Destroy()
		for p in paths:
			self._add_to_project(p)
		if self.ws_visible:
			self.workspace.refresh()

	def on_project_new_part(self, evt):
		if not self._need_project():
			return
		folders = sorted(set(os.path.dirname(projmod.input_name(self.project.path, e.path)) for e in projmod.scan(self.project.path, self.read_text) if e.kind not in ("main", "bib")))
		folder = next((f for f in folders if f), "chapters")
		main_text = self.read_text(self.project.path)
		has_chapters = re.search(r"\\documentclass\s*(?:\[[^\]]*\])?\s*\{(?:report|book|memoir|scrbook|scrreprt)\}", main_text) is not None
		v = dialogs.ask(self, "New file in the project", [
			{"key": "name", "type": "combo", "choices": [(f + "/" if f else "") + "chapter%d.tex" % (len(folders) + 1) for f in (folders or ["chapters"])],
				"label": "File &name, relative to the main file folder:", "default": "%s/%s%d.tex" % (folder, "chapter" if has_chapters else "section", len([e for e in projmod.scan(self.project.path, self.read_text) if e.kind not in ("main", "bib")]) + 1)},
			{"key": "title", "label": "&Heading of the new file (optional):", "default": ""},
		], validator=lambda v: None if v["name"].strip() and not os.path.isabs(v["name"].strip()) else "Type a file name such as chapters/chapter2.tex")
		if v is None:
			return
		rel = v["name"].strip().replace("\\", "/")
		if not rel.lower().endswith(".tex"):
			rel += ".tex"
		path = os.path.normpath(os.path.join(self.project.folder, rel))
		if not os.path.exists(path):
			os.makedirs(os.path.dirname(path), exist_ok=True)
			head = "chapter" if has_chapters else "section"
			projmod.write_text_file(path, ("\\%s{%s}\n\n" % (head, v["title"].strip())) if v["title"].strip() else "")
		if self._add_to_project(path):
			self.open_path(path, quiet=True)
			ui.message("%s created and added to the project. It is open now." % rel)

	def on_project_new(self, evt):
		self._store()
		if self.cur >= 0 and self.docs[self.cur].path:
			start = os.path.dirname(self.docs[self.cur].path)
		else:
			docs_dir = os.path.join(os.path.expanduser("~"), "Documents")
			start = docs_dir if os.path.isdir(docs_dir) else os.path.expanduser("~")
		key = self.choose_template("New Project")
		if not key:
			return
		r = dialogs.new_project_dialog(self, start, self._template_options(key))
		if r is None:
			return
		name, folder, chapters, opts = r
		main = os.path.join(folder, dialogs._safe_name(name) + ".tex")
		if os.path.exists(main) and wx.MessageBox("%s already exists. Replace it?" % main, "New project", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		try:
			os.makedirs(folder, exist_ok=True)
			part = None
			if chapters:
				kind = "chapter" if opts["documentclass"] in ("report", "book") else "section"
				part_path = os.path.join(folder, "chapters", "%s1.tex" % kind)
				if not os.path.exists(part_path):
					os.makedirs(os.path.dirname(part_path), exist_ok=True)
					projmod.write_text_file(part_path, templates.first_part(key, kind))
				part = "chapters/%s1" % kind
			# the long set-up goes into Macros/Macros.tex; the main file keeps the class, title, author and date
			main_pre, settings = projmod.split_settings(opts, os.path.basename(main))
			settings_path = projmod.resolve_tex(folder, projmod.SETTINGS_INPUT)
			os.makedirs(os.path.dirname(settings_path), exist_ok=True)
			projmod.write_text_file(settings_path, settings)
			preface = None
			if opts.get("preface") != "none" and chapters:
				# the introduction gets its own file, like the chapters
				preface_path = os.path.join(folder, "chapters", "preface.tex")
				if not os.path.exists(preface_path):
					os.makedirs(os.path.dirname(preface_path), exist_ok=True)
					projmod.write_text_file(preface_path, structure.preface_text(opts))
				preface = "chapters/preface"
			projmod.write_text_file(main, projmod.new_main_text(opts, part, settings_pre=main_pre, preface_part=preface))
		except (IOError, OSError) as exc:
			wx.MessageBox("Could not create the project\n%s" % exc, "New project", wx.OK | wx.ICON_ERROR, self)
			return
		logger.log("project created: %s" % main)
		self.set_project(main, announce=False)
		if part:
			self.open_path(os.path.join(folder, part + ".tex"), quiet=True)
			ui.message("Project %s created in %s. The first %s file is open; type its heading between the braces." % (name, folder, "chapter" if "chapter" in part else "section"))
		else:
			ui.message("Project %s created in %s. The main file is open." % (name, folder))

	def _settings_target(self):
		"""The main file whose preamble the settings change: the current document if it is a main file, else the project."""
		if self.cur >= 0:
			self._store()
			d = self.docs[self.cur]
			if projmod.is_main_text(d.text):
				return d.path, d.text
		if self.project:
			return self.project.path, self.read_text(self.project.path)
		return None, None

	def _doc_settings_context(self):
		"""The main file, its preamble and its settings file, read for Document Settings and the Page Preview.
		None (after saying why) when there is no preamble to change."""
		path, text = self._settings_target()
		if text is None:
			ui.message("Open a main .tex file or a project first. Document settings change the preamble of the main file.")
			return None
		pre, _body, _off = projmod.split_document(text)
		if pre is None:
			ui.message("This file has no \\begin{document}, so its preamble cannot be found")
			return None
		# a project made by LaTeX Builder keeps its settings in Macros/Macros.tex: read both files as one preamble
		settings_path = projmod.settings_file(path, text, self.read_text) if path else None
		settings_old = self.read_text(settings_path) if settings_path else ""
		full = projmod.join_settings(path, text, settings_path, settings_old) if settings_path else text
		full_pre = projmod.split_document(full)[0]
		res = importer.options_from_text(full, path or "document.tex")
		return {"path": path, "pre": pre, "settings_path": settings_path, "settings_old": settings_old, "full_pre": full_pre, "res": res}

	def on_doc_settings(self, evt, page=None):
		ctx = self._doc_settings_context()
		if ctx is None:
			return
		path = ctx["path"]
		r = dialogs.document_settings(self, ctx["res"].options, "Document Settings: %s" % (os.path.basename(path) if path else "Untitled"), page=page)
		if r is None:
			return
		return self._apply_doc_settings(ctx, r[0])

	def _apply_doc_settings(self, ctx, opts, confirm=True):
		"""Write the settings ``opts`` into the preamble (and the settings file). With ``confirm`` the new preamble is
		shown first. True when it was written."""
		path, pre, settings_path, settings_old = ctx["path"], ctx["pre"], ctx["settings_path"], ctx["settings_old"]
		full_pre, res = ctx["full_pre"], ctx["res"]
		magic = [l for l in pre.split("\n") if re.match(r"^\s*%\s*!\s*TEX", l)]
		if indic.uses_block(projmod.normalize_options(opts)):
			if not magic:
				magic = ["% !TEX program = xelatex"]
			else:
				magic = [re.sub(r"(program\s*=\s*)(pdflatex|lualatex)\b", r"\1xelatex", l, flags=re.I) for l in magic]
		magic_text = "\n".join(magic) + "\n" if magic else ""
		settings_new = None
		created = False
		if path and not settings_path:
			# every saved main file keeps its settings in a file of their own; the main file only brings it in
			settings_path = projmod.new_settings_path(path, self.read_text)
			created = not os.path.exists(settings_path)
		if settings_path:
			main_pre, settings_new = projmod.split_settings(opts, os.path.basename(path), self.plugin.cfg, program=False)
			# keep the \input line as it was written
			old_name = projmod.settings_input_name(path, pre, settings_path) or projmod.input_name(path, settings_path)
			if old_name:
				main_pre = main_pre.replace("\\input{%s}" % projmod.SETTINGS_INPUT, "\\input{%s}" % old_name, 1)
			new_pre = magic_text + main_pre
			shown = new_pre + "\n%% ----- %s -----\n" % os.path.relpath(settings_path, os.path.dirname(path)) + settings_new
		else:
			new_pre = magic_text + projmod.build_preamble(opts, self.plugin.cfg)
			shown = new_pre
		comments = len([l for l in projmod.INDIC_BLOCK_RE.sub("", full_pre).split("\n") if l.strip().startswith("%") and not re.match(r"^\s*%\s*!\s*TEX", l)
			and not l.startswith("% LaTeX Builder settings file") and not l.startswith("% Project, Document Settings rewrite") and not l.startswith("% they are shown in the Extra")])
		changes = "".join("\n- " + n for n in res.notes if "0@" in n or "pdfLaTeX" in n)
		where = os.path.basename(path) if path else "this document"
		if settings_path:
			where += " and of %s%s" % (os.path.relpath(settings_path, os.path.dirname(path)), " (a new file: from now on the settings are kept there)" if created else "")
		intro = "The new preamble is below. Apply replaces the preamble of %s; Ctrl+Z undoes it.%s%s" % (
			where, (" %d comment line(s) of the old preamble are not kept." % comments) if comments else "",
			("\nAlso:" + changes) if changes else "")
		if confirm and not dialogs.confirm_text(self, "New Preamble", intro, shown, ok_label="&Apply"):
			return False
		if created:
			try:
				os.makedirs(os.path.dirname(settings_path), exist_ok=True)
				projmod.write_text_file(settings_path, settings_new)
			except (IOError, OSError) as exc:
				wx.MessageBox("Could not write %s\n%s" % (settings_path, exc), "Document Settings", wx.OK | wx.ICON_ERROR, self)
				return False
		elif settings_new is not None and settings_new != settings_old:
			self._edit_text(settings_path, lambda t: settings_new)
		if path:
			self.open_path(path, quiet=True)
		cur_text = self._text()
		pre2, _b, _o = projmod.split_document(cur_text)
		if pre2 is None:
			return False
		self._replace_range(0, len(pre2), new_pre, select=False)
		self.tc.MarkDirty()
		self._set_sel_idx(0)
		self._update_title()
		if not confirm:
			return True
		if created:
			ui.message("Settings saved in %s; the main file brings it in. Save the main file to keep it." % os.path.relpath(settings_path, os.path.dirname(path)))
		else:
			ui.message("Preamble replaced. Save to keep it; Ctrl+Z undoes it.")
		return True

	def _add_to_main_preamble(self, name, options=""):
		def add(t):
			if name in pkgedit.used_names(t):
				return None
			new, what = pkgedit.set_package(t, name, options)
			return new if what == "added" else None

		path, text, _c = self.package_target()
		if path and pkgedit.is_settings_file(text or ""):
			return self._edit_text(path, add)
		return self._edit_text(self.project.path, add)

	# ------------------------------------------------------------------ building
	def _build_targets(self):
		"""(label, path) choices for the build dialog, best first."""
		out = []
		cur = self.docs[self.cur] if self.cur >= 0 else None
		if self.project:
			out.append(("Project %s (main file %s)" % (self.project.name, os.path.basename(self.project.path)), self.project.path))
		if cur is not None and not (self.project and cur.path and same(cur.path, self.project.path)):
			out.append(("This document: %s" % cur.name(), cur.path or "__current__"))
		return out

	def cmd_build(self):
		targets = self._build_targets()
		if not targets:
			ui.message("There is nothing to build. Open a document or a project first.")
			return
		last = dict(self.plugin.cfg.get("last_build", {}))
		v = dialogs.build_dialog(self, targets, last)
		if v is None:
			return
		v["path"] = targets[v["target"]][1]
		saved = dict(v)
		saved.pop("path", None)
		saved.pop("target", None)
		self.plugin.cfg["last_build"] = saved
		self.plugin.save_cfg()
		self.run_build(v)

	def build_now(self, fmt_key):
		targets = self._build_targets()
		if not targets:
			ui.message("There is nothing to build. Open a document or a project first.")
			return
		v = dict(self.plugin.cfg.get("last_build", {}))
		v["fmt"] = [f[0] for f in builder.FORMATS].index(fmt_key)
		v["path"] = targets[0][1]
		self.run_build(v)

	def rebuild_last(self):
		if not self.plugin.cfg.get("last_build"):
			self.cmd_build()
			return
		targets = self._build_targets()
		if not targets:
			ui.message("There is nothing to build")
			return
		v = dict(self.plugin.cfg["last_build"])
		v["path"] = targets[0][1]
		self.run_build(v)

	def _save_for_build(self, path):
		self._store()
		for i, d in enumerate(self.docs):
			if d.path and d.modified:
				if not self.save_doc(i):
					return None
		if path == "__current__":
			ui.message("Please save this document first")
			if not self.save_doc_as():
				return None
			path = self.docs[self.cur].path
		return path

	def run_build(self, v):
		if self.building:
			ui.message("A build is already running. Ctrl+Shift+F5 stops it.")
			return
		fmt_key = builder.FORMATS[min(int(v.get("fmt", 0)), len(builder.FORMATS) - 1)][0]
		path = self._save_for_build(v.get("path"))
		if not path:
			return
		try:
			text = self.read_text(path)
		except (IOError, OSError) as exc:
			ui.message("Could not read %s: %s" % (path, exc))
			return
		if not projmod.is_main_text(text) and not self.project:
			main = projmod.find_main_for(path, self.read_text)
			if main and wx.MessageBox("This file has no \\documentclass. It is part of %s. Build that instead (and open it as the project)?" % os.path.basename(main),
					"Build", wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES:
				self.project = MainProject(main)
				self._add_recent("recent_projects", main)
				self._update_title()
				path = main
		engine_pref = builder.ENGINES[min(int(v.get("engine", 0)), 3)]
		cfg = dict(self.plugin.cfg)
		if cfg.get("check_first") and builder.FORMAT_BY_KEY[fmt_key][2] == "latex":
			issues = self._run_check(path, engine_pref)
			errs = [i for i in issues if i.severity == "error"]
			if errs and wx.MessageBox("The check found %d error(s). First: %s\n\nBuild anyway?" % (len(errs), errs[0].describe()), "Build", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
				self._set_problems(issues, "Document check")
				wx.CallAfter(self.cmd_errors)
				return
		job = builder.BuildJob()
		self.job = job

		def worker():
			try:
				res = builder.build(path, fmt_key, cfg, engine_pref, job)
			except Exception as exc:  # never let a thread die silently
				res = builder.BuildResult()
				res.message = "Unexpected error: %s" % exc
				res.log = traceback.format_exc()
				logger.exc("build failed")
			wx.CallAfter(self._build_done, res, v)

		self.building = True
		logger.log("build start: %s as %s (%s)" % (path, fmt_key, engine_pref))
		self._beep(500, 80)
		ui.message("Building %s as %s. Please wait." % (os.path.basename(path), builder.FORMAT_BY_KEY[fmt_key][1].split(" (")[0]))
		self._tick = wx.CallLater(15000, self._still_building)
		threading.Thread(target=worker, daemon=True).start()
		return True

	def stop_build(self):
		if not self.building or not self.job:
			ui.message("No build is running")
			return
		self.job.cancel()
		ui.message("Stopping the build")

	def _beep(self, freq, dur):
		if self.plugin.cfg.get("beeps", True):
			tones.beep(freq, dur)

	def _still_building(self):
		if self.building:
			# only while this window is in front: the reminder would interrupt the screen reader in other programs
			if self.plugin.cfg.get("reminders", True) and self.IsActive():
				ui.message("Still building")
			self._tick = wx.CallLater(15000, self._still_building)

	def _set_problems(self, issues, title):
		order = {"error": 0}
		self.problems = sorted(issues, key=lambda i: order.get(i.severity, 1))
		self.problems_title = title
		self._err_index = None

	def _build_done(self, res, v):
		self.building = False
		self.job = None
		if self._tick:
			self._tick.Stop()
		logger.log("build finished: ok=%s partial=%s %s | %s" % (res.ok, res.partial, res.message, "; ".join(i.describe() for i in res.errors()[:5])))
		self.last_result = res
		self._set_problems(res.issues, "Build of %s" % os.path.basename(res.main or ""))
		after = v.get("_after")
		if after:
			if res.ok:
				self.last_output = res.output
			if after(res):
				self._beep(880, 120) if res.ok else self._beep(220, 300)
				return
		if res.cancelled:
			self._beep(300, 150)
			ui.message("The build was stopped")
			return
		errs, warns = res.errors(), res.warnings()
		if res.ok:
			self._beep(880, 120) if not res.partial else self._beep(600, 200)
			self.last_output = res.output
			msg = "Finished: %s." % os.path.basename(res.output)
			if errs:
				msg = "Finished with %d error(s): %s. Parts of it may be wrong. First: %s. Press F6 for the list." % (len(errs), os.path.basename(res.output), errs[0].describe(*self._issue_where(errs[0])))
			elif warns:
				msg += " %d warning(s); F6 lists them." % len(warns)
			for n in res.notes:
				msg += " " + n
			ui.message(msg)
			if v.get("open_after", True):
				self.open_output()
			return
		self._beep(220, 300)
		msg = res.message
		for n in res.notes:
			msg += " " + n
		# open the list only while the user is in this window; a dialog must not jump up over another program
		here = self.IsActive() and self.IsEnabled()
		if errs:
			msg += " First: %s. %s" % (errs[0].describe(*self._issue_where(errs[0])),
				"The list of errors and warnings is opening." if here else "Press F6 for the list of errors and warnings.")
		elif res.log and not here:
			msg += " Shift+F6 shows the build log."
		ui.message(msg)
		if getattr(res, "missing", "") and here:
			wx.CallAfter(self.offer_missing_tool, res.missing)
			return
		if errs and here:
			wx.CallAfter(self.cmd_errors)
		elif res.log and here:
			wx.CallAfter(self.cmd_log)

	def open_output(self):
		if not self.last_output or not os.path.isfile(self.last_output):
			ui.message("There is no result file yet. Build first.")
			return
		try:
			os.startfile(self.last_output)
		except (OSError, AttributeError) as exc:
			ui.message("Could not open the file: %s" % exc)

	# ------------------------------------------------------------------ page preview
	def _preview_pdf(self):
		"""The PDF of the main file when it has been built, else None."""
		targets = self._build_targets()
		main = targets[0][1] if targets else None
		if not main or main == "__current__":
			return None  # an unsaved document has no PDF of its own yet
		cands = []
		if self.last_output and self.last_output.lower().endswith(".pdf"):
			cands.append(self.last_output)
		cands.append(os.path.splitext(main)[0] + ".pdf")
		for c in cands:
			if os.path.isfile(c) and os.path.splitext(os.path.basename(c))[0].lower() == os.path.splitext(os.path.basename(main))[0].lower():
				return c
		return None

	def _preview_stale(self, pdf):
		"""True when a file of the document was changed after the PDF was made."""
		try:
			made = os.path.getmtime(pdf)
		except OSError:
			return False
		self._store()
		for d in self.docs:
			if d.modified:
				return True
			try:
				if d.path and os.path.getmtime(d.path) > made + 1:
					return True
			except OSError:
				pass
		return False

	def on_page_preview(self):
		"""Every page of the PDF at a glance, with the page setup beside it (Build, Page Preview)."""
		if self.building:
			ui.message("A build is running. Page Preview opens when it is finished; press Shift+F7 again then.")
			return
		if not self._build_targets():
			ui.message("There is nothing to preview. Open a document or a project first.")
			return
		pdf = self._preview_pdf()
		if not pdf:
			ui.message("There is no PDF yet, so it is built first.")
			self._preview_build(None)
			return
		note = "These pages are older than your last changes: Update the pages builds them again." if self._preview_stale(pdf) else ""
		self._open_preview(pdf, note)

	def _open_preview(self, pdf, note=""):
		ctx = self._doc_settings_context()
		if ctx is None:
			return
		r = preview.show(self, self, pdf, ctx["res"].options, note)
		self.plugin.save_cfg()
		if r == preview.ID_SETTINGS:
			if self.on_doc_settings(None, page="Page"):
				ui.message("Building the PDF again to show the new pages.", interrupt=False)
				self._preview_build(None)
				return
		self.focus_main()

	def _preview_build(self, dialog):
		"""Build the PDF of the main file; then show it in the open preview ``dialog``, or open the preview."""
		targets = self._build_targets()
		if not targets:
			return False
		v = dict(self.plugin.cfg.get("last_build", {}))
		v["fmt"] = [f[0] for f in builder.FORMATS].index("pdf")
		v["path"] = targets[0][1]
		v["open_after"] = False

		def after(res):
			if dialog is not None:
				if dialog:
					dialog.built(res)
				return bool(dialog)
			if res.ok and res.output and os.path.isfile(res.output):
				wx.CallAfter(self._open_preview, res.output)
				return True
			return False  # the usual message and list of errors

		v["_after"] = after
		return bool(self.run_build(v))

	def preview_update(self, dialog, opts):
		"""Update in the Page Preview: write the page setup ``opts``, save and build again. True when the build started."""
		ctx = self._doc_settings_context()
		if ctx is None or not self._apply_doc_settings(ctx, opts, confirm=False):
			return False
		return self._preview_build(dialog)

	def open_output_folder(self):
		target = self.last_output or (self.project.path if self.project else (self.docs[self.cur].path if self.cur >= 0 else None))
		if not target:
			ui.message("Build first")
			return
		try:
			os.startfile(os.path.dirname(target))
		except (OSError, AttributeError) as exc:
			ui.message("Could not open the folder: %s" % exc)

	def _main_target(self):
		if self.project:
			return self.project.path
		if self.cur >= 0:
			return self.docs[self.cur].path
		return None

	def clean_aux(self):
		main = self._main_target()
		if not main:
			ui.message("Open a project or a saved document first")
			return
		files = builder.aux_files(main, self.plugin.cfg)
		if not files:
			ui.message("There are no auxiliary files")
			return
		if wx.MessageBox("Delete %d auxiliary file(s) of %s (.aux, .log, .toc and similar)? Your .tex, .bib and PDF files are kept." % (len(files), os.path.basename(main)),
				"Clean", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		n = builder.clean(main, self.plugin.cfg)
		ui.message("%d file(s) deleted" % n)

	# --- problems
	def _issue_where(self, issue):
		"""(file name, line) for describe()."""
		return (os.path.basename(issue.path) if issue.path else None, issue.line)

	def _issue_details(self, what, issue):
		if what == "names":
			return self._issue_where(issue)
		src = None
		if issue.path and issue.line:
			try:
				lines = self.read_text(issue.path).split("\n")
				if 0 < issue.line <= len(lines):
					src = lines[issue.line - 1]
			except (IOError, OSError):
				src = None
		return issue.details(src)

	def cmd_errors(self):
		if not self.problems:
			if self.last_result is None and not self.problems_title:
				ui.message("No build or check has been run yet. F5 builds, F4 checks.")
			else:
				ui.message("No errors or warnings")
			return
		errs = len([i for i in self.problems if i.severity == "error"])
		title = "%s: %d error(s), %d warning(s)" % (self.problems_title or "Errors and warnings", errs, len(self.problems) - errs)
		dlg = dialogs.ProblemsDialog(self, title, self.problems, self._issue_details, self._log_text if self.last_result else None)
		try:
			dlg.ShowModal()
			r = dlg.result
		finally:
			dlg.Destroy()
		if r is not None:
			self._err_index = self.problems.index(r)
			self.goto_issue(r)
		else:
			self.focus_main()

	def nav_error(self, delta):
		issues = self.problems
		if not issues:
			ui.message("No errors or warnings. F5 builds, F4 checks.")
			return
		cur = self._err_index
		if cur is None or cur >= len(issues):
			i = 0 if delta > 0 else len(issues) - 1
		else:
			i = cur + delta
		if i < 0 or i >= len(issues):
			ui.message("This is the last one" if delta > 0 else "This is the first one")
			return
		self._err_index = i
		ui.message("%d of %d: %s" % (i + 1, len(issues), issues[i].describe(*self._issue_where(issues[i]))))
		self.goto_issue(issues[i], announce=False)

	def _log_text(self):
		res = self.last_result
		if res is None:
			return "No build has been run yet."
		head = [res.message] + res.notes + [""] + res.report + [""]
		for i in res.errors()[:20]:
			head.append(i.describe(*self._issue_where(i)))
		return "\n".join(head) + "\n\n" + (res.log or "")

	def cmd_log(self):
		if self.last_result is None:
			ui.message("No build has been run yet")
			return
		dialogs.show_text(self, "Build log", self._log_text())
		self.focus_main()

	def goto_issue(self, issue, announce=True):
		path, line = issue.path, issue.line
		if not path:
			ui.message("%s. %s %s" % (issue.describe(), issue.help, issue.fix))
			return
		if not os.path.isfile(path):
			ui.message("%s is not a file that can be opened here. %s" % (os.path.basename(path), issue.fix))
			return
		self.open_path(path, quiet=True)
		if issue.env and not line:
			target = texparse.unclosed_env_line(self._text().split("\n"), issue.env)
			if target is not None:
				line = target + 1
		if line:
			txt = self._goto_line(line - 1)
			if announce:
				ui.message("%s line %d: %s. %s" % (os.path.basename(path), line, txt.strip().rstrip("."), issue.message))
		elif announce:
			ui.message("%s: %s" % (os.path.basename(path), issue.message))

	def _run_check(self, main, engine_pref="auto"):
		texts = self.open_texts()
		try:
			text = self.read_text(main)
		except (IOError, OSError):
			return []
		engine = None
		if projmod.is_main_text(text):
			alltext = "\n".join(self.read_text(p) for p in projmod.tex_files(main, self.read_text))
			engine, _why = builder.choose_engine(engine_pref, alltext, projmod.expand_preamble(main, projmod.split_document(text)[0] or text, self.read_text))
		return lint.check_document(main, texts, self.plugin.cfg, engine)

	def check_document(self):
		self._store()
		main = self._main_target()
		if not main:
			if self.cur >= 0:
				ui.message("Save the document first")
			else:
				ui.message("Open a document or a project first")
			return
		last = self.plugin.cfg.get("last_build", {})
		issues = self._run_check(main, builder.ENGINES[min(int(last.get("engine", 0)), 3)])
		self._set_problems(issues, "Check of %s" % os.path.basename(main))
		if not issues:
			self._beep(880, 80)
			ui.message("No errors or warnings in %s%s" % (os.path.basename(main), " and its files" if self.project else ""))
			return
		errs = len([i for i in issues if i.severity == "error"])
		ui.message("%d error(s) and %d warning(s) found. The list is opening." % (errs, len(issues) - errs))
		wx.CallAfter(self.cmd_errors)

	# ------------------------------------------------------------------ crash recovery
	def _start_timer(self):
		try:
			secs = int(self.plugin.cfg.get("autosave_seconds", 15))
		except (TypeError, ValueError):
			secs = 15
		if self.timer is None:
			self.timer = wx.Timer(self)
			self.Bind(wx.EVT_TIMER, self._on_timer, self.timer)
		self.timer.Stop()
		if secs > 0:
			self.timer.Start(secs * 1000)

	def _on_timer(self, evt):
		self.autosave_now()

	def autosave_now(self):
		"""Copy unsaved documents to the recovery folder (used by the timer and when the program exits)."""
		try:
			self._store()
			self._flush_state()
			base = self.plugin.cfg_dir()
			for d in self.docs:
				if d.modified or (not d.path and d.text.strip()):
					if d.auto_text != d.text:
						recovery.save(base, d.uid, d.path, d.text, d.caret)
						d.auto_text = d.text
				else:
					recovery.remove(base, d.uid)
					d.auto_text = None
		except Exception:
			pass

	def start_up(self, restore=True):
		"""Called once after the window is shown: reopen the last session if wanted, then offer crash recovery."""
		try:
			if restore:
				self.restore_session()
		except Exception:
			logger.exc("could not restore the last session")
		self.offer_recovery()
		if not self.docs:
			self.show_workspace(announce=False)
		if sys.platform == "win32" and self.plugin.cfg.get("ask_missing_tools", True):
			# after the window has settled and the screen reader has read it
			wx.CallLater(2500, self._check_tools_at_start)

	# ---- MiKTeX and Pandoc not installed

	def _check_tools_at_start(self):
		try:
			if self.building or getattr(self, "installing", "") or not (self.IsActive() and self.IsEnabled()):
				return
			self.offer_missing_tools(at_start=True)
		except Exception:
			logger.exc("checking for MiKTeX and Pandoc failed")

	def offer_missing_tools(self, at_start=False):
		"""Offer to install each of MiKTeX and Pandoc that is not found."""
		if getattr(self, "installing", ""):
			ui.message("%s is being installed. LaTeX Builder tells you when it is finished." % builder.TOOLS[self.installing]["name"])
			return
		missing = builder.missing_tools(self.plugin.cfg)
		if not missing:
			if not at_start:
				ui.message("MiKTeX and Pandoc are both installed. Tools, Check Installation shows where.")
			return
		for key in missing:
			if not self.offer_missing_tool(key, at_start=at_start):
				break

	def offer_missing_tool(self, key, at_start=False):
		"""Show the dialog for MiKTeX ("latex") or Pandoc ("pandoc"). Returns False when the user stopped (Not now with
		asking turned off, or an install started)."""
		cfg = self.plugin.cfg
		t = builder.TOOLS[key]
		if getattr(self, "installing", ""):
			ui.message("%s is being installed. LaTeX Builder tells you when it is finished." % builder.TOOLS[self.installing]["name"])
			return False
		action, ask_again = dialogs.missing_tool_dialog(self, key, bool(builder.winget_exe()), at_start)
		if bool(ask_again) != cfg.get("ask_missing_tools", True):
			cfg["ask_missing_tools"] = bool(ask_again)
			self.plugin.save_cfg()
		if action == "install":
			self.install_tool(key)
			return False
		if action == "page":
			wx.LaunchDefaultBrowser(t["url"])
			ui.message("Opening the %s download page in your web browser. After installing it, build again." % t["name"])
			return False
		if action == "folder":
			self._choose_tool_location(key)
			return True
		ui.message("Not now. Tools, Get MiKTeX or Pandoc offers it again.")
		return ask_again or not at_start

	def _choose_tool_location(self, key):
		cfg = self.plugin.cfg
		t = builder.TOOLS[key]
		if key == "latex":
			d = wx.DirDialog(self, "Choose the folder that has pdflatex.exe", defaultPath=cfg.get("latex_dir", ""), style=wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST)
		else:
			d = wx.FileDialog(self, "Choose pandoc.exe", wildcard="Programs (*.exe)|*.exe|All files (*.*)|*.*", style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
		try:
			if d.ShowModal() != wx.ID_OK:
				return
			path = d.GetPath()
		finally:
			d.Destroy()
		old = cfg.get("latex_dir" if key == "latex" else "pandoc_path", "")
		cfg["latex_dir" if key == "latex" else "pandoc_path"] = path
		if builder.tool_found(key, cfg):
			self.plugin.save_cfg()
			ui.message("%s found. It is saved in Tools, Preferences." % t["name"])
		else:
			cfg["latex_dir" if key == "latex" else "pandoc_path"] = old
			wx.MessageBox("%s was not found there. For MiKTeX choose the folder that has pdflatex.exe, usually ending in miktex\\bin\\x64; "
				"for Pandoc choose pandoc.exe." % t["name"], "Not found", wx.OK | wx.ICON_WARNING, self)

	def install_tool(self, key):
		"""Install MiKTeX or Pandoc in the background and say when it is done: with winget when Windows has it,
		otherwise (or when winget fails) LaTeX Builder downloads the official installer itself, checks it and runs it."""
		t = builder.TOOLS[key]
		self.installing = key
		self.install_job = builder.BuildJob()
		use_winget = bool(builder.winget_exe())
		ui.message("Installing %s. This can take several minutes; you can keep working. Windows may ask for permission." % t["name"])
		logger.log("installing %s (%s)" % (key, "winget" if use_winget else "download"))

		def progress(done, total):
			if done < 0:
				wx.CallAfter(ui.message, "%s is downloaded and checked. Installing it now." % t["name"], interrupt=False)
			else:
				mb = "%d of %d MB" % (done // 1048576, total // 1048576) if total else "%d MB" % (done // 1048576)
				wx.CallAfter(self._status, "Downloading %s: %s" % (t["name"], mb))

		def work():
			log = ""
			ok = False
			try:
				if use_winget:
					ok, log = builder.winget_install(key, self.install_job)
				if not ok and not self.install_job.cancelled:
					if use_winget:
						log += "\n\nThe Windows Package Manager did not install it, so LaTeX Builder downloads the installer itself.\n"
						wx.CallAfter(ui.message, "Downloading the %s installer." % t["name"], interrupt=False)
					ok2, log2 = builder.direct_install(key, self.install_job, progress)
					ok, log = ok2, (log + "\n" + log2).strip()
			except Exception as exc:
				ok, log = False, "%s\nThe installation failed: %s" % (log, exc)
			wx.CallAfter(self._install_done, key, ok, log)

		threading.Thread(target=work, daemon=True).start()

	def _status(self, text):
		try:
			self.SetStatusText(text[:200])
		except Exception:
			pass

	def _install_done(self, key, ok, log):
		self.installing = ""
		t = builder.TOOLS[key]
		logger.log("install %s: ok=%s\n%s" % (key, ok, log[-2000:]))
		if builder.tool_found(key, self.plugin.cfg):
			self._beep(880, 120)
			msg = "%s is installed. You can build now." % t["name"]
			if key == "latex":
				msg += " MiKTeX downloads the packages a document needs the first time it is built, so the first build takes longer."
			ui.message(msg)
			return
		self._beep(220, 300)
		if ok:
			text = ("%s was installed, but LaTeX Builder cannot find it yet. Close and start LaTeX Builder again; "
				"if it is still not found, set its place in Tools, Preferences.\n\n%s" % (t["name"], log))
		else:
			text = ("%s could not be installed. You can open the download page and install it yourself: %s\n\n"
				"What happened:\n%s" % (t["name"], t["url"], log))
		ui.message(text.split("\n")[0])
		if self.IsActive() and self.IsEnabled():
			dialogs.show_text(self, "Installing %s" % t["name"], text)
			self.focus_main()

	def restore_session(self):
		cfg = self.plugin.cfg
		if not cfg.get("reopen_session", False):
			return
		sess = cfg.get("session") or {}
		proj = sess.get("project", "")
		if proj and os.path.isfile(proj) and not proj.lower().endswith(".texproj"):
			self.project = MainProject(proj)
		files = [f for f in sess.get("files", []) if os.path.isfile(f)]
		for f in files:
			self.open_path(f, quiet=True)
		cur = sess.get("current", "")
		if cur:
			for i, d in enumerate(self.docs):
				if d.path and same(d.path, cur):
					self._show(i, announce=False)
					break
		self._update_title()
		if files or self.project:
			ui.message("Reopened %d file(s)%s. The cursor is where you stopped." % (len(files), (" and project " + self.project.name) if self.project else ""))

	def offer_recovery(self):
		base = self.plugin.cfg_dir()
		mine = set(d.uid for d in self.docs)
		entries = [e for e in recovery.pending(base) if e["uid"] not in mine]
		if not entries:
			return
		names = ", ".join((os.path.basename(e["path"]) if e.get("path") else "Untitled") for e in entries[:8])
		dlg = wx.MessageDialog(
			self,
			"LaTeX Builder found %d document(s) with unsaved changes from an earlier session, for example after a crash: %s.\n\nRecover them now?" % (len(entries), names),
			"Recover unsaved work", wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION,
		)
		dlg.SetYesNoCancelLabels("&Recover", "&Discard", "&Ask me next time")
		try:
			r = dlg.ShowModal()
		finally:
			dlg.Destroy()
		if r == wx.ID_CANCEL:
			return
		if r == wx.ID_NO:
			for e in entries:
				recovery.remove(base, e["uid"])
			ui.message("Unsaved work discarded")
			return
		first = None
		for e in entries:
			recovery.remove(base, e["uid"])
			doc = Doc(e.get("path") or None, e["text"], True)
			doc.caret = int(e.get("caret", 0))
			self._store()
			self.docs.append(doc)
			if first is None:
				first = len(self.docs) - 1
		self._show(first, announce=False)
		ui.message("%d document(s) recovered. They are marked as modified; save them to keep the changes." % len(entries))

	# ------------------------------------------------------------------ view
	def _view_font(self):
		size = int(self.plugin.cfg.get("editor_font_size", 12))
		face = self.plugin.cfg.get("editor_font_face", "")
		return wx.Font(size, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL, False, face)

	def _apply_view(self, preserve=True):
		"""Apply the editor font, size and colours."""
		try:
			tc = self.tc
			mod = tc.IsModified()
			font = self._view_font()
			theme = dict((t[0], t) for t in THEMES).get(self.plugin.cfg.get("theme", "default"), THEMES[0])
			if theme[2] is None:
				fg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
				bg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
			else:
				fg, bg = wx.Colour(*theme[2]), wx.Colour(*theme[3])
			tc.SetFont(font)
			tc.SetBackgroundColour(bg)
			tc.SetForegroundColour(fg)
			attr = wx.TextAttr(fg, bg, font)
			tc.SetDefaultStyle(attr)
			tc.SetStyle(0, tc.GetLastPosition(), attr)
			tc.Refresh()
			if preserve and not mod:
				tc.DiscardEdits()
		except Exception:
			logger.exc("apply view failed")

	def _zoom(self, delta):
		cfg = self.plugin.cfg
		size = 12 if delta == 0 else max(8, min(72, int(cfg.get("editor_font_size", 12)) + delta))
		cfg["editor_font_size"] = size
		self.plugin.save_cfg()
		self._apply_view()
		ui.message("Text size %d points" % size)

	def on_editor_font(self, evt):
		cfg = self.plugin.cfg
		r = dialogs.editor_font_dialog(self, cfg.get("editor_font_face", ""), cfg.get("editor_font_size", 12))
		if r is None:
			return
		cfg["editor_font_face"], cfg["editor_font_size"] = r
		self.plugin.save_cfg()
		self._apply_view()
		ui.message("Editor font: %s, %d points" % (r[0] or "system default", r[1]))

	def on_theme(self, evt):
		cur = self.plugin.cfg.get("theme", "default")
		items = [(t[1], t[0]) for t in THEMES]
		keys = [t[0] for t in THEMES]
		r = dialogs.choose(self, "Colour theme", items, show_filter=False, initial=keys.index(cur) if cur in keys else 0)
		if r is None:
			return
		self.plugin.cfg["theme"] = r
		self.plugin.save_cfg()
		self._apply_view()
		ui.message("Colour theme: %s" % dict((t[0], t[1]) for t in THEMES)[r])

	def on_global_preferences(self, evt):
		if dialogs.preferences_dialog(self):
			self.plugin.save_cfg()
			self._start_timer()
			self.set_wrap(self.plugin.cfg.get("word_wrap", True), announce=False)
			self._apply_view()
			ui.message("Preferences saved")
		self._refresh_menus_if_needed()
		self.focus_main()

	def on_installation(self, evt):
		"""The programs are asked for their versions in the background (this takes a few seconds), so the window
		never stops answering; the report opens when it is ready."""
		if getattr(self, "_checking_install", False):
			ui.message("Still checking the installation. Please wait.")
			return
		kept = getattr(self, "_install_report", None)
		self._install_report = None
		if kept and time.time() - kept[0] < 120:
			dialogs.show_text(self, "Installation", kept[1])
			self.focus_main()
			return
		self._checking_install = True
		ui.message("Checking the installation. Please wait.")
		self._status("Checking the installation...")
		cfg = dict(self.plugin.cfg)

		def work():
			try:
				text = builder.installation_report(cfg)
			except Exception as exc:
				logger.exc("installation report")
				text = "The installation could not be checked: %s" % exc
			wx.CallAfter(self._installation_ready, text)

		threading.Thread(target=work, daemon=True).start()

	def _installation_ready(self, text):
		self._checking_install = False
		if not self:
			return
		self._status("")
		if not self.IsEnabled():
			# another window of LaTeX Builder is open: keep the report instead of jumping over it
			self._install_report = (time.time(), text)
			ui.message("The installation check is finished. Tools, Check Installation shows it.", interrupt=False)
			return
		dialogs.show_text(self, "Installation", text)
		self.focus_main()

	def on_statistics(self, evt):
		text = self._text()
		st = texparse.statistics(text)
		parts = ["%d lines, %d words, %d characters" % (st["lines"], st["words"], st["characters"])]
		heads = [(k, st["headings"][k]) for k in texparse.LEVELS if k in st["headings"]]
		parts.append(", ".join("%d %s%s" % (n, k, "" if n == 1 else "s") for k, n in heads) if heads else "no headings")
		parts.append("%d footnotes or endnotes, %d environments" % (st["notes"], st["environments"]))
		sel = self._sel_text()
		if sel.strip():
			parts.append("Selection: %d words, %d characters" % (len(sel.split()), len(sel)))
		ui.message(". ".join(parts))

	def _speak_plain(self, src):
		plain = texparse.plain_text(src)
		if not plain:
			ui.message("Nothing to read here")
			return
		if len(plain) > 4000:
			plain = plain[:4000] + " ... The text was shortened."
		ui.message(plain)

	def on_read_section(self, evt):
		sel = self._sel_text()
		if sel.strip():
			self._speak_plain(sel)
			return
		lines = self._text().split("\n")
		a, b = texparse.section_range(lines, self._cur_line())
		self._speak_plain("\n".join(lines[a:b]))

	def on_read_paragraph(self, evt):
		lines = self._text().split("\n")
		a, b = texparse.paragraph_range(lines, self._cur_line())
		self._speak_plain("\n".join(lines[a:b]))

	def on_read_line(self, evt):
		lines = self._text().split("\n")
		self._speak_plain(lines[self._cur_line()])

	# ------------------------------------------------------------------ packages
	def package_target(self):
		"""(path or None, text, is_current_document): the main file whose preamble holds the packages.
		The current document when it has \\begin{document}, else the project main file; text is None if neither."""
		found = None
		if self.cur >= 0:
			self._store()
			d = self.docs[self.cur]
			if pkgedit.preamble_end(d.text) is not None:
				found = (d.path, d.text, True)
		if found is None and self.project:
			try:
				found = (self.project.path, self.read_text(self.project.path), False)
			except (IOError, OSError):
				found = None
		if found is None:
			return None, None, False
		# a main file whose settings live in Macros/Macros.tex: packages go there
		path, text, _cur = found
		sp = projmod.settings_file(path, text, self.read_text) if path and not pkgedit.is_settings_file(text) else None
		if sp:
			cur_doc = self.docs[self.cur] if self.cur >= 0 else None
			return sp, self.read_text(sp), bool(cur_doc and cur_doc.path and same(cur_doc.path, sp))
		return found

	def packages_in_use(self):
		return list(self.package_uses().keys())

	def package_uses(self):
		"""Packages loaded in the preamble (also lines typed by hand): dict name -> PackageUse, in order."""
		_p, text, _c = self.package_target()
		out = {}
		for u in pkgedit.find_packages(text or ""):
			out.setdefault(u.name, u)
		return out

	def _replace_doc_text(self, new):
		"""Change the current document to ``new``, replacing only the part that differs (keeps Undo and the caret)."""
		old = self._text()
		if old == new:
			return
		n = min(len(old), len(new))
		a = 0
		while a < n and old[a] == new[a]:
			a += 1
		b = 0
		while b < n - a and old[len(old) - 1 - b] == new[len(new) - 1 - b]:
			b += 1
		sa, sb = self._sel_idx()
		old_end = len(old) - b
		delta = len(new) - len(old)

		def shift(x):
			return x + delta if x >= old_end else min(x, a)

		self._replace_range(a, old_end, new[a:len(new) - b], select=False)
		self._set_sel_idx(shift(sa), shift(sb))
		self.tc.MarkDirty()
		self._update_title()

	def set_package(self, name, options=None, merge=False):
		"""Load ``name`` with ``options`` (list or string), or change the options of the line that loads it.
		Returns a sentence for the screen reader."""
		path, text, current = self.package_target()
		opts = pkgedit.split_options(options) if isinstance(options, str) else list(options or [])
		if text is None:
			if self.cur >= 0:
				self._insert_text(pkgedit.command(name, opts) + "\n", block=True)
				return "This file has no \\begin{document}, so \\usepackage{%s} was inserted at the cursor. Move it into the preamble of the main file." % name
			return "Open a document first."
		new, what = pkgedit.set_package(text, name, opts, merge)
		if pkgedit.is_settings_file(text):
			where = "the settings file %s" % os.path.basename(path)
		else:
			where = "this document" if current else "the main file %s" % os.path.basename(path)
		if what == "same":
			u = pkgedit.find(text, name)
			return "%s is already loaded in %s%s, line %d. Nothing was changed." % (name, where, (" with the options " + pkgedit.join_options(u.options)) if u.options else "", u.line + 1)
		if current:
			self._replace_doc_text(new)
		else:
			self._edit_text(path, lambda t: pkgedit.set_package(t, name, opts, merge)[0])
		u = pkgedit.find(new, name)
		line = (", line %d" % (u.line + 1)) if u else ""
		if what == "added":
			return "Added %s to the preamble of %s%s." % (pkgedit.command(name, opts), where, line)
		return "Changed the options of %s in %s%s: %s." % (name, where, line, pkgedit.join_options(opts) or "no options")

	def add_package(self, name, options=""):
		"""Add \\usepackage{name} where it belongs, or report how it is loaded already."""
		_p, text, _c = self.package_target()
		if text is not None and not options:
			u = pkgedit.find(text, name)
			if u is not None:
				return "%s is already loaded%s, line %d. Choose Options to change them." % (name, (" with the options " + pkgedit.join_options(u.options)) if u.options else " without options", u.line + 1)
		return self.set_package(name, options)

	def remove_package(self, name):
		path, text, current = self.package_target()
		if text is None:
			return "Open a main file or a project first."
		new = pkgedit.remove_package(text, name)
		if new is None:
			return "%s is not loaded." % name
		if current:
			self._replace_doc_text(new)
		else:
			self._edit_text(path, lambda t: pkgedit.remove_package(t, name))
		return "%s was removed from the preamble." % name

	def act_packages(self, snip):
		dlg = dialogs.PackageManagerDialog(self)
		try:
			dlg.ShowModal()
		finally:
			dlg.alive = False
			dlg.Destroy()
		self.focus_main()

	def update_all_packages(self):
		if wx.MessageBox("Update all installed packages? This can take several minutes and needs an internet connection.", "Update packages", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
			return
		if self._pkg_busy:
			ui.message("A package update is already running")
			return
		self._pkg_busy = True
		cfg = dict(self.plugin.cfg)
		ui.message("Updating all packages. Please wait.")
		logger.log("update all packages")

		def worker():
			try:
				result = builder.update_packages(cfg)
			except Exception:
				logger.exc("package update failed")
				result = (False, "The update failed.")
			wx.CallAfter(done, result)

		def done(result):
			self._pkg_busy = False
			ok, _log = result
			logger.log("package update finished: ok=%s" % ok)
			ui.message("Packages updated." if ok else "The update reported a problem. See the log for details.")

		threading.Thread(target=worker, daemon=True).start()

	# ------------------------------------------------------------------ logs
	def _diagnostics(self):
		import platform
		out = ["LaTeX Builder %s" % VERSION, "Python %s, %s" % (platform.python_version(), platform.platform())]
		try:
			out.append("wxPython %s" % wx.version())
		except Exception:
			pass
		try:
			import buildVersion
			out.append("screen reader %s" % buildVersion.version)
		except Exception:
			pass
		cfg = self.plugin.cfg
		out.append("LaTeX: %s" % (builder.tex_tool("pdflatex", cfg) or "not found"))
		out.append("XeLaTeX: %s" % (builder.tex_tool("xelatex", cfg) or "not found"))
		out.append("Pandoc: %s" % (builder.find_tool("pandoc", cfg.get("pandoc_path", "")) or "not found"))
		out.append("Open documents: %d, project: %s" % (len(self.docs), self.project.path if self.project else "none"))
		return "\n".join(out)

	def _log_report(self):
		return "System information\n%s\n\nProgram log (newest at the end)\n%s" % (self._diagnostics(), logger.read_tail(400))

	def on_view_log(self, evt):
		dialogs.show_text(self, "Program log (newest at the end)", self._log_report(), caret_end=True)
		self.focus_main()

	def on_copy_log(self, evt):
		text = self._log_report()
		if wx.TheClipboard.Open():
			try:
				wx.TheClipboard.SetData(wx.TextDataObject(text))
			finally:
				wx.TheClipboard.Close()
			ui.message("The program log was copied to the clipboard")
		else:
			ui.message("Could not open the clipboard")

	def on_nvda_log(self, evt):
		dialogs.show_text(self, "Screen reader log entries about LaTeX Builder", logger.nvda_log_entries(), caret_end=True)
		self.focus_main()

	def on_open_log_folder(self, evt):
		p = logger.path()
		if not p:
			ui.message("There is no log yet")
			return
		try:
			os.startfile(os.path.dirname(p))
		except (OSError, AttributeError) as exc:
			ui.message("Could not open the folder: %s" % exc)

	def on_clear_log(self, evt):
		if wx.MessageBox("Delete the program log?", "LaTeX Builder", wx.YES_NO | wx.ICON_QUESTION, self) == wx.YES:
			logger.clear()
			ui.message("The program log was cleared")

	# ------------------------------------------------------------------ help
	def on_manual(self, evt):
		dialogs.show_manual(self)
		self.focus_main()

	def on_about(self, evt):
		name = "LaTeX Builder for NVDA" if getattr(self.plugin, "is_addon", True) else "LaTeX Builder"
		dialogs.show_text(self, "About", "%s\nVersion %s\n\nAn accessible LaTeX editor, navigator and builder.\nUses MiKTeX or TeX Live and Pandoc installed on this computer.\n\nCreated by Narayan Raikar\nEmail: audioaccessvision@gmail.com\n\nFree software under the GNU General Public License, version 3 or later. There is no warranty." % (name, VERSION))


def _insert_before_begin(text, code):
	m = re.search(r"^[ \t]*\\begin\{document\}", text, re.M)
	if not m:
		return None
	return text[:m.start()] + code + text[m.start():]
