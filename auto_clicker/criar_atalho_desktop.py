"""
Script para criar atalho na área de trabalho
Execute este script uma vez para criar o atalho
"""

import os
import sys
from pathlib import Path

from desktop_folder import desktop_dir

try:
    import win32com.client
    HAS_WIN32COM = True
except ImportError:
    HAS_WIN32COM = False

def criar_atalho_desktop():
    """Cria um atalho do MacroClicker na área de trabalho"""
    
    # Caminho do executável
    script_dir = Path(__file__).parent.absolute()
    exe_path = script_dir / "dist" / "MacroClicker.exe"
    
    # Se não encontrar em dist/, tenta na pasta executables/
    if not exe_path.exists():
        project_root = script_dir.parent
        exe_path = project_root / "executables" / "MacroClicker.exe"
    
    if not exe_path.exists():
        print("❌ Executável não encontrado!")
        print(f"   Procurando em: {exe_path}")
        return False
    
    # Caminho da área de trabalho (considera o OneDrive / pasta redirecionada)
    desktop = desktop_dir()
    
    # Caminho do atalho
    shortcut_path = desktop / "MacroClicker.lnk"
    
    if HAS_WIN32COM:
        # Método 1: Usando win32com (requer pywin32)
        try:
            shell = win32com.client.Dispatch("WScript.Shell")
            shortcut = shell.CreateShortCut(str(shortcut_path))
            shortcut.Targetpath = str(exe_path)
            shortcut.WorkingDirectory = str(exe_path.parent)
            shortcut.IconLocation = str(exe_path)  # Usa o ícone do próprio .exe
            shortcut.save()
            print(f"✅ Atalho criado com sucesso!")
            print(f"   Localização: {shortcut_path}")
            return True
        except Exception as e:
            print(f"❌ Erro ao criar atalho: {e}")
            return False
    else:
        # Método 2: Usando PowerShell (não requer bibliotecas extras)
        try:
            ps_script = f"""
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("{shortcut_path}")
$Shortcut.TargetPath = "{exe_path}"
$Shortcut.WorkingDirectory = "{exe_path.parent}"
$Shortcut.IconLocation = "{exe_path}"
$Shortcut.Save()
"""
            import subprocess
            result = subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                print(f"✅ Atalho criado com sucesso!")
                print(f"   Localização: {shortcut_path}")
                return True
            else:
                print(f"❌ Erro ao criar atalho: {result.stderr}")
                return False
        except Exception as e:
            print(f"❌ Erro ao criar atalho: {e}")
            return False

def main():
    print("="*50)
    print("  Criar Atalho na Área de Trabalho")
    print("="*50)
    print()
    
    if criar_atalho_desktop():
        print()
        print("💡 Agora você pode executar o MacroClicker")
        print("   diretamente da área de trabalho!")
    else:
        print()
        print("💡 Dica: Você pode criar o atalho manualmente:")
        print("   1. Clique com botão direito na área de trabalho")
        print("   2. Novo > Atalho")
        print("   3. Navegue até o MacroClicker.exe")
        print("   4. Nomeie como 'MacroClicker'")

if __name__ == "__main__":
    main()
