#pragma once

#include <cstdint>
#include <iosfwd>
#include <string>
#include <utility>

struct Opciones {
    bool barrido;
    int pasos = 41;
    int repeticiones = 1;
    int dac0 = 2048;
    int dac1 = 2048;
    std::string ruta = "/dev/biofet";
};

class Instrumento {
public:
    explicit Instrumento(const std::string& ruta);
    void aplicar_consignas(int dac0, int dac1) const;
    void disparar() const;
    std::pair<int, int> leer_canales() const;

private:
    // P6: declarad el atributo que conserva la ruta de los dispositivos.
};

void escribir(const std::string& ruta, int valor);
int leer_adc(const std::string& ruta);
std::int32_t corriente_centesimas(int codigo);
void adquirir(const Opciones& opciones, std::ostream& salida);
