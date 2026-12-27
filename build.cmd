@echo off
setlocal
cd /d "%~dp0"
if exist WishAtlasExport.exe (
  echo BLOCKED: WishAtlasExport.exe already exists. Use a fresh clone for a rebuild.
  exit /b 2
)
python -B -c "import sys,struct,importlib.metadata as m;assert sys.version_info[:3] == (3,12,10) and struct.calcsize('P')==8;assert m.version('PyInstaller')=='6.22.3'"
if errorlevel 1 exit /b 2
python -B test_wish_atlas_export.py || exit /b 1
python -B test_first_history.py || exit /b 1
python -B test_previous_bridge.py || exit /b 1
python -m PyInstaller --noconfirm --onefile --windowed --noupx --name WishAtlasExport --distpath . --workpath _build --specpath _build-spec wish_atlas_export.py || exit /b 1
python -B check_packaged_exporter.py || exit /b 1
echo Build and packaged synthetic tests passed. See SHA256 with Get-FileHash.
exit /b 0
