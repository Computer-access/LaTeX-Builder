# -*- coding: UTF-8 -*-
"""NVDA reads a rich edit control through TOM (ITextDocument), which moves one code point at a time: on ಕಾ it
said ಕ, and the app's own "ಕಾ" came 6 to 30 ms later, heard as "ಕ್ಕಾ". When the editor refuses TOM to NVDA
(WM_GETOBJECT with OBJID_NATIVEOM), NVDA reads it through window messages and Uniscribe and says whole letters
itself; the app then only moves the caret. As in AccessWord 2.4.3."""

import sys

WM_GETOBJECT = 0x003D
OBJID_NATIVEOM = -16


class TomGuard:
	"""Subclasses one window. ``hidden`` becomes True once NVDA has asked for TOM and was refused."""

	def __init__(self, hwnd):
		self.hidden = False
		self._proc = None
		self._hwnd = hwnd
		if sys.platform != "win32" or not hwnd:
			return
		import ctypes
		from ctypes import wintypes
		LRESULT = ctypes.c_ssize_t
		SUBCLASSPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
										   ctypes.c_size_t, ctypes.c_size_t)
		comctl = ctypes.WinDLL("comctl32")
		comctl.DefSubclassProc.restype = LRESULT
		comctl.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
		comctl.SetWindowSubclass.argtypes = [wintypes.HWND, SUBCLASSPROC, ctypes.c_size_t, ctypes.c_size_t]
		comctl.RemoveWindowSubclass.argtypes = [wintypes.HWND, SUBCLASSPROC, ctypes.c_size_t]
		user32 = ctypes.WinDLL("user32")
		user32.FindWindowW.restype = wintypes.HWND
		user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]

		def proc(h, msg, wp, lp, uid, ref):
			try:
				if msg == WM_GETOBJECT and ctypes.c_long(lp & 0xFFFFFFFF).value == OBJID_NATIVEOM \
						and user32.FindWindowW("wxWindowClassNR", "NVDA"):
					self.hidden = True
					return 0
			except Exception:
				pass
			return comctl.DefSubclassProc(h, msg, wp, lp)

		self._proc = SUBCLASSPROC(proc)  # kept alive as long as the guard
		self._comctl = comctl
		if not comctl.SetWindowSubclass(hwnd, self._proc, 0x7B4C, 0):
			self._proc = None

	def remove(self):
		if self._proc is not None:
			try:
				self._comctl.RemoveWindowSubclass(self._hwnd, self._proc, 0x7B4C)
			except Exception:
				pass
			self._proc = None


def send_backspace(hwnd):
	"""Backspace sent to the control as a key: it removes one code point, where a selection inside a letter
	would be widened to the whole letter."""
	import ctypes
	from ctypes import wintypes
	f = ctypes.WinDLL("user32").SendMessageW  # own copy: other code keeps its own argument types
	f.restype = ctypes.c_ssize_t
	f.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
	f(hwnd, 0x0100, 0x08, 0x000E0001)  # WM_KEYDOWN, VK_BACK


def caret_timeout_ms():
	"""NVDA's caret timeout (Advanced settings, 100 ms unless changed) plus 40 ms: NVDA says nothing for a
	Backspace whose caret has not moved by then."""
	ms = 100
	try:
		import os
		p = os.path.join(os.environ.get("APPDATA", ""), "nvda", "nvda.ini")
		section = ""
		with open(p, encoding="utf-8", errors="replace") as f:  # configobj format, not plain ini
			for line in f:
				s = line.strip()
				if s.startswith("["):
					section = s.strip("[]").strip()
				elif section == "editableText" and s.split("=")[0].strip() == "caretMoveTimeoutMs":
					v = int(s.split("=", 1)[1].strip())
					if 20 <= v <= 1000:
						ms = v
	except Exception:
		pass
	return ms + 40
