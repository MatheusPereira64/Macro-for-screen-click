# 📥 Guia de Instalação Completo - Macro Clicker

Este guia vai te ajudar passo a passo desde o download até o uso do Macro Clicker.

## 🎯 Escolha seu método de instalação:

### ✅ **Método 1: Executável (.exe) - MAIS FÁCIL** ⭐ RECOMENDADO
**Ideal para:** Usuários que querem usar rapidamente sem instalar nada

### ✅ **Método 2: Python + Código Fonte**
**Ideal para:** Usuários que já têm Python ou querem modificar o código

---

## 📦 MÉTODO 1: Executável (.exe) - Recomendado

### Passo 1: Baixar o Executável

1. Acesse: https://github.com/MatheusPereira64/Macro-for-screen-click/releases
2. Procure pela seção **"Assets"** ou **"Arquivos"**
3. Clique em **`MacroClicker.exe`** para baixar
   - Ou baixe o arquivo ZIP se disponível
4. O arquivo será baixado para sua pasta de Downloads

### Passo 2: Executar o Programa

#### Opção A: Primeira execução (Windows pode bloquear)

1. Navegue até sua pasta de **Downloads**
2. Localize o arquivo `MacroClicker.exe`
3. Clique com o botão direito → **"Executar como administrador"** (recomendado)
   - Ou dê duplo clique
4. Se aparecer o aviso **"Windows protegeu seu PC"**:
   - Clique em **"Mais informações"**
   - Depois em **"Executar mesmo assim"**
5. Se seu antivírus bloquear:
   - Adicione o arquivo às **exceções do antivírus**
   - Este é um **falso positivo** comum com programas Python compilados

#### Opção B: Executar de qualquer lugar

1. Crie uma pasta (ex: `C:\Programas\MacroClicker`)
2. Copie o `MacroClicker.exe` para essa pasta
3. Dê duplo clique para executar

### Passo 3: Usar o Programa

1. A janela do Macro Clicker vai abrir
2. Siga as instruções na tela para configurar
3. **Pronto!** Não precisa instalar mais nada

---

## 🐍 MÉTODO 2: Python + Código Fonte

### Pré-requisito: Instalar Python (se não tiver)

#### Como verificar se já tem Python:

1. Pressione `Windows + R`
2. Digite `cmd` e pressione Enter
3. Digite: `python --version`
4. Se aparecer algo como `Python 3.x.x`, você já tem! Pule para o próximo passo.
5. Se aparecer erro, continue abaixo.

#### Instalar Python:

1. Acesse: https://www.python.org/downloads/
2. Clique em **"Download Python"** (versão mais recente)
3. Execute o instalador baixado
4. **IMPORTANTE:** Marque a opção **"Add Python to PATH"**
5. Clique em **"Install Now"**
6. Aguarde a instalação terminar
7. Feche e abra um novo terminal para testar

### Passo 1: Baixar o Código Fonte

#### Opção A: Download ZIP (mais fácil)

1. Acesse: https://github.com/MatheusPereira64/Macro-for-screen-click
2. Clique no botão verde **"Code"** (ou **"Código"**)
3. Selecione **"Download ZIP"**
4. Extraia o ZIP para uma pasta (ex: `C:\Projetos\`)
5. Você terá uma pasta chamada `Macro-for-screen-click-main`

#### Opção B: Usando Git (para usuários avançados)

```bash
git clone https://github.com/MatheusPereira64/Macro-for-screen-click.git
cd Macro-for-screen-click
```

### Passo 2: Instalar Dependências

1. Abra o terminal/PowerShell na pasta do projeto:
   - Navegue até a pasta no Windows Explorer
   - Clique com botão direito na pasta `auto_clicker`
   - Selecione **"Abrir no Terminal"** ou **"Abrir no PowerShell"**
   
   Ou manualmente:
   - Pressione `Windows + R`
   - Digite `cmd` e pressione Enter
   - Digite: `cd C:\caminho\para\Macro-for-screen-click\auto_clicker`
   - (Substitua pelo caminho real da sua pasta)

2. Instale as dependências:

   ```bash
   pip install -r requirements.txt
   ```

3. Aguarde até que todos os pacotes sejam instalados

### Passo 3: Executar o Programa

#### Opção A: Usando o arquivo .bat (Windows - mais fácil)

1. Navegue até a pasta `auto_clicker`
2. Dê duplo clique em `iniciar.bat`
3. O programa vai abrir automaticamente

#### Opção B: Usando o terminal

1. Abra o terminal na pasta `auto_clicker`
2. Execute:

   ```bash
   python macro_gui.py
   ```

### Passo 4: Usar o Programa

1. A interface gráfica vai abrir
2. Configure suas preferências
3. Pronto para usar!

---

## 🎮 Como Usar o Macro Clicker

Após instalar (qualquer método):

### 1. Capturar Posição

1. Clique em **"◎ Capturar"** (ao lado dos campos X e Y)
2. Mova o mouse até onde você quer que o clique aconteça — os campos X e Y acompanham o mouse em tempo real
3. Pressione **ESPAÇO** para confirmar (ou **ESC** para cancelar e manter a posição anterior)
4. Se você iniciar o macro ou o movimento antes de confirmar, a captura é cancelada e a posição anterior é mantida — só vale a posição confirmada com **ESPAÇO**

### 2. Configurar

- **Tecla:** clique no campo e **pressione a tecla** desejada (ex.: F6, ou uma combinação como Ctrl + F6). Não é preciso digitar o nome da tecla
- **Cliques:** quantos cliques por disparo (1 a 100)
- **Intervalo (s):** pausa entre os disparos enquanto a tecla estiver pressionada (padrão 0,08 s; de 0,02 a 60 s)
- **Botão:** Esquerdo, Direito ou Meio

As configurações são salvas automaticamente e restauradas na próxima vez que o programa abrir.

### Perfis (opcional)

Use perfis para guardar configurações diferentes (por exemplo, uma por jogo):

1. Clique em **"+ Novo"** ao lado do seletor **Perfil** e dê um nome
2. Configure posição, tecla, cliques, intervalo e movimento normalmente
3. Para alternar, escolha o perfil no seletor — as alterações do perfil atual são gravadas antes da troca
4. Em **"Gerenciar"** você pode salvar/descartar alterações, renomear, duplicar ou excluir o perfil
5. Enquanto o macro ou o movimento estiver rodando, o perfil fica travado (etiqueta **Em uso**): pare-os para editar, trocar ou gerenciar perfis

### 3. Testar

1. Clique em **"Testar clique"**
2. Veja se o mouse vai para a posição correta e clica (o resultado aparece na linha de avisos, no rodapé)

### 4. Iniciar

1. Clique em **"▶ Iniciar macro"** — a etiqueta do cartão fica verde ("Ativo")
2. Segure a tecla configurada para clicar na posição
3. Clique em **"■ Parar macro"** quando terminar

Se algum campo estiver inválido, ele fica com a borda vermelha e o motivo aparece no rodapé.

---

## ❓ Problemas Comuns e Soluções

### "Python não é reconhecido como comando"

**Solução:**
1. Reinstale o Python
2. Durante a instalação, marque **"Add Python to PATH"**
3. Reinicie o computador

### "pip não é reconhecido"

**Solução:**
1. Tente: `python -m pip install -r requirements.txt`
2. Ou reinstale Python marcando "Add Python to PATH"

### Antivírus bloqueando o .exe

**Solução:**
1. Isso é um falso positivo comum
2. Adicione o arquivo às exceções do seu antivírus
3. Ou desative temporariamente o antivírus para testar

### "Não tem executável nas Releases"

**Solução:**
- Use o Método 2 (Python + Código Fonte)
- Ou gere seu próprio executável usando `build_exe.bat`

### Programa não clica no jogo

**Solução:**
1. Execute como **Administrador** (botão direito → Executar como administrador)
2. Alguns jogos bloqueiam automação por segurança

### Programa não abre

**Solução:**
1. Verifique se tem todas as dependências instaladas
2. Execute no terminal para ver mensagens de erro:
   ```bash
   python macro_gui.py
   ```
3. Certifique-se de estar na pasta `auto_clicker`

---

## 📞 Precisa de Ajuda?

- Abra uma **Issue** no GitHub
- Verifique a documentação em `README.md`
- Leia o guia de build em `GUIA_BUILD.md` se quiser gerar executável

---

## ✅ Checklist de Instalação

Para usuários de executável (.exe):
- [ ] Baixei o `MacroClicker.exe`
- [ ] Executei o arquivo (mesmo com avisos do Windows)
- [ ] Configurei o antivírus se necessário
- [ ] Programa abriu com sucesso

Para usuários de código fonte:
- [ ] Instalei Python 3.11 ou 3.12
- [ ] Baixei o código fonte
- [ ] Instalei as dependências (`pip install -r requirements.txt`)
- [ ] Executei o programa (`python macro_gui.py` ou `iniciar.bat`)
- [ ] Programa abriu com sucesso

---

**Bom uso! 🎮**
