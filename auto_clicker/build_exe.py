"""
Script para gerar executável (.exe) do Macro Clicker
Execute: python build_exe.py
"""

import subprocess
import os
import sys

def convert_png_to_ico(png_path, ico_path=None):
    """Converte PNG para ICO usando Pillow (PIL)"""
    try:
        from PIL import Image
        
        if ico_path is None:
            ico_path = png_path.replace('.png', '.ico')
        
        # Abre a imagem PNG
        img = Image.open(png_path)
        
        # Salva como ICO com múltiplos tamanhos
        img.save(ico_path, format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        
        print(f"✅ Ícone convertido: {ico_path}")
        return ico_path
    except ImportError:
        print("⚠️ Pillow não instalado. Tentando usar PNG diretamente...")
        # PyInstaller pode aceitar PNG em algumas versões
        return png_path
    except Exception as e:
        print(f"⚠️ Erro ao converter ícone: {e}. Usando PNG diretamente...")
        return png_path

def update_spec_icon(spec_file, icon_path):
    """Atualiza o arquivo .spec para usar o ícone correto"""
    try:
        if os.path.exists(spec_file):
            with open(spec_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Atualiza a linha do ícone
            import re
            # Procura por icon=... e substitui
            pattern = r"icon=['\"].*?['\"]"
            replacement = f"icon='{icon_path}'"
            # lambda: o caminho entra literalmente (barras invertidas do Windows
            # não são interpretadas como escapes pelo re.sub)
            new_content = re.sub(pattern, lambda _m: replacement, content)
            
            if new_content != content:
                with open(spec_file, 'w', encoding='utf-8') as f:
                    f.write(new_content)
    except Exception as e:
        print(f"⚠️ Não foi possível atualizar .spec: {e}")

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
    
    # Verifica e converte ícone se necessário
    png_icon = os.path.join(current_dir, "Imgs", "icon_macro_clicker.png")
    ico_icon = os.path.join(current_dir, "Imgs", "icon_macro_clicker.ico")
    icon_to_use = None
    
    if os.path.exists(png_icon):
        if not os.path.exists(ico_icon):
            print("🖼️ Convertendo ícone PNG para ICO...")
            try:
                # Tenta instalar Pillow se não estiver instalado
                try:
                    import PIL
                except ImportError:
                    print("📦 Instalando Pillow para conversão de ícone...")
                    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "--quiet"])
                
                icon_to_use = convert_png_to_ico(png_icon, ico_icon)
                
                # Atualiza o .spec para usar ICO
                if os.path.exists(ico_icon):
                    print("✅ Ícone ICO criado e será usado no executável")
                    update_spec_icon(spec_file, "Imgs/icon_macro_clicker.ico")
                    icon_to_use = ico_icon
                else:
                    icon_to_use = png_icon
            except Exception as e:
                print(f"⚠️ Não foi possível converter ícone: {e}")
                print("   Usando PNG diretamente...")
                icon_to_use = png_icon
        else:
            print("✅ Ícone ICO já existe")
            icon_to_use = ico_icon
            update_spec_icon(spec_file, "Imgs/icon_macro_clicker.ico")
    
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
            "--noupx",  # igual ao .spec: sem UPX (menos alertas falsos de antivírus)
            # Sem estes arquivos o app mostra a versão 1.0.0 (e o atualizador
            # acharia que sempre há versão nova) e fica sem ícone
            f"--add-data=VERSION.txt{os.pathsep}.",
            f"--add-data=Imgs/icon_macro_clicker.png{os.pathsep}Imgs",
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
    
    # Copia para a pasta executables na raiz do projeto
    try:
        # current_dir está em auto_clicker, então volta dois níveis para a raiz
        project_root = os.path.dirname(current_dir)
        executables_dir = os.path.join(project_root, "executables")
        executables_path = os.path.join(executables_dir, "MacroClicker.exe")
        
        # Cria pasta executables se não existir
        if not os.path.exists(executables_dir):
            os.makedirs(executables_dir)
        
        # Copia o executável
        import shutil
        shutil.copy2(exe_path, executables_path)
        print(f"📦 Copiado para: {executables_path}")
        print("   (Disponível para download no repositório)")
    except Exception as e:
        print(f"⚠️ Não foi possível copiar para executables/: {e}")
    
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
