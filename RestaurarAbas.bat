@echo off
rem Restaurar Abas - lancador para Windows
rem Autor: Apio Carniello e Silva - Marion
rem Versao: 1.0.1
rem Verifica se o Python esta instalado e abre o programa sem janela de console.

setlocal
cd /d "%~dp0"

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0restaurar-abas.py"
    exit /b 0
)

where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw "%~dp0restaurar-abas.py"
    exit /b 0
)

where python >nul 2>nul
if %errorlevel%==0 (
    python "%~dp0restaurar-abas.py"
    exit /b 0
)

echo.
echo  O Python nao foi encontrado neste computador.
echo.
echo  O Restaurar Abas precisa do Python 3 para funcionar.
echo  Baixe e instale a versao mais recente em:
echo.
echo      https://www.python.org/downloads/
echo.
echo  Durante a instalacao, marque a opcao "Add python.exe to PATH".
echo  Depois disso, execute este arquivo novamente.
echo.
pause
