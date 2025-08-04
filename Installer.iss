[Setup]
AppName=DatabaseApp
AppVersion=1.2.0
DefaultDirName={pf}\DatabaseApp
DefaultGroupName=DatabaseApp
OutputBaseFilename=DatabaseApp
Compression=lzma
SolidCompression=yes
DisableProgramGroupPage=yes  

[Files]
; Main EXE and dependencies (include whole dist folder)
Source: "dist\main\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

; version.txt file
Source: "version.txt"; DestDir: "{app}"; Flags: ignoreversion

; JSON config file
Source: "credentials.json"; DestDir: "{app}"; Flags: ignoreversion

; GIF file
Source: "spinner.gif"; DestDir: "{app}"; Flags: ignoreversion

; PNG file
Source: "CeeCare.png"; DestDir: "{app}"; Flags: ignoreversion

; Export folder
Source: "exports\*"; DestDir: "{app}\exports"; Flags: recursesubdirs createallsubdirs ignoreversion

; Photos folder
Source: "photos\*"; DestDir: "{app}\photos"; Flags: recursesubdirs createallsubdirs ignoreversion


[Icons]
; Desktop shortcut
Name: "{commondesktop}\Database"; Filename: "{app}\main.exe"; IconFilename: "{app}\CeeCares.ico"

; Start Menu shortcut
Name: "{group}\Database"; Filename: "{app}\main.exe"; IconFilename: "{app}\CeeCares.ico"

; Uninstall shortcut
Name: "{group}\Uninstall Database"; Filename: "{uninstallexe}"


[Run]
Filename: "{app}\main.exe"; Description: "Launch DatabaseApp"; Flags: nowait postinstall