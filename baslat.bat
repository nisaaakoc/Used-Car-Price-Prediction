@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem Paketler bu bilgisayarda calisiyorsa kurulumu atla
if not exist ".venv\Scripts\python.exe" goto kur
".venv\Scripts\python.exe" -c "import streamlit, sklearn, xgboost, matplotlib, notebook" >nul 2>nul
if not errorlevel 1 goto calistir

:kur

echo Ilk calistirma: gerekli paketler kuruluyor. Internet gerekir, birkac dakika surebilir.
where py >nul 2>nul
if errorlevel 1 (python -m venv --clear .venv) else (py -3 -m venv --clear .venv)
if errorlevel 1 goto hata
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto hata

:calistir
if /i "%~1"=="defter" (
  ".venv\Scripts\python.exe" -m notebook arac_fiyat_analizi.ipynb
) else (
  echo Ekran tarayicida acilacak. Kapatmak icin bu pencereyi kapat.
  ".venv\Scripts\python.exe" -m streamlit run uygulama.py
)
if errorlevel 1 goto hata
exit /b 0

:hata
echo.
echo Bir sorun oldu. Python kurulu mu ve internet acik mi kontrol et, sonra tekrar dene.
pause
exit /b 1
