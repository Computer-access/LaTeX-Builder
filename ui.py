# -*- coding: utf-8 -*-
"""Speech output for the program: speaks through a running screen reader when possible.

The screen reader is called from a thread of its own, so a key press never waits for it: a call into
NVDA takes 30 to 50 ms, and NVDA answers only after it has finished its own work for the key. A message
that interrupts drops the messages still waiting before it.
"""

import ctypes
import os
import sys
import threading

sink = None  # optional callable(text), for example the status bar of the window
_backend = None
_tried = False
_ao = None
_dll = None
_lock = threading.Condition()
_queue = []  # (text, interrupt)
_thread = None


def _base_dirs():
	dirs = [os.path.dirname(os.path.abspath(sys.argv[0])), os.getcwd()]
	if getattr(sys, "_MEIPASS", None):
		dirs.insert(0, sys._MEIPASS)
	return dirs


def _init():
	global _tried, _ao, _dll, _backend
	if _tried:
		return
	_tried = True
	try:
		import accessible_output2.outputs.auto as auto
		# screen readers only: the Windows voice (SAPI) would talk to sighted users who run no screen reader
		_ao = [o for o in auto.Auto().outputs if "sapi" not in str(getattr(o, "name", o.__class__.__name__)).lower()]
		_backend = "accessible_output2"
	except Exception:
		_ao = None
	if sys.platform == "win32":
		names = ["nvdaControllerClient64.dll" if ctypes.sizeof(ctypes.c_void_p) == 8 else "nvdaControllerClient32.dll", "nvdaControllerClient.dll"]
		for d in _base_dirs():
			for n in names:
				p = os.path.join(d, n)
				if os.path.isfile(p):
					try:
						_dll = ctypes.windll.LoadLibrary(p)
						_backend = "nvdaControllerClient"
						return
					except OSError:
						_dll = None


def _say(text, interrupt):
	if _ao:
		for o in _ao:
			try:
				if o.is_active():
					o.speak(text, interrupt=interrupt)
					return
			except Exception:
				continue
	if _dll is not None and _dll.nvdaController_testIfRunning() == 0:
		if interrupt:
			_dll.nvdaController_cancelSpeech()
		_dll.nvdaController_speakText(ctypes.c_wchar_p(text))


def _worker():
	if sys.platform == "win32":
		try:
			ctypes.windll.ole32.CoInitialize(None)  # some screen readers are reached through COM
		except Exception:
			pass
	_init()
	while True:
		with _lock:
			while not _queue:
				_lock.wait()
			text, interrupt = _queue.pop(0)
		try:
			_say(text, interrupt)
		except Exception:
			pass


def message(text, *args, **kwargs):
	"""Speak ``text`` (and show it through ``sink``). interrupt=False lets the screen reader finish first."""
	global _thread
	if not text:
		return
	text = str(text)
	interrupt = kwargs.get("interrupt", True)
	if sink:
		try:
			sink(text)
		except Exception:
			pass
	with _lock:
		if interrupt:
			del _queue[:]
		_queue.append((text, interrupt))
		if _thread is None:
			_thread = threading.Thread(target=_worker, name="speech", daemon=True)
			_thread.start()
		_lock.notify()
