# 📦 Guia de Releases - Sistema de Atualização Automática

Este guia explica como publicar uma nova versão de forma que o sistema de atualização automática do Macro Clicker a encontre.

## 🎯 Como o Sistema Funciona

O atualizador (`auto_clicker/updater.py`) **não usa GitHub Releases**. Ele lê arquivos diretamente da branch `main`:

1. Ao abrir (após ~2,5 s) ou ao clicar em **"Verificar atualizações"**, o app baixa
   `https://raw.githubusercontent.com/MatheusPereira64/Macro-for-screen-click/main/auto_clicker/VERSION.txt`
2. Compara com a versão embutida no próprio app (o `VERSION.txt` usado no build)
3. Se a versão publicada for maior, o link do rodapé vira **"↑ Atualizar para vX"**
4. No executável, ao confirmar, baixa
   `https://github.com/MatheusPereira64/Macro-for-screen-click/raw/main/executables/MacroClicker.exe`,
   confere se é um executável válido (cabeçalho `MZ`, tamanho mínimo), renomeia o atual para
   `MacroClicker_backup_<versão antiga>.exe` e coloca o novo no lugar
5. Rodando pelo código-fonte, apenas abre a página do projeto no navegador

**Consequência:** publicar uma versão = enviar para a `main`, **no mesmo commit**, o `auto_clicker/VERSION.txt` atualizado e o `executables/MacroClicker.exe` gerado com ele.

## ✅ Formato de Versão

Use `MAJOR.MINOR.PATCH` (ex.: `1.2.0`). A comparação é numérica, parte por parte:

- `1.10.0` > `1.9.9` ✅
- `1.2` é igual a `1.2.0`
- Um `v` no início é aceito (`v1.2.0`), mas prefira só os números no `VERSION.txt`

## 🪟 Validação no Windows (antes de publicar)

Faça em um Windows 10 **e** em um Windows 11 (64 bits), com Python 3.11 ou 3.12. **Não altere o `VERSION.txt` nem o `executables/MacroClicker.exe` antes de tudo passar.**

```bat
git clone https://github.com/MatheusPereira64/Macro-for-screen-click.git
cd Macro-for-screen-click\auto_clicker
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m unittest discover -s tests
python tests\gui_smoke.py
```

- `unittest`: deve terminar com `OK` (no Windows com tela, nenhum teste deve ser pulado)
- `gui_smoke.py`: move e clica o mouse de verdade; deve terminar com todas as verificações passando (`22/22`) e código de saída 0

Gere um executável **candidato** sem substituir o publicado (o `build_exe.bat` copiaria para `executables/` automaticamente):

```bat
python -m PyInstaller --clean --noconfirm MacroClicker.spec
```

O candidato fica em `auto_clicker\dist\MacroClicker.exe`. Teste-o manualmente, incluindo: tecla segurada num jogo/app, captura com ESPAÇO/ESC com outra janela em foco, perfis, migração de um `settings.json` existente em `%LOCALAPPDATA%\MacroClicker`, atalho criado por `criar_atalho_desktop.bat` e removido por "Desinstalar" numa Área de Trabalho no OneDrive ("Backup de pastas" ativado), escala de tela 100/125/150%, segundo monitor e ícone/versão no cabeçalho.

## 🚀 Como Publicar uma Versão

### Passo 1: Atualizar o VERSION.txt

```
auto_clicker/VERSION.txt  ->  1.2.0
```

### Passo 2: Gerar o Executável (no Windows)

```bash
cd auto_clicker
build_exe.bat
```

O build usa o `MacroClicker.spec`, que embute o `VERSION.txt` e o ícone. O executável é copiado para `executables/MacroClicker.exe`.

> ⚠️ Gere o executável **depois** de alterar o `VERSION.txt`. Um executável sem o `VERSION.txt` embutido se identifica como 1.0.0 e sempre oferecerá uma "nova versão".

### Passo 3: Testar o Executável

Abra o `executables/MacroClicker.exe` e confira a versão no cabeçalho da janela.

### Passo 4: Publicar na `main`

```bash
git add auto_clicker/VERSION.txt executables/MacroClicker.exe
git commit -m "Versão 1.2.0"
git push origin main
```

A partir deste push, os usuários passam a ver a atualização.

### Passo 5 (opcional): Criar uma Release no GitHub

Útil para quem baixa manualmente (link "Releases" do README), mas **não é usada pelo atualizador**:
https://github.com/MatheusPereira64/Macro-for-screen-click/releases/new — anexe o `executables/MacroClicker.exe`.

## 📋 Checklist para Cada Release

- [ ] `auto_clicker/VERSION.txt` atualizado
- [ ] Executável gerado com `build_exe.bat` **depois** da mudança de versão
- [ ] Versão conferida no cabeçalho do executável
- [ ] `VERSION.txt` e `executables/MacroClicker.exe` no **mesmo commit** na `main`
- [ ] (Opcional) Release no GitHub com o `.exe` anexado

## ⚠️ Problemas Comuns

### O app sempre oferece uma "nova versão"

**Causa:** o executável foi gerado sem o `VERSION.txt` embutido (aparece "v1.0.0" no cabeçalho).

**Solução:** gere pelo `build_exe.bat` / `MacroClicker.spec`, ou inclua `--add-data` (veja `auto_clicker/GUIA_BUILD.md`).

### Usuários baixam a versão antiga marcada como nova

**Causa:** o `VERSION.txt` foi enviado sem o executável novo (ou antes dele).

**Solução:** envie os dois no mesmo commit.

### "Não foi possível verificar atualizações"

**Causa:** sem conexão, ou o repositório/arquivo não está acessível publicamente.

**Solução:** confira a conexão e se a URL do `VERSION.txt` acima abre no navegador.

### "O arquivo baixado não é um executável válido"

**Causa:** o `executables/MacroClicker.exe` da `main` não é um executável Windows completo (ex.: arquivo ausente e o GitHub devolveu uma página de erro).

**Solução:** confira se o `.exe` foi enviado corretamente.

## 🔗 Links Úteis

- VERSION.txt publicado: https://raw.githubusercontent.com/MatheusPereira64/Macro-for-screen-click/main/auto_clicker/VERSION.txt
- Executável publicado: https://github.com/MatheusPereira64/Macro-for-screen-click/raw/main/executables/MacroClicker.exe
- Criar Release (opcional): https://github.com/MatheusPereira64/Macro-for-screen-click/releases/new
- Semantic Versioning: https://semver.org/
