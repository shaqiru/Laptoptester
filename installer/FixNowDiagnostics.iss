; Skrip Inno Setup 6.x untuk FixNow Diagnostics.
; Dipanggil oleh tools\make_release.py, yang memberi versi dan folder sumber:
;   ISCC.exe /DAppVersion=6.0.0 /DSourceDir=dist\FixNowDiagnostics-6.0.0 /DOutputDir=dist installer\FixNowDiagnostics.iss
#ifndef AppVersion
  #error AppVersion wajib diberikan lewat /DAppVersion=... (versi tunggal ada di fixnow\__version__.py)
#endif
#ifndef SourceDir
  #error SourceDir wajib diberikan lewat /DSourceDir=... (folder hasil PyInstaller --onedir)
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif

[Setup]
AppId={{6A9DC336-838E-484F-8FB7-C9EFA0C3D499}
AppName=FixNow Diagnostics
AppVersion={#AppVersion}
AppVerName=FixNow Diagnostics {#AppVersion}
AppPublisher=FixNow.id
AppPublisherURL=https://fixnow.id
DefaultDirName={autopf}\FixNow Diagnostics
DefaultGroupName=FixNow Diagnostics
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\FixNowDiagnostics.exe
OutputDir={#OutputDir}
OutputBaseFilename=FixNowDiagnostics-{#AppVersion}-setup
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
WindowsVersionNotSupported=FixNow Diagnostics membutuhkan Windows 10 versi 1809 (64-bit) atau lebih baru. Windows 7, Windows 8, dan Windows 32-bit tidak didukung.

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\FixNow Diagnostics"; Filename: "{app}\FixNowDiagnostics.exe"
Name: "{autodesktop}\FixNow Diagnostics"; Filename: "{app}\FixNowDiagnostics.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Buat pintasan di Desktop"; Flags: unchecked

[Run]
Filename: "{app}\FixNowDiagnostics.exe"; Description: "Jalankan FixNow Diagnostics"; Flags: nowait postinstall skipifsilent
