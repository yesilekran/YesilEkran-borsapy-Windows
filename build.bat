@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
REM YesilEkran-borsapy.exe derler.
REM Desteklenen Python: 3.10 - 3.13 (3.14/3.15 icin pandas, lxml, tradingview-screener paketleri henuz uyumlu olmayabilir).
REM Hata olursa pencere kapanmaz; ayrintilar build.log dosyasindadir.

set "PY="
set "PYV="
for %%V in (3.13 3.12 3.11 3.10) do (
  if not defined PY (
    py -%%V --version >nul 2>&1
    if not errorlevel 1 (
      set "PY=py -%%V"
      set "PYV=%%V"
    )
  )
)

if not defined PY (
  echo.
  echo [HATA] Python 3.10 - 3.13 bulunamadi. Kurulu surum:
  py --version 2>nul
  echo.
  echo Cozum: Python 3.13 kurun ^(yanindaki Python 3.15 kalabilir, birlikte sorunsuz calisir^):
  echo   winget install Python.Python.3.13
  echo veya https://www.python.org/downloads/windows/ adresinden 3.13.x indirin ^("py launcher" secili olsun^).
  echo Kurduktan sonra bu dosyayi tekrar calistirin.
  goto :end
)

echo Kullanilan Python:
%PY% --version
set "VENV=.venv-!PYV!"

echo [1/4] Sanal ortam hazirlaniyor (!VENV!)...
if exist build.log del build.log
if not exist "!VENV!\Scripts\python.exe" (
  %PY% -m venv "!VENV!" > build.log 2>&1 || goto :fail
)
set "VPY=!VENV!\Scripts\python.exe"

echo [2/4] Bagimliliklar kuruluyor...
"!VPY!" -m pip install --upgrade pip >> build.log 2>&1 || goto :fail
"!VPY!" -m pip install -r requirements.txt >> build.log 2>&1 || goto :fail
"!VPY!" -m pip install --no-deps "borsapy>=0.11.0" >> build.log 2>&1 || goto :fail

echo [3/4] Kurulum dogrulaniyor...
"!VPY!" -c "import borsapy_bridge as b; bp = b.BRIDGE.load(); print('borsapy yuklendi:', getattr(bp, '__version__', '?'))" >> build.log 2>&1 || goto :fail

echo [4/4] YesilEkran-borsapy.exe derleniyor (birkac dakika surebilir)...
"!VPY!" -m PyInstaller --noconfirm --clean YesilEkran-borsapy.spec >> build.log 2>&1 || goto :fail

echo.
echo Hazir: dist\YesilEkran-borsapy.exe
goto :end

:fail
echo.
echo [HATA] Derleme basarisiz. Son satirlar:
echo ------------------------------------------------------------
powershell -NoProfile -Command "if (Test-Path build.log) { Get-Content build.log -Tail 25 }"
echo ------------------------------------------------------------
echo Tum kayit: %~dp0build.log
pause
exit /b 1

:end
pause
exit /b 0
