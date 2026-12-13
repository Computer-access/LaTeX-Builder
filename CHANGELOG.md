# Changelog

## Unreleased (on GitHub, 2026-12-13)
* Page setup, fonts and footnotes made easier for blind users; settings in a clear order.
* Offers to install MiKTeX or Pandoc when they are missing (winget, download page, or choose where
  it is); also Tools, Get MiKTeX or Pandoc. The question at start can be turned off.

## 2.6.0 - 2026-11-30
* Book structure settings: front and main matter page numbers, contents and chapter names in the
  document's language, contents depth, chapter heading styles, verses and quotations, tables.
* Footnote marks with a dot or in brackets.
* New tabs in Document Settings: Page Numbers, Title Page, Contents, Chapters, Verses and Quotations,
  Tables. New Project asks for the matter, the introduction's place and the title first.
* Opening a main file made elsewhere offers to read its settings once.
* GPL 3 licence; GitHub workflow that builds and signs the installer.

## 2.5.1 - 2026-11-24
* Clearer settings names; the other-languages list leaves out the main language.
* Build scripts fixed so the program and installer can be built without help.

## 2.5.0 - 2026-11-24
* Document Settings moves the settings of an existing main file into Macros/Settings.tex.
* Header height is set for Indian scripts and scaled fonts.
* "Ignored error" lines are shown as warnings.

## 2.4.1 - 2026-11-24
* No false "& outside a table" warnings for own table environments.
* Language fonts print TeX quotes and dashes correctly.
* Fonts installed only for the user are listed.

## 2.4.0 - 2026-11-24
* New projects keep their settings in Macros/Macros.tex; the main file keeps only the common lines.

## 2.3.1 - 2026-11-24
* Bare margin numbers get units; digit commands accept counters; Pandoc no longer loops on the Indian
  settings block; own environment definitions are checked.

## 2.3.0 - 2026-11-22
* Templates: books in 14 Indian languages, verses, commentary, articles, English documents.
* Many settings round-trip bugs fixed; settings tabs in a clear order.

## 2.2.0 - 2026-11-22
* Native or Western numbers chosen per place (page, sections, notes, figures, equations, lists, date).
* Digit packages for every Indian script; sans font set up automatically for Indian main fonts.
* Menu names in Title Case, as in TeXstudio.

## 2.1.0 - 2026-11-21
* Hand-written \usepackage lines are understood and changed in place.
* Language and Fonts tabs in Document Settings for Indian-language books.
* Fixed "0@" in PDF page and section numbers.
* Package options chosen from lists; own environments (New Environment).
* Shorter menu and settings names; more Insert snippets (tables, coloured text, columns, code, boxes).
* Undo and Redo fixed.

## 2.0.0
* XeLaTeX PDFs with correct Indian conjuncts; builds in place with errors pointing to the real line.
* Errors and Warnings list with plain explanations (F6); Check Document without building (F4).
* Automatic engine and fonts for Sanskrit, Hindi and Kannada; native digits.
* Close Project; a Workspace panel when no document is open.
* Word conversion through Pandoc with options chosen from the document.
* Many editing and build commands known from TeXnicCenter and Texmaker.
* A project is just the main .tex file; settings dialogs on tabs. NSIS installer.
