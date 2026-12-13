@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Encerrar Anime Hub

set "PY="
py -3 -c "pass" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "pass" >nul 2>nul && set "PY=python"

if not defined ANIME_HUB_PORTA set "ANIME_HUB_PORTA=8765"

echo Encerrando o Anime Hub...
if defined PY (
  %PY% -c "import urllib.request;r=urllib.request.Request('http://127.0.0.1:%ANIME_HUB_PORTA%/api/encerrar',data=b'{}',headers={'Content-Type':'application/json'});print(urllib.request.urlopen(r,timeout=4).read().decode())" >nul 2>nul
  if not errorlevel 1 (
    echo Servidor encerrado pelo proprio site.
    goto fim
  )
)

if not exist "data\servidor.pid" (
  echo O Anime Hub nao esta rodando por este atalho.
  goto fim
)
set /p PID=<"data\servidor.pid"
echo Encerrando o processo %PID%...
taskkill /F /PID %PID% >nul 2>nul
if errorlevel 1 (
  echo Nao consegui encerrar o PID %PID%. Ele talvez ja tenha saido.
) else (
  echo Anime Hub encerrado.
)

:fim
del /q "data\servidor.pid" >nul 2>nul
ping -n 3 127.0.0.1 >nul 2>nul
