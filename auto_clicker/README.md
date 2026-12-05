# 🎮 Macro Script for Character Selection

Script de automação para cliques rápidos em posições específicas da tela.

## 📦 Instalação

1. Certifique-se de ter o Python instalado
2. Abra o terminal nesta pasta e execute:

```bash
pip install -r requirements.txt
```

## 🚀 Como Usar

### 📦 Método 1: Executável (.exe) - RECOMENDADO

**Para gerar um executável standalone:**

1. Execute o script de build:

   ```bash
   build_exe.bat
   ```

   Ou:

   ```bash
   python build_exe.py
   ```

2. O executável será gerado em `dist/MacroClicker.exe`

3. Você pode copiar este arquivo para qualquer lugar e executá-lo sem precisar do Python!

**Para mais detalhes, consulte:** `GUIA_BUILD.md`

### 🖥️ Método 2: Interface Gráfica (Python)

Execute a interface gráfica para configurar tudo visualmente:

```bash
python macro_gui.py
```

Ou use o arquivo `iniciar.bat` (duplo clique no Windows).

**Recursos da GUI:**
- ✅ Captura de posição do mouse em tempo real
- ✅ Tecla de ativação gravada (clique no campo e pressione a tecla)
- ✅ Ajuste do número de cliques, do intervalo entre disparos e do botão (esquerdo/direito/meio)
- ✅ Botão de teste para verificar antes de usar
- ✅ Botões liga/desliga com status ao vivo
- ✅ Perfis de macro: vários conjuntos de configurações com nome, salvos automaticamente

**Como usar a GUI:**
1. Clique em **"◎ Capturar"**
2. Mova o mouse até a posição desejada (X e Y acompanham em tempo real)
3. Pressione **ESPAÇO** para capturar ou **ESC** para cancelar (iniciar o macro ou o movimento antes de confirmar também cancela a captura)
4. Clique no campo **Tecla** e pressione a tecla desejada; ajuste cliques, intervalo e botão
5. Clique em **"Testar clique"** para verificar
6. Clique em **"▶ Iniciar macro"** para começar
7. Segure a tecla configurada para clicar na posição; **"■ Parar macro"** encerra

### 📝 Método 3: Script de Linha de Comando

#### Passo 1: Descobrir a Posição

Execute o script auxiliar para descobrir as coordenadas:

```bash
python get_mouse_position.py
```

Mova o mouse até a área desejada e anote os valores X e Y.

#### Passo 2: Configurar o Script

Abra o arquivo `macro_clicker.py` e altere as configurações:

```python
TARGET_X = 960   # Coordenada X (horizontal)
TARGET_Y = 540   # Coordenada Y (vertical)
HOTKEY = 'f1'    # Tecla para ativar
NUM_CLICKS = 1   # Número de cliques
```

#### Passo 3: Executar

```bash
python macro_clicker.py
```

- Pressione **F1** (ou a tecla configurada) para clicar na posição
- Pressione **ESC** para sair do script

## ⚠️ Segurança

- **Failsafe ativo**: leve o mouse até **qualquer canto da tela principal** para parar em emergência (a parada acontece na próxima ação do macro)
- O script usa `pyautogui.FAILSAFE = True` por padrão

## 🎯 Dicas

- Para cliques mais rápidos em sequência, aumente `NUM_CLICKS`
- Para jogos, você pode precisar executar como **Administrador**
- Use o botão "Testar clique" na GUI antes de iniciar o macro
- A GUI permite capturar a posição do mouse sem precisar anotar coordenadas manualmente

## 📁 Arquivos

| Arquivo | Descrição |
|---------|-----------|
| `macro_gui.py` | **Interface gráfica** - Recomendado para uso |
| `click_macro.py` | Loop do macro de clique usado pela interface |
| `mouse_mover.py` / `mouse_backend.py` | Movimento automático do mouse |
| `settings.py` | Modelo de configurações e validação dos campos |
| `profiles.py` | Perfis de macro e sua persistência (`profiles.json`) |
| `desktop_folder.py` | Localiza a Área de Trabalho no Windows (API do Shell, registro, OneDrive) |
| `hotkeys.py` | Gravação e formatação da tecla de ativação |
| `updater.py` | Verificação e instalação de atualizações |
| `ui_theme.py` / `mascot.py` | Tema visual, componentes e mascote |
| `tests/` | Testes unitários: `python -m unittest discover -s tests` |
| `tests/gui_smoke.py` | Teste da interface real (move o mouse e clica): `python tests/gui_smoke.py` |
| `tests/bench_ui.py` | Benchmark do mascote e da CPU do app: `python tests/bench_ui.py` |
| `macro_clicker.py` | Script de linha de comando do macro |
| `get_mouse_position.py` | Utilitário para capturar coordenadas (modo terminal) |
| `build_exe.py` | Script Python para gerar executável |
| `build_exe.bat` | Atalho Windows para gerar executável |
| `MacroClicker.spec` | Configuração do PyInstaller |
| `GUIA_BUILD.md` | Guia detalhado para gerar executável |
| `requirements.txt` | Dependências Python |
| `iniciar.bat` | Atalho para iniciar a GUI |
| `criar_atalho_desktop.py` / `.bat` | Cria um atalho do executável na Área de Trabalho real (inclusive no OneDrive) |