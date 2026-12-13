@echo off
cd /d "%~dp0"
set "D=%~dp0"
python make_icon.py
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "Pozdrav" ^
  --workpath "%TEMP%\pozdrav_build" --specpath "%TEMP%\pozdrav_build" --distpath "%D%dist" ^
  --icon "%D%logo.ico" --add-data "%D%logo.ico;." --add-data "%D%logo_48.png;." ^
  --add-data "%D%mascot.png;." --add-data "%D%mascot_talk.png;." --add-data "%D%fonts;fonts" "%D%app.py"
echo.
echo Done: dist\Pozdrav.exe
