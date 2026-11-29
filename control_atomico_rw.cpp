#include "control_atomico_rw.hpp"

#include <thread>

ControlAtomicoRW::ControlAtomicoRW(int num_hebras)
    : contadores_por_hebra(static_cast<std::size_t>(num_hebras)) {}

void ControlAtomicoRW::entrar_lectura() {
    auto& cont = contadores_por_hebra[static_cast<std::size_t>(id_hebra)];

    while (true) {
        std::uint64_t estado_actual = estado.load();
        const bool escritor_activo = (estado_actual & BIT_ESC_ACTIVA) != 0;
        const std::uint64_t escritores_esperando =
            (estado_actual & MASK_ESC_ESP) >> SHIFT_ESC_ESP;

        if (escritor_activo) {
            cont.recurso_ocupado++;
            std::this_thread::yield();
            continue;
        }

        if (escritores_esperando > 0) {
            cont.escritoras_esperando++;
            std::this_thread::yield();
            continue;
        }

        const std::uint64_t nuevo = estado_actual + UNO_LECTORA;
        if (estado.compare_exchange_weak(estado_actual, nuevo)) {
            return;
        }

        cont.cas_fallido++;
    }
}

void ControlAtomicoRW::salir_lectura() {
    estado.fetch_sub(UNO_LECTORA);
}

void ControlAtomicoRW::entrar_escritura() {
    auto& cont = contadores_por_hebra[static_cast<std::size_t>(id_hebra)];

    // Registrar escritora esperando antes de competir por la admisión (R9)
    estado.fetch_add(UNO_ESC_ESP);

    while (true) {
        std::uint64_t estado_actual = estado.load();
        const std::uint64_t lectores_activos = estado_actual & MASK_LECTORAS;
        const bool escritor_activo = (estado_actual & BIT_ESC_ACTIVA) != 0;

        if (lectores_activos > 0 || escritor_activo) {
            cont.recurso_ocupado++;
            std::this_thread::yield();
            continue;
        }

        // Descontar de esperando y marcar activa en un único CAS (R9)
        const std::uint64_t nuevo = estado_actual - UNO_ESC_ESP + BIT_ESC_ACTIVA;
        if (estado.compare_exchange_weak(estado_actual, nuevo)) {
            return;
        }

        cont.cas_fallido++;
    }
}

void ControlAtomicoRW::salir_escritura() {
    estado.fetch_sub(BIT_ESC_ACTIVA);
}

std::optional<MetricasAtomicas> ControlAtomicoRW::obtener_metricas_atomicas() const {
    MetricasAtomicas metricas{};
    for (const auto& contadores : contadores_por_hebra) {
        metricas.recurso_ocupado += contadores.recurso_ocupado;
        metricas.escritoras_esperando += contadores.escritoras_esperando;
        metricas.cas_fallido += contadores.cas_fallido;
    }
    return metricas;
}