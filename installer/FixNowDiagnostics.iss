; Skrip Inno Setup 6.x untuk FixNow (edisi publik dan Teknisi).
; Dipanggil oleh tools\make_release.py, yang memberi versi dan folder sumber:
;   ISCC.exe /DAppVersion=6.0.0 /DSourceDir=dist\FixNowDiagnostics-6.0.0 /DOutputDir=dist installer\FixNowDiagnostics.iss
#ifndef AppVersion
  #error AppVersion wajib diberikan lewat /DAppVersion=... (versi tunggal ada di fixnow\__version__.py)
#endif
#ifndef SourceDir
  #error SourceDir wajib diberikan lewat /DSourceDir=... (folder hasil PyInstaller --onedir)
#endif
; Edisi publik (bawaan) atau teknisi; make_release.py memberi /DEdition=teknisi untuk edisi Teknisi.
#ifndef Edition
  #define Edition "publik"
#endif
#if Edition == "teknisi"
  #define AppTitle "FixNow Teknisi"
  #define ExeName "FixNowTeknisi"
  #define AppGuid "{{2F7B1C84-5D3E-4A96-B0C1-8E4A7D2F6C13}"
#else
  #define AppTitle "FixNow Diagnostics"
  #define ExeName "FixNowDiagnostics"
  #define AppGuid "{{6A9DC336-838E-484F-8FB7-C9EFA0C3D499}"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif

[Setup]
AppId={#AppGuid}
AppName={#AppTitle}
AppVersion={#AppVersion}
AppVerName={#AppTitle} {#AppVersion}
AppPublisher=FixNow.id
AppPublisherURL=https://fixnow.id
DefaultDirName={autopf}\{#AppTitle}
DefaultGroupName={#AppTitle}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#ExeName}.exe
OutputDir={#OutputDir}
OutputBaseFilename={#ExeName}-{#AppVersion}-setup
SetupIconFile=..\app_icon.ico
; Windows 10 versi 1809 (build 17763) atau lebih baru, 64-bit saja.
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Aplikasi berjalan tanpa hak Administrator (manifest asInvoker), jadi pemasangan per pengguna tanpa UAC menjadi bawaan.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Messages]
WindowsVersionNotSupported={#AppTitle} membutuhkan Windows 10 versi 1809 (64-bit) atau lebih baru. Windows 7, Windows 8, dan Windows 32-bit tidak didukung.

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#AppTitle}"; Filename: "{app}\{#ExeName}.exe"
Name: "{autodesktop}\{#AppTitle}"; Filename: "{app}\{#ExeName}.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Buat pintasan di Desktop"; Flags: unchecked

[Run]
Filename: "{app}\{#ExeName}.exe"; Description: "Jalankan {#AppTitle}"; Flags: nowait postinstall skipifsilent
