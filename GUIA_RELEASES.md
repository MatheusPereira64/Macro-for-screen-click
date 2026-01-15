# 📦 Guia de Releases - Sistema de Atualização Automática

Este guia explica como criar releases no GitHub que funcionem corretamente com o sistema de atualização automática do Macro Clicker.

## 🎯 Como o Sistema Funciona

O sistema de atualização:
1. Busca a última release usando a API do GitHub: `/releases/latest`
2. Extrai a versão do **tag_name** (removendo o prefixo 'v' se existir)
3. Compara com a versão atual em `auto_clicker/VERSION.txt`
4. Procura um arquivo `.exe` nos **assets** da release
5. Se houver atualização, mostra notificação e link para download

## ✅ Formato Correto de Tags/Releases

### **Formato de Versão (Semantic Versioning)**

Use o formato: `MAJOR.MINOR.PATCH`

**Exemplos válidos:**
- `1.0.0` ✅
- `1.0.1` ✅
- `1.1.0` ✅
- `2.0.0` ✅
- `v1.0.0` ✅ (o sistema remove o 'v' automaticamente)
- `v1.2.3` ✅

**Exemplos inválidos:**
- `1.0` ❌ (falta o patch)
- `v1.0-beta` ❌ (caracteres especiais)
- `1.0.0.1` ❌ (muitos números)

### **Como Criar uma Release no GitHub**

#### Passo 1: Atualizar o VERSION.txt

Antes de criar a release, atualize o arquivo de versão:

```bash
# Edite o arquivo
auto_clicker/VERSION.txt
```

Coloque a nova versão, por exemplo:
```
1.0.1
```

#### Passo 2: Gerar o Executável

```bash
cd auto_clicker
build_exe.bat
```

Isso gerará o `MacroClicker.exe` em `executables/`

#### Passo 3: Criar a Release no GitHub

1. Acesse: https://github.com/MatheusPereira64/Auto-macro-for-screen-position/releases/new

2. **Tag version:**
   - Digite a versão no formato: `1.0.1` ou `v1.0.1`
   - **IMPORTANTE:** Deve corresponder ao `VERSION.txt`
   - Se não existir a tag, o GitHub criará automaticamente

3. **Release title:**
   - Exemplo: `v1.0.1 - Correções e Melhorias`
   - Ou simplesmente: `v1.0.1`

4. **Description:**
   - Descreva as mudanças desta versão
   - Exemplo:
   ```
   ## 🎉 Novidades
   - Botões de atualização reposicionados
   - Melhor tratamento de erros
   - Correções de bugs
   
   ## 📥 Download
   Baixe o arquivo `MacroClicker.exe` abaixo.
   ```

5. **Attach binaries:**
   - Clique em **"Attach binaries by dropping them here or selecting them"**
   - Selecione o arquivo: `executables/MacroClicker.exe`
   - **IMPORTANTE:** O arquivo DEVE ter extensão `.exe` para ser detectado automaticamente

6. **Publicar:**
   - Marque como **"Set as the latest release"** (se for a versão mais recente)
   - Clique em **"Publish release"**

## 📋 Checklist para Cada Release

- [ ] Atualizar `auto_clicker/VERSION.txt` com a nova versão
- [ ] Gerar novo executável com `build_exe.bat`
- [ ] Testar o executável antes de publicar
- [ ] Criar tag no formato `1.0.1` ou `v1.0.1`
- [ ] Anexar o arquivo `MacroClicker.exe` na release`
- [ ] Marcar como "latest release" se for a versão mais recente
- [ ] Adicionar descrição das mudanças

## 🔍 Como o Sistema Detecta Atualizações

### Comparação de Versões

O sistema compara versões usando **Semantic Versioning**:

```
Versão atual: 1.0.0
Release no GitHub: 1.0.1
Resultado: ✅ Atualização disponível (1.0.1 > 1.0.0)

Versão atual: 1.0.1
Release no GitHub: 1.0.0
Resultado: ❌ Já está atualizado (1.0.1 > 1.0.0)

Versão atual: 1.0.0
Release no GitHub: 1.0.0
Resultado: ✅ Já está atualizado (1.0.0 == 1.0.0)
```

### Busca do Arquivo .exe

O sistema procura nos **assets** da release por um arquivo que termine com `.exe`:

```python
# Código atual
for asset in data.get('assets', []):
    if asset['name'].endswith('.exe'):
        download_url = asset['browser_download_url']
        break
```

**Recomendação:** Nomeie o arquivo como `MacroClicker.exe` para consistência.

## ⚠️ Problemas Comuns

### 1. "Nenhuma release encontrada" (404)

**Causa:** Não há releases publicadas no repositório.

**Solução:** Crie a primeira release seguindo os passos acima.

### 2. "Você está usando a versão mais recente" (mas deveria ter atualização)

**Causa:** A tag da release não corresponde ao formato esperado ou a versão não é maior.

**Solução:**
- Verifique se a tag está no formato `1.0.1` ou `v1.0.1`
- Verifique se a versão da release é realmente maior que a atual
- Certifique-se de que a release está marcada como "latest"

### 3. "Erro ao verificar atualizações"

**Causa:** Problema de conexão ou API do GitHub.

**Solução:**
- Verifique sua conexão com a internet
- Aguarde alguns minutos e tente novamente
- Verifique se o repositório é público e acessível

### 4. Arquivo .exe não encontrado na release

**Causa:** O arquivo não foi anexado como asset na release.

**Solução:**
- Certifique-se de anexar o arquivo `.exe` na release
- O arquivo deve estar nos "assets" da release, não apenas no código

## 📝 Exemplo Completo

### Versão 1.0.1

1. **Atualizar VERSION.txt:**
   ```
   1.0.1
   ```

2. **Gerar executável:**
   ```bash
   cd auto_clicker
   build_exe.bat
   ```

3. **Criar release no GitHub:**
   - Tag: `v1.0.1`
   - Title: `v1.0.1 - Melhorias na Interface`
   - Description: `Correções e melhorias na interface do usuário`
   - Attach: `executables/MacroClicker.exe`
   - ✅ Set as latest release
   - Publish

4. **Resultado:**
   - Usuários com versão 1.0.0 verão notificação de atualização
   - Ao clicar, serão redirecionados para a release
   - Podem baixar o novo `MacroClicker.exe`

## 🔗 Links Úteis

- API do GitHub Releases: https://api.github.com/repos/MatheusPereira64/Auto-macro-for-screen-position/releases/latest
- Criar Release: https://github.com/MatheusPereira64/Auto-macro-for-screen-position/releases/new
- Semantic Versioning: https://semver.org/
