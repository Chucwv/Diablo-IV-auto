@echo off
chcp 65001 >nul
REM 打包成 exe（onedir）。需先 pip install pyinstaller
cd /d "%~dp0"

echo [1/3] PyInstaller 打包……
pyinstaller --noconfirm --clean --windowed --name "暗黑4挂机" --uac-admin ^
  --hidden-import pytesseract --hidden-import PIL --hidden-import PIL.Image ^
  --collect-submodules mss ^
  --exclude-module torch --exclude-module torchvision --exclude-module torchaudio ^
  --exclude-module transformers --exclude-module scipy --exclude-module pandas ^
  --exclude-module matplotlib --exclude-module sklearn --exclude-module faiss ^
  --exclude-module pyarrow --exclude-module PyQt5 --exclude-module numba ^
  --exclude-module llvmlite --exclude-module sympy --exclude-module tensorflow ^
  --exclude-module IPython --exclude-module notebook --exclude-module hf_xet ^
  app.py
if errorlevel 1 ( echo 打包失败 & pause & exit /b 1 )

set "DST=dist\暗黑4挂机"
echo [2/3] 复制数据文件到 %DST% ……
xcopy /E /I /Y templates "%DST%\templates" >nul
xcopy /E /I /Y avoid "%DST%\avoid" >nul
xcopy /E /I /Y tessdata "%DST%\tessdata" >nul
if not exist "%DST%\paths" mkdir "%DST%\paths"
if exist calib.json copy /Y calib.json "%DST%\" >nul
if exist settings.json copy /Y settings.json "%DST%\" >nul

echo  - 复制 Tesseract 引擎（自包含 OCR，换电脑也能用）……
set "TESS=%ProgramFiles%\Tesseract-OCR"
if exist "%TESS%\tesseract.exe" (
  if not exist "%DST%\Tesseract-OCR" mkdir "%DST%\Tesseract-OCR"
  copy /Y "%TESS%\tesseract.exe" "%DST%\Tesseract-OCR\" >nul
  copy /Y "%TESS%\*.dll" "%DST%\Tesseract-OCR\" >nul
) else (
  echo   警告：未找到系统 Tesseract，打包版将没有 OCR（识别名字功能不可用）
)

echo [3/3] 完成！
echo 可执行文件： %DST%\暗黑4挂机.exe
echo.
echo ★重要：本目录是中文路径，exe 在这里【无法启动】(PyInstaller 限制)！
echo   请把整个 "暗黑4挂机" 文件夹复制到【纯英文路径】再运行，例如 C:\D4Farm\
echo   或用 Inno Setup 编译 installer.iss 做安装包(会自动装到英文目录)。
pause
