# LaTeX Builder (stand-alone)

An accessible editor, checker and builder for LaTeX documents, as an ordinary Windows program, for blind and sighted users.
It needs MiKTeX or TeX Live (for PDF) and Pandoc (for Word, HTML and other formats) installed on the computer.

## What is new in 2.10.0

- The Applications key, Shift+F10 and a right click open a menu of the program: in the text, the workspace, the errors, the notes, the commands, the packages, the page preview and the lists to choose from.

## What was new in 2.9.0
- Page Preview (Build menu, Shift+F7): every page of the PDF at once, as pictures side by side (1 to 8 in a row, a double click shows one page large), with the page setup beside them: paper, orientation, text size, columns, margins, line spacing, two-sided printing and the ready-made page setups. Update the pages writes the setup into the document, builds the PDF again and shows the new pages. For screen reader users the preview lists the pages with their first words and gives the text of each page. It uses pdftoppm and pdftotext from MiKTeX, so nothing more has to be installed.
- Tools, Check Installation no longer stops the window: the programs are asked for their versions in the background, all at once (about 3 seconds instead of 6 to 12), and the list opens when it is ready. makeindex is no longer asked for a version it cannot give.
- Backspace inside an Indian letter now says only the part removed ("ಆ" in ಕಾ), no longer "ಆ removed, ಕ".
- Whole letters are no longer heard twice ("ಕ್ಕಾ" for ಕಾ): NVDA now reads the editor by whole letters itself, and LaTeX Builder no longer repeats them.

## What was new in 2.8.0
- Whole letters in Indian scripts (as in AccessWord): Left and Right arrow move over a whole letter (ಕಾ, ಕ್ಷ, ष्टा) and say it whole, where the screen reader alone said only its first part. Backspace inside such a letter removes only its last part and says what was removed and what is left ("ಆ removed, ಕ"). Tools, Preferences, Speech and Sounds can turn it off.
- Spoken messages go to the screen reader from a thread of their own, so a key never waits for the screen reader.
- Navigation as in AccessWord: Alt+Down and Alt+Up repeat the last kind of jump (headings until you jump to a note, table, figure, verse, environment, math or comment); new Next and Previous Table, Figure, and Verse or Quotation; Elements List (Alt+F7) lists all headings, notes, tables, figures, verses and math in line order. Next Heading is still in the Navigate menu, and Current Position and the lists now come first in it.
- MiKTeX or Pandoc missing: Install now also works without the Windows Package Manager, and when winget fails. LaTeX Builder then downloads the official installer (miktex.org, github.com/jgm/pandoc) into the Downloads folder, checks its SHA-256 against the Windows package list, and installs it for the current user only; a file that does not match is deleted, not run.
- Document Settings in the order of setting up a book: Language, Fonts, Page (now also the kind of document, two-sided printing and columns), Page Numbers, Margins, Text Layout, Title Page, Contents, Chapters, Footnotes, Endnotes, Verses and Quotations, Tables, Packages. Ready-made page setups are last on the Page tab, and the title page design last on the Title Page tab.
- test.cmd runs the quick tests and writes everything to test_output.txt.

## What was new in 2.7.0
- The version number is now in one file, latexBuilder\version.txt, which the program, the build files, both installers and the GitHub build read (see "The version number" below).
- MiKTeX or Pandoc not installed: at start, and when a build needs it, LaTeX Builder says which program is missing and offers to install it with the Windows Package Manager (winget), to open its download page, or to choose where it is installed. Tools, Get MiKTeX or Pandoc offers the same at any time; the question at start can be turned off.
- Page setup that can be understood without seeing the page: Document Settings have ready-made page setups (thesis, report, compact, three book sizes, US Letter, large print, landscape) and Describe this page, which says the paper in cm and inches, the margins, the text area, about how many lines and letters fit, and warns about margins that printers cut, lines that are too long or short, and margins wider than the paper. Paper sizes say their size and use; margin boxes say what is usual; OK refuses lengths such as 2,5cm.
- Fonts and sizes explained: each text size says what it is for, Font and size advice tells which fonts on this computer suit the language and what each one is, and footnote sizes give their points for the chosen text size.
- Settings in a clear order: Document (kind of document, two-sided, columns), Title Page, Language, Fonts, Page, Margins, Text Layout, Page Numbers (with Header and footer), Contents, Chapters, Footnotes, Endnotes, Verses and Quotations, Tables, Packages.
- Two-sided printing is now true for books: the book class prints on both sides by itself, so an unticked box writes oneside, choosing Book ticks it, and a book read from a file without oneside shows it ticked.
- Footnotes: Write or Change Footnote (Alt+Shift+F8) opens the note at the cursor in a box of its own, with Insert a table in the note; Footnotes and Endnotes List (Alt+F8) lists every note with its line and the words before it, to change, go to, add or delete.
- Word: a table at the end of a footnote is kept (Word and LibreOffice dropped it); with footnotes turned into endnotes, the Word export no longer stops with "Loop encountered in expanding macro footnote".
- Deleting text through a command (such as deleting a note) works the same on every system.
- One window: opening a .tex file from Explorer while LaTeX Builder runs opens it in the running window and brings that window to the front, instead of a second copy that offered to "recover" the unsaved work of the first one and overwrote its settings. `--new-window` still starts a second window.
- Focus: coming back to LaTeX Builder (Alt+Tab, closing the PDF viewer or another program) puts the focus in the editor or the workspace list again, also after word wrap was switched or workspace buttons were hidden.
- A build that ends while you work in another program no longer pops up the list of errors or the log over it, and "Still building" is not spoken there; F6 opens the list when you come back.
- No more Ctrl+Alt shortcuts: on Indian keyboards such as Inscript, Ctrl+Alt is the AltGr key that types letters. New keys: Save All Alt+Shift+S, Find in Project Ctrl+Shift+F3, No Indent Alt+Shift+J, Title Page Alt+Shift+H, New Environment Alt+Shift+V, Footnote and Endnote Settings Ctrl+Shift+F8, and in the Project menu Alt+Shift with the same letter as before (New Project O, Open Last Project L, Set as Main Document U, Open Main Document M, Project Files F, Add Current Document A, Add New File W, Document Settings P), Close Project Alt+Shift+Q, Preferences Alt+Shift+G. Shortcuts you set yourself are kept, and win over a new default that uses the same keys.
- Alt+letters that were used twice in a dialog: Commands and keyboard shortcuts (Commands list, Change shortcut and Reset this command), Errors and Warnings (list and Explanation), Title Page (Insert and Institution), New Environment (Create and Colour).
- Find, Find Previous and Find in Project with Match case off use a case-insensitive search that cannot shift the found place; jumping to a hit of Find in Project no longer asks about importing settings.

## What was new in 2.5.1
- Clearer settings: the list of other languages leaves out the main language; the Extra preamble lines box says what belongs there; footnote and endnote sizes are named plainly; empty values explained for fake italic, the Word template and the references heading; margins say that Top, Bottom, Left and Right override All sides.
- Build files: build_all.bat makes the program and the installer in one go; build_exe.bat, build_nsis.bat and build_installer.bat work from any folder and stop with a message when a step fails (build_exe.bat nopip skips the Python package update); run_from_source.bat works from a shortcut.

## What was new in 2.5.0
- Every saved main file keeps its settings in a file of its own: the first Apply of Document Settings moves them into Macros/Macros.tex (Macros/Settings.tex when a Macros.tex of your own exists; it is never overwritten). The main file keeps only the class, the \input, title, author and date.
- A page header with room for Indian scripts and scaled fonts (no more Overfull \vbox on every page).
- "ignored error" messages of TeX, such as Infinite glue shrinkage found in box being split when a longtable crosses a page (LaTeX 2025, longtable 4.24), are warnings with an explanation, not errors.
- Check Document treats files that a settings file brings in as preamble code.

## What was new in 2.4.1
- ` '' -- and --- print as quotes and dashes in Indian-language documents (the language fonts get Ligatures=TeX).
- Check Document knows environments of your own that wrap a table or a list, so & and \item inside them are no longer reported.
- Fonts installed for one user only appear in Choose font, and the explanation says how to make XeLaTeX find them.

## What was new in 2.4.0
- A new project keeps its long set-up (fonts, language, digits, page, packages, notes) in Macros/Macros.tex; the main file has only the document class, \input{Macros/Macros}, title, author and date. Document Settings, the Package Manager, inserting, New Environment, the check and the build all use that file. Documents made before keep working as they are.

## What was new in 2.3.1
- Word: documents with native digits no longer stop Pandoc ("Loop encountered in expanding macro lb@stop"); \devanagaridigits{2025} and the other digit commands come out in native digits; layout-only commands such as \vspace or \hyphenpenalty are no longer listed as lost text.
- Lengths typed as plain numbers get a unit (1.2 becomes 1.2cm; paragraph indent em, spacings pt), so geometry no longer stops with "Illegal unit".
- \devanagaridigits{\value{footnote}} (and the other scripts) works.
- Check Document (F4) and Errors and Warnings explain tabularx (or verbatim, comment...) started inside \newenvironment, and a digit command defined twice.
- Document Settings refuse fake italic or bold values that cannot work (fake italic 0.1 to 0.5).

## What was new in 2.3.0
- Templates for new documents and projects: books in Kannada, Sanskrit, Hindi, Marathi, Tamil, Telugu, Malayalam, Bengali, Gujarati, Punjabi, Odia, Nepali, Konkani and Assamese, a Kannada book with Sanskrit verses, Sanskrit text with Kannada commentary, articles, and English book, report and article. All build with XeLaTeX and carry the % !TEX program line for other editors.
- Document Settings now read back footnote and endnote settings, the column rule, empty page style, the pdfLaTeX font packages and line spacing; other languages, Nepali, Konkani and Assamese, and font scale are no longer lost when Document Settings are opened again. Checked with thousands of random settings.
- chngcntr is no longer loaded (LaTeX has \counterwithin itself).
- Settings in a clearer order: Title tab (title, subtitle, author, institution, date, then the design), Fonts tab (fonts, then size), Preferences (General, Editor, Speech and Sounds, Keyboard, Build, Word and Pandoc).

## What was new in 2.2.0
- Numbers: choose Western digits, native digits everywhere, or native digits only for page numbers, chapters and sections, footnotes, tables and figures, equations, lists, other numbers and dates (Document Settings, Language). The digit packages of polyglossia (devanagaridigits for Sanskrit, Hindi and Marathi; bengalidigits, gurmukhidigits, odiadigits) are loaded by themselves, and \devanagaridigits{...}, \kannadadigits{...} and the others also accept \thepage or \arabic{...} without printing 0@.
- Sans-serif text in Indian scripts (\textsf, sans headings, boxes) gets a font with those letters by itself.
- Menus use the usual names of LaTeX editors such as TeXstudio, for example Errors and Warnings, Check Document, Toggle Comment, Go to Definition, Package Manager.

## Also new since 2.0.0
- Numbers no longer come out as 0@: digit commands such as \kannadadigits{\arabic{page}} are repaired during the build, the check (F4) points to them, and native digits now work everywhere (table of contents, references, headers, PDF bookmarks).
- All settings of a document are in Project, Document settings, on tabs in the order a book is made: Document, Title, Language, Fonts, Page, Margins, Text layout, Footnotes, Endnotes, Packages. Tools, Preferences holds only the settings of the program.
- Indian languages are set on the Language and Fonts tabs: main language, other languages of the text in one list (Space ticks), fonts asked only for the scripts in use, automatic font switching between scripts, polyglossia, native digits, italic for fonts without italic, and the PDF language for screen readers. Setups written by hand are read into the tabs and cleaned up.
- Insert, New environment makes an environment of your own (a formatted block, a numbered block like Theorem 1, a box with a frame, or your own code), with its format, font and packages; the definition goes into the preamble of the main file.
- Inserting adds the packages it needs: tables with book style lines, wrapping columns or over several pages (booktabs, tabularx, longtable), coloured text, two columns, program code, boxes, landscape pages, matrices, and theorem-like environments, which are also defined.
- Shorter, plainer names in the menus, Preferences and Document settings; your own shortcuts keep working.
- Packages typed by hand are recognised (spaces, options over several lines, several packages in one line). Add or change options picks the options of about 60 packages from lists and changes the existing line instead of adding a second one; Remove and Add by name are new.
- Fixed: polyglossia options that stopped the build for Tamil, Telugu, Malayalam, Gujarati, Nepali and Assamese; cleveref with Indian main languages; Document settings moving hyperref after cleveref and dropping the % !TEX program line; Undo needing two presses and Redo not working; speech through the Windows voice for users without a screen reader; Pandoc warnings about preamble set-up lines.

## What was new in 2.0.0
- A project is simply its main .tex file (the one with \documentclass) and the files it brings in with \input, \include and \subfile. No .texproj file; old ones are converted on opening.
- The workspace: when no document is open, the window lists the project files or the recent files and projects. Close project is in the Project menu.
- Builds run on your own files in their folder, so every error points to the real file and line. A PDF made with errors is reported as such.
- The problem list (F6) explains each error and how to fix it; Check the document (F4) finds mistakes without building.
- XeLaTeX builds of Kannada, Sanskrit, Hindi and other Indian scripts get correct fonts automatically, also for several scripts in one document.
- Pandoc output is prepared for the document: parts joined, citations with a matching style, numbered equations, tables and figures, page breaks, pictures, fonts and language.
- Tabbed preferences and document settings; editing tools from TeXnicCenter and Texmaker (comment lines, matching begin/end, close environment, go to label or file, labels and citations from lists, find in project, stop build, clean auxiliary files, BibTeX/Biber/MakeIndex).

## Running it
1. Install Python 3.10 or later from python.org (tick "Add python.exe to PATH").
2. In a command prompt in this folder run: `python -m pip install wxPython accessible-output2`
3. Start it with `run_from_source.bat`, or `python app.py`. A .tex file name can follow it.

## The version number
The version number is in one file: `latexBuilder\version.txt`. It holds only the number, such as `2.6.0`, with nothing else in the file. To raise the version:
1. Open `latexBuilder\version.txt` in Notepad, change the number (for example to `2.7.0`) and save.
2. Commit and push it. Then build as below, or on GitHub push a tag with the same number and a v in front (`v2.7.0`) to make a release.

The program (Help, About and the log), `build_exe.bat`, `build_nsis.bat`, `build_all.bat`, `installer.nsi`, `installer.iss` and the GitHub build all read it from that file, so nothing else needs to change. The GitHub build stops with a message when the file holds something other than a number like 2.7.0, or when a tag does not match it.

## Making LaTeXBuilder.exe and an installer
Run `build_all.bat` to make the program and the NSIS installer in one go, with the number in `latexBuilder\version.txt` (`build_all.bat "" nopip` skips updating the Python packages).
Or step by step: `build_exe.bat` makes `dist\LaTeXBuilder\LaTeXBuilder.exe` (the whole folder can be copied anywhere), then `build_nsis.bat` makes the installer.

### Installer with NSIS (from cmd)
1. Install NSIS 3 from https://nsis.sourceforge.io
2. Open cmd in this folder and run `build_exe.bat`, then `build_nsis.bat` (`build_nsis.bat 2.7.0` uses another number for this installer only; the program still shows the number in version.txt).
   Without the batch file: `"C:\Program Files (x86)\NSIS\makensis.exe" installer.nsi`
3. The installer is `installer_output\LaTeXBuilder-Setup-<version>.exe`, for example `LaTeXBuilder-Setup-2.6.0.exe`.

It installs for the current user without administrator rights, or for all users (the installer asks when you are an administrator), and has: Start menu shortcuts, an optional desktop shortcut, the Open with entry for .tex files, optional opening of old .texproj files, an entry in Apps and features with an uninstaller, and a note at the end if MiKTeX or Pandoc is missing. The program always goes into its own folder named LaTeX Builder. Uninstalling keeps your settings in %APPDATA%\LaTeXBuilder.
Silent install: `LaTeXBuilder-Setup-2.6.0.exe /S` (for all users: `/S /AllUsers`, another folder: `/D=C:\Tools\LaTeX Builder` as the last option). Silent uninstall: `Uninstall.exe /S`.

### Installer with Inno Setup (alternative)
For an installer, install Inno Setup 6 (https://jrsoftware.org/isdl.php) and run `build_installer.bat`. It uses `installer.iss` and creates `installer_output\LaTeXBuilder-Setup-<version>.exe`.
The installer works for the current user without administrator rights (or for all users if you choose), adds a Start menu shortcut, an optional desktop shortcut, an Open with entry for .tex, an uninstaller, and says at the end if MiKTeX or Pandoc is missing.
Silent install: `LaTeXBuilder-Setup-2.10.0.exe /VERYSILENT /SUPPRESSMSGS`.
No Windows PC with Python? Upload this folder to a GitHub repository, open Actions, run "Build Windows program and installer", and download the result.

## Speech
Menus, dialogs and the text area are read by any screen reader as usual. The extra spoken messages are sent to the running screen reader when the optional package `accessible-output2` is installed. A controller DLL from the screen reader vendor
(for example `nvdaControllerClient64.dll`) placed next to the program also works. The last message is always shown in the status bar.

## Where things are kept
Settings, shortcuts, logs and crash-recovery copies are in `%APPDATA%\LaTeXBuilder`. The user manual is in the program: press F1.
