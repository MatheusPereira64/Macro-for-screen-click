# 🎮 Macro Script for Selection

Script de automação para cliques rápidos em posições específicas da tela, ideal para seleção rápida de personagens em jogos ou automação de tarefas repetitivas.

## 📦 Instalação

### Método Rápido - Executável (.exe) ⭐ RECOMENDADO

1. Execute o `MacroClicker.exe` da pasta [`executables/`](executables/) do repositório
   - Ou da seção [Releases do GitHub](https://github.com/MatheusPereira64/Macro-for-screen-click/releases)
2. Execute o arquivo (duplo clique)
3. Pronto! Não precisa instalar nada

### Método Alternativo - Código Fonte

1. Certifique-se de ter o Python 3.11 ou 3.12 (versões testadas; outras versões 3.8+ podem funcionar, mas não foram testadas) instalado
2. Baixe o código fonte (ZIP ou clone o repositório)
3. Abra o terminal na pasta `auto_clicker` e execute:

```bash
pip install -r requirements.txt
python macro_gui.py
```

## 🚀 Como Usar

### 📦 Método 1: Executável (.exe) - RECOMENDADO

**Para usuários que não querem instalar Python:**

1. Baixe o arquivo `MacroClicker.exe` da pasta [`executables/`](executables/) deste repositório
   - Ou da seção [Releases do GitHub](https://github.com/MatheusPereira64/Macro-for-screen-click/releases)
2. Execute o arquivo `.exe` (duplo clique)
3. Pronto! Não precisa instalar nada

**Para desenvolvedores gerarem o executável:**

```bash
cd auto_clicker
build_exe.bat
```

O executável será gerado automaticamente em `executables/MacroClicker.exe` e também em `auto_clicker/dist/MacroClicker.exe`

### 🖥️ Método 2: Interface Gráfica (Python)

Execute a interface gráfica para configurar tudo visualmente:

```bash
cd auto_clicker
python macro_gui.py
```

Ou use o arquivo `iniciar.bat` (duplo clique no Windows).

**Recursos da GUI:**

- ✅ Captura de posição do mouse em tempo real (aceita coordenadas de monitores secundários, inclusive negativas)
- ✅ Tecla de ativação **gravada**: clique no campo e pressione a tecla (padrão: F6; aceita combinações como Ctrl + F6)
- ✅ Ajuste do número de cliques (1 a 100), do intervalo entre disparos e do botão (esquerdo/direito/meio)
- ✅ Botão de teste para verificar antes de usar
- ✅ Botões liga/desliga com status ao vivo (contador de cliques e movimentos)
- ✅ **Perfis de macro**: vários conjuntos de configurações com nome (ex.: um por jogo), salvos automaticamente
- ✅ **Sistema de atualização automática** - Verifica novas versões no GitHub sem interromper o uso
- ✅ **Variação aleatória** - Evita detecção com cliques em posições e timing variados
- ✅ **Opção de desinstalação** - Remove configurações e atalhos do sistema

### 📝 Método 3: Script de Linha de Comando

Para usuários avançados que preferem configuração manual:

```bash
cd auto_clicker
python macro_clicker.py
```

## ⚠️ Segurança

- **Failsafe ativo**: leve o mouse até **qualquer canto da tela principal** para parar em emergência. A parada acontece na próxima ação do macro (clique ou movimento automático)
- O script usa `pyautogui.FAILSAFE = True` por padrão

## 🪟 Observações para Windows

- **Aviso do SmartScreen** ("O Windows protegeu o computador"): o executável não é assinado digitalmente. Clique em **Mais informações → Executar assim mesmo**
- **Administrador:** o Windows não entrega as teclas ao Macro Clicker enquanto um programa executado como administrador (por exemplo, alguns jogos) está em primeiro plano. Nesse caso, execute o Macro Clicker como administrador também — o app mostra essa dica ao iniciar o macro quando não está como administrador
- **Tela bloqueada / aviso do UAC:** o Windows bloqueia o controle do mouse; o movimento automático para com uma mensagem explicando o motivo
- **Arquivos do app:** perfis em `%LOCALAPPDATA%\MacroClicker\profiles.json`; erros inesperados são registrados em `%LOCALAPPDATA%\MacroClicker\error.log` (útil para relatar problemas)
- **Atualização automática:** o `MacroClicker.exe` precisa estar numa pasta em que você pode gravar (ex.: Documentos ou Área de Trabalho), não em "Arquivos de Programas"

## 🎯 Dicas

- Para cliques mais rápidos em sequência, aumente o número de cliques
- Para jogos, você pode precisar executar como **Administrador**
- Use o botão "Testar clique" na GUI antes de iniciar o macro
- A GUI permite capturar a posição do mouse sem precisar anotar coordenadas manualmente
- **Tecla padrão**: F6 (pode ser alterada nas configurações)
- O sistema verifica atualizações automaticamente ao iniciar
- Use o link "Verificar atualizações" no rodapé para verificar manualmente

## ✨ Novas Funcionalidades

### 🔄 Sistema de Atualização Automática

- Verifica automaticamente novas versões no GitHub ao iniciar
- Quando há versão nova, o link do rodapé vira **"↑ Atualizar para vX"** (sem janelas surgindo na sua frente)
- No executável, baixa e instala com barra de progresso (com opção de cancelar) e mantém um backup da versão anterior
- Rodando pelo código-fonte, abre a página do projeto no navegador
- Link "Verificar atualizações" para verificar manualmente a qualquer momento

### 🎲 Variação Aleatória Anti-Detecção

- **Variação de posição**: ±3 pixels em X e Y para cada clique (sem nunca sair da tela)
- **Variação de timing**: intervalo entre disparos (pausa, em segundos, entre uma rajada de cliques e a próxima enquanto a tecla estiver pressionada) configurável por perfil de 0,02 a 60 s (padrão 0,08 s), com variação aleatória de ±50% (no padrão: entre 0,04 s e 0,12 s, como nas versões anteriores)
- Torna o padrão de cliques menos detectável por sistemas anti-bot
- Mantém precisão enquanto evita detecção

### 🗂️ Perfis de Macro

- Cada perfil guarda: posição do clique, tecla de ativação, número de cliques, intervalo entre disparos, botão do mouse e as configurações do movimento automático
- Seletor **Perfil** no topo da janela: escolha o perfil ativo; **+ Novo** cria um perfil com os valores padrão
- Menu **Gerenciar**: salvar ou descartar alterações, renomear, duplicar e excluir (com confirmação; o último perfil não pode ser excluído)
- Etiqueta de estado ao lado do seletor: **Salvo**, **Não salvo** (há alterações ainda não gravadas) ou **Em uso** (macro ou movimento rodando). **Sem salvar** indica que a gravação de perfis está desativada nesta sessão (veja a proteção contra dados corrompidos abaixo); nesse caso a etiqueta continua visível mesmo com o macro rodando, o título da janela termina com "perfis não são salvos", passar o mouse na etiqueta mostra o motivo e **Gerenciar → Salvar alterações** fica desativado O nome do perfil ativo também aparece no título da janela
- As alterações válidas do perfil ativo são gravadas automaticamente ao trocar, criar ou duplicar um perfil, ao iniciar o macro ou o movimento, ao capturar uma posição, ao gravar uma tecla, em **Gerenciar → Salvar alterações** e ao fechar o app. Só editar um campo (ou renomear o perfil) não grava nada; **Descartar alterações** volta aos valores salvos
- Valores inválidos nunca são gravados: trocar, criar ou duplicar fica bloqueado (o campo fica destacado e o valor digitado é mantido); ao fechar o app, um campo inválido mantém o último valor válido
- **Enquanto o macro ou o movimento estiver rodando, o perfil fica travado**: não é possível editar, trocar, criar, duplicar, renomear ou excluir perfis até parar
- Nomes: até 40 caracteres, sem repetir (maiúsculas/minúsculas não diferenciam); até 50 perfis
- Os perfis ficam em `profiles.json`, na pasta de configurações (`%LOCALAPPDATA%\MacroClicker` no Windows). As configurações de versões anteriores (`settings.json`) são importadas automaticamente para o perfil "Padrão" e o arquivo antigo não é alterado
- Proteção contra dados corrompidos: um `profiles.json` ilegível é guardado como `profiles.corrupt-<data>.json` (nunca sobrescrito) e o app abre com os valores padrão. Se nem essa cópia puder ser feita (por exemplo, arquivo bloqueado por outro programa), o arquivo original é mantido intacto e os perfis **não são salvos nesta sessão** (etiqueta **Sem salvar**), para que nada o sobrescreva; perfis com valores inválidos são corrigidos campo a campo, com cópia `profiles.json.bak` do arquivo original — se essa cópia não puder ser criada, o original também é mantido intacto e a sessão fica **Sem salvar**, já que gravar a versão corrigida descartaria o que foi ignorado

**Limitações conhecidas dos perfis**

- **Uma janela por vez:** não abra o Macro Clicker duas vezes ao mesmo tempo. Cada janela grava a lista inteira de perfis, então a última a salvar sobrescreve as mudanças da outra (o arquivo não corrompe, mas perfis criados ou editados na outra janela se perdem). Duas janelas também disparariam cliques em dobro
- **Alterações "Não salvo" não sobrevivem a um travamento:** se o app for fechado à força (ou o computador desligar), só se perde o que ainda estava marcado como **Não salvo**; o que já foi gravado continua íntegro. Use **Gerenciar → Salvar alterações** para gravar na hora
- **Campos inválidos ao fechar:** o valor inválido não é gravado; o campo mantém o último valor válido
- **Falha ao salvar no fechamento:** se os perfis não puderem ser gravados ao fechar (arquivo em uso ou sem permissão), o app pergunta antes de descartar as alterações. Escolhendo continuar aberto, o macro e o movimento ficam parados e a etiqueta mostra **Não salvo** até uma nova tentativa (**Gerenciar → Salvar alterações**) dar certo

### 🖱️ Movimento Automático do Mouse

- Move o mouse automaticamente a cada **N segundos** (configurável, mínimo 0.5s)
- **Distância** do movimento configurável (1 a 500 pixels), em direção aleatória
- O cursor **desliza** até o destino e (opcionalmente) **volta à posição original**
- No Windows o movimento é feito via `SendInput`, então conta como atividade real do usuário
- Funciona de forma independente do macro de clique (pode rodar junto)
- Útil para evitar inatividade (bloqueio de tela, status "ausente")
- Respeita os limites da tela (inclusive com vários monitores) e para automaticamente se o FAILSAFE for acionado

### 🎨 Interface

- Dois cartões ("Macro de clique" e "Movimento automático"), cada um com etiqueta de status e botão liga/desliga
- Layout compacto (cerca de 625 px de altura em 100% de escala) que acompanha a escala de DPI do sistema
- Campos inválidos ficam com a borda vermelha e o motivo aparece na linha de avisos do rodapé — sem caixas de diálogo para eventos do dia a dia
- Dicas ao passar o mouse sobre os controles; navegação completa por teclado (Tab + Enter/Espaço)
- O título da janela mostra o que está ativo (útil com a janela minimizada)
- Mascote animado no topo: anda, pisca, dança e comemora cada movimento automático (clique nele!). A animação é leve e desacelera quase até parar quando a janela não está visível

### 🗑️ Desinstalação

- Link de desinstalação no rodapé da interface
- Remove o atalho `MacroClicker.lnk` da Área de Trabalho — inclusive quando ela está no OneDrive ("Backup de pastas") — e do local antigo `%USERPROFILE%\Desktop`
- Apaga as configurações e os perfis salvos (`%LOCALAPPDATA%\MacroClicker`)
- Instruções claras para remoção completa

## 📁 Estrutura do Projeto

```text
Macro Script for character selection/
├── executables/
│   └── MacroClicker.exe      # Executável pronto para download ⭐
├── auto_clicker/
│   ├── macro_gui.py          # Interface gráfica
│   ├── macro_clicker.py      # Script de linha de comando
│   ├── click_macro.py        # Loop do macro de clique (thread própria)
│   ├── mouse_mover.py        # Movimento automático do mouse em intervalo
│   ├── settings.py           # Modelo de configurações + validação dos campos
│   ├── profiles.py           # Perfis de macro (criar, renomear, duplicar, excluir) + persistência
│   ├── desktop_folder.py     # Localiza a Área de Trabalho (OneDrive/pasta redirecionada no Windows)
│   ├── hotkeys.py            # Gravação/formatação da tecla de ativação
│   ├── updater.py            # Verificação e instalação de atualizações
│   ├── mouse_backend.py      # Movimento via SendInput (Windows) / pyautogui
│   ├── ui_theme.py           # Tema visual e botões da interface
│   ├── mascot.py             # Mascote animado do cabeçalho
│   ├── tests/                # Testes unitários (python -m unittest discover -s tests),
│   │                         # gui_smoke.py (teste da interface real) e bench_ui.py (desempenho)
│   ├── get_mouse_position.py # Utilitário para capturar coordenadas
│   ├── VERSION.txt           # Arquivo de controle de versão
│   ├── requirements.txt      # Dependências Python
│   ├── build_exe.py          # Script para gerar executável
│   ├── build_exe.bat         # Atalho para gerar executável (Windows)
│   ├── MacroClicker.spec     # Configuração do PyInstaller
│   ├── iniciar.bat           # Atalho para iniciar a GUI (Windows)
│   ├── criar_atalho_desktop.py # Script para criar atalho (na Área de Trabalho real, inclusive no OneDrive)
│   ├── criar_atalho_desktop.bat # Atalho para criar atalho
│   ├── Imgs/
│   │   ├── icon_macro_clicker.png # Ícone PNG
│   │   └── icon_macro_clicker.ico # Ícone ICO (gerado automaticamente)
│   └── README.md             # Documentação detalhada
├── GUIA_INSTALACAO.md        # Guia completo de instalação
├── LICENSE                   # Licença MIT
└── README.md                 # Este arquivo
```

## 🔧 Requisitos

### Para usar o executável (.exe)

- ✅ **Nenhum requisito!** Apenas Windows 10 ou 11 (64 bits). Windows 7/8 não são suportados
- ✅ Não precisa instalar Python

### Para executar o código fonte

- Python 3.11 ou 3.12 (versões testadas; outras versões 3.8+ podem funcionar, mas não foram testadas)
- Windows, Linux ou macOS
- Bibliotecas: `pyautogui`, `keyboard` (instaladas via `pip install -r requirements.txt`)

### Para gerar o executável

- Python 3.11 ou 3.12 (versões testadas; outras versões 3.8+ podem funcionar, mas não foram testadas), no Windows 10/11 64 bits (o PyInstaller gera o .exe para o sistema em que roda)
- PyInstaller (instalado automaticamente pelo `build_exe.bat`)

## 📝 Licença

Este projeto é distribuído sob a [Licença MIT](LICENSE): você pode usar, copiar, modificar e redistribuir o código, inclusive para fins comerciais, desde que mantenha o aviso de copyright e o texto da licença. O software é fornecido "como está", sem garantias.

## 📚 Documentação Adicional

- 📥 [**Guia de Instalação Completo**](GUIA_INSTALACAO.md) - Passo a passo detalhado para iniciantes
- 🔨 [**Guia de Build**](auto_clicker/GUIA_BUILD.md) - Como gerar o executável

## 🤝 Contribuições

Contribuições são bem-vindas! Sinta-se à vontade para abrir issues ou pull requests.
