@echo off
chcp 65001 >nul
echo ========================================
echo    GERANDO EXECUTÁVEL - Macro Clicker
echo ========================================
echo.

REM Verifica se Python está instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python não encontrado!
    echo Por favor, instale o Python 3.7 ou superior.
    pause
    exit /b 1
)

REM Verifica se PyInstaller está instalado
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [INFO] PyInstaller não encontrado. Instalando...
    pip install pyinstaller
    echo.
)

echo [INFO] Gerando executável...
echo [INFO] Isso pode levar alguns minutos...
echo.

python build_exe.py

if errorlevel 1 (
    echo.
    echo [ERRO] Falha ao gerar executável!
    echo Verifique as mensagens de erro acima.
    pause
    exit /b 1
)

echo.
echo ========================================
echo    PROCESSO CONCLUÍDO!
echo ========================================
echo.
echo O executável está em: dist\MacroClicker.exe
echo.
echo Você pode copiar este arquivo para qualquer lugar
echo e executá-lo sem precisar do Python instalado!
echo.
pause
