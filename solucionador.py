"""
solucionador.py
Solución numérica (solve_ivp y RK4 propio) y analítica de las vibraciones.
Tampoco usa ventanas: se puede probar desde la consola.

"""

import numpy as np
from scipy.integrate import solve_ivp
from scipy.signal import find_peaks


class Solucionador:
    """Resuelve las ecuaciones de movimiento y compara con la solución analítica."""

    METODOS = ('RK45', 'RK23', 'LSODA', 'RK4 propio')

    def __init__(self, metodo='RK45', rtol=1e-8, atol=1e-10):
        """Guarda el método de integración y las tolerancias de solve_ivp."""
        if metodo not in self.METODOS:
            raise ValueError(f"Método desconocido: {metodo!r}. Opciones: {self.METODOS}")
        self.metodo = metodo
        self.rtol = rtol
        self.atol = atol

    # ---------------- malla de tiempo ----------------
    @staticmethod
    def malla_tiempo(t_final, frecuencia, minimo=2000, por_periodo=30, tope=100000):
        """Crea el vector de tiempo con suficientes puntos por periodo (frecuencia en Hz)."""
        if t_final <= 0:
            raise ValueError("El tiempo de simulación debe ser mayor que cero.")
        n = int(min(max(minimo, por_periodo * frecuencia * t_final), tope))
        return np.linspace(0.0, t_final, n + 1)

    # ---------------- solución numérica ----------------
    @staticmethod
    def rk4(f, y0, t):
        """Runge-Kutta de cuarto orden con paso fijo. Devuelve una matriz (len(t), n)."""
        y = np.zeros((len(t), len(y0)))
        y[0] = y0
        for i in range(len(t) - 1):
            h = t[i + 1] - t[i]
            k1 = np.asarray(f(t[i], y[i]), dtype=float)
            k2 = np.asarray(f(t[i] + h / 2, y[i] + h / 2 * k1), dtype=float)
            k3 = np.asarray(f(t[i] + h / 2, y[i] + h / 2 * k2), dtype=float)
            k4 = np.asarray(f(t[i] + h, y[i] + h * k3), dtype=float)
            y[i + 1] = y[i] + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        return y

    def integrar(self, f, y0, t):
        """Integra y' = f(t, y) con el método elegido. Devuelve una matriz (len(t), n)."""
        if self.metodo == 'RK4 propio':
            return self.rk4(f, np.asarray(y0, dtype=float), t)
        sol = solve_ivp(f, (t[0], t[-1]), y0, method=self.metodo, t_eval=t,
                        rtol=self.rtol, atol=self.atol, max_step=t[1] - t[0])
        if not sol.success:
            raise RuntimeError(f"solve_ivp no pudo resolver el problema: {sol.message}")
        return sol.y.T

    def resolver_1gdl(self, sistema, t, x0, v0, fuerza=None):
        """Resuelve el sistema de 1 GDL. Devuelve (x, v)."""
        f = lambda tt, y: sistema.ecuacion_estado(tt, y, fuerza)
        y = self.integrar(f, [x0, v0], t)
        return y[:, 0], y[:, 1]

    def resolver_2gdl(self, sistema, t, x0, v0):
        """Resuelve el sistema de 2 GDL. Devuelve una matriz (len(t), 4) con [x1, x2, v1, v2]."""
        y0 = np.concatenate([x0, v0])
        return self.integrar(sistema.ecuacion_estado, y0, t)

    @staticmethod
    def aceleracion(sistema, t, x, v, fuerza=None):
        """Aceleración x'' = (F - c x' - k x) / m de la masa."""
        F = 0.0 if fuerza is None else fuerza(t)
        return (F - sistema.amortiguamiento * v - sistema.rigidez * x) / sistema.masa

    # ---------------- solución analítica ----------------
    @staticmethod
    def analitica_libre(sistema, t, x0, v0):
        """Vibración libre de 1 GDL (los tres casos de zeta)."""
        t = np.asarray(t, dtype=float)
        wn, z = sistema.wn, sistema.zeta
        if sistema.amortiguamiento == 0:
            return x0 * np.cos(wn * t) + v0 / wn * np.sin(wn * t)
        if z < 1 - 1e-6:
            wd = sistema.wd
            return np.exp(-z * wn * t) * (x0 * np.cos(wd * t)
                                          + (v0 + z * wn * x0) / wd * np.sin(wd * t))
        if z <= 1 + 1e-6:
            return (x0 + (v0 + wn * x0) * t) * np.exp(-wn * t)
        raiz = wn * np.sqrt(z ** 2 - 1)
        r1, r2 = -z * wn + raiz, -z * wn - raiz
        C1 = (v0 - r2 * x0) / (r1 - r2)
        C2 = (r1 * x0 - v0) / (r1 - r2)
        return C1 * np.exp(r1 * t) + C2 * np.exp(r2 * t)

    def analitica_forzada(self, sistema, t, x0, v0, tipo, **p):
        """Respuesta completa (transitoria + estacionaria) para excitación armónica,
        desbalance o movimiento armónico de la base. El reductor no tiene solución analítica simple.
        Los parámetros p son los mismos de fuerza() (incluida la frecuencia w).
        """
        if tipo == 'reductor':
            raise NotImplementedError("El reductor de velocidad no tiene solución analítica simple.")
        t = np.asarray(t, dtype=float)
        w = p['w']
        est = sistema.estacionaria(tipo, **p)
        if est is None:
            # resonancia exacta sin amortiguamiento: la amplitud crece linealmente con t
            m, wn = sistema.masa, sistema.wn
            if tipo == 'armonica':
                xp = p['F0'] / (2 * m * wn) * t * np.sin(wn * t)
                vp0 = 0.0
            else:
                Fs = p['m0'] * p['e'] * w ** 2 if tipo == 'desbalance' else sistema.rigidez * p['Y']
                xp = -Fs / (2 * m * wn) * t * np.cos(wn * t)
                vp0 = -Fs / (2 * m * wn)
            return self.analitica_libre(sistema, t, x0, v0 - vp0) + xp
        A, psi = est
        x_ss = A * np.sin(w * t + psi)
        x_ss0 = A * np.sin(psi)          # estacionaria en t = 0
        v_ss0 = A * w * np.cos(psi)
        # la parte transitoria es una vibración libre con condiciones iniciales corregidas
        xh = self.analitica_libre(sistema, t, x0 - x_ss0, v0 - v_ss0)
        return xh + x_ss

    @staticmethod
    def analitica_2gdl_sin_amortiguamiento(sistema, t, x0, v0):
        """Vibración libre de 2 GDL sin amortiguamiento por superposición modal. Devuelve (2, len(t))."""
        t = np.asarray(t, dtype=float)
        w, Phi = sistema.valores_propios()           # Phi^T M Phi = I
        q0 = Phi.T @ sistema.M @ np.asarray(x0, dtype=float)
        qd0 = Phi.T @ sistema.M @ np.asarray(v0, dtype=float)
        x = np.zeros((2, len(t)))
        for i in range(2):
            qi = q0[i] * np.cos(w[i] * t) + qd0[i] / w[i] * np.sin(w[i] * t)
            x += np.outer(Phi[:, i], qi)
        return x

    # ---------------- verificación y resultados ----------------
    @staticmethod
    def rmse(x_num, x_an):
        """Raíz del error cuadrático medio entre la solución numérica y la analítica."""
        return float(np.sqrt(np.mean((np.asarray(x_num) - np.asarray(x_an)) ** 2)))

    @staticmethod
    def energia(sistema, x, v):
        """Energía cinética, potencial y total. Devuelve (Ec, Ep, E)."""
        ec = 0.5 * sistema.masa * np.asarray(v) ** 2
        ep = 0.5 * sistema.rigidez * np.asarray(x) ** 2
        return ec, ep, ec + ep

    @staticmethod
    def decremento_logaritmico(t, x):
        """Estima delta y zeta a partir de los picos de x(t). Devuelve (delta, zeta) o None."""
        x = np.asarray(x, dtype=float)
        for signo in (1, -1):                      # picos positivos o, si no hay, negativos
            idx, _ = find_peaks(signo * x)
            idx = idx[signo * x[idx] > 0]
            if len(idx) >= 2:
                picos = signo * x[idx]
                delta = np.log(picos[0] / picos[-1]) / (len(picos) - 1)
                zeta = delta / np.sqrt(4 * np.pi ** 2 + delta ** 2)
                return float(delta), float(zeta)
        return None
