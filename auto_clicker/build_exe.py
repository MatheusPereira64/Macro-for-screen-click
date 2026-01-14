"""
Script para gerar executável (.exe) do Macro Clicker
Execute: python build_exe.py
"""

import subprocess
import os
import sys

def main():
    print("="*60)
    print("  GERANDO EXECUTÁVEL - Macro Clicker")
    print("="*60)
    print()
    
    # Verifica se PyInstaller está instalado
    try:
        import PyInstaller
        print("✅ PyInstaller encontrado")
    except ImportError:
        print("❌ PyInstaller não encontrado. Instalando...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        print("✅ PyInstaller instalado")
    
    print()
    print("🔨 Iniciando build...")
    print()
    
    # Diretório atual
    current_dir = os.path.dirname(os.path.abspath(__file__))
    spec_file = os.path.join(current_dir, "MacroClicker.spec")
    
    # Usa o arquivo .spec se existir, senão usa comandos diretos
    if os.path.exists(spec_file):
        print("📄 Usando arquivo MacroClicker.spec...")
        subprocess.check_call([sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", spec_file])
    else:
        print("⚠️ Arquivo .spec não encontrado, usando configuração padrão...")
        subprocess.check_call([
            sys.executable, "-m", "PyInstaller",
            "--name=MacroClicker",
            "--onefile",
            "--windowed",
            "--hidden-import=keyboard",
            "--hidden-import=pyautogui",
            "--hidden-import=tkinter",
            "--hidden-import=threading",
            "--collect-all=keyboard",
            "--collect-all=pyautogui",
            "--clean",
            "--noconfirm",
            "macro_gui.py"
        ])
    
    print()
    print("="*60)
    print("✅ Executável gerado com sucesso!")
    print("="*60)
    print()
    exe_path = os.path.join(current_dir, "dist", "MacroClicker.exe")
    print(f"📁 Localização: {exe_path}")
    print()
    print("💡 Você pode copiar o arquivo .exe para qualquer lugar")
    print("   e executá-lo sem precisar do Python instalado!")
    print()
    
    # Pergunta se quer abrir a pasta
    try:
        import platform
        if platform.system() == "Windows":
            resposta = input("Deseja abrir a pasta do executável? (s/n): ").lower()
            if resposta == 's':
                os.startfile(os.path.join(current_dir, "dist"))
    except:
        pass

if __name__ == "__main__":
    main()
