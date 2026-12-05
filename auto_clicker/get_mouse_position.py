"""
Utilitário para descobrir a posição do mouse na tela.
Execute este script e mova o mouse para a área desejada.
Pressione CTRL+C para sair.
"""

import pyautogui
import time

print("═" * 50)
print("  DETECTOR DE POSIÇÃO DO MOUSE")
print("═" * 50)
print("\n  Mova o mouse para a posição desejada.")
print("  A posição será exibida em tempo real.")
print("  Pressione CTRL+C para sair.\n")
print("═" * 50)

x, y = pyautogui.position()
try:
    while True:
        x, y = pyautogui.position()
        print(f"\r  Posição atual: X = {x:4d}, Y = {y:4d}  ", end="", flush=True)
        time.sleep(0.1)
except KeyboardInterrupt:
    print("\n\n  Script encerrado.")
    print(f"\n  Última posição capturada: TARGET_X = {x}, TARGET_Y = {y}")
    print("\n  Copie esses valores para o macro_clicker.py!")
