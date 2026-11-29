Tarea 2 - Sistemas Operativos 2026
Lectores y escritores: monitores y operaciones atomicas

1. Requisitos
-------------
- Compilador g++ con soporte para C++17 y pthread (Linux / WSL)
- make
- Python 3 (opcional, para automatizar los experimentos E1 y E2)

2. Compilacion
--------------
Para compilar el ejecutable principal:
    make

Para compilar la version instrumentada con ThreadSanitizer:
    make tsan

Para limpiar los ejecutables generados:
    make clean

3. Ejecucion manual
-------------------
Sintaxis:
    ./rw <modo> <politica> <L> <E> <K> <dur_lec_us> <dur_esc_us> [notraza]

Parametros:
    modo       : cond | atomic
    politica   : lectores | escritores | fifo
                 (el modo atomic solo admite la politica escritores)
    L, E       : numero de hebras lectoras y escritoras (L >= 1, E >= 1, L + E <= 1000)
    K          : numero de operaciones por hebra (K >= 1)
    dur_lec_us : duracion simulada de lectura en microsegundos (>= 0)
    dur_esc_us : duracion simulada de escritura en microsegundos (>= 0)
    notraza    : opcional, desactiva el registro y verificacion de traza (para E2)

Ejemplos:
    ./rw cond lectores 6 2 100 200 500
    ./rw cond escritores 6 2 100 200 500
    ./rw cond fifo 6 2 100 200 500
    ./rw atomic escritores 6 2 100 200 500
    ./rw cond escritores 6 2 100 200 500 notraza

Exportar la traza completa de una ejecucion (modo cond sin notraza):
    DUMP_TRAZA=traza.txt ./rw cond escritores 2 6 50 500 200

4. Reproduccion de experimentos (E1 y E2)
-----------------------------------------
Compilar y ejecutar el script de experimentos (5 repeticiones por configuracion):
    make
    python3 experimentos.py

El script genera:
    - resultados_e1_raw.csv / resultados_e1_resumen.csv
    - resultados_e2_raw.csv / resultados_e2_resumen.csv
    - trazas_anexo.txt (fragmentos de traza donde actua cada politica)

5. Verificacion de carreras de datos (ThreadSanitizer)
------------------------------------------------------
    make tsan
    ./rw_tsan cond lectores 8 8 100 0 0
    ./rw_tsan cond escritores 8 8 100 0 0
    ./rw_tsan cond fifo 8 8 100 0 0
    ./rw_tsan atomic escritores 8 8 100 0 0

6. Estructura de archivos
-------------------------
- control_rw.hpp          : Interfaz abstracta ControlRW y tipos compartidos
- monitor_rw.hpp/.cpp     : Monitor MonitorRW (politicas lectores, escritores y fifo + traza)
- verificador.hpp/.cpp    : Verificador independiente de traza y evidencia (verificar_traza)
- control_atomico_rw.hpp/.cpp : ControlAtomicoRW (prioridad escritores con atomicos y CAS)
- rw.cpp                  : CLI, creacion de hebras, registro compartido y mediciones
- Makefile                : Reglas de compilacion (all, tsan, clean)
- experimentos.py         : Script de automatizacion de pruebas E1/E2 y extraccion de trazas