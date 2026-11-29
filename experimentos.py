#!/usr/bin/env python3
import csv
import os
import re
import statistics
import subprocess
import sys
import tempfile

BINARIO = "./rw"
REPETICIONES = 5

# (L, E, K, dur_lec_us, dur_esc_us)
CONFIGS_E1 = [
    (1, 1, 20, 500, 500),
    (6, 2, 100, 200, 500),
    (2, 6, 100, 500, 200),
    (8, 8, 100, 0, 0),
    (8, 1, 200, 1000, 100),
]

CONFIGS_E2 = [
    (1, 1, 20, 500, 500),
    (6, 2, 100, 200, 500),
    (2, 6, 100, 500, 200),
    (8, 8, 10000, 0, 0),
    (8, 1, 200, 1000, 100),
]


def ejecutar_rw(modo, politica, cfg, notraza=False, dump_traza=None):
    L, E, K, d_lec, d_esc = cfg
    cmd = [BINARIO, modo, politica, str(L), str(E), str(K), str(d_lec), str(d_esc)]
    if notraza:
        cmd.append("notraza")

    env = os.environ.copy()
    if dump_traza:
        env["DUMP_TRAZA"] = dump_traza

    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Fallo ejecutando {' '.join(cmd)} (rc={proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )

    out = proc.stdout
    datos = {
        "modo": modo,
        "politica": politica,
        "L": L,
        "E": E,
        "K": K,
        "dur_lec_us": d_lec,
        "dur_esc_us": d_esc,
        "inconsistencias": int(re.search(r"inconsistencias=(\d+)", out).group(1)),
        "colisiones_escritora": int(re.search(r"colisiones_escritora=(\d+)", out).group(1)),
        "max_lectoras": int(re.search(r"max_lectoras_simultaneas=(\d+)", out).group(1)),
        "tiempo_pared_ms": float(re.search(r"tiempo_pared_ms=([0-9.]+)", out).group(1)),
        "tiempo_cpu_ms": float(re.search(r"tiempo_cpu_ms=([0-9.]+)", out).group(1)),
        "correcto": re.search(r"correcto=(SI|NO)", out).group(1),
        "politica_ok": "",
        "evidencia": "",
        "fallo_ocupado": "",
        "fallo_esc_esp": "",
        "fallo_cas": "",
    }

    m_lec = re.search(r"espera_lectoras_us:\s*prom=([0-9.]+)\s*max=([0-9.]+)", out)
    m_esc = re.search(r"espera_escritoras_us:\s*prom=([0-9.]+)\s*max=([0-9.]+)", out)
    datos["espera_lec_prom_us"] = float(m_lec.group(1))
    datos["espera_lec_max_us"] = float(m_lec.group(2))
    datos["espera_esc_prom_us"] = float(m_esc.group(1))
    datos["espera_esc_max_us"] = float(m_esc.group(2))

    m_pol = re.search(r"politica_ok=(SI|NO)\s*evidencia=(\d+)", out)
    if m_pol:
        datos["politica_ok"] = m_pol.group(1)
        datos["evidencia"] = int(m_pol.group(2))

    m_at = re.search(
        r"fallos_atomic:\s*recurso_ocupado=(\d+)\s*escritoras_esperando=(\d+)\s*cas_fallido=(\d+)",
        out,
    )
    if m_at:
        datos["fallo_ocupado"] = int(m_at.group(1))
        datos["fallo_esc_esp"] = int(m_at.group(2))
        datos["fallo_cas"] = int(m_at.group(3))

    return datos


def correr_e1():
    print("=== Ejecutando E1 (correccion y prioridades) ===")
    variantes = [
        ("cond", "lectores"),
        ("cond", "escritores"),
        ("cond", "fifo"),
        ("atomic", "escritores"),
    ]

    filas = []
    resumen = []

    for cfg in CONFIGS_E1:
        for modo, politica in variantes:
            corridas = []
            for rep in range(1, REPETICIONES + 1):
                r = ejecutar_rw(modo, politica, cfg, notraza=False)
                r["rep"] = rep
                filas.append(r)
                corridas.append(r)

            todo_correcto = all(c["correcto"] == "SI" for c in corridas)
            todo_pol_ok = all(c["politica_ok"] == "SI" for c in corridas) if modo == "cond" else None

            res = {
                "config": f"L={cfg[0]} E={cfg[1]} K={cfg[2]} ({cfg[3]}/{cfg[4]}us)",
                "variante": f"{modo}/{politica}",
                "correcto": "SI" if todo_correcto else "NO",
                "politica_ok": ("SI" if todo_pol_ok else "NO") if modo == "cond" else "-",
                "max_lec_prom": round(statistics.mean(c["max_lectoras"] for c in corridas), 2),
                "evidencia_prom": round(statistics.mean(c["evidencia"] for c in corridas), 2) if modo == "cond" else "-",
                "ocupado_prom": round(statistics.mean(c["fallo_ocupado"] for c in corridas), 1) if modo == "atomic" else "-",
                "esc_esp_prom": round(statistics.mean(c["fallo_esc_esp"] for c in corridas), 1) if modo == "atomic" else "-",
                "cas_prom": round(statistics.mean(c["fallo_cas"] for c in corridas), 1) if modo == "atomic" else "-",
                "esp_lec_prom_us": round(statistics.mean(c["espera_lec_prom_us"] for c in corridas), 2),
                "esp_esc_prom_us": round(statistics.mean(c["espera_esc_prom_us"] for c in corridas), 2),
            }
            resumen.append(res)
            print(
                f"  {res['config']:30s} | {res['variante']:17s} | ok={res['correcto']} "
                f"pol={res['politica_ok']:2s} | maxL={res['max_lec_prom']} | "
                f"ev={res['evidencia_prom']} | fallos=({res['ocupado_prom']}, {res['esc_esp_prom']}, {res['cas_prom']})"
            )

    with open("resultados_e1_raw.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        writer.writeheader()
        writer.writerows(filas)

    with open("resultados_e1_resumen.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(resumen[0].keys()))
        writer.writeheader()
        writer.writerows(resumen)


def correr_e2():
    print("\n=== Ejecutando E2 (costo de sincronizacion, notraza) ===")
    variantes = [
        ("cond", "escritores"),
        ("atomic", "escritores"),
    ]

    filas = []
    resumen = []

    for cfg in CONFIGS_E2:
        for modo, politica in variantes:
            corridas = []
            for rep in range(1, REPETICIONES + 1):
                r = ejecutar_rw(modo, politica, cfg, notraza=True)
                r["rep"] = rep
                filas.append(r)
                corridas.append(r)

            res = {
                "config": f"L={cfg[0]} E={cfg[1]} K={cfg[2]} ({cfg[3]}/{cfg[4]}us)",
                "modo": modo,
                "pared_ms": round(statistics.mean(c["tiempo_pared_ms"] for c in corridas), 3),
                "cpu_ms": round(statistics.mean(c["tiempo_cpu_ms"] for c in corridas), 3),
                "esp_lec_prom_us": round(statistics.mean(c["espera_lec_prom_us"] for c in corridas), 2),
                "esp_lec_max_us": round(statistics.mean(c["espera_lec_max_us"] for c in corridas), 2),
                "esp_esc_prom_us": round(statistics.mean(c["espera_esc_prom_us"] for c in corridas), 2),
                "esp_esc_max_us": round(statistics.mean(c["espera_esc_max_us"] for c in corridas), 2),
                "max_lectoras": round(statistics.mean(c["max_lectoras"] for c in corridas), 2),
                "fallo_ocupado": round(statistics.mean(c["fallo_ocupado"] for c in corridas), 1) if modo == "atomic" else "-",
                "fallo_esc_esp": round(statistics.mean(c["fallo_esc_esp"] for c in corridas), 1) if modo == "atomic" else "-",
                "fallo_cas": round(statistics.mean(c["fallo_cas"] for c in corridas), 1) if modo == "atomic" else "-",
            }
            resumen.append(res)
            print(
                f"  {res['config']:32s} | {modo:6s} | pared={res['pared_ms']:8.3f}ms "
                f"cpu={res['cpu_ms']:8.3f}ms | lec(p/m)={res['esp_lec_prom_us']}/{res['esp_lec_max_us']}us "
                f"esc(p/m)={res['esp_esc_prom_us']}/{res['esp_esc_max_us']}us"
            )

    with open("resultados_e2_raw.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        writer.writeheader()
        writer.writerows(filas)

    with open("resultados_e2_resumen.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(resumen[0].keys()))
        writer.writeheader()
        writer.writerows(resumen)


def extraer_fragmento(ruta_traza, politica):
    pasos = []
    with open(ruta_traza) as f:
        for linea in f:
            idx, hebra, tipo, accion, turno = linea.split()
            pasos.append((int(idx), int(hebra), tipo, accion, int(turno)))

    lec_act = esc_act = lec_pend = esc_pend = 0
    objetivo = None

    for i, (_, _, tipo, accion, _) in enumerate(pasos):
        if accion == "Pide":
            if politica == "escritores" and tipo == "Lectora" and esc_pend > 0 and objetivo is None:
                objetivo = i
            if tipo == "Lectora":
                lec_pend += 1
            else:
                esc_pend += 1
        elif accion == "Entra":
            if politica == "lectores" and tipo == "Lectora" and esc_pend > 0 and objetivo is None:
                objetivo = i
            if politica == "fifo" and tipo == "Lectora" and lec_act > 0 and objetivo is None:
                objetivo = i
            if tipo == "Lectora":
                lec_pend -= 1
                lec_act += 1
            else:
                esc_pend -= 1
                esc_act += 1
        elif accion == "Sale":
            if tipo == "Lectora":
                lec_act -= 1
            else:
                esc_act -= 1

    if objetivo is None:
        return ["(No se detecto evento de evidencia en esta corrida)\n"]

    ini = max(0, objetivo - 6)
    fin = min(len(pasos), objetivo + 10)
    lineas = []
    for idx, hebra, tipo, accion, turno in pasos[ini:fin]:
        marca = " <-- evidencia" if idx == objetivo else ""
        lineas.append(f"[{idx:5d}] H{hebra:<2d} {tipo:<9s} {accion:<5s} turno={turno}{marca}\n")
    return lineas


def generar_trazas_anexo():
    print("\n=== Generando fragmentos de traza para anexo ===")
    casos = [
        ("lectores", (6, 2, 50, 500, 200)),
        ("escritores", (2, 6, 50, 500, 200)),
        ("fifo", (6, 2, 50, 200, 500)),
    ]

    with open("trazas_anexo.txt", "w") as salida:
        for politica, cfg in casos:
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                ruta_tmp = tmp.name
            try:
                ejecutar_rw("cond", politica, cfg, notraza=False, dump_traza=ruta_tmp)
                salida.write(f"=== Politica: {politica} (L={cfg[0]} E={cfg[1]} K={cfg[2]} dur={cfg[3]}/{cfg[4]}us) ===\n")
                salida.writelines(extraer_fragmento(ruta_tmp, politica))
                salida.write("\n")
            finally:
                if os.path.exists(ruta_tmp):
                    os.remove(ruta_tmp)

    print("Fragmentos guardados en trazas_anexo.txt")


if __name__ == "__main__":
    if not os.path.exists(BINARIO):
        print(f"Error: no existe {BINARIO}. Ejecuta 'make' primero.", file=sys.stderr)
        sys.exit(1)

    correr_e1()
    correr_e2()
    generar_trazas_anexo()
    print("\nListo. Archivos generados: resultados_e1_*.csv, resultados_e2_*.csv, trazas_anexo.txt")