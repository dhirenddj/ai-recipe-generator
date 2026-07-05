@echo off
setlocal
cd /d "%~dp0"

where flutter >nul 2>nul
if errorlevel 1 (
  echo Flutter is not on PATH. Add your Flutter SDK\bin folder to PATH, then reopen this window.
  pause
  exit /b 1
)

if not exist "android\" (
  echo Adding Android project files ^(first run only^)...
  call flutter create . --platforms=android
  if errorlevel 1 pause & exit /b 1
)

call flutter pub get
if errorlevel 1 pause & exit /b 1

echo.
echo Devices / emulators Flutter can see:
call flutter devices
echo.
echo Tip: start an emulator from Android Studio, or plug in a phone with USB debugging.
echo.
call flutter run
pause
