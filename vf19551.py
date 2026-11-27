#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cookie clicker - autoclicker para Cookie Clicker (solo Windows, sin dependencias)

Flujo:
  1. Pide permisos de administrador (UAC).
  2. Se abre un cmd que solo muestra "Acceso denegado" en blanco (la interfaz trampa).
  3. Si pulsas ENTER, el cmd se cierra y aparece la interfaz azul pastel.
  4. Eliges los clics por segundo y arrancas el autoclicker.

Controles:
  F6                      -> iniciar / detener (funciona aunque la ventana no tenga el foco)
  Cursor en esquina (0,0) -> parada de emergencia
  Cursor sobre la ventana -> pausa automatica (no se clickea a si mismo)

Ejecutar con:  python cookie_clicker.py   (usa python, no pythonw)
"""

import ctypes
import os
import subprocess
import sys
import threading
import time
import tkinter as tk

# ----------------------------------------------------------------------------
# Windows API (ctypes, sin librerias externas)
# ----------------------------------------------------------------------------
if os.name == "nt":
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    shell32 = ctypes.windll.shell32
else:  # pragma: no cover
    user32 = kernel32 = shell32 = None

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
VK_F6 = 0x75
HOTKEY_NAME = "F6"


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def cursor_pos():
    p = POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def click():
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def key_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def es_admin():
    try:
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def python_exe():
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        exe = exe[:-len("pythonw.exe")] + "python.exe"
    return exe


# ----------------------------------------------------------------------------
# Interfaz trampa (consola)
# ----------------------------------------------------------------------------
def pantalla_trampa():
    os.system("")  # activa los colores ANSI en la consola de Windows
    os.system("cls")
    print("\033[97mAcceso denegado\033[0m")
    input()  # el ENTER es el truco


def cerrar_consola():
    """Desvincula la consola del proceso: al ser la unica, la ventana cmd se cierra."""
    try:
        kernel32.FreeConsole()
    except Exception:
        pass


# ----------------------------------------------------------------------------
# Motor del autoclicker (hilo aparte)
# ----------------------------------------------------------------------------
class Clicker:
    def __init__(self):
        self.cps = 10.0
        self.running = False
        self.clicks = 0
        self.skip_rect = None  # (x1, y1, x2, y2) de la ventana de la app
        self._alive = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _en_ventana_propia(self, x, y):
        r = self.skip_rect
        return r is not None and r[0] <= x <= r[2] and r[1] <= y <= r[3]

    def _loop(self):
        siguiente = time.perf_counter()
        while self._alive:
            if not self.running:
                time.sleep(0.01)
                siguiente = time.perf_counter()
                continue

            ahora = time.perf_counter()
            if ahora >= siguiente:
                x, y = cursor_pos()
                if x <= 1 and y <= 1:  # parada de emergencia
                    self.running = False
                    continue
                if not self._en_ventana_propia(x, y):
                    click()
                    self.clicks += 1
                siguiente += 1.0 / max(self.cps, 0.1)
                if ahora - siguiente > 0.1:  # si nos retrasamos, no hacemos rafagas
                    siguiente = ahora
            else:
                time.sleep(max(0.0, min(siguiente - ahora, 0.01)))

    def close(self):
        self._alive = False
        self.running = False


# ----------------------------------------------------------------------------
# Interfaz grafica (azul pastel)
# ----------------------------------------------------------------------------
BG = "#d4e9ff"        # fondo azul pastel
CARD = "#e8f3ff"      # paneles
TEXTO = "#3f5f85"     # texto principal
SUAVE = "#7c9cc2"     # texto secundario
ACENTO = "#9ccbf5"    # sliders / botones neutros
VERDE = "#b5ead7"     # iniciar
ROJO = "#ffb7b2"      # detener
FUENTE = "Segoe UI"


class App:
    def __init__(self):
        self.clicker = Clicker()
        self.contando = False
        self._f6_prev = False
        self._ultimo_contador = -1

        self.root = root = tk.Tk()
        root.title("cookie clicker")
        root.configure(bg=BG)
        root.geometry("360x470")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        root.protocol("WM_DELETE_WINDOW", self.cerrar)

        # --- cabecera ---
        tk.Label(root, text="🍪 cookie clicker", bg=BG, fg=TEXTO,
                 font=(FUENTE, 22, "bold")).pack(pady=(18, 0))
        tk.Label(root, text="autoclicker para Cookie Clicker", bg=BG, fg=SUAVE,
                 font=(FUENTE, 10)).pack(pady=(0, 12))

        # --- contador ---
        card1 = tk.Frame(root, bg=CARD)
        card1.pack(fill="x", padx=20, pady=4)
        self.lbl_contador = tk.Label(card1, text="0", bg=CARD, fg=TEXTO,
                                     font=(FUENTE, 30, "bold"))
        self.lbl_contador.pack(pady=(10, 0))
        tk.Label(card1, text="clics enviados", bg=CARD, fg=SUAVE,
                 font=(FUENTE, 10)).pack(pady=(0, 10))

        # --- clics por segundo ---
        card2 = tk.Frame(root, bg=CARD)
        card2.pack(fill="x", padx=20, pady=8)
        tk.Label(card2, text="Clics por segundo", bg=CARD, fg=TEXTO,
                 font=(FUENTE, 11, "bold")).pack(pady=(10, 0))
        self.lbl_cps = tk.Label(card2, text="10", bg=CARD, fg=TEXTO,
                                font=(FUENTE, 26, "bold"))
        self.lbl_cps.pack()

        self.escala = tk.Scale(
            card2, from_=1, to=100, orient="horizontal", showvalue=False,
            length=280, bg=CARD, fg=TEXTO, troughcolor=ACENTO,
            highlightthickness=0, bd=0, sliderrelief="flat",
            activebackground=TEXTO, command=self.on_cps)
        self.escala.set(10)
        self.escala.pack(pady=(0, 6))

        fila = tk.Frame(card2, bg=CARD)
        fila.pack(pady=(0, 12))
        for valor in (1, 5, 10, 25, 50, 100):
            tk.Button(fila, text=str(valor), width=4, relief="flat", bd=0,
                      bg=ACENTO, fg=TEXTO, activebackground=BG, cursor="hand2",
                      font=(FUENTE, 9, "bold"),
                      command=lambda v=valor: self.escala.set(v)
                      ).pack(side="left", padx=3)

        # --- boton iniciar / detener ---
        self.btn = tk.Button(
            root, text=f"▶  Iniciar ({HOTKEY_NAME})", relief="flat", bd=0,
            bg=VERDE, fg=TEXTO, activebackground=VERDE, cursor="hand2",
            font=(FUENTE, 13, "bold"), command=self.on_boton)
        self.btn.pack(fill="x", padx=20, pady=(8, 6), ipady=8)

        self.estado = tk.StringVar(value="Detenido")
        tk.Label(root, textvariable=self.estado, bg=BG, fg=TEXTO,
                 font=(FUENTE, 10, "bold")).pack()

        tk.Label(
            root,
            text=(f"Pon el cursor sobre la galleta grande y pulsa {HOTKEY_NAME}.\n"
                  "Esquina superior izquierda de la pantalla = parada de emergencia."),
            bg=BG, fg=SUAVE, font=(FUENTE, 8), justify="center"
        ).pack(pady=(8, 0))

        self.on_cps(10)
        self.tick()

    # --- eventos ---
    def on_cps(self, valor):
        v = int(float(valor))
        self.clicker.cps = float(v)
        self.lbl_cps.config(text=str(v))
        if self.clicker.running:
            self.estado.set(f"Clickeando a {v} clics/s")

    def on_boton(self):
        if self.clicker.running or self.contando:
            self.detener()
        else:
            # cuenta atras para que te dé tiempo a mover el cursor a la galleta
            self.contando = True
            self.cuenta_atras(3)

    def cuenta_atras(self, n):
        if not self.contando:
            return
        if n > 0:
            self.estado.set(f"Empieza en {n}... mueve el cursor a la galleta")
            self.btn.config(text=f"■  Cancelar ({HOTKEY_NAME})", bg=ROJO, activebackground=ROJO)
            self.root.after(1000, self.cuenta_atras, n - 1)
        else:
            self.contando = False
            self.iniciar()

    def iniciar(self):
        self.contando = False
        self.clicker.cps = float(self.escala.get())
        self.clicker.running = True
        self.btn.config(text=f"■  Detener ({HOTKEY_NAME})", bg=ROJO, activebackground=ROJO)
        self.estado.set(f"Clickeando a {int(self.clicker.cps)} clics/s")

    def detener(self):
        self.contando = False
        self.clicker.running = False
        self.btn.config(text=f"▶  Iniciar ({HOTKEY_NAME})", bg=VERDE, activebackground=VERDE)
        self.estado.set("Detenido")

    # --- bucle de la interfaz (hotkey, contador, rectangulo de la ventana) ---
    def tick(self):
        f6 = key_down(VK_F6)
        if f6 and not self._f6_prev:
            if self.clicker.running or self.contando:
                self.detener()
            else:
                self.iniciar()
        self._f6_prev = f6

        # la parada de emergencia detiene el hilo; sincronizamos el boton
        if not self.clicker.running and not self.contando and self.btn.cget("bg") == ROJO:
            self.detener()

        r = self.root
        self.clicker.skip_rect = (r.winfo_rootx(), r.winfo_rooty(),
                                  r.winfo_rootx() + r.winfo_width(),
                                  r.winfo_rooty() + r.winfo_height())

        if self.clicker.clicks != self._ultimo_contador:
            self._ultimo_contador = self.clicker.clicks
            self.lbl_contador.config(text=f"{self._ultimo_contador:,}".replace(",", "."))

        self.root.after(15, self.tick)

    def cerrar(self):
        self.clicker.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ----------------------------------------------------------------------------
# Punto de entrada
# ----------------------------------------------------------------------------
def main():
    if os.name != "nt":
        print("cookie clicker solo funciona en Windows.")
        return

    # Mejor precision de temporizador y coordenadas correctas con escalado de pantalla
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    script = os.path.abspath(__file__)

    # Primera ejecucion: pedir administrador (UAC) o abrir un cmd nuevo
    if "--trap" not in sys.argv:
        if not es_admin():
            # "runas" muestra el aviso de UAC y abre el cmd ya elevado
            res = shell32.ShellExecuteW(None, "runas", python_exe(),
                                        f'"{script}" --trap', None, 1)
            if res <= 32:  # el usuario canceló el UAC o falló
                print("Se necesitan permisos de administrador.")
                input()
        else:
            subprocess.Popen([python_exe(), script, "--trap"],
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
        return

    pantalla_trampa()   # "Acceso denegado"... hasta que pulses ENTER
    cerrar_consola()    # el cmd desaparece
    App().run()         # aparece la interfaz azul pastel


if __name__ == "__main__":
    main()
