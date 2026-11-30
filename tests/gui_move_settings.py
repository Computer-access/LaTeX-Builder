# -*- coding: utf-8 -*-
"""Document Settings on a main file that still has its whole preamble: the settings move to a file of their own."""
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_mv")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
sys.path.insert(0, APP)
os.chdir(APP)
import wx  # noqa
import ui  # noqa
import app  # noqa
from latexBuilder import builder, dialogs, editor, lint, logger, pkgedit, project as P  # noqa

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda t, *a, **k: spoken.append(str(t))
fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what, flush=True)
	if not c:
		fails.append(what)


def rd(p):
	return io.open(p, encoding="utf-8").read()


def save_all(frame):
	frame._store()
	for d in frame.docs:
		if d.path and d.modified:
			io.open(d.path, "w", encoding="utf-8", newline="\n").write(d.text)
			d.modified = False


wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
work = tempfile.mkdtemp(prefix="lbmv", dir=HERE)
dialogs.confirm_text = lambda *a, **k: True
seen = {}


def fake_ds(parent, opts, title="", extra_pages=(), ok_label=None, page=None):
	w = P.normalize_options(opts)
	seen["opts"] = dict(w)
	return w, {}


dialogs.document_settings = fake_ds
try:
	# 1. a single-file Sanskrit document
	doc = os.path.join(work, "single", "grantha.tex")
	os.makedirs(os.path.dirname(doc))
	io.open(doc, "w", encoding="utf-8", newline="\n").write(P.build_skeleton({"language": "Sanskrit", "documentclass": "book", "title": "ग्रन्थः"}).replace("\\chapter{}", "\\chapter{प्रस्तावना}\nपाठः।"))
	frame.open_path(doc)
	frame.on_doc_settings(None)
	sp = os.path.join(work, "single", "Macros", "Macros.tex")
	main_pre = P.split_document(frame._text())[0]
	check(os.path.isfile(sp) and pkgedit.is_settings_file(rd(sp)), "Macros/Macros.tex created")
	check("\\input{Macros/Macros}" in main_pre and "fontspec" not in main_pre and "\\title{ग्रन्थः}" in main_pre, "main file is short:\n" + main_pre)
	check("\\setmainlanguage" in rd(sp), "settings are in Macros.tex")
	save_all(frame)
	before_main, before_sp = rd(doc), rd(sp)
	frame.on_doc_settings(None)
	save_all(frame)
	check(rd(doc) == before_main and rd(sp) == before_sp, "second Apply changes nothing")
	check(seen["opts"]["language"] == "Sanskrit", "settings read back from Macros.tex")
	r = builder.build(doc, "pdf", host.cfg)
	check(r.ok and not r.errors(), "PDF builds: %s" % [i.describe() for i in r.errors()][:3])
	# 2. a copy of the user's book, which has a Macros/Macros.tex of its own
	src = os.environ.get("LB_TEST_BOOK", os.path.join(os.path.dirname(HERE), "Files for testing"))  # a book project of your own to test with
	book = os.path.join(work, "book")
	os.makedirs(book)
	for name in ("main.tex", "Files", "Macros"):
		s = os.path.join(src, name)
		(shutil.copytree if os.path.isdir(s) else shutil.copy)(s, os.path.join(book, name))
	bm = os.path.join(book, "main.tex")
	bt = rd(bm)
	if "\\input{Macros/Macros}" not in bt:
		bt = bt.replace("\\usepackage{graphicx}\n", "\\usepackage{graphicx}\n\\input{Macros/Macros}\n", 1)
		io.open(bm, "w", encoding="utf-8", newline="\n").write(bt)
	own = os.path.join(book, "Macros", "Macros.tex")
	own_text = rd(own)
	bmain = os.path.join(book, "main.tex")
	frame.open_path(bmain)
	frame.on_doc_settings(None)
	save_all(frame)
	bs = os.path.join(book, "Macros", "Settings.tex")
	mt = rd(bmain)
	check(rd(own) == own_text, "the user's own Macros/Macros.tex is untouched")
	check(os.path.isfile(bs) and pkgedit.is_settings_file(rd(bs)), "settings go to Macros/Settings.tex")
	check("\\input{Macros/Settings}" in P.split_document(mt)[0] and "fontspec" not in P.split_document(mt)[0], "book main file is short:\n" + P.split_document(mt)[0])
	check("\\input{Macros/Macros}" in rd(bs), "the own Macros file is still brought in (from Settings.tex)")
	check("\\input{Macros/Macros}" in seen["opts"]["extra_preamble"], "book settings read correctly")
	frame.on_doc_settings(None)
	check("\\input{Macros/Macros}" in seen["opts"]["extra_preamble"] and seen["opts"]["mainfont"], "book settings read back from Settings.tex")
	save_all(frame)
	issues = lint.check_document(bmain, {}, host.cfg, "xelatex")
	check(not issues, "check reports nothing: %s" % [i.describe() for i in issues][:4])
	r = builder.build(bmain, "pdf", host.cfg)
	check(r.ok and not r.errors(), "book PDF builds: %s %s" % (r.message, [i.describe() for i in r.errors()][:3]))
	r = builder.build(bmain, "docx", host.cfg)
	check(r.ok, "book Word builds: %s" % r.message)
	# 3. an untitled document keeps its preamble (no folder to put a file in)
	frame.new_doc(P.build_skeleton({"language": "Kannada"}), announce=False)
	frame.on_doc_settings(None)
	check("fontspec" in P.split_document(frame._text())[0], "untitled document keeps its preamble")
except Exception:
	import traceback
	traceback.print_exc()
	fails.append("exception")
for d in frame.docs:
	d.modified = False
frame.Destroy()
wxapp.Destroy()
print("RESULT:", "ALL OK" if not fails else "FAILED %s" % fails)
