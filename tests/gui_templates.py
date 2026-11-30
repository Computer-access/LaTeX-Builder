# -*- coding: utf-8 -*-
"""New from Template and New Project with a template, in the real window."""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SANDBOX = os.path.join(HERE, "appdata_tpl")
shutil.rmtree(SANDBOX, ignore_errors=True)
os.makedirs(SANDBOX)
os.environ["APPDATA"] = SANDBOX
APP = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
sys.path.insert(0, APP)
os.chdir(APP)
import wx  # noqa
import ui  # noqa
import app  # noqa
from latexBuilder import dialogs, editor, logger, pkgedit  # noqa

spoken = []
ui.message = editor.ui.message = dialogs.ui.message = lambda t, *a, **k: spoken.append(str(t))
fails = []


def check(c, what):
	print(("ok   " if c else "FAIL ") + what)
	if not c:
		fails.append(what)


wxapp = wx.App(False)
host = app.Host()
logger.init(host.dir)
frame = editor.EditorFrame(host)
try:
	dialogs.choose = lambda parent, title, items, **kw: "kn_sa_book"
	orig_ds = dialogs.document_settings

	def fake_ds(parent, opts, title="", extra_pages=(), ok_label=None, page=None):
		d = dialogs.TabbedFormDialog(parent, title, [mk(dialogs.projmod.normalize_options(opts)) for mk, _a in dialogs.DOC_PAGES], None, ok_label)
		v = d.values()
		d.Destroy()
		w = dialogs.projmod.normalize_options(opts)
		for _mk, ap in dialogs.DOC_PAGES:
			ap(w, v)
		return w, v
	dialogs.document_settings = fake_ds
	frame.act_newdoc(None)
	t = frame._text()
	check("\\setmainlanguage" in t and "kannada" in t and "\\newenvironment{shloka}" in t, "Kannada + Sanskrit template preamble")
	check("\\chapter{ಪೀಠಿಕೆ}" in t and "\\begin{shloka}" in t, "first chapter in Kannada with a verse")
	check(frame._sel_text() == "ಪೀಠಿಕೆ", "heading selected for typing over: %r" % frame._sel_text())
	check(host.cfg.get("last_template") == "kn_sa_book", "last template remembered")
	# New Project with the Sanskrit template
	work = tempfile.mkdtemp(prefix="lbtpl", dir=HERE)
	dialogs.choose = lambda parent, title, items, **kw: "sa_book"

	def fake_np(parent, folder, opts):
		w = dialogs.projmod.normalize_options(opts)
		return "Grantha", os.path.join(work, "Grantha"), True, w
	dialogs.new_project_dialog = fake_np
	frame.on_project_new(None)
	main = os.path.join(work, "Grantha", "Grantha.tex")
	part = os.path.join(work, "Grantha", "chapters", "chapter1.tex")
	check(os.path.isfile(main) and os.path.isfile(part), "project files created")
	mt = open(main, encoding="utf-8").read()
	pt = open(part, encoding="utf-8").read()
	st = open(os.path.join(work, "Grantha", "Macros", "Macros.tex"), encoding="utf-8").read()
	check("sanskrit" in st and "devanagaridigits" in pkgedit.used_names(st) and "% !TEX program = xelatex" in mt and "\\input{Macros/Macros}" in mt, "Sanskrit project: XeLaTeX line in main, set-up with devanagaridigits in Macros.tex")
	check(pt.startswith("\\chapter{प्रस्तावना}") and "shloka" in pt, "first chapter file in Sanskrit")
	dialogs.choose = lambda parent, title, items, **kw: None
	n = len(frame.docs)
	frame.act_newdoc(None)
	check(len(frame.docs) == n, "cancelled template list creates nothing")
except Exception:
	import traceback
	traceback.print_exc()
	fails.append("exception")
for d in frame.docs:
	d.modified = False
frame.Destroy()
wxapp.Destroy()
print("RESULT:", "ALL OK" if not fails else "FAILED %s" % fails)
