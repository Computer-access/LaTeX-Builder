# -*- coding: utf-8 -*-
"""Page Preview: every page of the built PDF at a glance, with the page setup beside it.

The pages are drawn as pictures by pdftoppm and their text is read by pdftotext; both come with MiKTeX, so no other
program is needed. Changing the page setup here writes it into the preamble, builds the PDF again and shows the new
pages. For screen reader users the list of pages and the text of each page say the same as the pictures."""

import copy
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

import ui
import wx

from . import builder
from . import ctxmenu
from . import dialogs
from . import logger
from . import pagesetup
from . import project as projmod

PER_ROW = ["1", "2", "3", "4", "6", "8"]
ID_SETTINGS = wx.NewIdRef()
_PAGE_FILE = re.compile(r"^p-(\d+)\.png$", re.I)


def page_texts(pdf, cfg):
	"""The text of every page (a list), or None when pdftotext is missing."""
	exe = builder.tex_tool("pdftotext", cfg)
	if not exe:
		return None
	out = builder._quick([exe, "-enc", "UTF-8", "-layout", pdf, "-"], timeout=180)
	if not out:
		return []
	pages = out.replace("\r\n", "\n").split("\f")
	if pages and not pages[-1].strip():
		pages.pop()
	return pages


def first_words(text, n=8):
	words = text.split()
	if not words:
		return "(no text)"
	return " ".join(words[:n]) + (" ..." if len(words) > n else "")


def ready_pages(folder, finished):
	"""{page number: picture file} for the pictures pdftoppm has finished writing."""
	found = {}
	try:
		names = os.listdir(folder)
	except OSError:
		return found
	for name in names:
		m = _PAGE_FILE.match(name)
		if m:
			found[int(m.group(1))] = os.path.join(folder, name)
	if not finished and found:
		# the picture with the highest number may still be being written
		found.pop(max(found))
	return found


def quick_options(opts, vals):
	"""``opts`` with the values of the quick page setup put in. Paper or margin changes turn the geometry package on,
	because without it LaTeX keeps its own margins."""
	o = copy.deepcopy(projmod.normalize_options(opts))
	page_keys = ("paper", "paper_width", "paper_height", "orientation", "margin_all", "margin_top", "margin_bottom", "margin_left", "margin_right")
	if any(str(o.get(k, "")) != str(vals[k]) for k in page_keys if k in vals):
		o["use_geometry"] = True
	o.update(vals)
	return projmod.normalize_options(o)


class PageGrid(wx.ScrolledWindow):
	"""The pages side by side; a click chooses one, a double click shows it large (and back)."""

	GAP = 14
	LABEL = 20

	def __init__(self, parent, on_select, on_activate):
		wx.ScrolledWindow.__init__(self, parent, style=wx.VSCROLL | wx.FULL_REPAINT_ON_RESIZE)
		self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
		self.SetScrollRate(0, 20)
		self.on_select, self.on_activate = on_select, on_activate
		self.count = 0
		self.files = {}
		self.per_row = 4
		self.selected = 0
		self.ratio = 1.414
		self._cache = {}
		self.Bind(wx.EVT_PAINT, self._paint)
		self.Bind(wx.EVT_SIZE, lambda e: (self._layout(), e.Skip()))
		self.Bind(wx.EVT_LEFT_DOWN, self._click)
		self.Bind(wx.EVT_LEFT_DCLICK, self._dclick)

	def AcceptsFocusFromKeyboard(self):
		return False  # the list of pages is the keyboard way; this is for the eyes

	def set_pages(self, count, files):
		if count != self.count or files != self.files:
			changed = {k for k in files if self.files.get(k) != files[k]}
			self.count, self.files = count, dict(files)
			for key in [k for k in self._cache if k[0] in changed or k[0] not in files]:
				del self._cache[key]
			if files and not self._cache:
				self._measure(files[min(files)])
			self._layout()
			self.Refresh()

	def clear(self):
		self._cache.clear()
		self.files = {}

	def _measure(self, path):
		with wx.LogNull():
			img = wx.Image(path, wx.BITMAP_TYPE_PNG)
		if img.IsOk() and img.GetWidth():
			self.ratio = img.GetHeight() / float(img.GetWidth())

	def _cell(self):
		w = self.GetClientSize().width
		cw = max(60, (w - self.GAP * (self.per_row + 1)) // self.per_row)
		ch = int(cw * self.ratio)
		return cw, ch

	def _layout(self):
		cw, ch = self._cell()
		rows = (self.count + self.per_row - 1) // self.per_row if self.count else 0
		self.SetVirtualSize((-1, rows * (ch + self.LABEL + self.GAP) + self.GAP))

	def _rect(self, i):
		cw, ch = self._cell()
		r, c = divmod(i, self.per_row)
		return wx.Rect(self.GAP + c * (cw + self.GAP), self.GAP + r * (ch + self.LABEL + self.GAP), cw, ch)

	def _bitmap(self, i, cw, ch):
		key = (i + 1, cw)
		bmp = self._cache.get(key)
		if bmp is None and (i + 1) in self.files:
			with wx.LogNull():
				img = wx.Image(self.files[i + 1], wx.BITMAP_TYPE_PNG)
			if img.IsOk():
				bmp = wx.Bitmap(img.Scale(cw, ch, wx.IMAGE_QUALITY_HIGH))
				if len(self._cache) > 80:
					self._cache.pop(next(iter(self._cache)))
				self._cache[key] = bmp
		return bmp

	def _paint(self, evt):
		dc = wx.AutoBufferedPaintDC(self)
		self.DoPrepareDC(dc)
		dc.SetBackground(wx.Brush(wx.Colour(128, 128, 128)))
		dc.Clear()
		if not self.count:
			return
		cw, ch = self._cell()
		top = self.CalcUnscrolledPosition(0, 0)[1]
		bottom = top + self.GetClientSize().height
		row_h = ch + self.LABEL + self.GAP
		first = max(0, (top - self.GAP) // row_h) * self.per_row
		last = min(self.count, ((bottom // row_h) + 1) * self.per_row)
		dc.SetFont(wx.Font(wx.FontInfo(9)))
		for i in range(first, last):
			r = self._rect(i)
			dc.SetPen(wx.TRANSPARENT_PEN)
			dc.SetBrush(wx.Brush(wx.Colour(70, 70, 70)))
			dc.DrawRectangle(r.x + 4, r.y + 4, r.width, r.height)
			bmp = self._bitmap(i, cw, ch)
			if bmp:
				dc.DrawBitmap(bmp, r.x, r.y)
			else:
				dc.SetBrush(wx.WHITE_BRUSH)
				dc.DrawRectangle(r)
			if i == self.selected:
				dc.SetPen(wx.Pen(wx.Colour(0, 102, 204), 4))
				dc.SetBrush(wx.TRANSPARENT_BRUSH)
				dc.DrawRectangle(r.x - 3, r.y - 3, r.width + 6, r.height + 6)
			dc.SetTextForeground(wx.WHITE)
			label = "Page %d" % (i + 1)
			tw = dc.GetTextExtent(label)[0]
			dc.DrawText(label, r.x + (r.width - tw) // 2, r.y + r.height + 4)

	def _hit(self, evt):
		x, y = self.CalcUnscrolledPosition(evt.GetX(), evt.GetY())
		for i in range(self.count):
			if self._rect(i).Contains(x, y):
				return i
		return None

	def _click(self, evt):
		i = self._hit(evt)
		if i is not None:
			self.select(i)
			self.on_select(i)

	def _dclick(self, evt):
		i = self._hit(evt)
		if i is not None:
			self.on_activate(i)

	def select(self, i, scroll=True):
		self.selected = i
		if scroll and self.count:
			r = self._rect(i)
			top = self.CalcUnscrolledPosition(0, 0)[1]
			h = self.GetClientSize().height
			if r.y - self.GAP < top or r.y + r.height + self.LABEL > top + h:
				self.Scroll(0, max(0, (r.y - self.GAP) // 20))
		self.Refresh()


class PreviewDialog(wx.Dialog):
	"""``editor`` is the main window; it writes the settings and builds the PDF (see Editor.preview_update)."""

	def __init__(self, parent, editor, pdf, opts, note=""):
		wx.Dialog.__init__(self, parent, title="Page Preview: %s" % os.path.basename(pdf),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX)
		self.editor, self.pdf, self.cfg = editor, pdf, dict(editor.plugin.cfg)
		self.opts = projmod.normalize_options(opts)
		self.texts = []
		self.proc = None
		self.folder = None
		self.folders = []
		self.updating = False
		self._build(note)
		self.Bind(wx.EVT_CLOSE, self._on_close)
		self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)
		area = wx.Display(wx.Display.GetFromWindow(parent) if parent else 0).GetClientArea()
		self.SetSize(int(area.width * 0.92), int(area.height * 0.9))
		self.CentreOnScreen()
		self.load(pdf, lambda n: ("Page Preview. %d page%s. %s" % (n, "" if n == 1 else "s", note)).strip())

	# ---------------------------------------------------------------- building the window
	def _build(self, note):
		w = self.opts
		main = wx.BoxSizer(wx.HORIZONTAL)

		left = wx.BoxSizer(wx.VERTICAL)
		left.Add(wx.StaticText(self, label="Pa&ges:"), 0, wx.ALL, 4)
		self.list = wx.ListBox(self, size=(280, 220))
		left.Add(self.list, 1, wx.EXPAND | wx.ALL, 4)
		left.Add(wx.StaticText(self, label="Te&xt of this page (as the PDF has it):"), 0, wx.ALL, 4)
		self.text = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2, size=(280, 220))
		left.Add(self.text, 1, wx.EXPAND | wx.ALL, 4)
		main.Add(left, 0, wx.EXPAND | wx.ALL, 4)

		mid = wx.BoxSizer(wx.VERTICAL)
		row = wx.BoxSizer(wx.HORIZONTAL)
		row.Add(wx.StaticText(self, label="Pages side b&y side:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
		self.per_row = wx.Choice(self, choices=PER_ROW)
		self.per_row.SetSelection(PER_ROW.index(str(self.cfg.get("preview_per_row", "4"))) if str(self.cfg.get("preview_per_row", "4")) in PER_ROW else 3)
		row.Add(self.per_row, 0, wx.RIGHT, 12)
		self.status = wx.StaticText(self, label=note)
		row.Add(self.status, 1, wx.ALIGN_CENTER_VERTICAL)
		mid.Add(row, 0, wx.EXPAND | wx.ALL, 4)
		self.grid = PageGrid(self, self._grid_select, self._grid_activate)
		self.grid.per_row = int(PER_ROW[self.per_row.GetSelection()])
		mid.Add(self.grid, 1, wx.EXPAND | wx.ALL, 4)
		main.Add(mid, 1, wx.EXPAND | wx.ALL, 4)

		right = wx.BoxSizer(wx.VERTICAL)
		box = wx.StaticBoxSizer(wx.VERTICAL, self, "Page setup")
		sb = box.GetStaticBox()
		fg = wx.FlexGridSizer(2, 4, 6)
		fg.AddGrowableCol(1)
		self.c = {}

		def add(key, label, ctrl):
			fg.Add(wx.StaticText(sb, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
			fg.Add(ctrl, 1, wx.EXPAND)
			self.c[key] = ctrl

		def combo(key, label, choices):
			add(key, label, wx.ComboBox(sb, value=str(w.get(key, "")), choices=choices, size=(130, -1)))

		add("paper", "&Paper size:", wx.Choice(sb, choices=[projmod.PAPER_LABELS[p].split(":")[0].split(" (")[0] for p in projmod.PAPERS], size=(200, -1)))
		self.c["paper"].SetSelection(dialogs._idx(projmod.PAPERS, w["paper"]))
		combo("paper_width", "Custom &width:", dialogs.PAPERSIZE_CHOICES)
		combo("paper_height", "Custom &height:", dialogs.PAPERSIZE_CHOICES)
		add("orientation", "&Orientation:", wx.Choice(sb, choices=["Portrait", "Landscape"]))
		self.c["orientation"].SetSelection(dialogs._idx(projmod.ORIENTATIONS, w["orientation"]))
		add("fontsize", "&Text size (points):", wx.Choice(sb, choices=projmod.FONT_SIZES))
		self.c["fontsize"].SetSelection(dialogs._idx(projmod.FONT_SIZES, w["fontsize"]))
		add("columns", "&Columns of text:", wx.Choice(sb, choices=["One", "Two"]))
		self.c["columns"].SetSelection(1 if str(w["columns"]) == "2" else 0)
		combo("margin_all", "Margins, &all sides:", dialogs.MARGIN_CHOICES)
		combo("margin_top", "Top margi&n:", dialogs.MARGIN_CHOICES)
		combo("margin_bottom", "&Bottom margin:", dialogs.MARGIN_CHOICES)
		combo("margin_left", "&Left or inner margin:", dialogs.MARGIN_CHOICES)
		combo("margin_right", "&Right or outer margin:", dialogs.MARGIN_CHOICES)
		combo("spacing", "Line &spacing:", dialogs.SPACING_CHOICES)
		box.Add(fg, 0, wx.EXPAND | wx.ALL, 4)
		self.c["twoside"] = wx.CheckBox(sb, label="Two-si&ded printing (pages mirror)")
		self.c["twoside"].SetValue(bool(w["twoside"]))
		box.Add(self.c["twoside"], 0, wx.ALL, 4)
		hint = wx.StaticText(sb, label="Empty margin boxes are as All sides. Type lengths with a unit: 2cm, 25mm, 1in.")
		hint.Wrap(300)
		box.Add(hint, 0, wx.ALL, 4)
		describe = wx.Button(sb, label="Descr&ibe this page...")
		describe.Bind(wx.EVT_BUTTON, self._describe)
		box.Add(describe, 0, wx.ALL, 4)
		# the ready-made setups last, as on every settings page
		box.Add(wx.StaticText(sb, label="Ready-&made page setup:"), 0, wx.LEFT | wx.TOP, 4)
		self.preset = wx.Choice(sb, choices=[l for l, _v in pagesetup.PRESETS], size=(300, -1))
		self.preset.SetSelection(0)
		box.Add(self.preset, 0, wx.EXPAND | wx.ALL, 4)
		fill = wx.Button(sb, label="&Fill in this page setup")
		fill.Bind(wx.EVT_BUTTON, self._fill)
		box.Add(fill, 0, wx.ALL, 4)
		right.Add(box, 0, wx.EXPAND | wx.ALL, 4)

		self.update_btn = wx.Button(self, label="&Update the pages")
		self.update_btn.SetToolTip("Writes the page setup into the document, saves, builds the PDF again and shows the new pages.")
		self.update_btn.Bind(wx.EVT_BUTTON, self._update)
		right.Add(self.update_btn, 0, wx.EXPAND | wx.ALL, 4)
		more = wx.Button(self, label="All Document S&ettings...")
		more.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(ID_SETTINGS))
		right.Add(more, 0, wx.EXPAND | wx.ALL, 4)
		viewer = wx.Button(self, label="Open in PDF &viewer")
		viewer.Bind(wx.EVT_BUTTON, self._viewer)
		right.Add(viewer, 0, wx.EXPAND | wx.ALL, 4)
		close = wx.Button(self, wx.ID_CLOSE, "Close")
		close.Bind(wx.EVT_BUTTON, lambda e: self.Close())
		right.Add(close, 0, wx.EXPAND | wx.ALL, 4)
		self.SetEscapeId(wx.ID_CLOSE)
		main.Add(right, 0, wx.EXPAND | wx.ALL, 4)

		self.SetSizer(main)
		self.list.Bind(wx.EVT_LISTBOX, self._list_select)
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self._grid_activate(self.list.GetSelection()))
		self.per_row.Bind(wx.EVT_CHOICE, self._per_row)
		self.menu_buttons = right
		ctxmenu.for_list(self.list, lambda: ctxmenu.buttons(right))
		ctxmenu.for_text(self.text)
		self.grid.Bind(wx.EVT_CONTEXT_MENU, self._grid_menu)

	def _grid_menu(self, evt):
		"""A right click on the picture of a page selects the page and opens the menu of the list."""
		at = self.grid.ScreenToClient(evt.GetPosition())
		x, y = self.grid.CalcUnscrolledPosition(at.x, at.y)
		page = next((i for i in range(self.grid.count) if self.grid._rect(i).Contains(x, y)), None)
		if page is not None:
			self.grid.select(page, scroll=False)
			self._grid_select(page)
		ctxmenu.popup(self.grid, at, lambda: ctxmenu.buttons(self.menu_buttons))

	# ---------------------------------------------------------------- the pages
	def load(self, pdf, announce=None):
		"""Show the pages of ``pdf``. Their text is read and their pictures are drawn in the background, so the window
		always answers; ``announce(count)`` gives what to say when the pages are known."""
		self.pdf = pdf
		self.SetTitle("Page Preview: %s" % os.path.basename(pdf))
		self._stop_render()
		self.grid.clear()
		self.grid.set_pages(0, {})
		self.texts = []
		self.texts_ready = False
		self.list.Set([])
		self.text.SetValue("")
		self.status.SetLabel("Reading the pages...")
		self._load_id = getattr(self, "_load_id", 0) + 1
		lid, cfg = self._load_id, self.cfg

		def read():
			try:
				texts = page_texts(pdf, cfg)
			except Exception:
				logger.exc("page texts")
				texts = None
			wx.CallAfter(self._texts_ready, lid, texts, announce)

		threading.Thread(target=read, daemon=True).start()
		exe = builder.tex_tool("pdftoppm", self.cfg)
		if not exe:
			return
		self.folder = tempfile.mkdtemp(prefix="lbpreview")
		self.folders.append(self.folder)
		try:
			self.proc = subprocess.Popen([exe, "-png", "-r", "72", pdf, os.path.join(self.folder, "p")], stdin=subprocess.DEVNULL,
				stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=builder.CREATE_NO_WINDOW)
		except OSError as exc:
			self.proc = None
			self._say("The pictures of the pages could not be made: %s" % exc)
			return
		proc = self.proc

		def watch():
			# look for new pictures while pdftoppm draws them; the window shows each as it comes
			while True:
				done = proc.poll() is not None
				wx.CallAfter(self._poll, proc)
				if done:
					return
				time.sleep(0.4)

		threading.Thread(target=watch, daemon=True).start()

	def _texts_ready(self, lid, texts, announce):
		if not self or lid != self._load_id:
			return  # the window is closed, or a newer PDF is being read
		if texts is None:
			# no pdftotext: the pictures still tell how many pages there are
			texts = [""] * self.grid.count
		self.texts = texts
		self.texts_ready = True
		count = len(texts)
		self._fill_list(count)
		if count > self.grid.count:
			self.grid.set_pages(count, self.grid.files)
		if self.proc is None:
			self.status.SetLabel(self._summary())
		else:
			self.status.SetLabel("%d page%s. Drawing the pages..." % (count, "" if count == 1 else "s"))
		if announce:
			ui.message(announce(count), interrupt=False)
		if not builder.tex_tool("pdftoppm", self.cfg):
			self._say("Pictures of the pages need pdftoppm, which comes with MiKTeX; the list and the text of the pages still work.")

	def _fill_list(self, count):
		sel = max(0, self.list.GetSelection())
		self.list.Set(["Page %d of %d: %s" % (i + 1, count, first_words(t)) for i, t in enumerate(self.texts)])
		if count:
			sel = min(sel, count - 1)
			self.list.SetSelection(sel)
			self._show_page(sel, scroll=True)
		else:
			self.text.SetValue("")

	def _poll(self, proc):
		if not self or proc is not self.proc:
			return  # an older drawing, or the window is closed
		finished = proc.poll() is not None
		files = ready_pages(self.folder, finished) if self.folder else {}
		count = max(len(self.texts), max(files) if files else 0)
		self.grid.set_pages(count, files)
		if finished:
			self.proc = None
			self.status.SetLabel(self._summary())

	def _summary(self):
		n = self.grid.count
		return "%d page%s. %s" % (n, "" if n == 1 else "s", pagesetup.describe_page(self.opts).split("\n")[0])

	def _stop_render(self):
		if self.proc and self.proc.poll() is None:
			try:
				self.proc.kill()
				self.proc.wait(3)
			except (OSError, subprocess.TimeoutExpired):
				pass
		self.proc = None

	def _show_page(self, i, scroll=True):
		if 0 <= i < len(self.texts):
			self.text.SetValue(self.texts[i].strip() or "(This page has no text the PDF can give: it may be empty or a picture.)")
		self.grid.select(i, scroll)

	def _list_select(self, evt):
		self._show_page(self.list.GetSelection())

	def _grid_select(self, i):
		if i < self.list.GetCount():
			self.list.SetSelection(i)
			self._show_page(i, scroll=False)

	def _grid_activate(self, i):
		"""Double click: one page large, and back to the pages side by side."""
		if i is None or i < 0:
			return
		if self.grid.per_row != 1:
			self._back_to = self.per_row.GetSelection()
			self.per_row.SetSelection(0)
		else:
			self.per_row.SetSelection(getattr(self, "_back_to", 3))
		self._per_row(None)
		self.grid.select(i)
		n = self.grid.per_row
		ui.message("Page %d large" % (i + 1) if n == 1 else "%d pages side by side" % n)

	def _per_row(self, evt):
		n = int(PER_ROW[self.per_row.GetSelection()])
		self.grid.per_row = n
		self.grid.clear()
		self.grid._layout()
		self.grid.select(self.grid.selected)
		self.editor.plugin.cfg["preview_per_row"] = str(n)

	# ---------------------------------------------------------------- the page setup
	def values(self):
		c = self.c
		v = {"paper": projmod.PAPERS[c["paper"].GetSelection()], "orientation": projmod.ORIENTATIONS[c["orientation"].GetSelection()],
			"fontsize": projmod.FONT_SIZES[c["fontsize"].GetSelection()], "columns": "2" if c["columns"].GetSelection() == 1 else "1",
			"twoside": bool(c["twoside"].GetValue())}
		for k in ("paper_width", "paper_height", "margin_all", "margin_top", "margin_bottom", "margin_left", "margin_right"):
			v[k] = c[k].GetValue().strip()
		v["spacing"] = c["spacing"].GetValue().strip() or "1"
		return v

	def problem(self):
		v = self.values()
		err = dialogs.doc_settings_problem(dict(v))
		if err:
			return err
		_lines, problems = pagesetup.page_summary(quick_options(self.opts, v))
		for p in problems:
			if "larger than the paper" in p or "not a length" in p:
				return p
		return None

	def _describe(self, evt):
		dialogs.show_text(self, "This Page in Words", pagesetup.describe_page(quick_options(self.opts, self.values())))

	def _fill(self, evt):
		label, vals = pagesetup.PRESETS[self.preset.GetSelection()]
		if not vals:
			ui.message("Nothing changed")
			return
		lists = {"paper": projmod.PAPERS, "orientation": projmod.ORIENTATIONS, "fontsize": projmod.FONT_SIZES}
		for k, val in vals.items():
			ctrl = self.c.get(k)
			if ctrl is None:
				continue
			if k in lists:
				ctrl.SetSelection(dialogs._idx(lists[k], val))
			else:
				ctrl.SetValue(val)
		ui.message("Filled in: %s. Update the pages shows it." % label)

	def _update(self, evt):
		if self.updating:
			ui.message("The pages are being updated. Please wait.")
			return
		err = self.problem()
		if err:
			wx.MessageBox(err, "Page setup", wx.OK | wx.ICON_WARNING, self)
			return
		new = quick_options(self.opts, self.values())
		self.updating = True
		self.update_btn.Disable()
		self.status.SetLabel("Updating: building the PDF again...")
		if not self.editor.preview_update(self, new):
			self.updating = False
			self.update_btn.Enable()
			self.status.SetLabel(self._summary())
			return
		self.opts = new

	def built(self, res):
		"""Called by the editor when the build started by Update ends."""
		if not self:
			return
		self.updating = False
		self.update_btn.Enable()
		if res.ok and res.output and os.path.isfile(res.output):
			before = self.grid.count

			def say(n):
				change = "" if not before or before == n else " (before: %d)" % before
				return "Pages updated: %d page%s%s." % (n, "" if n == 1 else "s", change)
			self.load(res.output, say)
		elif res.cancelled:
			self._say("The build was stopped. The pages shown are the old ones.")
		else:
			errs = res.errors()
			first = (" First error: %s" % errs[0].describe()) if errs else ""
			self._say("The PDF could not be built: %s%s After closing, F6 lists the errors." % (res.message, first))

	def _viewer(self, evt):
		try:
			os.startfile(self.pdf)
		except (OSError, AttributeError) as exc:
			ui.message("Could not open the file: %s" % exc)

	def _say(self, text):
		self.status.SetLabel(text[:200])
		ui.message(text)

	# ---------------------------------------------------------------- closing
	def _on_close(self, evt):
		if self.updating:
			ui.message("Closing; the build goes on and the PDF is kept.")
		self._stop_render()
		self.EndModal(wx.ID_CLOSE)

	def cleanup(self):
		"""Stop drawing and delete the pictures of the pages."""
		self._stop_render()
		for f in self.folders:
			shutil.rmtree(f, ignore_errors=True)
		self.folders = []

	def _on_destroy(self, evt):
		if evt.GetEventObject() is self:
			self.cleanup()
		evt.Skip()


def show(parent, editor, pdf, opts, note=""):
	"""Open the Page Preview; returns ID_SETTINGS when the user asked for all Document Settings."""
	logger.log("dialog: Page Preview %s" % pdf)
	dlg = PreviewDialog(parent, editor, pdf, opts, note)
	editor.preview_dialog = dlg
	try:
		wx.CallAfter(lambda: dlg and dlg.list.SetFocus())
		return dlg.ShowModal()
	finally:
		editor.preview_dialog = None
		dlg.cleanup()
		dlg.Destroy()
