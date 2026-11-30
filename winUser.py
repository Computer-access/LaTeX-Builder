# -*- coding: utf-8 -*-
"""Window focus helper."""

import ctypes
import sys


def setForegroundWindow(hwnd):
	if sys.platform == "win32":
		ctypes.windll.user32.SetForegroundWindow(hwnd)
