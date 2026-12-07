@echo off
setlocal
cd /d "%~dp0"
title ANAR Sound - kurulum

echo.
echo  ANAR Sound kurulumu
echo  -------------------
echo  Ilk kurulum internet hizina gore 10-20 dakika surer (yaklasik 4 GB indirme).
echo  Daha once kurduysan bu dosyayi tekrar calistirmak programi gunceller.
echo.

set "PY="
py -3.12 --version >nul 2>&1 && set "PY=py -3.12"
if not defined PY py -3.11 --version >nul 2>&1 && set "PY=py -3.11"

if not defined PY (
    echo  Python 3.12 bulunamadi, winget ile kuruluyor...
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
    echo.
    echo  Python kuruldu. Bu pencereyi kapat ve install.bat dosyasini TEKRAR calistir.
    echo  winget calismadiysa Python 3.12'yi python.org adresinden kur.
    pause
    exit /b 1
)

echo  [1/4] Sanal ortam hazirlaniyor
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv || goto :fail
)
set "VPY=%~dp0.venv\Scripts\python.exe"
"%VPY%" -m pip install --upgrade pip --quiet || goto :fail

echo  [2/4] Ekran kartina uygun PyTorch kuruluyor
"%VPY%" tools\setup_torch.py || goto :fail

echo  [3/4] Diger paketler kuruluyor
"%VPY%" -m pip install -r requirements.txt -c tools\constraints.txt || goto :fail

echo  [4/4] Kontrol
"%VPY%" -c "import torch; ok=torch.cuda.is_available(); print('        GPU:', torch.cuda.get_device_name(0) if ok else 'YOK - ayirma CPU ile calisacak (yavas)')"

powershell -NoProfile -ExecutionPolicy Bypass -File tools\make_shortcut.ps1 "%CD%" >nul 2>&1

echo.
echo  Kurulum tamam. Masaustundeki "ANAR Sound" kisayolu ya da run.bat ile ac.
echo  Ilk ayirmada modeller (yaklasik 1 GB) bir kez indirilir.
echo.
pause
exit /b 0

:fail
echo.
echo  HATA: Kurulum yarida kaldi. Yukaridaki son kirmizi satirlari kontrol et.
echo  Internet baglantisini kontrol edip install.bat'i tekrar calistirabilirsin.
pause
exit /b 1
