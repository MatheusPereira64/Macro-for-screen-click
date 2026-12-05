# 🔨 Guia para Gerar Executável (.exe)

Este guia explica como gerar um executável standalone do Macro Clicker que pode ser executado sem precisar instalar Python.

## 📋 Pré-requisitos

1. Python 3.11 ou 3.12 instalado, no Windows 10/11 64 bits (versões testadas)
2. Acesso à internet (para baixar dependências)

## 🚀 Método Rápido (Windows)

### Opção 1: Usando o script automatizado

1. Abra a pasta `auto_clicker`
2. Dê duplo clique em `build_exe.bat`
3. Aguarde o processo terminar
4. O executável estará em `dist/MacroClicker.exe`

### Opção 2: Manual via terminal

```bash
cd auto_clicker
pip install pyinstaller
pyinstaller MacroClicker.spec
```

## 📝 Método Detalhado

### Passo 1: Instalar dependências

```bash
cd auto_clicker
pip install -r requirements.txt
```

### Passo 2: Gerar o executável

**Usando o arquivo .spec (recomendado):**
```bash
pyinstaller MacroClicker.spec
```

**Ou usando o script Python:**
```bash
python build_exe.py
```

**Ou usando PyInstaller diretamente:**
```bash
pyinstaller --name=MacroClicker --onefile --windowed --add-data "VERSION.txt;." --add-data "Imgs/icon_macro_clicker.png;Imgs" macro_gui.py
```

> ⚠️ Os `--add-data` são obrigatórios: sem o `VERSION.txt` o app se identifica como versão 1.0.0 e o verificador de atualizações sempre oferece uma "nova versão". (No Linux/macOS use `:` no lugar de `;`.)

### Passo 3: Localizar o executável

Após o build, o executável estará em:
```
auto_clicker/dist/MacroClicker.exe
```

## 📦 Distribuir o Executável

1. Copie apenas o arquivo `MacroClicker.exe` da pasta `dist/`
2. Você pode compartilhar este arquivo com qualquer pessoa
3. **Não é necessário** enviar outros arquivos ou instalar Python

## ⚠️ Avisos Importantes

- O executável pode ser detectado como vírus por alguns antivírus (falso positivo comum com PyInstaller)
- O arquivo `.exe` será grande (~50-100MB) pois inclui o Python e todas as dependências
- O executável só funciona no Windows. Para Linux/Mac, use o código fonte

## 🐛 Solução de Problemas

### Erro: "PyInstaller não encontrado"
```bash
pip install pyinstaller
```

### Erro: "Módulo não encontrado"
Certifique-se de que todas as dependências estão instaladas:
```bash
pip install -r requirements.txt
```

### Executável não abre
- Execute como Administrador
- Verifique se o antivírus não bloqueou o arquivo
- Tente gerar novamente com `--clean`:
  ```bash
  pyinstaller --clean MacroClicker.spec
  ```

### Executável muito grande
Isso é normal. O PyInstaller inclui o Python inteiro. Para reduzir:
- Use `--onefile` (já está no .spec)
- Remova imports não utilizados
- Use UPX (já configurado no .spec)

## 🎯 Próximos Passos

Após gerar o executável:
1. Teste em uma máquina sem Python instalado
2. Adicione o `.exe` ao repositório GitHub nas Releases
3. Crie um arquivo ZIP para facilitar o download
