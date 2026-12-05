"""
Benchmark da interface (mascote + CPU do app). Não faz parte dos testes.

Uso:
    python tests/bench_ui.py                 # mede esta pasta
    python tests/bench_ui.py PASTA [PASTA2]  # compara pastas (ex.: versão antiga)

Para comparar com a versão do último commit:
    git archive HEAD auto_clicker | tar -x -C /tmp/antigo
    python tests/bench_ui.py /tmp/antigo/auto_clicker .

Cada medição roda em um processo novo; o resultado é a mediana de --runs
execuções (padrão 5). Os números dependem da máquina e do sistema gráfico:
compare sempre pastas medidas na mesma sessão.
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile

MASCOT_PROBE = r"""
import json, random, sys, time, tkinter as tk
sys.path.insert(0, sys.argv[1]); random.seed(1)
import mascot as M
r = tk.Tk()
c = tk.Canvas(r, width=480, height=104, bg="#2B2A27", highlightthickness=0); c.pack(); r.update()
m = M.Mascot(c, ground_y=92)
def frames(n):
    t = time.perf_counter()
    for _ in range(n):
        m._update(); m._draw(); r.update_idletasks()
    return (time.perf_counter() - t) / n * 1000
m.next_pause = time.time() + 1e6          # só andando
walk = frames(200)
m.dance(1e6); m.say("Vou mexer a cada 30s!", 1e6)
dance = frames(60)
print(json.dumps({"walk_ms": walk, "dance_ms": dance, "canvas_items": len(c.find_all())}))
"""

APP_PROBE = r"""
import json, os, sys, time, tkinter as tk
sys.path.insert(0, sys.argv[1]); os.chdir(sys.argv[1])
import macro_gui
r = tk.Tk()
macro_gui.MacroGUI.check_for_updates = lambda self, *a, **k: None  # sem rede
app = macro_gui.MacroGUI(r)
out = {}
def measure(name, seconds, then):
    c0, w0 = time.process_time(), time.time()
    def end():
        out[name] = (time.process_time() - c0) / (time.time() - w0) * 100
        then()
    r.after(int(seconds * 1000), end)
def hidden():
    r.withdraw(); r.update(); measure("cpu_hidden_pct", 4, done)
def done():
    print(json.dumps(out)); r.destroy()
# espera a dança de boas-vindas terminar antes de medir
r.after(4000, lambda: measure("cpu_visible_pct", 4, hidden))
r.mainloop()
"""


def run_probe(code, folder, config_dir):
    env = dict(os.environ, XDG_CONFIG_HOME=config_dir, LOCALAPPDATA=config_dir)
    proc = subprocess.run([sys.executable, "-c", code, os.path.abspath(folder)],
                          capture_output=True, text=True, env=env, timeout=120)
    lines = [l for l in proc.stdout.splitlines() if l.startswith("{")]
    if proc.returncode != 0 or not lines:
        raise RuntimeError(proc.stderr.strip()[-500:])
    return json.loads(lines[-1])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="*",
                        default=[os.path.dirname(os.path.dirname(os.path.abspath(__file__)))])
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as config_dir:
        for folder in args.folders:
            samples = {}
            for _ in range(args.runs):
                for probe in (MASCOT_PROBE, APP_PROBE):
                    for key, value in run_probe(probe, folder, config_dir).items():
                        samples.setdefault(key, []).append(value)
            print(f"\n{folder}  (mediana de {args.runs}; [mín – máx])")
            for key, values in samples.items():
                print(f"  {key:16s} {statistics.median(values):8.2f}   "
                      f"[{min(values):.2f} – {max(values):.2f}]")


if __name__ == "__main__":
    main()
