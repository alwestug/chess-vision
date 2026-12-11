@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem --- Python bul ---
set "PY="
if exist "C:\Users\musas\anaconda3\python.exe" set "PY=C:\Users\musas\anaconda3\python.exe"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo Python bulunamadi. Lutfen Python 3.10+ kur veya bu dosyadaki yolu guncelle.
    pause
    exit /b 1
)

:menu
cls
echo ================================================
echo   chess-vision - ekran tabanli satranc takibi
echo ================================================
echo.
echo   1) Ortam kontrolu        (doctor)
echo   2) Tahtayi kalibre et    (calibrate)
echo   3) Tas sablonlari topla  (collect)
echo   4) Tek kare dene         (snapshot)
echo   5) Canli izle            (watch)
echo   6) Testleri calistir     (pytest)
echo   0) Cikis
echo.
set /p secim=Secim (0-6): 

if "%secim%"=="1" "%PY%" -m chessvision doctor
if "%secim%"=="2" "%PY%" -m chessvision calibrate
if "%secim%"=="3" "%PY%" -m chessvision collect
if "%secim%"=="4" "%PY%" -m chessvision snapshot --out data\debug\tahta.png
if "%secim%"=="5" (
    if not exist "data\config.json" (
        echo.
        echo Once kalibrasyon gerekiyor: menu 2
        pause
        goto menu
    )
    "%PY%" -m chessvision watch --log data\debug\hamleler.txt
)
if "%secim%"=="6" "%PY%" -m pytest
if "%secim%"=="0" exit /b 0

echo.
pause
goto menu
