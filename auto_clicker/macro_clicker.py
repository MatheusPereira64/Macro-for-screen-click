"""
Script de Macro - Clique Rápido em Área Específica
Autor: Assistente IA
Descrição: Move o mouse rapidamente e clica em coordenadas definidas
"""

import pyautogui
import time
import keyboard

# Configurações de segurança do PyAutoGUI
pyautogui.FAILSAFE = True  # Mouse em qualquer canto da tela principal interrompe o script
pyautogui.PAUSE = 0  # Remove delay padrão entre ações (máxima velocidade)

# ═══════════════════════════════════════════════════════════════
# CONFIGURAÇÃO - ALTERE ESTES VALORES CONFORME NECESSÁRIO
# ═══════════════════════════════════════════════════════════════

# Coordenadas do alvo (X, Y) - use get_mouse_position.py para descobrir
TARGET_X = 960  # Posição horizontal (pixels da esquerda)
TARGET_Y = 540  # Posição vertical (pixels do topo)

# Tecla para ativar o clique
HOTKEY = 'f1'  # Pressione F1 para clicar na posição

# Tecla para parar o script
EXIT_KEY = 'esc'  # Pressione ESC para sair

# Número de cliques
NUM_CLICKS = 1  # Quantos cliques por ativação

# Tipo de clique: 'left', 'right', 'middle'
CLICK_TYPE = 'left'

# ═══════════════════════════════════════════════════════════════


def click_at_position(x, y, clicks=1, button='left'):
    """
    Move instantaneamente para a posição e clica.
    
    Args:
        x: Coordenada X do alvo
        y: Coordenada Y do alvo
        clicks: Número de cliques
        button: Tipo de botão ('left', 'right', 'middle')
    """
    # Move instantaneamente (duration=0 para velocidade máxima)
    pyautogui.moveTo(x, y, duration=0)
    
    # Executa o(s) clique(s)
    pyautogui.click(x, y, clicks=clicks, button=button)


def rapid_click_loop(x, y, duration_seconds=1, button='left'):
    """
    Clica repetidamente na posição por um período de tempo.
    
    Args:
        x: Coordenada X
        y: Coordenada Y
        duration_seconds: Duração em segundos
        button: Tipo de botão
    """
    end_time = time.time() + duration_seconds
    click_count = 0
    
    while time.time() < end_time:
        pyautogui.click(x, y, button=button)
        click_count += 1
    
    return click_count


def main():
    print("═" * 60)
    print("  MACRO CLICKER - Script de Clique Rápido")
    print("═" * 60)
    print(f"\n  Posição alvo: ({TARGET_X}, {TARGET_Y})")
    print(f"  Tecla de ativação: {HOTKEY.upper()}")
    print(f"  Tecla para sair: {EXIT_KEY.upper()}")
    print(f"  Tipo de clique: {CLICK_TYPE}")
    print(f"\n  DICA: Mova o mouse para um canto da tela principal")
    print("        para parar em caso de emergência!")
    print("═" * 60)
    print("\n  Aguardando comandos...\n")
    
    running = True
    
    while running:
        try:
            # Verifica se a tecla de saída foi pressionada
            if keyboard.is_pressed(EXIT_KEY):
                print("\n  [ESC] Script encerrado pelo usuário.")
                running = False
                break
            
            # Verifica se a hotkey foi pressionada
            if keyboard.is_pressed(HOTKEY):
                print(f"  [CLICK] Clicando em ({TARGET_X}, {TARGET_Y})...")
                click_at_position(TARGET_X, TARGET_Y, NUM_CLICKS, CLICK_TYPE)
                
                # Pequeno delay para evitar múltiplas ativações
                time.sleep(0.1)
            
            # Pequeno delay para não sobrecarregar a CPU
            time.sleep(0.01)
            
        except Exception as e:
            print(f"\n  [ERRO] {e}")
            running = False


if __name__ == "__main__":
    main()
