@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -r requirements.txt
python -m PyInstaller --onefile --name PentominoRobot --add-data "app.html;." bridge.py
echo.
echo dist\PentominoRobot.exe 를 학생 노트북에 복사해 실행합니다.
pause
