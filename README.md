# 🎮 Macro Script for Character Selection

Script de automação para cliques rápidos em posições específicas da tela, ideal para seleção rápida de personagens em jogos ou automação de tarefas repetitivas.

## 📦 Instalação

1. Certifique-se de ter o Python 3.7+ instalado
2. Abra o terminal na pasta `auto_clicker` e execute:

```bash
pip install -r requirements.txt
```

## 🚀 Como Usar

### 🖥️ Método 1: Interface Gráfica (Recomendado)

Execute a interface gráfica para configurar tudo visualmente:

```bash
cd auto_clicker
python macro_gui.py
```

Ou use o arquivo `iniciar.bat` (duplo clique no Windows).

**Recursos da GUI:**
- ✅ Captura de posição do mouse em tempo real
- ✅ Configuração de tecla de ativação
- ✅ Ajuste do número de cliques
- ✅ Seleção do tipo de clique (esquerdo/direito/meio)
- ✅ Botão de teste para verificar antes de usar
- ✅ Controles de iniciar/parar intuitivos

### 📝 Método 2: Script de Linha de Comando

Para usuários avançados que preferem configuração manual:

```bash
cd auto_clicker
python macro_clicker.py
```

## ⚠️ Segurança

- **Failsafe ativo**: Mova o mouse rapidamente para o canto superior esquerdo da tela para parar o script em emergência
- O script usa `pyautogui.FAILSAFE = True` por padrão

## 🎯 Dicas

- Para cliques mais rápidos em sequência, aumente o número de cliques
- Para jogos, você pode precisar executar como **Administrador**
- Use o botão "Testar Clique" na GUI antes de iniciar o macro
- A GUI permite capturar a posição do mouse sem precisar anotar coordenadas manualmente

## 📁 Estrutura do Projeto

```
Macro Script for character selection/
└── auto_clicker/
    ├── macro_gui.py          # Interface gráfica (RECOMENDADO)
    ├── macro_clicker.py      # Script de linha de comando
    ├── get_mouse_position.py # Utilitário para capturar coordenadas
    ├── requirements.txt      # Dependências Python
    ├── iniciar.bat          # Atalho para iniciar a GUI (Windows)
    └── README.md            # Documentação detalhada
```

## 🔧 Requisitos

- Python 3.7 ou superior
- Windows, Linux ou macOS
- Bibliotecas: `pyautogui`, `keyboard`

## 📝 Licença

Este projeto é fornecido "como está" para uso pessoal e educacional.

## 🤝 Contribuições

Contribuições são bem-vindas! Sinta-se à vontade para abrir issues ou pull requests.
