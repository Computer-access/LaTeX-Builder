# LaTeX Builder User Manual

Version 2.0.0. Created by Narayan Raikar (audioaccessvision@gmail.com).

## 1. What LaTeX Builder is

LaTeX Builder is an accessible place to read, write, check and build LaTeX documents, for blind and sighted users alike. It gives you:

- An editor that screen readers read like any edit field, with menus for everything, and a workspace when no document is open.
- Quick insert commands for headings, formatting, alignment, lists, poems, footnotes, endnotes, headers and footers, tables, pictures, links, references, citations and mathematics.
- Projects that are simply a main .tex file and the files it brings in.
- A builder that runs MiKTeX or TeX Live for PDF (with BibTeX, Biber and MakeIndex when needed) and Pandoc for Word, OpenDocument, HTML, EPUB, RTF, Markdown and text.
- A list of errors and warnings that explains every error in plain words and takes you to the right file and line, and a document check that finds mistakes without building.
- Kannada, Sanskrit, Hindi and all major Indian scripts, with automatic fonts.
- A package manager, customizable shortcuts, crash recovery, logs and this manual.

## 2. Requirements and installation

### 2.1 What you need

- MiKTeX (or TeX Live) for PDF output. It provides pdflatex, xelatex, lualatex, bibtex, biber and makeindex.
- Pandoc, only for Word, OpenDocument, RTF, HTML, EPUB, Markdown and text output.
- For Indian languages, a font for the script. Nirmala UI comes with Windows 10 and 11 and covers every Indian script.

### 2.2 Installing the program

Run the installer, or copy the program folder anywhere and run LaTeXBuilder.exe. Settings, shortcuts, logs and recovery copies are kept in %APPDATA%\LaTeXBuilder. Tools, Check Installation lists the programs and fonts that were found; it takes a few seconds, during which you can keep working, and the list opens when it is ready.

### 2.3 When MiKTeX or Pandoc is not installed

When LaTeX Builder starts and cannot find MiKTeX or Pandoc, it says which one is missing and what it is needed for, and offers:

- **Install now:** installs it for you only (no administrator needed). LaTeX Builder uses the Windows Package Manager (winget), which comes with Windows 10 and 11. When winget is not there, or it fails, LaTeX Builder downloads the official installer itself (MiKTeX from miktex.org, about 150 MB; Pandoc from github.com, about 40 MB) into your Downloads folder, checks it against the SHA-256 published in the Windows package list, and runs it; a file that does not match is deleted, not run. The status bar shows how much is downloaded. MiKTeX and Pandoc are free; installing accepts their licence. Windows may ask for permission. You can keep working; LaTeX Builder says when the installation is finished, or shows what went wrong.
- **Open the download page:** opens miktex.org or pandoc.org in your web browser, to install it yourself.
- **Choose the folder** (MiKTeX, the folder with pdflatex.exe) or **Choose the program** (pandoc.exe): when it is installed somewhere LaTeX Builder does not look. This is saved in Tools, Preferences.
- **Not now.**

Untick **Ask when LaTeX Builder starts** to stop the question at start. A build that needs the missing program still offers it, and **Tools, Get MiKTeX or Pandoc** offers it at any time. After installing MiKTeX, the first build takes longer, because MiKTeX downloads the packages the document needs.

LaTeX Builder runs in one window. When it is already open and you open a .tex file from Explorer (Enter or Open with), the file opens in that window, which comes to the front; when a dialog of LaTeX Builder is open, the file opens as soon as you close the dialog. For a second window, start LaTeXBuilder.exe --new-window.

## 3. The two most useful keys

- **Control+Shift+C** opens the list of all commands with their shortcuts. Type part of a name, such as footnote or build, press Down arrow and Enter to run it. You never need to remember a shortcut.
- **F1** opens this manual: a search box, a tree of sections, and the text of the selected section (press Tab to reach it).

## 4. The window: editor and workspace

The menu bar has File, Edit, Insert, Navigate, View, Project, Build, Tools and Help.

The **Applications key**, **Shift+F10** or a right click opens a menu for the place you are in. In the text it has cut, copy and paste, go to the file, label or citation at the cursor, matching begin or end, select environment, comment, the Insert groups, read line and paragraph, current position, elements, check, errors and build. In the workspace and in the lists of other windows (errors, notes, commands, packages, pages) it has the commands of the buttons and Copy This Line.

### 4.1 The workspace

When no document is open, the window shows the workspace instead of an empty editor:

- Without a project: the recent projects and files. Enter opens the selected one, Delete removes it from the list.
- With a project: every file of the project in the order it is used: the main file, the parts brought in with \input, \include and \subfile (indented under the file that brings them in), and the bibliography files. Missing files are marked. Enter opens a file (a missing one can be created), Delete removes it from the project (the file itself is kept), Control+Up and Control+Down change the order.
- Buttons for new and open, and in a project: add an existing file, add a new file, build, check, document settings and close the project.

**Control+F12** switches between the editor and the workspace at any time; Escape in the workspace returns to the editor. Commands that need a document say so when none is open.

### 4.2 Documents

- **Control+N** new, **Control+O** open, **Control+S** save, **Control+Shift+S** save as, **Alt+Shift+S** save all, **Control+F4** close, File, Close all documents.
- **Control+Tab** and **Control+Shift+Tab** next and previous document, **Control+Shift+D** list of open documents, **Control+Shift+F12** recent files and projects.
- Files are read as UTF-8 (with a fallback for older encodings) and always saved as UTF-8.
- The cursor position of every file is remembered. In Tools, Preferences, Files you can also reopen the files and project of the last session.

### 4.3 Finding and replacing

**Control+F** find, **F3** and **Shift+F3** next and previous, **Control+H** replace, **Control+G** go to line, **Control+Shift+F3** find in all files of the project; the list of places shows file, line and text, and Enter goes there.

### 4.4 Editing tools

- **Whole letters in Indian scripts:** Left and Right arrow move over a whole letter (ಕಾ, ಕ್ಷ, ष्टा) and say it whole; the screen reader alone would say only its first part (ಕ for ಕಾ). Backspace inside such a letter removes only its last part, as in Word, and says only the part removed: in ಕಾ, "ಆ"; in ರ್ಯ, "ಯ". With NVDA, NVDA itself says the whole letter, once; the part is removed a moment after Backspace (just after NVDA's caret timeout), so that NVDA does not say the whole letter first. This can be turned off in Tools, Preferences, Speech and Sounds.
- **Control+5** comments or uncomments the selected lines (or the current line) with %.
- **Alt+Shift+Right** and **Alt+Shift+Left** indent and unindent lines.
- **Control+]** goes from a \begin to its \end and back. **Control+Shift+]** selects the environment around the cursor.
- **Alt+Shift+E** closes the environment that is still open at the cursor by writing its \end.
- Insert, Environment (**Alt+Shift+B**) inserts an environment: choose a name from the list or type one. Your own environments come first. Theorem, lemma, definition, example and remark are defined in the preamble when needed, and environments such as multicols, landscape, tabularx or lstlisting bring their package.
- **F12** goes to what is under the cursor: the file of an \input or \include (it can be created), the \label of a \ref, the entry of a \cite in the .bib file, or the picture of an \includegraphics.

## 5. Inserting LaTeX quickly

All insert commands are in the Insert menu, grouped by purpose.

### 5.1 How every insert command behaves

- With nothing selected, the code is inserted and the cursor is placed inside the braces.
- With text selected, the selection is wrapped: select Introduction and press Control+1 to make it a section heading.
- Blocks start on their own line. A package that a command needs is added to the preamble (in a part file, to the preamble of the project's main file).
- Each insertion is confirmed; Tools, Preferences, Speech and sounds makes this shorter or silent.

### 5.2 Headings, formatting, alignment, lists

- Headings: part, chapter, section to subparagraph, with or without numbers.
- Format text: bold, italic, underline, emphasis, monospace, small capitals, coloured text, strike through, superscript, subscript, sizes, quotation marks, line break.
- Alignment: left, centred, right and justified blocks (**Control+L**, **Control+E**, **Control+R**, **Control+J**), single paragraphs, indent and no indent, two columns.
- Lists and quotes: bulleted, numbered and description lists, new item (**Control+Shift+L**), quote, quotation, verbatim, program code, box with a frame, abstract.

### 5.3 Notes, poems, headers and footers

- Footnote **Control+Shift+F**, endnote **Control+Shift+E**, print the endnotes here, margin note.
- Write or Change Footnote (**Alt+Shift+F8**): when the cursor is inside a footnote or endnote, its text opens in a box of its own, so you read and change the note without moving through the paragraph; elsewhere the box writes a new footnote at the cursor. The text can run over several lines (Enter starts a new line, Tab moves to the buttons), and Insert a table in the note puts a table in it (a table inside a note cannot float and cannot run over pages). OK changes the note in one step, so Control+Z brings the old text back. Braces that do not pair up are reported before anything changes.
- Footnotes and Endnotes List (**Alt+F8**): every note of the document in one list, each with its number, its line, the last words before it and its text, and "has a table" when it holds one. The note at the cursor is selected. Enter or Change text opens the note in the box above; Go to puts the cursor in the note; New note at the cursor writes a footnote or an endnote; Delete removes a note after asking (Control+Z in the editor brings it back).
- Poem (**Control+Shift+V**): select plain lines with blank lines between stanzas; they become a verse.
- Header and footer: left, centre and right text of the header and footer, chosen from a list (page number, page x of y, chapter name, title, author, date) or typed.
- Footnote and Endnote Settings (**Control+Shift+F8**) opens Document Settings on the Footnotes tab: numbering, style, size, font, layout, and on the Endnotes tab the endnote heading.

### 5.4 Document sections, title pages

Table of contents (**Alt+Shift+T**), lists of figures and tables, new page (**Alt+Shift+N**), clear page, appendix, landscape pages, vertical space, line spacing, comment, and include a file (inserted with a path relative to the main file). Title Page (**Alt+Shift+H**): title, author and date on one tab, the design on the other (standard, centred, book cover, thesis, minimal, boxed, with subtitle, institution, department, extra lines and logo).

### 5.5 References, citations, tables, pictures, mathematics

- Label (**Control+Shift+J**), reference (**Control+Shift+R**), page reference, citation (**Control+Shift+X**), bibliography list, hyperlink (**Control+Shift+Y**), web address.
- **Reference from List** (**Alt+Shift+R**): every \label of the project with its caption or heading; \eqref is used for labels that start with eq.
- **Citation from List** (**Alt+Shift+C**): every entry of the .bib files with author, year and title; type part of any of them to filter.
- Table (**Control+Shift+T**): rows, columns, header row, lines (around every cell, book style or none), column alignment or text that wraps to the page width, a long table that continues over pages, caption and label. The packages it needs (booktabs, tabularx, longtable) are added. Figure (**Control+Shift+P**): file, width, caption, label; the path is written relative to the main file.
- Mathematics: inline (**Control+Shift+M**), display, numbered and aligned equations, matrix, cases, fraction, root, sub- and superscript, and Symbols (**Control+Shift+G**).

Boxes for lengths are lists you can open with Alt+Down or type into. Buttons that choose a file, folder or font come right after their box.

### 5.6 Environments of your own

Insert, New Environment (**Alt+Shift+V**) makes an environment for text that needs its own look, for example a note, a verse block in another font, a numbered rule or a coloured box. The tabs:

- **Environment:** the name (letters only), the kind, a title word shown at the start, whether a title is asked each time, and whether to insert it at the cursor now.
- **Format:** style, size, alignment, indent, space above and below, line spacing, colour, and a font with its script.
- **Numbered Block:** the numbering (1, 2, 3; within chapters; none) and the look.
- **Own Code:** the code at the beginning and at the end, for your own kind.
- **Packages:** more packages to load. The packages the environment needs are added by themselves.

The definition goes into the preamble of the main file, before hyperref, and stays there when Document Settings change the preamble. A name that LaTeX already uses (such as rule or quote) is refused. Choosing a name that you defined before replaces the old definition. Your environments appear first in Insert, Environment.
## 6. Reading and navigating

- **F2** (Current Position): line, column, heading path and the environments around the cursor.
- **Alt+F7** (Elements List): all headings, notes, tables, figures, verses and math of the document in line order. Type to filter (for example Table), Enter goes there.
- Navigate, Document Structure (headings only); Navigate, Labels.
- **Alt+Down** and **Alt+Up**: the next and previous one of the same kind as the last jump. Until you jump to something else they go to headings; after F8 they go to notes, after Next Table to tables, and so on. With Shift: the next heading of this level (or higher).
- **F8**, **Shift+F8**: footnotes and endnotes. **F9**, **Shift+F9**: environments. Next Heading, tables, figures, verses and quotations, math and comments are in the Navigate menu; give them keys in the Command List if you use them often.
- View, Read section (**Control+F8**, or the selection), Read paragraph (**Control+F9**), Read line (**Control+F7**): the text without LaTeX commands. Document statistics: **Control+F3**.

## 7. Projects

### 7.1 What a project is

A project is its main .tex file, the one with \documentclass and \begin{document}. Its parts are the files named in \input, \include and \subfile, and its bibliography the files named in \bibliography or \addbibresource. Nothing else is stored, so the same project opens in TeXstudio, Overleaf or any other editor, and every file stays an ordinary .tex file.

### 7.2 Opening and closing

- **Project, Open project** (**Control+Shift+O**): choose the main file. If you choose a part file, LaTeX Builder finds the main file that brings it in and offers to open that.
- **Set as Main Document** (**Alt+Shift+U**), **Open Last Project** (**Alt+Shift+L**), **Open Main Document** (**Alt+Shift+M**).
- **Project files** (**Alt+Shift+F**) shows the workspace with the files of the project.
- **Close project** (**Alt+Shift+Q**) asks whether to close the open files of the project too.
- In Tools, Preferences, General you choose whether opening a project opens its main file or shows its files.

### 7.3 New project and new parts

**Project, New Project** (**Alt+Shift+O**) first asks for a template (section 7.6), then opens one window with tabs: the project name and folder (a new folder named after the project can be made), whether to start with a separate file for the first chapter or section, and all document settings. The main file is named after the project. It stays short: the document class, \input{Macros/Macros}, the title, author and date. Everything else that Document Settings write (fonts, language, digits, page, packages, notes) is kept in **Macros/Macros.tex**, so the main file stays free for your own work. **Add New File** (**Alt+Shift+W**) creates a file such as chapters/chapter2.tex with an optional heading and adds \input{chapters/chapter2} to the main file after the last part. **Add Current Document** (**Alt+Shift+A**) and **Add Existing File** do the same for existing files.

### 7.4 Document Settings

**Project, Document Settings** (**Alt+Shift+P**, also a button in the workspace) reads the preamble of the main file (or of the current document if it has \documentclass) and shows it as settings. All settings of a document are here, and nowhere else. Control+Tab moves between the tabs, which follow the order in which a book is set up: the language and its fonts, the page, its numbers and margins, the title page, the contents and chapters, the notes, verses and quotations, and tables:

1. **Language:** the main language, the other languages of the text, hyphenation, Western or native digits and where, the language of the PDF (section 9.1). The packages a language needs are added by themselves.
2. **Fonts:** first the text size, each size with what it is used for (12 points: theses, reports and most documents; 11: books; 10: journals; 14 to 20: large print). **Font and size advice** explains the sizes, why Indian scripts look smaller at the same size, which fonts on this computer suit the main language (with a word on each: comes with Windows or free, book style or plain letters, bold and italic), and whether the chosen font is installed. Then the main font (Choose main font marks the suggested fonts and says what each is), font scale, fonts for the other scripts, sans-serif and monospace fonts; then fine tuning: fake italic and bold, letter spacing, bold and italic font files, and the standard font packages for pdfLaTeX.
3. **Page:** the kind of document, each with what it is for (Article: a paper or short report without chapters; Report: a thesis or long report with chapters, one-sided; Book: chapters starting on a right-hand page, two-sided), two-sided printing, the paper size with its size in cm and inches and what it is used for, custom width and height, orientation, one or two columns, the space and a line between the columns, the box that keeps the paper size and margins (untick it only for LaTeX's own wide margins), and **Describe this page**. Choosing Book ticks two-sided printing and choosing Article or Report unticks it; you can change it afterwards. A book that is not two-sided gets the class option oneside. Last comes **Ready-made page setup** with **Fill in this page setup**: thesis (A4, 2.5cm, 3.5cm on the left for binding), report or article (A4, 2.5cm), compact (A4, 2cm), three book sizes (demy octavo 14 by 21.6cm, royal octavo 15.6 by 23.4cm, A5), US Letter with 1 inch margins, large print (17 points, line spacing 1.25) and landscape A4. Fill in sets the paper, the margins and, where the setup says so, two-sided printing, the text size and the line spacing on their tabs; nothing is kept before OK.
4. **Page Numbers:** numbering of the front matter (for example i, ii, iii) and of the main matter (1, 2, 3), the first page number of the main matter, and Header and footer (it adds the lines to Extra preamble lines on the Packages tab).
5. **Margins:** a line on usual margins, all sides, top, bottom, left (inner when two-sided), right (outer when two-sided), extra space for the binding, the space to the header and to the footer, and Describe this page. A length is typed with its unit (2.5cm, 25mm, 1in); a number alone counts as cm. OK refuses a value that is not a length, such as 2,5cm, and margins wider than the paper.
6. **Text Layout:** line spacing (1.5 is usual for a thesis), first-line indent, space between paragraphs.
7. **Title Page:** title, subtitle, author, institution or publisher, department or series, date, whether the title is printed, extra lines, logo, and last the design of the title page.
8. **Contents** and 9. **Chapters:** the table of contents, its name, its depth, the chapter word in it, the lists of figures and tables; the chapter and section words (such as ಅಧ್ಯಾಯ or प्रकरणम्), the chapter heading style and how deep headings are numbered.
10. **Footnotes:** the keys for writing and listing notes, numbering, number style, size (each size with its points for the chosen text size: with 12-point text the usual footnote is 10 points), font, layout, space, rule, bottom of the page. 11. **Endnotes:** the same for endnotes.
12. **Verses and Quotations**, 13. **Tables**, and 14. **Packages:** mathematics, pictures, links, and last the extra preamble lines, where packages and commands written by hand are kept.

**Describe this page** (Page and Margins tabs) says in words what the settings give, before anything is built: the paper in cm and inches, one- or two-sided, the four margins (inner and outer when two-sided), the text area, about how many lines fit on a full page and how many letters on a line, and the footnote size. It warns about margins under 1cm (printers may cut the text), lines longer than about 90 letters (tiring to read) or shorter than about 35 (many broken words), and margins wider than the paper. The numbers are estimates for English text; Indian scripts fit fewer letters on a line.

Document Settings keep the settings in a file of their own, so the main file stays short: the class, \input of the settings file, title, author and date. A project made with Project, New Project starts that way. For any other saved main file, the first Apply moves the settings into Macros/Macros.tex (or Macros/Settings.tex when a Macros.tex of your own is already there; it is never overwritten, and an \input of it is kept in the settings file). After that, Document Settings read and rewrite both files, and the review shows both. An untitled document keeps its preamble until it is saved. Lines of your own in Macros/Macros.tex (packages, \newcommand, environments) are kept: they appear in the Extra preamble lines box. The Package Manager, inserting with packages, New Environment and Header and Footer also write to Macros/Macros.tex. Building while Macros/Macros.tex is open builds its main file.

Every text box says what an empty value means. After OK, the new preamble is shown for review; Apply replaces the preamble in the editor, and Control+Z undoes it. Comment lines of the old preamble are not kept, except the % !TEX program line. A new project (Project, New Project) and a new document (File, New from Template) have the same tabs.

### 7.5 Projects of LaTeX Builder 1

A .texproj file is converted into a main .tex file the first time you open it (or with Project, Import Old Project). Parts that are complete documents are brought in with the docmute package.

### 7.6 Templates

**File, New from Template** and **Project, New Project** start from a template. Type a few letters to filter the list, then press Enter. The Document Settings of the template open next, so everything can still be changed.

- **Indian-language books (XeLaTeX):** Kannada, Sanskrit, Hindi, Marathi, Tamil, Telugu, Malayalam, Bengali, Gujarati, Punjabi, Odia, Nepali, Konkani and Assamese. Each is a two-sided book with a table of contents, the language's hyphenation and headings, Nirmala UI, the PDF language for screen readers, and inner and outer margins for binding. Kannada, Sanskrit and Marathi books use native digits.
- **Kannada book with Sanskrit verses** and **Sanskrit text with Kannada commentary:** both scripts with automatic font switching, and a centred verse environment, shloka (\begin{shloka} ... \end{shloka}).
- **Articles:** Kannada, Sanskrit, Hindi.
- **English:** book, report or thesis, article.
- **Blank:** the standard settings, to choose everything yourself.

The first chapter or section starts with a heading in the language, ready to be overwritten.
## 8. Building

### 8.1 Build commands

- **F5** opens the build window: format, what to build (the project or this document), engine, and whether to open the result.
- **Shift+F5** builds again, **Control+F5** builds the PDF now, **Alt+F5** builds the Word document now, **Control+Shift+F5** stops a build.
- **F7** opens the result; Build also opens the folder of the result and cleans the auxiliary files.
- **Shift+F7** opens the Page Preview (section 8.5).

### 8.2 What happens

Modified documents are saved. The main file is compiled in its own folder, so your files are never copied or changed; auxiliary files go to the folder named in Tools, Preferences, Build (normally build), and the PDF is put next to the main file. LaTeX runs at least the number of passes you choose, BibTeX or Biber and MakeIndex run when the document needs them, and LaTeX runs again while it asks for it. A part file without \documentclass is built as part of its project, or with a default preamble when it has none.

The engine is chosen automatically unless you choose one: a % !TEX program line, Lua code, fontspec or polyglossia, and Indian text all lead to the right engine.

Tones: a short one at the start, a high one for success, a middle one when the PDF was made but with errors, a low one for failure. Still building is announced every 15 seconds while LaTeX Builder is the active window, so that it does not interrupt your screen reader in other programs. When a build fails while you are in another program, the list of errors does not open by itself; press F6 when you come back.

### 8.3 When there are errors

LaTeX often makes a PDF even when there are errors. LaTeX Builder then says that the PDF was made with errors and that parts of it may be wrong, and reads the first error.

**F6** opens Errors and Warnings. Each item says the file, the line and the message. Below the list, the explanation shows the line of your file, where LaTeX stopped, what the message means and how to fix it. **Go to** opens the right file at the right line, even inside a project. **Alt+F6** and **Alt+Shift+F6** go to the next and previous error straight from the editor, and announce them. **Shift+F6** shows the full log.

Messages that LaTeX gives without a line, such as File ended while scanning use of \textbf, are located by finding the brace that is not closed.

### 8.4 Checking without building

**F4** checks the document and all its files without running LaTeX and fills the same list of errors and warnings: braces that are not closed or not opened, environments that are not closed or closed with the wrong name, $ and \[ that are not closed, _ ^ & # outside math or tables, \item outside a list, \usepackage after \begin{document}, missing \begin or \end{document}, missing files and pictures, missing labels and citation keys, labels used twice, missing .bib files, font problems with Indian scripts, and digit commands that would print 0@ instead of numbers. Tools, Preferences, Build can run the check before every build.

### 8.5 Page Preview

Build, Page Preview (**Shift+F7**) shows every page of the PDF at once, with the page setup beside it, so the pages can be seen and changed in one window. When there is no PDF yet it is built first; when the document was changed after the PDF was made, the preview says so.

- **Pages**: the list of pages, each with its first words. Below it, **Text of this page** gives the text of the chosen page as the PDF has it, so the pages can be checked without seeing them. Text in Indian scripts may come out incomplete there; the PDF itself is not affected.
- **Pages side by side**: 1, 2, 3, 4, 6 or 8 pictures in a row. A click on a picture chooses the page; a double click, or Enter in the list, shows that page large, and again the pages side by side.
- **Page setup**: paper size (and a custom width and height), orientation, text size, one or two columns, the margins (all sides, or top, bottom, left or inner, right or outer), line spacing and two-sided printing. Describe this page says in words what the values give. A ready-made page setup, last as on every settings page, fills in the boxes.
- **Update the pages** writes the page setup into the document (as Document Settings does), saves, builds the PDF again and shows the new pages; it says how many pages there are now. Ctrl+Z in the editor undoes the change of the preamble. Values that cannot work, such as margins larger than the paper, are refused first.
- **All Document Settings** closes the preview and opens Document Settings on the Page tab; after Apply the PDF is built again and the preview opens with the new pages. **Open in PDF viewer** opens the PDF in your usual PDF program.

The pictures are made with pdftoppm and the text with pdftotext, which come with MiKTeX; nothing else needs to be installed. They are kept in a temporary folder and deleted when the preview closes.

## 9. Indian languages

Type Kannada, Sanskrit, Hindi and other text directly. When Indian text is found, XeLaTeX is used.

XeLaTeX joins the letters of Indian scripts correctly only when the font is loaded with the right script. When a document has no font for its script (or sets a font without a script), LaTeX Builder sets the fonts for the build automatically, without changing your file: the main font with the main script, and for other scripts in the same document (for example Sanskrit verses in a Kannada book) a separate font that is switched automatically. The build log shows the setup that was used. This can be turned off in Tools, Preferences, Build. To choose the fonts yourself, use the Language and Fonts tabs of Document Settings.

### 9.1 Setting up a book in an Indian language

Everything for Indian languages is in **Project, Document Settings** (**Alt+Shift+P**), on the Language and Fonts tabs. A new project and a new document from a template have the same tabs.

**Language tab:**

- **Main language:** Kannada, Sanskrit, Hindi, Marathi, Tamil, Telugu, Malayalam, Bengali, Punjabi, Odia, Gujarati, Nepali, Konkani, Assamese or English.
- **Other languages in the text:** one list. Arrow keys move through it and Space ticks a language, for example Sanskrit for verses in a Kannada book, or English. Each item says whether it is ticked.
- **Hyphenation and words such as Chapter and Contents in the main language** (polyglossia, when it has the language).
- **Numbers:** Western digits everywhere (1 2 3), native digits of the main language everywhere (೧ ೨ ೩, १ २ ३), or native digits only in the places you tick in the list below it: page numbers (also in the contents and headers), chapter and section numbers, footnote and endnote numbers, table and figure numbers, equation numbers, numbered lists, other numbers (theorems, numbered blocks of your own) and dates. A table number such as 2.3 follows the place of tables, also for its chapter part. Native digits work everywhere: in the contents, references, headers and PDF bookmarks.
- **Digit commands:** the digit packages of polyglossia are loaded by themselves (devanagaridigits for Sanskrit, Hindi, Marathi and the other Devanagari languages; bengalidigits, gurmukhidigits, odiadigits), and \devanagaridigits{2025}, \kannadadigits{...} and the commands of the other scripts work in the text, also with \thepage or \arabic{...}.
- **Mark the language of the PDF**, so screen readers read it with the right voice.

**Fonts tab:**

- **Main font**, with Choose main font: every installed font, suggestions for the script first. Empty means Nirmala UI, or the first suggested font that is installed.
- **Fonts for the other scripts:** asks only for the scripts of the languages you ticked, for example Devanagari when Sanskrit is ticked in a Kannada book. Text in these scripts switches to its font by itself; no command is needed around it.
- **Fake italic:** auto (the default) slants the letters only for fonts that have no italic, such as Nirmala UI; empty never slants; a number always slants.
- Text size, sans-serif and monospace fonts, scale (when the sans-serif font is empty, Indian text in sans-serif uses the main font, so \textsf, sans headings and boxes show the letters); fake bold, letter spacing, and real bold and italic fonts.

Line spacing is on the Text layout tab.

After OK, the new preamble is shown before it is applied; Control+Z undoes it. The language setup is one marked block in the preamble, and % !TEX program = xelatex is added at the top. Lines that would fight with it are taken out and shown in the review: \usepackage[T1]{fontenc}, inputenc, lmodern, an older language or font setup, and digit commands that print 0@. A setup written by hand, or by another editor, is read into the tabs, so you can open Document Settings at any time to change it; nothing is ever doubled.

### 9.2 Numbers that come out as 0@

A common way of writing Kannada digits, \renewcommand{\thepage}{\kannadadigits{\arabic{page}}}, prints **0@** instead of every page, chapter, section and footnote number, and breaks the table of contents. The same happens with \devanagaridigits (Hindi, Sanskrit, Marathi), \bengalidigits, \odiadigits and \digits (Gurmukhi): these commands of polyglossia understand plain digits only.

LaTeX Builder repairs this by itself when it builds the PDF, without changing your file, and the build message says so. The check (F4) points to every such line. To repair the file for good, open Project, Document Settings and press OK (native digits are chosen for you under Numbers): it removes these lines and writes digits that work everywhere, also in the table of contents, references, headers and PDF bookmarks. By hand, \kannadanumber{\value{page}} (or \hindinumber, \sanskritnumber, \marathinumber) works too.

## 10. Word and other formats through Pandoc

LaTeX Builder reads the document before Pandoc does and chooses the options for it. The build log lists what was found and what was used.

- All parts brought in with \input, \include and \subfile are joined, and problems are reported in the original file and line.
- Citations: the .bib files are found and formatted with citeproc. Numeric styles (plain, unsrt, IEEE, biblatex numeric and others) use a numeric style; others use Pandoc's default; a .csl file chosen in Preferences overrides both. The references appear where \printbibliography or \bibliography is. A thebibliography list is numbered and its citations replaced by the numbers. Without any bibliography, citations show their keys.
- Equations are numbered like in the PDF, and \ref, \eqref, \autoref and \cref show the numbers. Figure and table captions are numbered and references to them are filled in.
- Table of contents (with its depth), numbered headings, page breaks from \newpage and \clearpage, alignment, endnotes as footnotes (also when Document Settings turn all footnotes into endnotes).
- Tables inside footnotes are kept in the Word file, also when a table is the last thing in the note (Word and LibreOffice need a paragraph after a table, so an empty one is added).
- Pictures named without an extension or in a \graphicspath folder are found; PDF pictures are replaced by a PNG or JPG of the same name when there is one.
- Language and fonts: Indian text gets the right font in Word; HTML and EPUB get the language.
- Commands that Pandoc cannot convert are listed as warnings with their line, so you know what is missing from the Word file.

Word output cannot copy the exact PDF layout. A Word template (.docx) and extra Pandoc options can be set in Tools, Preferences, Word and Pandoc.

## 11. Package Manager

**Control+Shift+U** opens the package list: 130 common packages with what they do, whether they are installed and whether the document uses them; views for used, installed and missing packages, and all MiKTeX packages. A package added from a part file goes into the preamble of the project's main file.

Packages you typed yourself are recognised too: with spaces, with options spread over several lines, several packages in one \usepackage, \RequirePackage, and a date after the name. The list says for each package in use its options and its line, for example "in use with a4paper,margin=2cm (line 3)".

The buttons:

- **Add to document:** adds \usepackage{name} where it belongs: after the other packages, but before hyperref; cleveref and the others that must follow hyperref go after it. If the package is loaded already, it says so with its options.
- **Add or change options:** opens the options of the package as check boxes and lists, already set to what the document uses now; for example paper size and margins for geometry, link colours and the PDF language for hyperref, the citation style for natbib and biblatex. Options that are not in the lists are kept in Other options. OK changes the line that loads the package instead of adding a second one; when several packages share one \usepackage line, this one gets its own line. Control+Z in the editor undoes the change.
- **Remove from document:** removes the loading of the package (the other packages of the same line stay).
- **Add a package by name:** for a package that is not in the list.
- **Install, Details, Update Packages, Refresh status.**

## 12. Preferences

**Tools, Preferences** (**Alt+Shift+G**) holds the settings of the program itself, the same for every document. The settings of a document (language, fonts, page and so on) are in Project, Document Settings. The tabs:

- **General:** what opening a project does, remembering the cursor, reopening the last session, the safety copy interval.
- **Editor:** word wrap, font, size, colours.
- **Speech and Sounds:** what is said after inserting, tones, the Still building reminder, and moving by whole letters in Indian scripts (section 4.4).
- **Keyboard:** the window for changing shortcuts.
- **Build:** the LaTeX program folder, the folder for auxiliary files, the number of passes, the time limit; then automatic package installation, BibTeX or Biber, MakeIndex, automatic fonts for Indian text that has none, checking before each build, and line width warnings, and whether to offer to install MiKTeX or Pandoc when they are missing.
- **Word and Pandoc:** the Pandoc program, a citation style, the references heading, a Word template, numbered headings, extra Pandoc options.

## 13. Commands and keyboard shortcuts

**Control+Shift+C** or **Control+F1** shows every command with its shortcut. Type to filter, press Down arrow, and Enter runs the command. Change shortcut asks for a new one such as Ctrl+Shift+X, Alt+Down or F7 and offers to move it when another command uses it. Remove, reset and reset all are there too. A shortcut needs Ctrl or Alt, or must be a function key; Ctrl+C, Ctrl+X, Ctrl+V and Ctrl+A are reserved. The full list is in section 17.

## 14. Crash recovery

Unsaved text is copied to a recovery folder every 15 seconds (Tools, Preferences, Files). After a crash, LaTeX Builder offers to recover the documents the next time it starts.

## 15. Logs and getting help

Help, View Log (**Shift+F1**) shows system information and the latest events; Copy Log copies them for a message; Open Log Folder and Clear Log are also there. Tools, Check Installation lists LaTeX, Pandoc and the fonts for every Indian script.

## 16. Troubleshooting

**LaTeX or Pandoc cannot be found.** Use Tools, Get MiKTeX or Pandoc to install it or to choose where it is (section 2.3), or set its folder in Tools, Preferences. If it was installed while LaTeX Builder was running and is still not found, restart LaTeX Builder.

**The build waits a long time.** MiKTeX may be downloading a package or making its font list the first time XeLaTeX runs. Ctrl+Shift+F5 stops the build.

**Indian letters are broken or missing.** Keep automatic fonts on, or set the languages and fonts in Project, Document Settings, Language and Fonts. Remove \usepackage[T1]{fontenc}. Press F6: Errors and Warnings names the font that lacks the letters.

**Numbers come out as 0@.** See section 9.2: Project, Document Settings repairs the file.

**The PDF cannot be replaced.** Close it in the PDF viewer; the new PDF is also in the build folder.

**The Word file cannot be written.** Close it in Word and build again.

**Citations show keys in Word.** The .bib file was not found; it must be named in \bibliography or \addbibresource and be in the folder of the main file.

**A table inside a new environment stops the build (File ended while scanning use of \TX@get@body).** tabularx reads its body up to a literal \end{tabularx}, which inside \newenvironment is in the definition. Use \tabularx and \endtabularx in the definition, or longtable, which also breaks across pages. F4 points to the definition.

**A table is too wide or its text runs out of the cells.** Use tabularx with X columns at \linewidth instead of fixed p{...} widths or \resizebox. When hyphenation is switched off for the book, allow it inside the table ({\hyphenpenalty=50 \exhyphenpenalty=50 ...}) or mark break points in long compounds with \-.

**Something freezes.** Restart, then open Help, View Log and read the last lines.

## 17. Keyboard shortcut reference

Commands without a shortcut are in the menus and in the command list (Control+Shift+C), where you can give them one.

### File

- New: **Ctrl+N**
- Open...: **Ctrl+O**
- Open Recent...: **Ctrl+Shift+F12**
- Save: **Ctrl+S**
- Save As...: **Ctrl+Shift+S**
- Save All: **Alt+Shift+S**
- Close: **Ctrl+F4**
- Next Document: **Ctrl+Tab**
- Previous Document: **Ctrl+Shift+Tab**
- Document List...: **Ctrl+Shift+D**
- Workspace: **Ctrl+F12**
- Exit: **Ctrl+Q**

### Edit

- Undo: **Ctrl+Z**
- Redo: **Ctrl+Shift+Z**
- Find...: **Ctrl+F**
- Find Next: **F3**
- Find Previous: **Shift+F3**
- Replace...: **Ctrl+H**
- Find in Project...: **Ctrl+Shift+F3**
- Go to Line...: **Ctrl+G**
- Toggle Comment: **Ctrl+5**
- Indent: **Alt+Shift+Right**
- Unindent: **Alt+Shift+Left**
- Go to Matching Begin/End: **Ctrl+]**
- Select Environment: **Ctrl+Shift+]**
- Close Environment: **Alt+Shift+E**
- Go to Definition: **F12**
- Command List...: **Ctrl+Shift+C**

### Insert Sectioning

- Part: **Ctrl+Shift+1**
- Chapter: **Ctrl+Shift+2**
- Section: **Ctrl+1**
- Subsection: **Ctrl+2**
- Subsubsection: **Ctrl+3**
- Paragraph: **Ctrl+4**

### Insert Text Formatting

- Bold: **Ctrl+B**
- Italic: **Ctrl+I**
- Underline: **Ctrl+U**
- Emphasis: **Ctrl+Shift+I**
- Monospace: **Ctrl+Shift+W**
- Small Caps: **Ctrl+Shift+A**
- Small Text: **Ctrl+Shift+,**
- Large Text: **Ctrl+Shift+.**
- Larger Text: **Ctrl+Shift+/**
- Huge Text: **Ctrl+Shift+H**
- Quotation Marks: **Ctrl+Shift+Q**
- Line Break: **Ctrl+\**

### Insert Alignment

- Left Aligned: **Ctrl+L**
- Centred: **Ctrl+E**
- Right Aligned: **Ctrl+R**
- Justified: **Ctrl+J**
- No Indent: **Alt+Shift+J**

### Insert Lists and Quotations

- Bulleted List: **Ctrl+Shift+B**
- Numbered List: **Ctrl+Shift+N**
- Description List: **Ctrl+Shift+K**
- List Item: **Ctrl+Shift+L**
- Quote: **Ctrl+Shift+`**

### Insert Notes

- Footnote: **Ctrl+Shift+F**
- Endnote: **Ctrl+Shift+E**
- Write or Change Footnote: **Alt+Shift+F8**
- Footnotes and Endnotes List: **Alt+F8**
- Verse (Poem): **Ctrl+Shift+V**

### Insert Page and Document

- Table of Contents: **Alt+Shift+T**
- New Page: **Alt+Shift+N**
- Include File...: **Alt+Shift+I**

### Insert References and Links

- Label: **Ctrl+Shift+J**
- Reference: **Ctrl+Shift+R**
- Citation: **Ctrl+Shift+X**
- Hyperlink...: **Ctrl+Shift+Y**
- Reference from List...: **Alt+Shift+R**
- Citation from List...: **Alt+Shift+C**

### Insert Tables and Figures

- Figure...: **Ctrl+Shift+P**
- Table...: **Ctrl+Shift+T**

### Insert Mathematics

- Inline Math: **Ctrl+Shift+M**
- Symbols...: **Ctrl+Shift+G**

### Insert

- Environment...: **Alt+Shift+B**
- New Environment...: **Alt+Shift+V**
- Title Page...: **Alt+Shift+H**
- Footnote and Endnote Settings...: **Ctrl+Shift+F8**

### Navigate

- Current Position: **F2**
- Elements List...: **Alt+F7**
- Next of the Same Kind: **Alt+Down**
- Previous of the Same Kind: **Alt+Up**
- Next Heading at Same Level: **Alt+Shift+Down**
- Previous Heading at Same Level: **Alt+Shift+Up**
- Next Note: **F8**
- Previous Note: **Shift+F8**
- Next Environment: **F9**
- Previous Environment: **Shift+F9**
- Next and Previous Heading, Table, Figure, Verse or Quotation, Math, Comment: no shortcut

### View

- Zoom In: **Alt+PgUp**
- Zoom Out: **Alt+PgDn**
- Reset Zoom: **Ctrl+0**
- Document Statistics: **Ctrl+F3**
- Read Section: **Ctrl+F8**
- Read Paragraph: **Ctrl+F9**
- Read Line: **Ctrl+F7**

### Project

- New Project...: **Alt+Shift+O**
- Open Project...: **Ctrl+Shift+O**
- Open Last Project: **Alt+Shift+L**
- Close Project: **Alt+Shift+Q**
- Set as Main Document: **Alt+Shift+U**
- Open Main Document: **Alt+Shift+M**
- Project Files: **Alt+Shift+F**
- Add Current Document: **Alt+Shift+A**
- Add New File...: **Alt+Shift+W**
- Document Settings...: **Alt+Shift+P**

### Build

- Build...: **F5**
- Repeat Last Build: **Shift+F5**
- Build PDF: **Ctrl+F5**
- Build Word Document: **Alt+F5**
- Stop Build: **Ctrl+Shift+F5**
- Check Document: **F4**
- Errors and Warnings: **F6**
- Next Error: **Alt+F6**
- Previous Error: **Alt+Shift+F6**
- View Log: **Shift+F6**
- Open Output: **F7**
- Page Preview...: **Shift+F7**

### Tools

- Package Manager...: **Ctrl+Shift+U**
- Get MiKTeX or Pandoc...: no shortcut
- Preferences...: **Alt+Shift+G**

### Help

- User Manual: **F1**
- Keyboard Shortcuts...: **Ctrl+F1**
- View Log...: **Shift+F1**
