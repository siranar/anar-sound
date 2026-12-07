; ANAR Sound setup. Build: makensis installer/ANARSound.nsi
; Registry keys keep the old internal name (StemStudio) so an update finds the existing install.
Unicode true
!define APP "ANAR Sound"
!define VERSION "0.6.0"
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\StemStudio"

Name "${APP}"
OutFile "..\dist\ANAR-Sound-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\ANAR Sound"
InstallDirRegKey HKCU "Software\StemStudio" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
BrandingText " "

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "Sections.nsh"

!define MUI_ICON "..\studio\icons\app.ico"
!define MUI_UNICON "..\studio\icons\app.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEFINISHPAGE_BITMAP "welcome.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "welcome.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "header.bmp"
!define MUI_HEADERIMAGE_UNBITMAP "header.bmp"
!define MUI_COMPONENTSPAGE_SMALLDESC
!define MUI_WELCOMEPAGE_TITLE "$(WELCOME_TITLE)"
!define MUI_WELCOMEPAGE_TEXT "$(WELCOME_TEXT)"
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchApp
!define MUI_FINISHPAGE_TITLE "$(FINISH_TITLE)"
!define MUI_FINISHPAGE_TEXT "$(FINISH_TEXT)"
!define MUI_FINISHPAGE_RUN_TEXT "$(FINISH_RUN)"
!define MUI_LANGDLL_REGISTRY_ROOT HKCU
!define MUI_LANGDLL_REGISTRY_KEY "Software\StemStudio"
!define MUI_LANGDLL_REGISTRY_VALUENAME "InstallerLanguage"
!define MUI_LANGDLL_WINDOWTITLE "ANAR Sound"
!define MUI_LANGDLL_INFO "Kurulum dili / Setup language / Sprache / Idioma / Langue"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!define MUI_DIRECTORYPAGE_TEXT_TOP "$(DIR_TOP)"
!insertmacro MUI_PAGE_DIRECTORY
!define MUI_PAGE_CUSTOMFUNCTION_PRE ComponentsPre
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Turkish"
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "German"
!insertmacro MUI_LANGUAGE "Spanish"
!insertmacro MUI_LANGUAGE "French"
!insertmacro MUI_RESERVEFILE_LANGDLL

LangString LANG_CODE ${LANG_TURKISH} "tr"
LangString LANG_CODE ${LANG_ENGLISH} "en"
LangString LANG_CODE ${LANG_GERMAN} "de"
LangString LANG_CODE ${LANG_SPANISH} "es"
LangString LANG_CODE ${LANG_FRENCH} "fr"
LangString WELCOME_TITLE ${LANG_TURKISH} "ANAR Sound kurulumuna hoş geldin"
LangString WELCOME_TITLE ${LANG_ENGLISH} "Welcome to the ANAR Sound setup"
LangString WELCOME_TITLE ${LANG_GERMAN} "Willkommen beim Setup von ANAR Sound"
LangString WELCOME_TITLE ${LANG_SPANISH} "Te damos la bienvenida a la instalación de ANAR Sound"
LangString WELCOME_TITLE ${LANG_FRENCH} "Bienvenue dans l'installation d'ANAR Sound"
LangString WELCOME_TEXT ${LANG_TURKISH} "Şarkıları vokal, davul, bas ve diğer parçalara ayıran, tempo ve tonunu değiştirmeni sağlayan masaüstü programı.$\r$\n$\r$\nKurulum gerekli dosyaları internetten indirir (seçimine göre 4-8 GB). İnternet hızına göre 10-30 dakika sürebilir; bu sırada bilgisayarı kapatma.$\r$\n$\r$\nİstediğin araçları bir sonraki sayfalarda seçebilirsin. Seçmediklerini sonra programın içinden (Araç Paneli) kurabilirsin."
LangString WELCOME_TEXT ${LANG_ENGLISH} "A desktop program that splits songs into vocals, drums, bass and other parts and lets you change their tempo and key.$\r$\n$\r$\nSetup downloads the files it needs from the internet (4-8 GB depending on your choice). It can take 10-30 minutes depending on your connection; do not turn the computer off meanwhile.$\r$\n$\r$\nYou can choose the tools you want on the next pages. Anything you skip can be installed later from inside the program (Tool Panel)."
LangString WELCOME_TEXT ${LANG_GERMAN} "Ein Desktop-Programm, das Songs in Gesang, Schlagzeug, Bass und weitere Spuren trennt und Tempo und Tonart ändern kann.$\r$\n$\r$\nDas Setup lädt die nötigen Dateien aus dem Internet (je nach Auswahl 4-8 GB). Das kann je nach Verbindung 10-30 Minuten dauern; schalte den Computer währenddessen nicht aus.$\r$\n$\r$\nAuf den nächsten Seiten wählst du die gewünschten Werkzeuge. Nicht gewählte kannst du später im Programm (Werkzeuge) installieren."
LangString WELCOME_TEXT ${LANG_SPANISH} "Un programa de escritorio que separa canciones en voz, batería, bajo y otras partes y te permite cambiar su tempo y tono.$\r$\n$\r$\nLa instalación descarga de internet los archivos necesarios (4-8 GB según lo que elijas). Puede tardar 10-30 minutos según tu conexión; no apagues el equipo mientras tanto.$\r$\n$\r$\nEn las páginas siguientes puedes elegir las herramientas que quieras. Las que no elijas puedes instalarlas después desde el programa (Herramientas)."
LangString WELCOME_TEXT ${LANG_FRENCH} "Un programme de bureau qui sépare les chansons en voix, batterie, basse et autres pistes et permet de changer leur tempo et leur tonalité.$\r$\n$\r$\nL'installation télécharge les fichiers nécessaires depuis internet (4 à 8 Go selon ton choix). Cela peut prendre 10 à 30 minutes selon ta connexion ; n'éteins pas l'ordinateur pendant ce temps.$\r$\n$\r$\nTu peux choisir les outils voulus aux pages suivantes. Ceux que tu ne choisis pas pourront être installés plus tard depuis le programme (Outils)."
LangString FINISH_TITLE ${LANG_TURKISH} "Kurulum tamamlandı"
LangString FINISH_TITLE ${LANG_ENGLISH} "Setup is complete"
LangString FINISH_TITLE ${LANG_GERMAN} "Setup abgeschlossen"
LangString FINISH_TITLE ${LANG_SPANISH} "Instalación completada"
LangString FINISH_TITLE ${LANG_FRENCH} "Installation terminée"
LangString FINISH_TEXT ${LANG_TURKISH} "ANAR Sound bilgisayarına kuruldu. Başlat menüsüne kısayol eklendi."
LangString FINISH_TEXT ${LANG_ENGLISH} "ANAR Sound is installed on your computer. A shortcut was added to the Start menu."
LangString FINISH_TEXT ${LANG_GERMAN} "ANAR Sound ist auf deinem Computer installiert. Im Startmenü wurde eine Verknüpfung angelegt."
LangString FINISH_TEXT ${LANG_SPANISH} "ANAR Sound está instalado en tu equipo. Se añadió un acceso directo al menú Inicio."
LangString FINISH_TEXT ${LANG_FRENCH} "ANAR Sound est installé sur ton ordinateur. Un raccourci a été ajouté au menu Démarrer."
LangString FINISH_RUN ${LANG_TURKISH} "ANAR Sound'u şimdi aç"
LangString FINISH_RUN ${LANG_ENGLISH} "Open ANAR Sound now"
LangString FINISH_RUN ${LANG_GERMAN} "ANAR Sound jetzt öffnen"
LangString FINISH_RUN ${LANG_SPANISH} "Abrir ANAR Sound ahora"
LangString FINISH_RUN ${LANG_FRENCH} "Ouvrir ANAR Sound maintenant"
LangString DIR_TOP ${LANG_TURKISH} "ANAR Sound'un program dosyaları bu klasöre kurulur (yaklaşık 5 GB). İstersen başka bir klasör ya da disk seçebilirsin.$\r$\n$\r$\nAyrılmış şarkılar, modeller ve projeler her zaman Belgeler\ANAR Sound klasöründe durur; başka bir kurulumda da aynı dosyalar kullanılır."
LangString DIR_TOP ${LANG_ENGLISH} "ANAR Sound's program files are installed in this folder (about 5 GB). You can choose another folder or drive.$\r$\n$\r$\nSeparated songs, models and projects always stay in Documents\ANAR Sound; another installation uses the same files."
LangString DIR_TOP ${LANG_GERMAN} "Die Programmdateien von ANAR Sound werden in diesen Ordner installiert (etwa 5 GB). Du kannst einen anderen Ordner oder ein anderes Laufwerk wählen.$\r$\n$\r$\nGetrennte Songs, Modelle und Projekte bleiben immer in Dokumente\ANAR Sound; eine andere Installation nutzt dieselben Dateien."
LangString DIR_TOP ${LANG_SPANISH} "Los archivos del programa ANAR Sound se instalan en esta carpeta (unos 5 GB). Puedes elegir otra carpeta u otra unidad.$\r$\n$\r$\nLas canciones separadas, los modelos y los proyectos siempre están en Documentos\ANAR Sound; otra instalación usa los mismos archivos."
LangString DIR_TOP ${LANG_FRENCH} "Les fichiers du programme ANAR Sound sont installés dans ce dossier (environ 5 Go). Tu peux choisir un autre dossier ou disque.$\r$\n$\r$\nLes chansons séparées, les modèles et les projets restent toujours dans Documents\ANAR Sound ; une autre installation utilise les mêmes fichiers."
LangString SEC_CORE ${LANG_TURKISH} "Ayırma motoru (gerekli)"
LangString SEC_CORE ${LANG_ENGLISH} "Separation engine (required)"
LangString SEC_CORE ${LANG_GERMAN} "Trenn-Engine (erforderlich)"
LangString SEC_CORE ${LANG_SPANISH} "Motor de separación (obligatorio)"
LangString SEC_CORE ${LANG_FRENCH} "Moteur de séparation (obligatoire)"
LangString SEC_BEATS ${LANG_TURKISH} "Vuruş ve tempo tespiti (Beat This!)"
LangString SEC_BEATS ${LANG_ENGLISH} "Beat and tempo detection (Beat This!)"
LangString SEC_BEATS ${LANG_GERMAN} "Beat- und Tempoerkennung (Beat This!)"
LangString SEC_BEATS ${LANG_SPANISH} "Detección de pulsos y tempo (Beat This!)"
LangString SEC_BEATS ${LANG_FRENCH} "Détection des temps et du tempo (Beat This!)"
LangString SEC_VOCAL ${LANG_TURKISH} "Vokal araçları (yankı silme, temizleme, ana/arka vokal)"
LangString SEC_VOCAL ${LANG_ENGLISH} "Vocal tools (de-reverb, clean-up, lead/backing)"
LangString SEC_VOCAL ${LANG_GERMAN} "Vokalwerkzeuge (Hall, Bereinigung, Lead/Backing)"
LangString SEC_VOCAL ${LANG_SPANISH} "Herramientas de voz (reverb, limpieza, principal/coros)"
LangString SEC_VOCAL ${LANG_FRENCH} "Outils voix (réverb, nettoyage, lead/chœurs)"
LangString SEC_LYRICS ${LANG_TURKISH} "Şarkı sözleri (Whisper)"
LangString SEC_LYRICS ${LANG_ENGLISH} "Lyrics (Whisper)"
LangString SEC_LYRICS ${LANG_GERMAN} "Liedtext (Whisper)"
LangString SEC_LYRICS ${LANG_SPANISH} "Letras (Whisper)"
LangString SEC_LYRICS ${LANG_FRENCH} "Paroles (Whisper)"
LangString SEC_MODELS ${LANG_TURKISH} "Modelleri şimdi indir (önerilir)"
LangString SEC_MODELS ${LANG_ENGLISH} "Download the models now (recommended)"
LangString SEC_MODELS ${LANG_GERMAN} "Modelle jetzt laden (empfohlen)"
LangString SEC_MODELS ${LANG_SPANISH} "Descargar los modelos ahora (recomendado)"
LangString SEC_MODELS ${LANG_FRENCH} "Télécharger les modèles maintenant (conseillé)"
LangString SEC_DESKTOP ${LANG_TURKISH} "Masaüstü kısayolu"
LangString SEC_DESKTOP ${LANG_ENGLISH} "Desktop shortcut"
LangString SEC_DESKTOP ${LANG_GERMAN} "Desktop-Verknüpfung"
LangString SEC_DESKTOP ${LANG_SPANISH} "Acceso directo en el escritorio"
LangString SEC_DESKTOP ${LANG_FRENCH} "Raccourci sur le bureau"
LangString PRESENT ${LANG_TURKISH} " (zaten mevcut)"
LangString PRESENT ${LANG_ENGLISH} " (already here)"
LangString PRESENT ${LANG_GERMAN} " (bereits vorhanden)"
LangString PRESENT ${LANG_SPANISH} " (ya instalado)"
LangString PRESENT ${LANG_FRENCH} " (déjà présent)"
LangString MODELS_PRESENT ${LANG_TURKISH} " (modeller mevcut)"
LangString MODELS_PRESENT ${LANG_ENGLISH} " (models here)"
LangString MODELS_PRESENT ${LANG_GERMAN} " (Modelle vorhanden)"
LangString MODELS_PRESENT ${LANG_SPANISH} " (modelos presentes)"
LangString MODELS_PRESENT ${LANG_FRENCH} " (modèles présents)"
LangString D_CORE ${LANG_TURKISH} "Ayırma (BS-RoFormer + HT-Demucs), tempo/ton, dışa aktarma ve arayüz. Ekran kartına uygun PyTorch kendiliğinden seçilir."
LangString D_CORE ${LANG_ENGLISH} "Separation (BS-RoFormer + HT-Demucs), tempo/key, export and the interface. The right PyTorch for your graphics card is chosen automatically."
LangString D_CORE ${LANG_GERMAN} "Trennung (BS-RoFormer + HT-Demucs), Tempo/Tonart, Export und Oberfläche. Das passende PyTorch für deine Grafikkarte wird automatisch gewählt."
LangString D_CORE ${LANG_SPANISH} "Separación (BS-RoFormer + HT-Demucs), tempo/tono, exportación e interfaz. Se elige solo el PyTorch adecuado para tu tarjeta gráfica."
LangString D_CORE ${LANG_FRENCH} "Séparation (BS-RoFormer + HT-Demucs), tempo/tonalité, export et interface. Le PyTorch adapté à ta carte graphique est choisi automatiquement."
LangString D_BEATS ${LANG_TURKISH} "Vuruşları ve tempoyu daha doğru bulur; metronom ve vuruş çizgileri bunu kullanır. Kurulmazsa daha basit bir yöntem kullanılır."
LangString D_BEATS ${LANG_ENGLISH} "Finds beats and tempo more accurately; the metronome and beat lines use it. Without it a simpler method is used."
LangString D_BEATS ${LANG_GERMAN} "Findet Beats und Tempo genauer; Metronom und Beatlinien nutzen es. Ohne wird eine einfachere Methode verwendet."
LangString D_BEATS ${LANG_SPANISH} "Encuentra pulsos y tempo con más precisión; el metrónomo y las líneas de pulso lo usan. Sin él se usa un método más simple."
LangString D_BEATS ${LANG_FRENCH} "Trouve les temps et le tempo plus précisément ; le métronome et les lignes de temps l'utilisent. Sans lui, une méthode plus simple est utilisée."
LangString D_VOCAL ${LANG_TURKISH} "Yankı silme, vokal temizleme ve ana/arka vokal ayırma modelleri."
LangString D_VOCAL ${LANG_ENGLISH} "Models for de-reverb, vocal clean-up and lead/backing split."
LangString D_VOCAL ${LANG_GERMAN} "Modelle für Hall entfernen, Gesangsbereinigung und Lead/Backing-Trennung."
LangString D_VOCAL ${LANG_SPANISH} "Modelos para quitar reverb, limpiar la voz y separar voz principal/coros."
LangString D_VOCAL ${LANG_FRENCH} "Modèles de dé-réverb, nettoyage de la voix et séparation lead/chœurs."
LangString D_LYRICS ${LANG_TURKISH} "Şarkı sözlerini otomatik yazar (OpenAI Whisper). Yaklaşık 1.8 GB."
LangString D_LYRICS ${LANG_ENGLISH} "Writes the lyrics automatically (OpenAI Whisper). About 1.8 GB."
LangString D_LYRICS ${LANG_GERMAN} "Schreibt den Liedtext automatisch (OpenAI Whisper). Etwa 1,8 GB."
LangString D_LYRICS ${LANG_SPANISH} "Escribe la letra automáticamente (OpenAI Whisper). Unos 1,8 GB."
LangString D_LYRICS ${LANG_FRENCH} "Écrit les paroles automatiquement (OpenAI Whisper). Environ 1,8 Go."
LangString D_MODELS ${LANG_TURKISH} "Modelleri şimdi indirir; böylece ilk şarkıda bekleme olmaz. Seçmezsen ilk kullanımda iner."
LangString D_MODELS ${LANG_ENGLISH} "Downloads the models now so the first song does not wait. If you skip it they download on first use."
LangString D_MODELS ${LANG_GERMAN} "Lädt die Modelle jetzt, damit der erste Song nicht warten muss. Sonst werden sie bei der ersten Nutzung geladen."
LangString D_MODELS ${LANG_SPANISH} "Descarga los modelos ahora para que la primera canción no espere. Si no lo eliges, se descargan en el primer uso."
LangString D_MODELS ${LANG_FRENCH} "Télécharge les modèles maintenant pour que la première chanson n'attende pas. Sinon ils sont téléchargés à la première utilisation."
LangString D_DESKTOP ${LANG_TURKISH} "Masaüstüne ANAR Sound kısayolu koyar."
LangString D_DESKTOP ${LANG_ENGLISH} "Puts an ANAR Sound shortcut on the desktop."
LangString D_DESKTOP ${LANG_GERMAN} "Legt eine ANAR-Sound-Verknüpfung auf den Desktop."
LangString D_DESKTOP ${LANG_SPANISH} "Pone un acceso directo de ANAR Sound en el escritorio."
LangString D_DESKTOP ${LANG_FRENCH} "Place un raccourci ANAR Sound sur le bureau."
LangString DL_PYTHON ${LANG_TURKISH} "Python 3.12 indiriliyor"
LangString DL_PYTHON ${LANG_ENGLISH} "Downloading Python 3.12"
LangString DL_PYTHON ${LANG_GERMAN} "Python 3.12 wird geladen"
LangString DL_PYTHON ${LANG_SPANISH} "Descargando Python 3.12"
LangString DL_PYTHON ${LANG_FRENCH} "Téléchargement de Python 3.12"
LangString ERR_PYTHON ${LANG_TURKISH} "Python indirilemedi. İnternet bağlantını kontrol edip kurulumu tekrar çalıştır."
LangString ERR_PYTHON ${LANG_ENGLISH} "Python could not be downloaded. Check your internet connection and run setup again."
LangString ERR_PYTHON ${LANG_GERMAN} "Python konnte nicht geladen werden. Prüfe deine Internetverbindung und starte das Setup erneut."
LangString ERR_PYTHON ${LANG_SPANISH} "No se pudo descargar Python. Revisa tu conexión a internet y vuelve a ejecutar la instalación."
LangString ERR_PYTHON ${LANG_FRENCH} "Impossible de télécharger Python. Vérifie ta connexion internet et relance l'installation."
LangString ERR_VENV ${LANG_TURKISH} "Python ortamı oluşturulamadı."
LangString ERR_VENV ${LANG_ENGLISH} "The Python environment could not be created."
LangString ERR_VENV ${LANG_GERMAN} "Die Python-Umgebung konnte nicht erstellt werden."
LangString ERR_VENV ${LANG_SPANISH} "No se pudo crear el entorno de Python."
LangString ERR_VENV ${LANG_FRENCH} "Impossible de créer l'environnement Python."
LangString INSTALLING ${LANG_TURKISH} "Paketler kuruluyor: $Comps (bu adım uzun sürer)"
LangString INSTALLING ${LANG_ENGLISH} "Installing packages: $Comps (this step takes a while)"
LangString INSTALLING ${LANG_GERMAN} "Pakete werden installiert: $Comps (dieser Schritt dauert)"
LangString INSTALLING ${LANG_SPANISH} "Instalando paquetes: $Comps (este paso tarda)"
LangString INSTALLING ${LANG_FRENCH} "Installation des paquets : $Comps (cette étape est longue)"
LangString ERR_PKGS ${LANG_TURKISH} "Paketler kurulamadı. Ayrıntılar bu penceredeki kayıtta. İnternet bağlantını kontrol edip kurulumu tekrar çalıştır; inen dosyalar tekrar inmez."
LangString ERR_PKGS ${LANG_ENGLISH} "The packages could not be installed. Details are in the log in this window. Check your internet connection and run setup again; files already downloaded are not downloaded again."
LangString ERR_PKGS ${LANG_GERMAN} "Die Pakete konnten nicht installiert werden. Details stehen im Protokoll in diesem Fenster. Prüfe deine Internetverbindung und starte das Setup erneut; bereits geladene Dateien werden nicht erneut geladen."
LangString ERR_PKGS ${LANG_SPANISH} "No se pudieron instalar los paquetes. Los detalles están en el registro de esta ventana. Revisa tu conexión y vuelve a ejecutar la instalación; lo ya descargado no se descarga otra vez."
LangString ERR_PKGS ${LANG_FRENCH} "Impossible d'installer les paquets. Les détails sont dans le journal de cette fenêtre. Vérifie ta connexion et relance l'installation ; les fichiers déjà téléchargés ne le seront pas à nouveau."
LangString DL_MODELS ${LANG_TURKISH} "Modeller indiriliyor"
LangString DL_MODELS ${LANG_ENGLISH} "Downloading the models"
LangString DL_MODELS ${LANG_GERMAN} "Modelle werden geladen"
LangString DL_MODELS ${LANG_SPANISH} "Descargando los modelos"
LangString DL_MODELS ${LANG_FRENCH} "Téléchargement des modèles"
LangString DONE ${LANG_TURKISH} "Kurulum tamam."
LangString DONE ${LANG_ENGLISH} "Setup done."
LangString DONE ${LANG_GERMAN} "Setup fertig."
LangString DONE ${LANG_SPANISH} "Instalación lista."
LangString DONE ${LANG_FRENCH} "Installation terminée."
LangString UN_ASK ${LANG_TURKISH} "Ayrılmış şarkılar, indirilen modeller ve projeler (Belgeler\ANAR Sound) de silinsin mi?$\r$\n$\r$\nHayır dersen sonra tekrar kurduğunda hepsi yerinde olur."
LangString UN_ASK ${LANG_ENGLISH} "Delete the separated songs, downloaded models and projects (Documents\ANAR Sound) too?$\r$\n$\r$\nIf you say No, everything is still there when you install again."
LangString UN_ASK ${LANG_GERMAN} "Getrennte Songs, geladene Modelle und Projekte (Dokumente\ANAR Sound) ebenfalls löschen?$\r$\n$\r$\nBei Nein ist bei einer erneuten Installation alles noch da."
LangString UN_ASK ${LANG_SPANISH} "¿Borrar también las canciones separadas, los modelos descargados y los proyectos (Documentos\ANAR Sound)?$\r$\n$\r$\nSi dices que no, todo seguirá ahí cuando vuelvas a instalar."
LangString UN_ASK ${LANG_FRENCH} "Supprimer aussi les chansons séparées, les modèles téléchargés et les projets (Documents\ANAR Sound) ?$\r$\n$\r$\nSi tu réponds Non, tout sera encore là à la prochaine installation."

Function .onInit
  !insertmacro MUI_LANGDLL_DISPLAY
FunctionEnd

Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
FunctionEnd

Var Comps

Function LaunchApp
  Exec '"$INSTDIR\.venv\Scripts\pythonw.exe" "$INSTDIR\main.py"'
FunctionEnd

Section "$(SEC_CORE)" SecCore
  SectionIn RO
  AddSize 4500000
  SetOutPath "$INSTDIR"
  File "..\main.py"
  File "..\LICENSE"
  File "..\README.md"
  File "..\THIRD_PARTY_NOTICES.md"
  File "..\requirements.txt"
  File /r /x __pycache__ "..\studio"
  SetOutPath "$INSTDIR\tools"
  File "..\tools\uv.exe"
  File "..\tools\pick_torch.py"
  File "..\tools\setup_torch.py"
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\StemStudio" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\StemStudio\StemStudio" "language" "$(LANG_CODE)"
  WriteRegStr HKCU "${REGKEY}" "DisplayName" "${APP}"
  WriteRegStr HKCU "${REGKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${REGKEY}" "Publisher" "ANAR"
  WriteRegStr HKCU "${REGKEY}" "DisplayIcon" "$INSTDIR\studio\icons\app.ico"
  WriteRegStr HKCU "${REGKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${REGKEY}" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "${REGKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${REGKEY}" "NoRepair" 1
  StrCpy $Comps "core"
SectionEnd

Section "$(SEC_BEATS)" SecBeats
  AddSize 150000
  StrCpy $Comps "$Comps beats"
SectionEnd

Section "$(SEC_VOCAL)" SecVocal
  AddSize 1000000
  StrCpy $Comps "$Comps vocal_tools"
SectionEnd

Section "$(SEC_LYRICS)" SecLyrics
  AddSize 1900000
  StrCpy $Comps "$Comps lyrics"
SectionEnd

Section "$(SEC_MODELS)" SecModels
SectionEnd

Section "$(SEC_DESKTOP)" SecDesktop
SectionEnd

Section "-Kurulum" SecRun
  SetOutPath "$INSTDIR"
  System::Call 'Kernel32::SetEnvironmentVariable(t "UV_PYTHON_INSTALL_DIR", t "$INSTDIR\python")'
  System::Call 'Kernel32::SetEnvironmentVariable(t "UV_CACHE_DIR", t "$INSTDIR\.uv-cache")'
  System::Call 'Kernel32::SetEnvironmentVariable(t "UV_LINK_MODE", t "copy")'
  System::Call 'Kernel32::SetEnvironmentVariable(t "PYTHONUTF8", t "1")'

  ${IfNot} ${FileExists} "$INSTDIR\.venv\Scripts\python.exe"
    DetailPrint "$(DL_PYTHON)"
    nsExec::ExecToLog '"$INSTDIR\tools\uv.exe" python install 3.12'
    Pop $0
    ${If} $0 != 0
      MessageBox MB_ICONSTOP "$(ERR_PYTHON)"
      Abort
    ${EndIf}
    nsExec::ExecToLog '"$INSTDIR\tools\uv.exe" venv --python 3.12 "$INSTDIR\.venv"'
    Pop $0
    ${If} $0 != 0
      MessageBox MB_ICONSTOP "$(ERR_VENV)"
      Abort
    ${EndIf}
  ${EndIf}

  DetailPrint "$(INSTALLING)"
  nsExec::ExecToLog '"$INSTDIR\.venv\Scripts\python.exe" -m studio.setup_cli install $Comps'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "$(ERR_PKGS)"
    Abort
  ${EndIf}

  ${If} ${SectionIsSelected} ${SecModels}
    DetailPrint "$(DL_MODELS)"
    nsExec::ExecToLog '"$INSTDIR\.venv\Scripts\python.exe" -m studio.setup_cli models $Comps'
    Pop $0
  ${EndIf}

  nsExec::ExecToLog '"$INSTDIR\tools\uv.exe" cache prune'
  Pop $0

  Delete "$SMPROGRAMS\Stem Studio.lnk"
  Delete "$DESKTOP\Stem Studio.lnk"
  CreateShortCut "$SMPROGRAMS\ANAR Sound.lnk" "$INSTDIR\.venv\Scripts\pythonw.exe" '"$INSTDIR\main.py"' "$INSTDIR\studio\icons\app.ico" 0
  ${If} ${SectionIsSelected} ${SecDesktop}
    CreateShortCut "$DESKTOP\ANAR Sound.lnk" "$INSTDIR\.venv\Scripts\pythonw.exe" '"$INSTDIR\main.py"' "$INSTDIR\studio\icons\app.ico" 0
  ${EndIf}
  DetailPrint "$(DONE)"
SectionEnd

Var Data
!define SITE "$INSTDIR\.venv\Lib\site-packages"

; Writes " (zaten mevcut)" next to parts that are already on this computer.
; $0 = 1 if the package is in the chosen folder, $1 = 1 if its models are downloaded.
!macro MarkPresent SEC TITLE
  ${If} $0 == 1
  ${AndIf} $1 == 1
    SectionSetText ${SEC} "${TITLE}$(PRESENT)"
  ${ElseIf} $1 == 1
    SectionSetText ${SEC} "${TITLE}$(MODELS_PRESENT)"
  ${Else}
    SectionSetText ${SEC} "${TITLE}"
  ${EndIf}
!macroend

!macro Exists PATH VAR
  StrCpy ${VAR} 0
  IfFileExists "${PATH}" 0 +2
    StrCpy ${VAR} 1
!macroend

Function ComponentsPre
  ; models live in Documents\ANAR Sound; before the first start of 0.6 they are still in Documents\StemStudio
  StrCpy $Data "$PROFILE\Documents\ANAR Sound"
  IfFileExists "$Data\models\*.*" +2 0
    StrCpy $Data "$PROFILE\Documents\StemStudio"
  !insertmacro Exists "${SITE}\demucs\__init__.py" $0
  !insertmacro Exists "$Data\models\model_bs_roformer_ep_317_sdr_12.9755.ckpt" $1
  !insertmacro MarkPresent ${SecCore} "$(SEC_CORE)"

  !insertmacro Exists "${SITE}\beat_this\__init__.py" $0
  !insertmacro Exists "$PROFILE\.cache\torch\hub\checkpoints\beat_this-final0.ckpt" $1
  !insertmacro MarkPresent ${SecBeats} "$(SEC_BEATS)"

  StrCpy $0 1
  StrCpy $1 0
  IfFileExists "$Data\models\dereverb_mel_band_roformer_anvuew_sdr_19.1729.ckpt" 0 +4
  IfFileExists "$Data\models\denoise_mel_band_roformer_aufr33_sdr_27.9959.ckpt" 0 +3
  IfFileExists "$Data\models\mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt" 0 +2
  StrCpy $1 1
  !insertmacro MarkPresent ${SecVocal} "$(SEC_VOCAL)"

  !insertmacro Exists "${SITE}\whisper\__init__.py" $0
  !insertmacro Exists "$Data\models\whisper\large-v3-turbo.pt" $1
  !insertmacro MarkPresent ${SecLyrics} "$(SEC_LYRICS)"
FunctionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecCore} "$(D_CORE)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecBeats} "$(D_BEATS)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecVocal} "$(D_VOCAL)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecLyrics} "$(D_LYRICS)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecModels} "$(D_MODELS)"
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop} "$(D_DESKTOP)"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  Delete "$SMPROGRAMS\ANAR Sound.lnk"
  Delete "$DESKTOP\ANAR Sound.lnk"
  Delete "$SMPROGRAMS\Stem Studio.lnk"
  Delete "$DESKTOP\Stem Studio.lnk"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${REGKEY}"
  DeleteRegKey HKCU "Software\StemStudio"
  MessageBox MB_YESNO|MB_ICONQUESTION "$(UN_ASK)" IDNO keep
    RMDir /r "$DOCUMENTS\ANAR Sound"
    RMDir /r "$DOCUMENTS\StemStudio"
  keep:
SectionEnd
