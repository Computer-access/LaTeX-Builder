; NSIS 3 script for LaTeX Builder (stand-alone).
; 1. Build the program first: build_exe.bat  (makes dist\LaTeXBuilder)
; 2. Then from cmd:           build_nsis.bat  (or: makensis installer.nsi)
; The installer is written to installer_output\LaTeXBuilder-Setup-<version>.exe
;
; Command line of the finished installer:
;   /S              silent install
;   /CurrentUser    install for the current user only (default, no administrator rights needed)
;   /AllUsers       install for all users (needs administrator rights)
;   /D=C:\path      install folder (must be the last option)

Unicode true
ManifestDPIAware true

; the version number is in latexBuilder\version.txt (build_nsis.bat /DVERSION=... can override it)
!ifndef VERSION
  !define /file VERSION "latexBuilder\version.txt"
!endif
!define APPNAME "LaTeX Builder"
!define EXENAME "LaTeXBuilder.exe"
!define PUBLISHER "Narayan Raikar"
!define UNINSTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\LaTeXBuilder"
!define SRCDIR "dist\LaTeXBuilder"

!if ! /FileExists "${SRCDIR}\${EXENAME}"
  !error "${SRCDIR}\${EXENAME} was not found. Run build_exe.bat first."
!endif
!system 'if not exist installer_output mkdir installer_output'

Name "${APPNAME} ${VERSION}"
OutFile "installer_output\LaTeXBuilder-Setup-${VERSION}.exe"
SetCompressor /SOLID lzma
BrandingText "${APPNAME} ${VERSION}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "FileDescription" "${APPNAME} installer"
VIAddVersionKey "LegalCopyright" "${PUBLISHER}"

; ---------------------------------------------------------------- current user or all users
!define MULTIUSER_EXECUTIONLEVEL Highest
!define MULTIUSER_MUI
!define MULTIUSER_INSTALLMODE_COMMANDLINE
!define MULTIUSER_USE_PROGRAMFILES64
!define MULTIUSER_INSTALLMODE_INSTDIR "${APPNAME}"
!define MULTIUSER_INSTALLMODE_DEFAULT_REGISTRY_KEY "${UNINSTKEY}"
!define MULTIUSER_INSTALLMODE_DEFAULT_REGISTRY_VALUENAME "InstallMode"
!define MULTIUSER_INSTALLMODE_INSTDIR_REGISTRY_KEY "${UNINSTKEY}"
!define MULTIUSER_INSTALLMODE_INSTDIR_REGISTRY_VALUENAME "InstallLocation"
!include MultiUser.nsh
!include MUI2.nsh
!include FileFunc.nsh
!include LogicLib.nsh
!include x64.nsh

Var ToolNote

; ---------------------------------------------------------------- pages
!define MUI_ABORTWARNING
!define MUI_COMPONENTSPAGE_SMALLDESC

!insertmacro MUI_PAGE_WELCOME
!insertmacro MULTIUSER_PAGE_INSTALLMODE
!insertmacro MUI_PAGE_COMPONENTS
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE DirLeave
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_PRE FinishPre
!define MUI_FINISHPAGE_TEXT "${APPNAME} ${VERSION} is installed.$\r$\n$\r$\nPress F1 in the program for the user manual.$ToolNote"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${EXENAME}"
!define MUI_FINISHPAGE_RUN_TEXT "Start ${APPNAME}"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

; ---------------------------------------------------------------- what is installed
Section "${APPNAME} (required)" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "${SRCDIR}\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  CreateShortCut "$SMPROGRAMS\${APPNAME}.lnk" "$INSTDIR\${EXENAME}" "" "$INSTDIR\${EXENAME}" 0
  CreateShortCut "$SMPROGRAMS\Uninstall ${APPNAME}.lnk" "$INSTDIR\Uninstall.exe"

  WriteRegStr SHCTX "${UNINSTKEY}" "DisplayName" "${APPNAME}"
  WriteRegStr SHCTX "${UNINSTKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr SHCTX "${UNINSTKEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr SHCTX "${UNINSTKEY}" "DisplayIcon" "$INSTDIR\${EXENAME}"
  WriteRegStr SHCTX "${UNINSTKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr SHCTX "${UNINSTKEY}" "InstallMode" "$MultiUser.InstallMode"
  WriteRegStr SHCTX "${UNINSTKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe" /$MultiUser.InstallMode'
  WriteRegStr SHCTX "${UNINSTKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /$MultiUser.InstallMode /S'
  WriteRegDWORD SHCTX "${UNINSTKEY}" "NoModify" 1
  WriteRegDWORD SHCTX "${UNINSTKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD SHCTX "${UNINSTKEY}" "EstimatedSize" "$0"
SectionEnd

Section /o "Desktop shortcut" SecDesktop
  CreateShortCut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${EXENAME}" "" "$INSTDIR\${EXENAME}" 0
SectionEnd

Section "Open with list for .tex files" SecTex
  WriteRegStr SHCTX "Software\Classes\.tex\OpenWithProgids" "LaTeXBuilder.Tex" ""
  WriteRegStr SHCTX "Software\Classes\LaTeXBuilder.Tex" "" "LaTeX document"
  WriteRegStr SHCTX "Software\Classes\LaTeXBuilder.Tex\DefaultIcon" "" "$INSTDIR\${EXENAME},0"
  WriteRegStr SHCTX "Software\Classes\LaTeXBuilder.Tex\shell\open\command" "" '"$INSTDIR\${EXENAME}" "%1"'
  WriteRegStr SHCTX "Software\Classes\Applications\${EXENAME}\shell\open\command" "" '"$INSTDIR\${EXENAME}" "%1"'
  WriteRegStr SHCTX "Software\Classes\Applications\${EXENAME}\SupportedTypes" ".tex" ""
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

Section /o "Open old LaTeX Builder 1 projects (.texproj)" SecProj
  WriteRegStr SHCTX "Software\Classes\.texproj" "" "LaTeXBuilder.Project"
  WriteRegStr SHCTX "Software\Classes\LaTeXBuilder.Project" "" "LaTeX Builder 1 project"
  WriteRegStr SHCTX "Software\Classes\LaTeXBuilder.Project\shell\open\command" "" '"$INSTDIR\${EXENAME}" "%1"'
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} "The program, its user manual and Start menu shortcuts."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop} "A shortcut on the desktop."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecTex} "Adds LaTeX Builder to the Open with list of .tex files. Your default program for .tex is not changed."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecProj} "Opens .texproj files of LaTeX Builder 1, which are converted into a main .tex file."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---------------------------------------------------------------- functions
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "${APPNAME} needs 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  SetRegView 64
  ; MULTIUSER_INIT replaces $INSTDIR with the earlier or default folder: keep a folder given with /D=
  StrCpy $1 $INSTDIR
  !insertmacro MULTIUSER_INIT
  ${If} $1 != ""
    StrCpy $INSTDIR $1
    Call DirLeave
  ${EndIf}
FunctionEnd

; Always install into a folder of its own ("\LaTeX Builder" is 14 characters), so that uninstalling never removes other files.
Function DirLeave
  StrCpy $0 $INSTDIR 1 -1
  ${If} $0 == "\"
    StrCpy $INSTDIR $INSTDIR -1
  ${EndIf}
  StrCpy $0 $INSTDIR "" -14
  ${If} $0 != "\${APPNAME}"
    StrCpy $INSTDIR "$INSTDIR\${APPNAME}"
  ${EndIf}
FunctionEnd

Function FinishPre
  StrCpy $ToolNote ""
  SearchPath $0 "pdflatex.exe"
  ${If} $0 == ""
  ${AndIfNot} ${FileExists} "$LOCALAPPDATA\Programs\MiKTeX\miktex\bin\x64\pdflatex.exe"
  ${AndIfNot} ${FileExists} "$PROGRAMFILES64\MiKTeX\miktex\bin\x64\pdflatex.exe"
  ${AndIfNot} ${FileExists} "$PROGRAMFILES32\MiKTeX\miktex\bin\pdflatex.exe"
    StrCpy $ToolNote "$ToolNote$\r$\n$\r$\nMiKTeX was not found. Install it from https://miktex.org to build PDF files."
  ${EndIf}
  SearchPath $0 "pandoc.exe"
  ${If} $0 == ""
  ${AndIfNot} ${FileExists} "$LOCALAPPDATA\Pandoc\pandoc.exe"
  ${AndIfNot} ${FileExists} "$PROGRAMFILES64\Pandoc\pandoc.exe"
    StrCpy $ToolNote "$ToolNote$\r$\n$\r$\nPandoc was not found. Install it from https://pandoc.org to make Word, HTML and other formats."
  ${EndIf}
FunctionEnd

Function un.onInit
  SetRegView 64
  !insertmacro MULTIUSER_UNINIT
FunctionEnd

; ---------------------------------------------------------------- uninstall
Section "Uninstall"
  Delete "$SMPROGRAMS\${APPNAME}.lnk"
  Delete "$SMPROGRAMS\Uninstall ${APPNAME}.lnk"
  Delete "$DESKTOP\${APPNAME}.lnk"

  DeleteRegValue SHCTX "Software\Classes\.tex\OpenWithProgids" "LaTeXBuilder.Tex"
  DeleteRegKey SHCTX "Software\Classes\LaTeXBuilder.Tex"
  DeleteRegKey SHCTX "Software\Classes\Applications\${EXENAME}"
  ReadRegStr $0 SHCTX "Software\Classes\.texproj" ""
  ${If} $0 == "LaTeXBuilder.Project"
    DeleteRegKey SHCTX "Software\Classes\.texproj"
  ${EndIf}
  DeleteRegKey SHCTX "Software\Classes\LaTeXBuilder.Project"
  DeleteRegKey SHCTX "${UNINSTKEY}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'

  ; the folder is always named after the program (see DirLeave), so removing it is safe
  StrCpy $0 $INSTDIR "" -14
  ${If} $0 == "\${APPNAME}"
  ${AndIf} ${FileExists} "$INSTDIR\${EXENAME}"
    RMDir /r "$INSTDIR"
  ${Else}
    Delete "$INSTDIR\${EXENAME}"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir /r "$INSTDIR\_internal"
    RMDir "$INSTDIR"
  ${EndIf}
  ; settings, shortcuts and logs in %APPDATA%\LaTeXBuilder are kept
SectionEnd
