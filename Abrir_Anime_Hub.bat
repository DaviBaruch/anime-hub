@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo =====================================
echo  ANIME HUB (feche esta janela para encerrar)
echo =====================================
python servir.py
pause
