import sys, subprocess, os
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from latexBuilder import builder, project as P, templates
XE = builder.find_tool("xelatex") or "xelatex"
os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.makedirs("langs", exist_ok=True)
bad = 0
for lang in [l for l in P.LANGUAGES if l != "English" and not l.startswith("Urdu")]:
    for digits in (False, True):
        o = P.normalize_options({"language": lang, "documentclass": "book", "native_digits": digits, "toc": True, "title": "T", "other_languages": ["English"]})
        w = templates.INTRO[lang]
        body = "\\begin{document}\n\\maketitle\\tableofcontents\n\\chapter{%s}\\section{%s}\n%s\\footnote{%s} \\Roman{chapter} \\Alph{chapter} \\roman{chapter} \\alph{chapter} \\today\n\\begin{enumerate}\\item a\\begin{enumerate}\\item b\\begin{enumerate}\\item c\\end{enumerate}\\end{enumerate}\\end{enumerate}\n\\appendix\\chapter{A}\n\\end{document}\n" % (w, w, w, w)
        name = "l%s%d" % (lang.split(" ")[0].lower(), digits)
        open("langs/%s.tex" % name, "w", encoding="utf-8").write(P.build_preamble(o) + body)
        for _ in range(2):
            p = subprocess.run([XE, "-interaction=nonstopmode", "-halt-on-error", name + ".tex"], cwd="langs", capture_output=True, text=True, encoding="utf-8", errors="replace")
        ok = p.returncode == 0
        bad += not ok
        print("%-30s digits=%-5s %s" % (lang, digits, "OK" if ok else "FAILED " + " | ".join(l for l in p.stdout.splitlines() if l.startswith("!") or l.startswith("l."))[:200]), flush=True)
print("RESULT:", "ALL OK" if not bad else "%d failed" % bad)
