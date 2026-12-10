#include "instrumento.hpp"

#include <cmath>
#include <iomanip>
#include <ostream>

std::int32_t corriente_centesimas(int codigo) {
    const std::int32_t centrado = codigo - 32768;
    const std::int32_t centesimas = (centrado / 20) * 100;
    return centesimas;
}

// P6: implementad el constructor y los métodos de Instrumento con la ruta
// privada y las operaciones sobre archivos que ya usa adquirir().

void adquirir(const Opciones& o, std::ostream& salida) {
    // P6: construid un Instrumento con la ruta solicitada.
    salida << "paso,repeticion,dac0,dac1,adc0,adc1,i0_nA,i1_nA,dif_nA\n";
    salida << std::fixed << std::setprecision(2);
    const int pasos = o.barrido ? o.pasos : 1;
    for (int paso = 0; paso < pasos; ++paso) {
        // TODO: calcula el código del barrido con ambos extremos y redondeo.
        const int rampa = 0;
        const int dac0 = o.barrido ? rampa : o.dac0;
        const int dac1 = o.barrido ? rampa : o.dac1;
        // P6: sustituid esta escritura por un método que aplique ambas consignas.
        escribir(o.ruta + "/dac0", dac0);
        for (int rep = 0; rep < o.repeticiones; ++rep) {
            // P6: usad el objeto para disparar y después leer ambos canales.
            escribir(o.ruta + "/trigger", 1);
            const int adc0 = leer_adc(o.ruta + "/adc0");
            const int adc1 = leer_adc(o.ruta + "/adc1");
            const std::int32_t i0_centesimas = corriente_centesimas(adc0);
            const std::int32_t i1_centesimas = corriente_centesimas(adc1);
            const std::int32_t diferencia_centesimas = i0_centesimas - i1_centesimas;
            salida << paso << ',' << rep << ',' << dac0 << ',' << dac1 << ','
                   << adc0 << ',' << adc1 << ',' << i0_centesimas / 100.0 << ','
                   << i1_centesimas / 100.0 << ',' << diferencia_centesimas / 100.0 << '\n';
        }
    }
}
