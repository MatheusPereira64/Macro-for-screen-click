@echo off
chcp 65001 >nul
echo ========================================
echo    Criar Atalho na Area de Trabalho
echo ========================================
echo.

python criar_atalho_desktop.py

if errorlevel 1 (
    echo.
    echo [ERRO] Nao foi possivel criar o atalho.
    echo.
    echo Voce pode criar manualmente:
    echo 1. Clique com botao direito na area de trabalho
    echo 2. Novo ^> Atalho
    echo 3. Navegue ate o MacroClicker.exe
    echo 4. Nomeie como MacroClicker
    echo.
)

pause
