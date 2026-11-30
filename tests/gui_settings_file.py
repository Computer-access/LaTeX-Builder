# -*- coding: utf-8 -*-
"""New projects keep their set-up in Macros/Macros.tex: create, Document Settings, packages, inserts, check, PDF and Word."""
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_sf")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = os.path.join(os.path.dirname(HERE), "LaTeXBuilder-standalone") if os.path.isdir(os.path.join(os.path.dirname(HERE), "LaTeXBuilder-standalone")) else __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
sys.path.insert(0, APP)
os.chdir(APP)
import wx  # noqa
import ui  # noqa
import app  # noqa
from latexBuilder import builder, dialogs, editor, envdef, lint, logger, pkgedit, project as P, snippets  # noqa

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda t, *a, **k: spoken.append(str(t))
fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what, flush=True)
	if not c:
		fails.append(what)


def rd(p):
	return io.open(p, encoding="utf-8").read()


wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
work = tempfile.mkdtemp(prefix="lbsf", dir=HERE)
try:
	# ---- create
	dialogs.choose = lambda parent, title, items, **kw: "kn_sa_book"
	dialogs.new_project_dialog = lambda parent, folder, opts: ("Pustaka", os.path.join(work, "Pustaka"), True, dict(P.normalize_options(opts), title="ಪುಸ್ತಕ", author="ಲೇಖಕ"))
	frame.on_project_new(None)
	main = os.path.join(work, "Pustaka", "Pustaka.tex")
	sfile = os.path.join(work, "Pustaka", "Macros", "Macros.tex")
	check(os.path.isfile(main) and os.path.isfile(sfile), "main file and Macros/Macros.tex created")
	mt, st = rd(main), rd(sfile)
	pre = P.split_document(mt)[0]
	check("\\input{Macros/Macros}" in pre and "\\title{ಪುಸ್ತಕ}" in pre and "fontspec" not in pre and len(pre.splitlines()) <= 7, "main preamble is short:\n" + pre)
	check(pkgedit.is_settings_file(st) and "\\setmainlanguage" in st and "shloka" in st and "\\title" not in st, "settings file holds the set-up")
	check(P.settings_file(main, mt) == sfile, "settings file found from the main file")
	# ---- Document Settings: change something, apply, apply again (stable)
	frame.open_path(main)
	orig = dialogs.document_settings

	def fake_ds(parent, opts, title="", extra_pages=(), ok_label=None, page=None):
		w = P.normalize_options(opts)
		seen["opts"] = dict(w)
		w["fontsize"] = "11"
		return w, {}
	seen = {}
	dialogs.document_settings = fake_ds
	dialogs.confirm_text = lambda *a, **k: True
	frame.on_doc_settings(None)
	o1 = seen["opts"]
	check(o1["language"] == "Kannada" and o1["other_languages"] == ["Sanskrit", "English"] and "\\newenvironment{shloka}" in o1["extra_preamble"], "settings read from both files: %s %s" % (o1["language"], o1["other_languages"]))
	mt2 = frame._text()
	st2 = frame.read_text(sfile)
	check("11pt" in mt2.split("\n")[1] and "\\input{Macros/Macros}" in mt2 and "fontspec" not in P.split_document(mt2)[0], "main file still short after Apply")
	check("\\setmainlanguage" in st2 and pkgedit.is_settings_file(st2), "settings file rewritten")
	frame.on_doc_settings(None)
	check(frame._text() == mt2 and frame.read_text(sfile) == st2, "second Apply changes nothing")
	dialogs.document_settings = orig
	# ---- packages, table insert, new environment go to the settings file
	msg = frame.set_package("xcolor", "")
	check("settings file Macros.tex" in msg, "message names the settings file")
	check("xcolor" in pkgedit.used_names(frame.read_text(sfile)) and "xcolor" not in frame._text(), "package added to Macros.tex: " + msg)
	frame.open_path(os.path.join(work, "Pustaka", "chapters", "chapter1.tex"))
	dialogs.ask = lambda parent, title, fields, **kw: {"rows": "2", "cols": "2", "header": True, "lines": 1, "align": 3, "long": False, "caption": "", "label": ""}
	frame.act_table(snippets.BY_KEY["table"])
	sf_now = frame.read_text(sfile)
	check(all(p in pkgedit.used_names(sf_now) for p in ("booktabs", "tabularx")), "table packages added to Macros.tex")
	spec = {"name": "note", "kind": "box", "word": "Note", "ask_title": False, "style": "", "size": "", "align": "", "indent": "", "space": "", "spacing": "",
		"colour": "red", "font": "", "script": "", "numbering": "", "theorem_style": "plain", "begin": "", "end": "", "packages": []}
	dialogs.new_environment_dialog = lambda parent, pre: (dict(spec), True, False)
	frame._set_sel_idx(len(frame._text()))
	frame.on_new_environment(None)
	check("\\newtcolorbox{note}" in frame.read_text(sfile), "new environment defined in Macros.tex")
	frame.on_save_all(None) if hasattr(frame, "on_save_all") else None
	for d in frame.docs:
		if d.path and d.modified:
			io.open(d.path, "w", encoding="utf-8", newline="\n").write(d.text)
	# ---- check: nothing reported for the settings file
	issues = lint.check_document(main, {}, host.cfg, "xelatex")
	bad = [i for i in issues if i.path and os.path.normcase(i.path) == os.path.normcase(sfile)]
	check(not bad, "check finds nothing in Macros.tex: %s" % [i.describe() for i in bad][:3])
	check(not [i for i in issues if i.severity == "error"], "check finds no errors: %s" % [i.describe() for i in issues if i.severity == "error"][:3])
	# ---- real builds
	cfg = dict(host.cfg)
	r = builder.build(main, "pdf", cfg)
	check(r.ok and r.output and os.path.isfile(r.output) and not r.errors(), "PDF built without errors: %s %s" % (r.message, [i.describe() for i in r.issues if i.severity == "error"][:3]))
	check(not any("automatically" in n for n in r.notes), "no second automatic font set-up: %s" % r.notes)
	r2 = builder.build(sfile, "pdf", cfg)
	check(r2.ok and os.path.basename(r2.output or "") == "Pustaka.pdf", "building with Macros.tex open builds the main file")
	r3 = builder.build(main, "docx", cfg)
	check(r3.ok, "Word built: %s" % r3.message)
	check(not [i for i in r3.issues if i.kind == "skipped" and i.path and "Macros" in i.path], "no lost-text warnings for Macros.tex")
	# ---- an old project with everything in the main file still works the old way
	old = os.path.join(work, "old.tex")
	io.open(old, "w", encoding="utf-8", newline="\n").write(P.build_skeleton({"language": "Kannada"}))
	frame.open_path(old)
	dialogs.document_settings = fake_ds
	frame.on_doc_settings(None)
	check("\\input{Macros/Macros}" in P.split_document(frame._text())[0] and "11pt" in frame._text() and os.path.isfile(os.path.join(work, "Macros", "Macros.tex")), "a single-file document gets its settings file too")
except Exception:
	import traceback
	traceback.print_exc()
	fails.append("exception")
for d in frame.docs:
	d.modified = False
frame.Destroy()
wxapp.Destroy()
print("RESULT:", "ALL OK" if not fails else "FAILED %s" % fails)
