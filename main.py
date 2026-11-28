"""
main.py
Punto de entrada del simulador. Se ejecuta con:  python main.py

"""

import tkinter as tk

from interfaz import VentanaPrincipal


def main():
    """Crea la ventana de Tkinter y arranca el simulador."""
    raiz = tk.Tk()
    VentanaPrincipal(raiz)
    raiz.mainloop()


if __name__ == '__main__':
    main()
