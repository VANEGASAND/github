#include "instrumento.hpp"

#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
int entero(const std::string& texto, int minimo, int maximo) {
    std::size_t usados = 0;
    const long valor = std::stol(texto, &usados);
    if (usados != texto.size() || valor < minimo || valor > maximo) {
        throw std::invalid_argument("entero fuera de rango: " + texto);
    }
    return static_cast<int>(valor);
}

Opciones argumentos(int argc, char** argv) {
    if (argc < 2) throw std::invalid_argument("falta el modo barrido o fijo");
    const std::string modo = argv[1];
    if (modo != "barrido" && modo != "fijo") throw std::invalid_argument("modo desconocido");
    Opciones o;
    o.barrido = modo == "barrido";
    if (const char* ruta = std::getenv("BIOFET_RUTA")) o.ruta = ruta;
    for (int i = 2; i < argc; i += 2) {
        if (i + 1 == argc) throw std::invalid_argument("falta el valor para " + std::string(argv[i]));
        const std::string clave = argv[i], valor = argv[i + 1];
        if (clave == "--ruta") o.ruta = valor;
        else if (clave == "--pasos" && o.barrido) o.pasos = entero(valor, 2, 4096);
        else if (clave == "--repeticiones") o.repeticiones = entero(valor, 1, 100000);
        else if (clave == "--dac0" && !o.barrido) o.dac0 = entero(valor, 0, 4095);
        else if (clave == "--dac1" && !o.barrido) o.dac1 = entero(valor, 0, 4095);
        else throw std::invalid_argument("opción no válida en " + modo + ": " + clave);
    }
    return o;
}
}

void escribir(const std::string& ruta, int valor) {
    // Abrir únicamente atributos existentes. Un nodo ausente indica un problema del driver.
    const int fd = open(ruta.c_str(), O_WRONLY | O_TRUNC | O_CLOEXEC);
    if (fd < 0) throw std::runtime_error(ruta + ": " + std::strerror(errno));
    const std::string dato = std::to_string(valor) + "\n";
    ssize_t n;
    do {
        n = write(fd, dato.data(), dato.size());
    } while (n < 0 && errno == EINTR);
    const int error = errno;
    const int cierre = close(fd);
    if (n < 0) throw std::runtime_error(ruta + ": " + std::strerror(error));
    if (n != static_cast<ssize_t>(dato.size()) || cierre != 0) {
        throw std::runtime_error("escritura incompleta en " + ruta);
    }
}

int leer_adc(const std::string& ruta) {
    std::ifstream atributo(ruta);
    int valor;
    char extra;
    if (!(atributo >> valor) || valor < 0 || valor > 65535 || (atributo >> extra)) {
        throw std::runtime_error("lectura ADC inválida en " + ruta);
    }
    return valor;
}

int main(int argc, char** argv) {
    try {
        adquirir(argumentos(argc, argv), std::cout);
        if (!std::cout.flush()) throw std::runtime_error("falló la salida CSV");
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "biofet-adquirir: " << e.what() << '\n';
        return 1;
    }
}
