# -*- coding: utf-8 -*-
"""Insert table, New environment and Insert environment in the real window; menus without duplicates."""
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_ins")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
sys.path.insert(0, APP)
os.chdir(APP)

import wx  # noqa: E402
import ui  # noqa: E402
import app  # noqa: E402
from latexBuilder import dialogs, editor, envdef, pkgedit, logger, snippets  # noqa: E402

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda text, *a, **k: spoken.append(str(text))
fails = []


def check(cond, what):
	print(("ok   " if cond else "FAIL ") + what)
	if not cond:
		fails.append(what)


work = tempfile.mkdtemp(prefix="lbins", dir=HERE)
book = os.path.join(work, "book.tex")
io.open(book, "w", encoding="utf-8", newline="\n").write("\\documentclass{book}\n\\usepackage{hyperref}\n\\begin{document}\nText\n\\end{document}\n")
part = os.path.join(work, "ch1.tex")
io.open(part, "w", encoding="utf-8", newline="\n").write("Chapter text\n")

wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
frame.CreateStatusBar()
try:
	# menus: every key once, labels short
	keys = frame.command_order
	check(len(keys) == len(set(keys)), "no duplicate command keys")
	long_ = [frame.command_labels[k] for k in keys if len(frame.command_labels[k].split(": ", 1)[-1]) > 36]
	check(not long_, "no long menu labels %s" % long_)
	accs = {}
	for k in keys:
		a = frame.effective(k)
		if a:
			accs.setdefault(a, []).append(frame.command_labels[k])
	dup = dict((a, l) for a, l in accs.items() if len(l) > 1)
	check(not dup, "no shortcut used twice %s" % dup)
	check(frame.effective("edit:insert environment...") == "Alt+Shift+B", "Insert, Environment keeps Alt+Shift+B")

	frame.open_path(book)
	t = frame._text()
	frame._set_sel_idx(t.index("Text") + 4)
	# table with book style and wrapping columns
	dialogs.ask = lambda parent, title, fields, **kw: {"rows": "2", "cols": "2", "header": True, "lines": 1, "align": 3, "long": False, "caption": "", "label": ""}
	frame.act_table(snippets.BY_KEY["table"])
	t = frame._text()
	used = pkgedit.used_names(t)
	check("booktabs" in used and "tabularx" in used and "array" in used, "table packages added: %s" % used)
	check(used.index("tabularx") < used.index("hyperref"), "packages before hyperref")
	check("\\begin{tabularx}{\\linewidth}" in t and "\\toprule" in t, "tabularx table inserted")

	# new environment
	spec = {"name": "note", "kind": "box", "word": "Note", "ask_title": False, "style": "", "size": "", "align": "", "indent": "",
		"space": "", "spacing": "", "colour": "red", "font": "", "script": "", "numbering": "", "theorem_style": "plain", "begin": "", "end": "", "packages": ["enumitem"]}
	dialogs.new_environment_dialog = lambda parent, pre: (dict(spec), True, False)
	frame.on_new_environment(None)
	t = frame._text()
	check("\\newtcolorbox{note}" in t and "\\begin{note}" in t, "new environment defined and inserted")
	check("tcolorbox" in pkgedit.used_names(t) and "enumitem" in pkgedit.used_names(t), "its packages added")
	check(any("Environment note created" in s for s in spoken), "spoken: %s" % spoken[-1])

	# Insert, Environment shows it and defines lemma
	seen = {}

	def fake_ask(parent, title, fields, **kw):
		seen["choices"] = fields[0]["choices"]
		return {"name": "lemma"}
	dialogs.ask = fake_ask
	frame.on_insert_env(None)
	t = frame._text()
	check(seen["choices"][0] == "note", "own environment first in the list")
	check("\\newtheorem{lemma}{Lemma}" in t and "amsthm" in pkgedit.used_names(t) and "\\begin{lemma}" in t, "lemma defined in the preamble")

	# a part file of a project: the definition goes into the main file
	frame.save_current() if hasattr(frame, "save_current") else frame.on_save(None)
	frame.set_project(book, announce=False)
	frame.open_path(part)
	spec2 = dict(spec, name="tip", kind="block", colour="", packages=[])
	dialogs.new_environment_dialog = lambda parent, pre: (dict(spec2), True, False)
	frame.on_new_environment(None)
	main_text = [d.text for d in frame.docs if d.path and os.path.samefile(d.path, book)][0]
	check("\\newenvironment{tip}" in main_text, "definition written to the main file")
	check("\\begin{tip}" in frame._text(), "used in the part file")
except Exception:
	import traceback
	traceback.print_exc()
	fails.append("exception")
for d in frame.docs:
	d.modified = False
try:
	frame.tc.DiscardEdits()
except Exception:
	pass
frame.Destroy()
wxapp.Destroy()
print("RESULT:", "ALL OK" if not fails else "FAILED %s" % fails)
