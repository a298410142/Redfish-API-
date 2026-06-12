@echo off
REM 在 Windows 上打包 redfish-tester.exe 與 redfish-tester-gui.exe
REM 需求: 已安裝 Python 3.10+

setlocal
cd /d "%~dp0"

if not exist venv (
    echo [1/3] 建立虛擬環境...
    python -m venv venv || goto :error
)

echo [2/3] 安裝依賴套件...
call venv\Scripts\activate.bat
pip install -r requirements.txt pyinstaller || goto :error

echo [3/3] 執行 PyInstaller 打包...
pyinstaller --noconfirm redfish-tester.spec || goto :error

echo.
echo 打包完成！執行檔位於 dist\ 目錄:
echo   dist\redfish-tester.exe      （命令列版）
echo   dist\redfish-tester-gui.exe  （圖形介面版）
goto :eof

:error
echo 打包失敗，請檢查上方錯誤訊息。
exit /b 1
