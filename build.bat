@echo off
cd /d "%~dp0"
echo === Installing libraries ===
python -m pip install -r requirements.txt
if errorlevel 1 goto err
echo === Building LiveTranslator.exe (3-10 min) ===
python -m PyInstaller --noconfirm --windowed --name LiveTranslator --collect-all customtkinter --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime --collect-data soundcard --hidden-import replies app.py
if errorlevel 1 goto err
echo === Creating desktop shortcut ===
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Live Translator.lnk'); $s.TargetPath='%~dp0dist\LiveTranslator\LiveTranslator.exe'; $s.WorkingDirectory='%~dp0dist\LiveTranslator'; $s.Save()"
echo.
echo DONE! Shortcut "Live Translator" is on your Desktop.
pause
exit /b 0
:err
echo.
echo ERROR - send this window text to Claude.
pause
exit /b 1
