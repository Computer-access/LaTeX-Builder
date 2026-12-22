# -*- coding: utf-8 -*-
"""Runs LaTeX (MiKTeX or TeX Live), BibTeX or Biber, MakeIndex and Pandoc. No screen reader / wx imports.

A document is always built where it is: the main file is compiled in its own folder, so every error
points to the real file and the real line. Auxiliary files go to a sub-folder (normally "build").
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from . import lint
from . import logparse
from . import pandocprep
from . import project as projmod
from . import scripts

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
EXE = ".exe" if sys.platform == "win32" else ""

# (key, label, kind, extension, pandoc writer)
FORMATS = [
	("pdf", "PDF (LaTeX)", "latex", ".pdf", None),
	("docx", "Word document .docx (Pandoc)", "pandoc", ".docx", "docx"),
	("odt", "OpenDocument text .odt (Pandoc)", "pandoc", ".odt", "odt"),
	("rtf", "Rich text .rtf (Pandoc)", "pandoc", ".rtf", "rtf"),
	("html", "Web page .html (Pandoc)", "pandoc", ".html", "html5"),
	("epub", "E-book .epub (Pandoc)", "pandoc", ".epub", "epub3"),
	("md", "Markdown .md (Pandoc)", "pandoc", ".md", "markdown"),
	("txt", "Plain text .txt (Pandoc)", "pandoc", ".txt", "plain"),
]
FORMAT_BY_KEY = dict((f[0], f) for f in FORMATS)
ENGINES = ["auto", "pdflatex", "xelatex", "lualatex"]
AUX_EXTS = (".aux", ".log", ".toc", ".lof", ".lot", ".out", ".bbl", ".blg", ".bcf", ".run.xml", ".idx", ".ind", ".ilg",
	".fls", ".fdb_latexmk", ".synctex.gz", ".synctex", ".nav", ".snm", ".vrb", ".xdv", ".glo", ".gls", ".glg", ".ist",
	".acn", ".acr", ".alg", ".ent", ".loa", ".lol", ".thm", ".brf", ".mtc", ".maf", ".ptc", ".tdo", ".xref", ".4ct", ".4tc", ".tmp")


# ------------------------------------------------------------------ finding programs

def _candidate_dirs(tool):
	local = os.environ.get("LOCALAPPDATA", "")
	pf = os.environ.get("ProgramFiles", r"C:\Program Files")
	pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
	if tool == "pandoc":
		return [os.path.join(local, "Pandoc"), os.path.join(pf, "Pandoc"), os.path.join(pf86, "Pandoc")]
	dirs = [
		os.path.join(local, "Programs", "MiKTeX", "miktex", "bin", "x64"),
		os.path.join(local, "Programs", "MiKTeX", "miktex", "bin"),
		os.path.join(pf, "MiKTeX", "miktex", "bin", "x64"),
		os.path.join(pf, "MiKTeX", "miktex", "bin"),
		os.path.join(pf86, "MiKTeX", "miktex", "bin"),
	]
	for year in range(2030, 2019, -1):
		dirs.append(r"C:\texlive\%d\bin\windows" % year)
		dirs.append(r"C:\texlive\%d\bin\win32" % year)
	return dirs


def find_tool(name, configured=""):
	"""Full path of a program, or '' if not found. ``configured`` may be a file or a folder."""
	if configured:
		if os.path.isdir(configured):
			cand = os.path.join(configured, name + EXE)
			if os.path.isfile(cand):
				return cand
		elif os.path.isfile(configured):
			return configured
	found = shutil.which(name)
	if found:
		return found
	for d in _candidate_dirs("pandoc" if name == "pandoc" else "latex"):
		cand = os.path.join(d, name + EXE)
		if os.path.isfile(cand):
			return cand
	return ""


def tex_tool(name, cfg):
	return find_tool(name, cfg.get("latex_dir", ""))


# the programs LaTeX Builder needs, where to get them, and their names in winget (Windows Package Manager)
TOOLS = {
	"latex": {"name": "MiKTeX", "for": "PDF files", "url": "https://miktex.org/download", "winget": "MiKTeX.MiKTeX",
		"pref": "Tools, Preferences, Build, LaTeX program folder"},
	"pandoc": {"name": "Pandoc", "for": "Word, HTML, EPUB and the other formats", "url": "https://pandoc.org/installing.html",
		"winget": "JohnMacFarlane.Pandoc", "pref": "Tools, Preferences, Word and Pandoc, Pandoc program"},
}


def tool_found(key, cfg):
	"""True when the program ``key`` ("latex" or "pandoc") can be found."""
	if key == "pandoc":
		return bool(find_tool("pandoc", cfg.get("pandoc_path", "")))
	return any(tex_tool(n, cfg) for n in ("pdflatex", "xelatex", "lualatex"))


def missing_tools(cfg):
	return [k for k in ("latex", "pandoc") if not tool_found(k, cfg)]


def winget_exe():
	"""The Windows Package Manager (winget), or '' (older Windows, or not Windows)."""
	if os.name != "nt":
		return ""
	found = shutil.which("winget")
	if found:
		return found
	cand = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WindowsApps", "winget.exe")
	return cand if os.path.isfile(cand) else ""


def winget_install(key, job=None, timeout=1800):
	"""Install MiKTeX or Pandoc with winget. Returns (ok, log). The installer may show its own windows
	(and Windows may ask for permission); MiKTeX and Pandoc are free software, and their licences are accepted."""
	exe = winget_exe()
	if not exe:
		return False, "winget (Windows Package Manager) was not found on this computer."
	args = [exe, "install", "--id", TOOLS[key]["winget"], "--exact", "--source", "winget",
		"--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"]
	try:
		p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=CREATE_NO_WINDOW)
		if job is not None:
			job.proc = p
		out, _err = p.communicate(timeout=timeout)
		log = out.decode("utf-8", "replace")
		# winget's progress bars are lines of block characters: keep the words
		log = "\n".join(l.strip() for l in log.replace("\r", "\n").split("\n") if re.search(r"[A-Za-z]{3}", l))
		return p.returncode == 0, log
	except subprocess.TimeoutExpired:
		p.kill()
		return False, "The installation took longer than %d minutes and was stopped." % (timeout // 60)
	except OSError as exc:
		return False, "winget could not be started: %s" % exc


# ---- installing without winget: LaTeX Builder downloads the installer itself
# Where the installer is and its SHA-256 come from the winget package list on GitHub (microsoft/winget-pkgs), which
# names the official download (miktex.org, github.com/jgm/pandoc). The file is run only when its SHA-256 matches.

WINGET_PKGS = "https://api.github.com/repos/microsoft/winget-pkgs/contents/manifests/%s"
WINGET_RAW = "https://raw.githubusercontent.com/microsoft/winget-pkgs/master/manifests/%s/%s/%s.installer.yaml"
MANIFEST_DIRS = {"latex": "m/MiKTeX/MiKTeX", "pandoc": "j/JohnMacFarlane/Pandoc"}
OFFICIAL_HOSTS = {"latex": ("miktex.org",), "pandoc": ("github.com",)}
USER_AGENT = "LaTeXBuilder (installer download)"


def _fetch(url, timeout=30):
	import urllib.request
	req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
	with urllib.request.urlopen(req, timeout=timeout) as r:
		return r.read()


def _version_key(v):
	return [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-]", v)]


def parse_installers(yaml_text):
	"""The installers of a winget installer manifest: a list of dicts with Architecture, InstallerType, Scope,
	InstallerUrl and InstallerSha256 (top-level values are inherited). Only the simple YAML winget uses."""
	top, items, cur, in_list = {}, [], None, False
	for raw in yaml_text.splitlines():
		line = raw.split(" #")[0].rstrip() if not raw.lstrip().startswith("#") else ""
		if not line.strip():
			continue
		if line.startswith("Installers:"):
			in_list = True
			continue
		m = re.match(r"^(\s*)(-\s+)?([A-Za-z0-9]+):\s*(.*)$", line)
		if not m:
			continue
		indent, dash, key, val = len(m.group(1)), m.group(2), m.group(3), m.group(4).strip().strip("'\"")
		if in_list and indent == 0 and not dash:
			in_list = False
		if in_list and dash and indent == 0:
			cur = {}
			items.append(cur)
		if in_list and cur is not None and indent <= 2:
			if val:
				cur[key] = val
		elif not in_list and indent == 0 and val:
			top[key] = val
	out = []
	for it in items:
		d = dict((k, top[k]) for k in ("InstallerType", "Scope") if k in top)
		d.update(it)
		out.append(d)
	return out


def pick_installer(key, installers):
	"""The installer LaTeX Builder runs: 64-bit, for this user only (no administrator needed), an .exe for MiKTeX
	and the .msi for Pandoc; or None."""
	want = "exe" if key == "latex" else "wix"
	for scope in ("user", "", "machine"):
		for it in installers:
			if it.get("Architecture") != "x64" or it.get("InstallerType", "").lower() not in (want, "msi"):
				continue
			if it.get("Scope", "") != scope or not it.get("InstallerUrl") or not it.get("InstallerSha256"):
				continue
			host = re.sub(r"^https://([^/]+)/.*$", r"\1", it["InstallerUrl"]).lower()
			if not it["InstallerUrl"].lower().startswith("https://") or not any(host == h or host.endswith("." + h) for h in OFFICIAL_HOSTS[key]):
				continue
			return it
	return None


def latest_installer(key):
	"""(version, url, sha256) of the newest MiKTeX or Pandoc installer. Raises an error with a plain message."""
	import json
	path = MANIFEST_DIRS[key]
	try:
		names = [e.get("name", "") for e in json.loads(_fetch(WINGET_PKGS % path).decode("utf-8")) if e.get("type") == "dir"]
	except Exception as exc:
		raise RuntimeError("The list of %s versions could not be read from GitHub: %s" % (TOOLS[key]["name"], exc))
	pkg = TOOLS[key]["winget"]
	for v in sorted(names, key=_version_key, reverse=True)[:3]:
		try:
			it = pick_installer(key, parse_installers(_fetch(WINGET_RAW % (path, v, pkg)).decode("utf-8")))
		except Exception:
			it = None
		if it:
			return v, it["InstallerUrl"], it["InstallerSha256"].lower()
	raise RuntimeError("No installer of %s for 64-bit Windows was found in the package list." % TOOLS[key]["name"])


def download_file(url, dest, job=None, progress=None, timeout=60):
	"""Download ``url`` to ``dest``. ``progress(done, total)`` is called now and then. Returns the SHA-256 (lower case)."""
	import hashlib
	import urllib.request
	req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
	h = hashlib.sha256()
	part = dest + ".part"
	with urllib.request.urlopen(req, timeout=timeout) as r, open(part, "wb") as out:
		total = int(r.headers.get("Content-Length") or 0)
		done, last = 0, 0
		while True:
			if job is not None and job.cancelled:
				raise RuntimeError("The download was stopped.")
			chunk = r.read(256 * 1024)
			if not chunk:
				break
			out.write(chunk)
			h.update(chunk)
			done += len(chunk)
			if progress and done - last >= 4 * 1024 * 1024:
				last = done
				progress(done, total)
	if total and done != total:
		os.remove(part)
		raise RuntimeError("The download stopped before the end (%d of %d bytes)." % (done, total))
	if os.path.exists(dest):
		os.remove(dest)
	os.replace(part, dest)
	return h.hexdigest()


def download_folder():
	d = os.path.join(os.path.expanduser("~"), "Downloads")
	return d if os.path.isdir(d) else tempfile.gettempdir()


def install_args(key, path):
	"""The command that installs the downloaded file for this user only, showing only its progress."""
	if key == "latex":
		return [path, "--unattended", "--private"]
	return ["msiexec", "/i", path, "/passive", "/norestart", "ALLUSERS=2", "MSIINSTALLPERUSER=1"]


def direct_install(key, job=None, progress=None, timeout=1800):
	"""Download the official installer of MiKTeX or Pandoc, check its SHA-256 and run it. Returns (ok, log)."""
	name = TOOLS[key]["name"]
	log = []
	try:
		ver, url, sha = latest_installer(key)
		log.append("%s %s: %s" % (name, ver, url))
		dest = os.path.join(download_folder(), url.rsplit("/", 1)[-1])
		got = download_file(url, dest, job, progress)
		if got != sha:
			try:
				os.remove(dest)
			except OSError:
				pass
			return False, "\n".join(log + ["The downloaded file is not the one in the package list (SHA-256 differs), so it was deleted and not run."])
		log.append("Downloaded to %s; SHA-256 checked." % dest)
		if job is not None and job.cancelled:
			return False, "\n".join(log + ["Stopped."])
		if progress:
			progress(-1, 0)  # the download is done; installing now
		p = subprocess.Popen(install_args(key, dest), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
		if job is not None:
			job.proc = p
		out, _err = p.communicate(timeout=timeout)
		text = out.decode("utf-8", "replace").strip()
		if text:
			log.append(text[-3000:])
		log.append("The installer ended with code %s." % p.returncode)
		return p.returncode in (0, 3010), "\n".join(log)
	except subprocess.TimeoutExpired:
		p.kill()
		return False, "\n".join(log + ["The installation took longer than %d minutes and was stopped." % (timeout // 60)])
	except Exception as exc:
		return False, "\n".join(log + [str(exc)])


_miktex_cache = {}
_help_cache = {}


def _quick(args, timeout=60):
	try:
		return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
			creationflags=CREATE_NO_WINDOW, timeout=timeout).stdout.decode("utf-8", "replace")
	except Exception:
		return ""


def is_miktex(exe):
	if exe not in _miktex_cache:
		_miktex_cache[exe] = "miktex" in _quick([exe, "--version"]).lower()
	return _miktex_cache[exe]


def supports_option(exe, option):
	if exe not in _help_cache:
		_help_cache[exe] = _quick([exe, "--help"])
	return option in _help_cache[exe]


def version_of(exe):
	out = _quick([exe, "--version"])
	return out.strip().split("\n")[0] if out.strip() else ""


def pandoc_version(exe):
	m = re.search(r"pandoc(?:\.exe)?\s+(\d+(?:\.\d+)*)", _quick([exe, "--version"]))
	return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)


# ------------------------------------------------------------------ running programs

class BuildJob(object):
	"""Lets the editor stop a running build."""

	def __init__(self):
		self.cancelled = False
		self.proc = None
		self.lock = threading.Lock()

	def cancel(self):
		with self.lock:
			self.cancelled = True
			p = self.proc
		if p is not None:
			try:
				p.kill()
			except Exception:
				pass


class Cancelled(Exception):
	pass


def _run(args, cwd, env, timeout, job=None):
	if job is not None and job.cancelled:
		raise Cancelled()
	proc = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
		creationflags=CREATE_NO_WINDOW)
	if job is not None:
		with job.lock:
			job.proc = proc
	try:
		out, _err = proc.communicate(timeout=timeout)
	except subprocess.TimeoutExpired:
		proc.kill()
		proc.communicate()
		raise
	finally:
		if job is not None:
			with job.lock:
				job.proc = None
	if job is not None and job.cancelled:
		raise Cancelled()
	return proc.returncode, out.decode("utf-8", "replace")


class BuildResult(object):
	def __init__(self):
		self.ok = False
		self.partial = False  # a result file was made, but there were errors
		self.cancelled = False
		self.output = ""
		self.main = ""
		self.engine = ""
		self.log = ""
		self.issues = []
		self.notes = []
		self.report = []
		self.message = ""
		self.missing = ""  # "latex" or "pandoc" when the program was not found

	def errors(self):
		return [i for i in self.issues if i.severity == "error"]

	def warnings(self):
		return [i for i in self.issues if i.severity != "error"]


# ------------------------------------------------------------------ what to build with what

def magic_program(text):
	m = re.search(r"^\s*%\s*!\s*TEX\s+(?:TS-)?program\s*=\s*(\w+)", text, re.I | re.M)
	if m and m.group(1).lower() in ("pdflatex", "xelatex", "lualatex"):
		return m.group(1).lower()
	return ""


def choose_engine(preferred, all_text, preamble=None):
	"""(engine, reason)."""
	if preferred and preferred != "auto":
		return preferred, "chosen in the build dialog"
	magic = magic_program(all_text)
	if magic:
		return magic, "named in a % !TEX program line"
	pre = scripts.strip_comments(preamble if preamble is not None else all_text)
	if re.search(r"\\usepackage\s*(?:\[[^\]]*\])?\s*\{[^}]*\b(?:luacode|luatexja|luaotfload)\b|\\directlua", pre):
		return "lualatex", "the preamble uses Lua"
	if scripts.uses_fontspec(pre):
		return "xelatex", "the preamble loads fontspec or polyglossia"
	counts = scripts.count(all_text)
	if counts:
		return "xelatex", "%s text was found" % scripts.describe(counts)
	return "pdflatex", "the document has no fontspec and no Indian text"


def aux_dir(main_path, cfg):
	folder = os.path.dirname(os.path.abspath(main_path))
	name = (cfg.get("aux_folder", "build") or "").strip().strip("/\\")
	return os.path.join(folder, name) if name else folder


def _texlive_env(env):
	env["max_print_line"] = "1000"
	env["error_line"] = "254"
	env["half_error_line"] = "238"
	return env


def _project_texts(main_path, read):
	texts = []
	for p in projmod.tex_files(main_path, read):
		try:
			texts.append((p, read(p)))
		except (IOError, OSError):
			pass
	return texts


def _resolve(issue, cwd):
	if issue.path:
		return
	if issue.file:
		f = issue.file.strip('"')
		issue.path = os.path.normpath(f if os.path.isabs(f) else os.path.join(cwd, f))


def _locate_runaways(issues, texts):
	"""Errors such as 'File ended while scanning use of \\textbf' carry no line: find the open brace."""
	for iss in issues:
		if iss.line or iss.kind not in ("runaway", "missingbrace", "runawaypar", "emergency"):
			continue
		for path, text in texts:
			ln = lint.first_unclosed_brace(text)
			if ln:
				iss.path, iss.line = path, ln
				iss.message += " (the brace that is not closed is on this line)"
				break


# ------------------------------------------------------------------ LaTeX

def run_latex(main_path, engine, cfg, job=None, read=projmod.read_text_file, cwd=None, jobname=None, texts=None, fix_code=""):
	res = BuildResult()
	res.main = main_path
	res.engine = engine
	exe = tex_tool(engine, cfg)
	if not exe:
		res.message = "%s was not found. Install MiKTeX, or set its folder in Tools, Preferences, Build." % engine
		res.missing = "latex"
		return res
	miktex = is_miktex(exe)
	cwd = cwd or os.path.dirname(os.path.abspath(main_path))
	base = jobname or os.path.splitext(os.path.basename(main_path))[0]
	outdir = aux_dir(os.path.join(cwd, base + ".tex"), cfg)
	os.makedirs(outdir, exist_ok=True)
	texts = texts if texts is not None else _project_texts(main_path, read)
	# \include writes an .aux file in the folder of each part: make those folders in the build folder
	for p, _t in texts:
		try:
			rel = os.path.relpath(os.path.dirname(p), cwd)
		except ValueError:
			continue
		if rel != "." and not rel.startswith(".."):
			os.makedirs(os.path.join(outdir, rel), exist_ok=True)
	env = dict(os.environ)
	env["PATH"] = os.path.dirname(exe) + os.pathsep + env.get("PATH", "")
	width = 79
	extra = []
	if miktex:
		extra.append("-enable-installer" if cfg.get("auto_install", True) else "-disable-installer")
		if supports_option(exe, "max-print-line"):
			extra.append("-max-print-line=1000")
			width = None
	else:
		_texlive_env(env)
		width = None
	src = os.path.relpath(os.path.abspath(main_path), cwd).replace("\\", "/")
	target = src
	if fix_code:
		fix_path = os.path.join(outdir, "lbfonts.tex")
		projmod.write_text_file(fix_path, fix_code)
		fix_rel = os.path.relpath(fix_path, cwd).replace("\\", "/")
		quoted = '"%s"' % src if " " in src else src
		target = "\\AddToHook{begindocument/before}{\\input{%s}}\\input{%s}" % (fix_rel if " " not in fix_rel else '"%s"' % fix_rel, quoted)
	args_base = [exe, "-interaction=nonstopmode", "-file-line-error", "-output-directory=" + os.path.relpath(outdir, cwd), "-jobname=" + base] + extra
	timeout = int(cfg.get("timeout", 600))
	passes = max(1, int(cfg.get("passes", 2)))
	logs = []
	start = time.time()
	need, runs, code = passes, 0, 0
	tools_ran = []
	log_text = ""
	pdf = os.path.join(outdir, base + ".pdf")
	try:
		while runs < need:
			try:
				code, out = _run(args_base + [target], cwd, env, timeout, job)
			except subprocess.TimeoutExpired:
				res.log = "\n".join(logs)
				res.message = "LaTeX took longer than %d seconds and was stopped. If MiKTeX is waiting to install a package, open MiKTeX Console once." % timeout
				return res
			runs += 1
			try:
				with open(os.path.join(outdir, base + ".log"), encoding="utf-8", errors="replace") as fh:
					log_text = fh.read()
			except OSError:
				log_text = out
			logs.append("===== Pass %d: %s =====\n%s" % (runs, engine, out))
			made = os.path.isfile(pdf) and os.path.getmtime(pdf) >= start - 1
			if not made and code != 0:
				break
			if runs == 1:
				tools_ran = _after_first_pass(base, outdir, cwd, cfg, env, job, logs, res)
				if tools_ran:
					need = max(need, 3)
			if runs >= need and runs < 5 and re.search(r"Rerun to get|Label\(s\) may have changed|Please rerun LaTeX|Rerun LaTeX", log_text) and code == 0:
				need = runs + 1
	except Cancelled:
		res.cancelled = True
		res.log = "\n".join(logs)
		res.message = "The build was stopped."
		return res
	except OSError as exc:
		res.message = "Could not start %s: %s" % (engine, exc)
		return res
	res.log = "\n".join(logs) + "\n===== %s.log =====\n%s" % (base, log_text)
	res.issues = logparse.parse_log(log_text, cfg.get("box_warnings", "overfull"), width) + res.issues
	for iss in res.issues:
		_resolve(iss, cwd)
	_locate_runaways(res.issues, texts)
	made = os.path.isfile(pdf) and os.path.getmtime(pdf) >= start - 1
	if made:
		res.ok = True
		res.output = pdf
		final = os.path.join(cwd, base + ".pdf")
		if os.path.normcase(final) != os.path.normcase(pdf):
			try:
				shutil.copyfile(pdf, final)
				res.output = final
			except OSError:
				res.notes.append("The PDF next to the main file could not be replaced, probably because it is open in a PDF viewer. Close it and build again. The new PDF is in the %s folder." % os.path.basename(outdir))
		errs = len(res.errors())
		res.partial = errs > 0
		res.message = ("PDF created, but LaTeX reported %d error(s), so parts of it may be wrong." % errs) if errs else "PDF created."
	else:
		res.message = "No PDF was created. LaTeX reported %d error(s)." % max(1, len(res.errors()))
	if tools_ran:
		res.report.append("Also ran: %s" % ", ".join(tools_ran))
	res.report.insert(0, "%d LaTeX pass(es) with %s" % (runs, engine))
	return res


def _after_first_pass(base, outdir, cwd, cfg, env, job, logs, res):
	"""Run Biber or BibTeX, MakeIndex and makeglossaries when the document needs them."""
	ran = []
	timeout = int(cfg.get("timeout", 600))
	bcf = os.path.join(outdir, base + ".bcf")
	aux = os.path.join(outdir, base + ".aux")
	src_dir = os.path.abspath(cwd)
	if cfg.get("run_bib", True):
		if os.path.isfile(bcf):
			tool = tex_tool("biber", cfg)
			if tool:
				code, out = _run([tool, "--input-directory=" + src_dir, "--output-directory=" + outdir, base], outdir, env, timeout, job)
				logs.append("===== biber =====\n" + out)
				res.issues += logparse.parse_bib_tool(out, "biber")
				ran.append("Biber")
			else:
				res.notes.append("The document uses biblatex, but Biber was not found, so the bibliography is empty. MiKTeX Console can install Biber.")
		elif os.path.isfile(aux):
			try:
				with open(aux, encoding="utf-8", errors="replace") as fh:
					wants = "\\bibdata" in fh.read()
			except OSError:
				wants = False
			if wants:
				tool = tex_tool("bibtex", cfg)
				if tool:
					benv = dict(env)
					benv["BIBINPUTS"] = src_dir + os.pathsep + benv.get("BIBINPUTS", "")
					benv["BSTINPUTS"] = src_dir + os.pathsep + benv.get("BSTINPUTS", "")
					args = [tool]
					if is_miktex(tool):
						args.append("-include-directory=" + src_dir)
					args.append(base)
					code, out = _run(args, outdir, benv, timeout, job)
					logs.append("===== bibtex =====\n" + out)
					res.issues += logparse.parse_bib_tool(out, "bibtex")
					ran.append("BibTeX")
				else:
					res.notes.append("BibTeX was not found, so the bibliography was not made.")
	if cfg.get("run_index", True):
		idx = os.path.join(outdir, base + ".idx")
		if os.path.isfile(idx) and os.path.getsize(idx) > 0:
			tool = tex_tool("makeindex", cfg)
			if tool:
				code, out = _run([tool, base + ".idx"], outdir, env, timeout, job)
				logs.append("===== makeindex =====\n" + out)
				ran.append("MakeIndex")
		glo = os.path.join(outdir, base + ".glo")
		if os.path.isfile(glo):
			tool = tex_tool("makeglossaries", cfg)
			if tool:
				code, out = _run([tool, base], outdir, env, timeout, job)
				logs.append("===== makeglossaries =====\n" + out)
				ran.append("makeglossaries")
	return ran


# ------------------------------------------------------------------ Pandoc

LAYOUT_ONLY_RE = re.compile(r"^Not converted: \\(?:hsize|arraybackslash|vspace\*?|hspace\*?|bgroup|egroup|hyphenpenalty|exhyphenpenalty|lefthyphenmin|righthyphenmin|uchyph|"
	r"emergencystretch|pretolerance|tolerance|markboth|markright|newcolumntype|addto|dimexpr|relax|sloppy|fussy|raggedbottom|flushbottom|"
	r"setstretch|linespread|arraystretch|LTpre|LTpost|setlength|addtolength|smallskip|medskip|bigskip|vfill|hfill|null|nopagebreak|"
	r"pagestyle|thispagestyle|enlargethispage|looseness|widowpenalty|clubpenalty|frontmatter|mainmatter|backmatter|noindent|indent|"
	r"titleformat|titlespacing|graphicspath|providecommand|makeatletter|makeatother|selectlanguage|setotherlanguage|setmainlanguage)(?![A-Za-z])")


def run_pandoc(main_path, fmt_key, cfg, job=None, read=projmod.read_text_file, root=None, out_base=None):
	"""``root``: folder that relative names start from (default: the folder of the main file)."""
	res = BuildResult()
	res.main = main_path
	exe = find_tool("pandoc", cfg.get("pandoc_path", ""))
	if not exe:
		res.message = "Pandoc was not found. Install Pandoc from pandoc.org, or set it in Tools, Preferences, Word and Pandoc."
		res.missing = "pandoc"
		return res
	ver = pandoc_version(exe)
	fmt = FORMAT_BY_KEY[fmt_key]
	root = root or os.path.dirname(os.path.abspath(main_path))
	base = out_base or os.path.splitext(os.path.basename(main_path))[0]
	outdir = aux_dir(os.path.join(root, base + ".tex"), cfg)
	os.makedirs(outdir, exist_ok=True)
	entries = projmod.scan(main_path, read) if projmod.is_main_text(read(main_path)) else [projmod.Entry(os.path.abspath(main_path), "main")]
	text, linemap, fnotes = pandocprep.flatten(main_path, read, root=root)
	pre = projmod.split_document(text)[0] or ""
	f = pandocprep.analyze(text, pre, read, entries)
	has_bib = bool(f.bib_files)
	text2, changes, cite_keys = pandocprep.rewrite(text, f, root, fmt_key, cfg, has_bib)
	src = os.path.join(outdir, base + ".lbpandoc.tex")
	macros = os.path.join(outdir, "lbmacros.tex")
	lua = os.path.join(outdir, "lbfilter.lua")
	projmod.write_text_file(src, text2)
	projmod.write_text_file(macros, pandocprep.MACROS)
	projmod.write_text_file(lua, pandocprep.LUA_FILTER)
	csl = cfg.get("csl_path", "").strip()
	if csl and not os.path.isfile(csl):
		res.notes.append("The citation style file %s was not found." % csl)
		csl = ""
	if not csl and has_bib and f.cites and f.numeric_citations():
		csl = os.path.join(outdir, "lbnumeric.csl")
		projmod.write_text_file(csl, pandocprep.NUMERIC_CSL)
	opts, chosen = pandocprep.choose_options(f, fmt_key, fmt[4], cfg, ver, has_bib, cite_keys, csl, root)
	out_path = os.path.join(root, base + fmt[3])
	args = [exe, "-f", "latex", "-s", "--verbose", "-o", out_path, "--lua-filter=" + lua] + opts
	extra = (cfg.get("pandoc_extra", "") or "").strip()
	if extra:
		import shlex
		try:
			args += shlex.split(extra, posix=(sys.platform != "win32"))
		except ValueError:
			res.notes.append("The extra Pandoc options could not be read and were not used.")
	args += [macros, src]
	res.report = ["Pandoc %s" % ".".join(str(x) for x in ver)] + ["Found: " + x for x in f.summary()]
	res.report += ["Prepared: " + x for x in changes + fnotes] + ["Option: " + x for x in chosen]
	try:
		code, out = _run(args, root, dict(os.environ), int(cfg.get("timeout", 600)), job)
	except Cancelled:
		res.cancelled = True
		res.message = "The build was stopped."
		return res
	except subprocess.TimeoutExpired:
		res.message = "Pandoc took too long and was stopped."
		return res
	except OSError as exc:
		res.message = "Could not start Pandoc: %s" % exc
		return res
	shown = [ln for ln in out.splitlines() if not re.match(r"^\[INFO\] (?:Could not load include file|Loaded |Not rendering|Parsing|Running filter|Completed|Converting|Skipped '\\(?:label|centering))", ln)]
	res.log = "===== Pandoc =====\n%s\n\n%s\n\n%s" % (" ".join('"%s"' % a if " " in a else a for a in args), "\n".join(res.report), "\n".join(shown))
	res.issues = logparse.parse_pandoc(out)
	src_name = os.path.basename(src).lower()
	for iss in res.issues:
		if iss.file and os.path.basename(iss.file).lower() == src_name and iss.line and 0 < iss.line <= len(linemap):
			iss.path, iss.line = linemap[iss.line - 1]
		elif iss.file:
			_resolve(iss, root)
	# preamble set-up (fonts, packages, digits) means nothing in Word or HTML: do not list it as lost text
	try:
		main_pre = projmod.split_document(read(main_path))[0]
	except (IOError, OSError):
		main_pre = None
	if main_pre is not None:
		last = main_pre.count("\n") + 1
		main_key = os.path.normcase(os.path.abspath(main_path))
		res.issues = [i for i in res.issues if not (i.kind == "skipped" and i.path and i.line and i.line <= last
			and os.path.normcase(os.path.abspath(i.path)) == main_key)]
		try:
			sp = projmod.settings_file(main_path, read(main_path), read)
		except (IOError, OSError):
			sp = None
		if sp:
			sp_key = os.path.normcase(os.path.abspath(sp))
			res.issues = [i for i in res.issues if not (i.kind == "skipped" and i.path and os.path.normcase(os.path.abspath(i.path)) == sp_key)]
	# commands that only change the look in LaTeX lose no text in Word: keep them out of the list (the log has them)
	quiet = [i for i in res.issues if i.kind == "skipped" and LAYOUT_ONLY_RE.match(i.message)]
	if quiet:
		res.issues = [i for i in res.issues if i not in quiet]
		res.report.append("%d layout command(s) such as \\vspace or \\hyphenpenalty have no meaning in %s and were left out" % (len(quiet), fmt[1]))
	if code == 0 and os.path.isfile(out_path):
		res.ok = True
		res.output = out_path
		res.message = "%s created." % os.path.basename(out_path)
		if fmt_key == "docx":
			try:
				template = bool(cfg.get("reference_docx") and os.path.isfile(cfg.get("reference_docx")))
				indic = [n for n in f.scripts if n in scripts.INDIC]
				primary = max(indic, key=lambda n: f.scripts[n]) if indic else None
				latin = "" if template else f.main_font
				ifont = ""
				if primary and not template:
					ifont = scripts.font_in_preamble(pre, primary) or scripts.font_for(primary, cfg)
				m = re.search(r"\\documentclass\s*\[([^\]]*)\]", pre)
				size = ""
				if m and not template:
					mm = re.search(r"(\d+)pt", m.group(1))
					size = mm.group(1) if mm else ""
				pandocprep.docx_postprocess(out_path, latin, ifont, size, scripts.BY_NAME[primary][4] + "-IN" if primary else "", update_fields=f.toc)
				if f.toc:
					res.notes.append("Word asks to update the fields when the file is opened: answer Yes to fill in the table of contents.")
			except Exception as exc:
				res.notes.append("The Word file was made, but its styles could not be improved: %s" % exc)
		lost = [i for i in res.issues if i.kind == "skipped"]
		if lost:
			res.notes.append("%d command(s) could not be converted; they are listed as warnings (F6)." % len(lost))
	else:
		errs = res.errors()
		if "permission denied" in out.lower() or "resource busy" in out.lower():
			res.message = "%s could not be written. Close it in Word or the other program that has it open, and build again." % os.path.basename(out_path)
		elif errs:
			res.message = "Pandoc could not read the document: %s" % errs[0].describe()
		else:
			first = next((ln for ln in out.splitlines() if ln.strip() and not ln.startswith("[")), "unknown error")
			res.message = "Pandoc failed: %s" % first
			res.issues.append(logparse.explain(logparse.LogIssue("error", first, source="pandoc")))
	return res


# ------------------------------------------------------------------ the entry point

def build(path, fmt_key, cfg, engine_pref="auto", job=None, read=projmod.read_text_file):
	"""Build the document whose main file is ``path`` (or a part file without \\documentclass)."""
	path = os.path.abspath(path)
	text = read(path)
	fmt = FORMAT_BY_KEY[fmt_key]
	if projmod.pkgedit.is_settings_file(text):
		# the settings file of a project (Macros/Macros.tex): build the main file that brings it in
		main = projmod.find_main_for(path, read)
		if main:
			path, text = main, read(main)
	if not projmod.is_main_text(text):
		return _build_fragment(path, text, fmt_key, cfg, engine_pref, job, read)
	if fmt[2] == "pandoc":
		return run_pandoc(path, fmt_key, cfg, job, read)
	texts = _project_texts(path, read)
	alltext = "\n".join(t for _p, t in texts) or text
	# the preamble with files it brings in (Macros/Macros.tex of a new project), so fonts are not set up twice
	pre = projmod.expand_preamble(path, projmod.split_document(text)[0] or text, read)
	engine, why = choose_engine(engine_pref, alltext, pre)
	fix, fix_notes = build_fixes(pre, alltext, engine, cfg)
	res = run_latex(path, engine, cfg, job, read, texts=texts, fix_code=fix)
	res.report.insert(0, "Engine %s: %s" % (engine, why))
	res.notes = fix_notes + res.notes
	if fix:
		res.report.append("Automatic setup for this build (your files are not changed):\n" + fix)
	return res


def build_fixes(pre, alltext, engine, cfg):
	"""(code, notes): font setup for Indian scripts and safe digit commands, loaded for this build only."""
	fix, notes = "", []
	if cfg.get("auto_fonts", True):
		fix, notes = scripts.font_fix(pre, scripts.count(alltext), engine, cfg)
	if engine in ("xelatex", "lualatex"):
		dfix = scripts.digits_fix(alltext)
		if dfix:
			fix += dfix
			if scripts.uses_fragile_digits(alltext):
				notes.append("Numbers written with \\kannadadigits{\\arabic{...}} or a similar digit command would print 0@; they were repaired for this build. Project, Document Settings, Language, Numbers makes the repair part of your file.")
	return fix, notes


def _build_fragment(path, text, fmt_key, cfg, engine_pref, job, read):
	"""A part file without a preamble: wrap it in a default preamble for this build only."""
	folder = os.path.dirname(path)
	base = os.path.splitext(os.path.basename(path))[0]
	outdir = aux_dir(path, cfg)
	os.makedirs(outdir, exist_ok=True)
	o = projmod.normalize_options(cfg.get("default_options") or {})
	o["maketitle"] = False
	wrapper = os.path.join(outdir, "_lb_%s.tex" % base)
	rel = os.path.basename(path)
	body = "\\begin{document}\n\\input{%s}\n%s\\end{document}\n" % (rel, "\\theendnotes\n" if "\\endnote" in text else "")
	pre = projmod.build_preamble(o, cfg)
	if "\\endnote" in text and "endnotes" not in pre:
		pre += "\\usepackage{endnotes}\n"
	projmod.write_text_file(wrapper, pre + body)
	if FORMAT_BY_KEY[fmt_key][2] == "pandoc":
		res = run_pandoc(wrapper, fmt_key, cfg, job, read, root=folder, out_base=base)
	else:
		engine, why = choose_engine(engine_pref, text, pre)
		fix, fix_notes = build_fixes(pre, pre + text, engine, cfg)
		res = run_latex(wrapper, engine, cfg, job, read, cwd=folder, jobname=base, texts=[(path, text)], fix_code=fix)
		res.notes = fix_notes + res.notes
		res.report.insert(0, "Engine %s: %s" % (engine, why))
	res.notes.insert(0, "This file has no \\documentclass, so it was built with a default preamble. Open the project main file to build the whole document.")
	for iss in res.issues:
		if iss.path and os.path.normcase(iss.path) == os.path.normcase(wrapper):
			iss.path, iss.line = None, None
			iss.message += " (in the default preamble)"
	return res


# ------------------------------------------------------------------ cleaning

def aux_files(main_path, cfg):
	"""Auxiliary files made by builds of ``main_path``."""
	base = os.path.splitext(os.path.basename(main_path))[0]
	folder = os.path.dirname(os.path.abspath(main_path))
	out = []
	for d in {aux_dir(main_path, cfg), folder}:
		if not os.path.isdir(d):
			continue
		for dirpath, _dirs, files in os.walk(d):
			if os.path.normcase(dirpath) != os.path.normcase(d) and os.path.normcase(d) == os.path.normcase(folder):
				continue
			for n in files:
				low = n.lower()
				if d == folder and not low.startswith(base.lower() + "."):
					continue
				if low.endswith(AUX_EXTS) or low in ("lbfonts.tex", "lbmacros.tex", "lbfilter.lua", "lbnumeric.csl") or low.endswith(".lbpandoc.tex") or (low.startswith("_lb_") and low.endswith(".tex")):
					out.append(os.path.join(dirpath, n))
	return sorted(set(out))


def clean(main_path, cfg):
	removed = 0
	for p in aux_files(main_path, cfg):
		try:
			os.remove(p)
			removed += 1
		except OSError:
			pass
	return removed


# ------------------------------------------------------------------ installation report

def installation_report(cfg):
	"""Where LaTeX, Pandoc and the fonts are. Asks the programs for their versions all at once (each answer can take
	a second or more), so call it from a background thread."""
	from concurrent.futures import ThreadPoolExecutor
	names = ("pdflatex", "xelatex", "lualatex", "biber", "bibtex", "makeindex", "kpsewhich")
	paths = [tex_tool(n, cfg) for n in names]
	pandoc = find_tool("pandoc", cfg.get("pandoc_path", ""))
	with ThreadPoolExecutor(max_workers=8) as pool:
		# makeindex has no --version: finding it is enough
		vers = [pool.submit(version_of, p) if p and n != "makeindex" else None for n, p in zip(names, paths)]
		pv = pool.submit(pandoc_version, pandoc) if pandoc else None
		mik = pool.submit(is_miktex, paths[0]) if paths[0] else None
		fonts = pool.submit(lambda: [(name, scripts.font_for(name, cfg)) for name in scripts.INDIC])
		out = []
		for n, p, f in zip(names, paths, vers):
			v = f.result() if f else ""
			out.append("%s: %s" % (n, ("%s (%s)" % (p, v) if v else p) if p else "not found"))
		out.append("pandoc: %s" % (("%s (%s)" % (pandoc, ".".join(str(x) for x in pv.result()))) if pandoc else "not found"))
		if mik:
			out.append("TeX system: %s" % ("MiKTeX" if mik.result() else "TeX Live or another"))
		out.append("")
		out.append("Fonts for Indian scripts:")
		for name, f in fonts.result():
			st = scripts.font_installed(f)
			out.append("  %s: %s (%s)" % (name, f, "installed" if st else ("not installed" if st is False else "cannot check")))
	return "\n".join(out)


# ---------------------------------------------------------------- LaTeX package tools (MiKTeX / TeX Live)

def package_system(cfg):
	"""Describe the TeX installation: dict(kind, mpm, tlmgr, kpsewhich, latex)."""
	latex = tex_tool("pdflatex", cfg)
	info = {"latex": latex, "kind": "", "mpm": tex_tool("mpm", cfg), "tlmgr": tex_tool("tlmgr", cfg), "kpsewhich": tex_tool("kpsewhich", cfg)}
	if latex:
		info["kind"] = "miktex" if is_miktex(latex) else "texlive"
	return info


def _tool_env(exe):
	env = dict(os.environ)
	env["PATH"] = os.path.dirname(exe) + os.pathsep + env.get("PATH", "")
	return env


def installed_styles(names, cfg, kind_info=None):
	"""Set of package names (from ``names``) whose .sty file is installed, or None if it cannot be checked."""
	info = kind_info or package_system(cfg)
	exe = info["kpsewhich"]
	if not exe:
		return None
	found = set()
	for i in range(0, len(names), 60):
		part = names[i:i + 60]
		try:
			_code, out = _run([exe] + [n + ".sty" for n in part], tempfile.gettempdir(), _tool_env(exe), 120)
		except Exception:
			return None
		for ln in out.splitlines():
			ln = ln.strip()
			if ln.lower().endswith(".sty"):
				found.add(os.path.basename(ln)[:-4].lower())
	return found


def mpm_package_list(cfg, info=None):
	"""MiKTeX packages: list of (name, installed True/False/None)."""
	info = info or package_system(cfg)
	if not info["mpm"]:
		return None
	env = _tool_env(info["mpm"])
	try:
		_c, names_out = _run([info["mpm"], "--list-package-names"], tempfile.gettempdir(), env, 300)
	except Exception:
		return None
	names = [ln.strip() for ln in names_out.splitlines() if ln.strip() and " " not in ln.strip()]
	status = {}
	try:
		_c, out = _run([info["mpm"], "--list"], tempfile.gettempdir(), env, 300)
		for ln in out.splitlines():
			t = ln.split()
			if len(t) >= 3 and t[0] in ("i", "-", "I"):
				status[t[-1]] = t[0] in ("i", "I")
	except Exception:
		pass
	return [(n, status.get(n)) for n in names]


def install_package(name, cfg, mpm_name=False, info=None):
	"""Install a package. Returns (ok, log). ``mpm_name`` True means ``name`` is a MiKTeX package name."""
	info = info or package_system(cfg)
	if info["kind"] == "miktex":
		if mpm_name and info["mpm"]:
			try:
				code, out = _run([info["mpm"], "--install=" + name], tempfile.gettempdir(), _tool_env(info["mpm"]), 1200)
			except Exception as exc:
				return False, "Could not run mpm: %s" % exc
			return code == 0, out
		# let MiKTeX fetch whatever provides name.sty by compiling a tiny document
		d = tempfile.mkdtemp(prefix="lbpkg")
		tex = os.path.join(d, "t.tex")
		projmod.write_text_file(tex, "\\documentclass{article}\n\\usepackage{%s}\n\\begin{document}x\\end{document}\n" % name)
		try:
			_code, out = _run([info["latex"], "-interaction=nonstopmode", "-enable-installer", "-output-directory=" + d, tex], d, _tool_env(info["latex"]), 1200)
		except subprocess.TimeoutExpired:
			return False, "The installation took too long and was stopped."
		except Exception as exc:
			return False, "Could not run LaTeX: %s" % exc
		found = installed_styles([name], cfg, info)
		return bool(found and name.lower() in found), out
	if info["tlmgr"]:
		env = _tool_env(info["tlmgr"])
		try:
			_c, found = _run([info["tlmgr"], "search", "--file", "--global", "/%s.sty" % name], tempfile.gettempdir(), env, 300)
			pkgs = [ln[:-1] for ln in found.splitlines() if ln.endswith(":") and not ln.startswith(" ")]
			target = pkgs[0] if pkgs else name
			code, out = _run([info["tlmgr"], "install", target], tempfile.gettempdir(), env, 1200)
		except Exception as exc:
			return False, "Could not run tlmgr: %s" % exc
		return code == 0, out
	return False, "No package manager was found. Install MiKTeX, or set its folder in Tools, Preferences, Build."


def update_packages(cfg, info=None):
	info = info or package_system(cfg)
	try:
		if info["mpm"]:
			code, out = _run([info["mpm"], "--update"], tempfile.gettempdir(), _tool_env(info["mpm"]), 3600)
			return code == 0, out
		if info["tlmgr"]:
			code, out = _run([info["tlmgr"], "update", "--all"], tempfile.gettempdir(), _tool_env(info["tlmgr"]), 3600)
			return code == 0, out
	except Exception as exc:
		return False, "Update failed: %s" % exc
	return False, "No package manager was found."
