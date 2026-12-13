# -*- coding: utf-8 -*-
"""The version number of LaTeX Builder.

It is kept in one place, latexBuilder\\version.txt, which holds only the number (for example 2.7.0). The program
(About, Help, View Log), build_exe.bat, build_nsis.bat, build_all.bat, installer.nsi, installer.iss and the GitHub
build all read it from there, so raising the version means changing only that file."""
import os

VERSION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "version.txt")


def read_version(path=VERSION_FILE):
	try:
		with open(path, encoding="utf-8-sig") as f:
			v = f.read().strip()
		return v or "unknown"
	except OSError:
		return "unknown"


VERSION = read_version()
