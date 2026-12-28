Tests for LaTeX Builder. Run each with python from this folder; they write their files next to themselves.
lifecycle.py      every menu command in seven states (nothing open, plain file, main file, project, part file, outside file, new file), dialogs cancelled
fuzz_settings.py  random Document Settings -> preamble -> read back -> same preamble (arguments: seed count)
fuzz_build.py     random Document Settings must build with LaTeX (FUZZ_N sets the count)
test_templates.py every template builds and reads back unchanged
lang_numbering.py every Indian language with all numbering styles
Others: digits, own environments, GUI flows for templates and inserting.
test_instance.py  a second start hands its files to the running window; a wrong token is ignored
gui_focus.py      files from a second start open (also after a dialog closes); the focus returns to the editor or the workspace list
gui_page_notes.py Document Settings tab order and access keys, ready-made page setups, Describe this page, length checks, one- and two-sided books, the footnote box and list, footnote tables in Word
gui_missing_tools.py MiKTeX or Pandoc not installed: the dialog, its buttons and access keys, download page, choosing the folder, the question at start, the end of an install, a build that offers it (winget is not run)
test_version.py   the version number comes from latexBuilder\version.txt, and the build files read it from there
gui_editor_letters.py whole Indian letters on Left/Right/Backspace, Alt+Down repeating the last jump, the Elements list, installing without winget (nothing downloaded)
gui_preview.py      Page Preview (builds a tiny PDF twice with pdflatex, draws its pages, Update writes the page setup) and Check Installation not stopping the window
gui_context_menus.py the menus of the Applications key, Shift+F10 and the right click, opened with real keys (only in the GitHub build, or with MENU_TESTS=1)
run_quick.py      runs the quick tests one after another; ..\test.cmd calls it and writes everything to test_output.txt
