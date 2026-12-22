# -*- coding: utf-8 -*-
"""LaTeX Builder, stand-alone version.

Run:  python app.py [file.tex ...]
When LaTeX Builder already runs, the files go to that window (add --new-window for a second window).
"""

import json
import os
import sys

import wx

import instance
import ui
from latexBuilder import logger
from latexBuilder.editor import EditorFrame

DEFAULT_CONFIG = {
	"passes": 2, "auto_install": True, "timeout": 600, "latex_dir": "", "pandoc_path": "", "aux_folder": "build",
	"run_bib": True, "run_index": True, "box_warnings": "overfull", "check_first": False,
	"auto_fonts": True, "script_fonts": {},
	"autosave_seconds": 15, "confirm": "full", "beeps": True, "reminders": True, "whole_letters": True, "ask_missing_tools": True,
	"editor_font_face": "", "editor_font_size": 12, "theme": "default", "word_wrap": True, "shortcuts": {},
	"csl_path": "", "references_title": "", "reference_docx": "", "word_numbering": True, "pandoc_extra": "", "project_open": "main",
	"remember_position": True, "reopen_session": False, "default_options": {}, "positions": {}, "session": {},
	"recent_files": [], "recent_projects": [],
}


class Host(object):
	"""What the editor window expects from the program that hosts it."""

	is_addon = False
	server = None

	def __init__(self):
		base = os.environ.get("APPDATA") or os.path.expanduser("~")
		self.dir = os.path.join(base, "LaTeXBuilder")
		os.makedirs(self.dir, exist_ok=True)
		self.cfg = dict(DEFAULT_CONFIG)
		try:
			with open(self._path(), "r", encoding="utf-8") as fh:
				self.cfg.update(json.load(fh))
		except (IOError, OSError, ValueError):
			pass

	def _path(self):
		return os.path.join(self.dir, "settings.json")

	def cfg_dir(self):
		return self.dir

	def save_cfg(self):
		try:
			with open(self._path(), "w", encoding="utf-8") as fh:
				json.dump(self.cfg, fh, ensure_ascii=False, indent=2)
		except (IOError, OSError):
			logger.exc("could not save settings")

	def frame_closed(self):
		if self.server is not None:
			self.server.stop()
			self.server = None


def main(argv):
	args = [a for a in argv[1:] if a.lower() != "--new-window"]
	new_window = len(args) != len(argv) - 1
	app = wx.App(False)
	host = Host()
	logger.init(host.dir)
	checker = None
	if not new_window:
		# one window per user: a second start (for example Open with in Explorer) hands its files to the first
		checker = wx.SingleInstanceChecker("LaTeXBuilder-%s" % wx.GetUserId(), host.dir)
		if checker.IsAnotherRunning():
			files = [os.path.abspath(a) for a in args if os.path.isfile(a)]
			if instance.send_to_running(host.dir, files):
				logger.log("LaTeX Builder already runs; handed it %d file(s)" % len(files))
				return 0
			logger.log("another LaTeX Builder seems to run but does not answer; starting a second window")
	logger.log("LaTeX Builder stand-alone started")
	frame = EditorFrame(host)
	frame.single_instance = checker
	if not new_window:
		host.server = instance.Server(host.dir, lambda paths: wx.CallAfter(frame.open_from_elsewhere, paths))
		if not host.server.start():
			host.server = None
	frame.CreateStatusBar()

	def show_status(text):
		try:
			frame.SetStatusText(text[:200])
		except Exception:
			pass

	ui.sink = show_status
	frame.Show()
	opened = False
	for arg in args:
		if not os.path.isfile(arg):
			continue
		path = os.path.abspath(arg)
		if path.lower().endswith(".texproj"):
			wx.CallAfter(frame.load_legacy, path)
		else:
			frame.open_path(path, quiet=True)
		opened = True
	ui.message("LaTeX Builder. Press Control Shift C for the list of commands, F1 for the user manual.")
	wx.CallAfter(lambda: frame.start_up(restore=not opened))
	frame.Raise()
	frame.focus_main()
	app.MainLoop()
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv))
