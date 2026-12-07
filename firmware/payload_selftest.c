// Arnes de prueba para payload.h. NO forma parte del firmware del FlexSense:
// lo compila test_payload.py para el host y lo corre contra el decodificador
// de Python. Es lo que detecta si payload.h y payload.py se desincronizan.
//
// Empaqueta el esquema de ejemplo con los valores recibidos por argv e imprime
// el payload en hexadecimal.
//
//   ./payload_selftest <sec> <tiempo_crudo> <temp> <hum> <pres> <bat> <estado>

#include <stdio.h>
#include <stdlib.h>

#include "payload.h"

int main(int argc, char **argv) {
  if (argc != 8) {
    fprintf(stderr, "argumentos: esperaba 7, recibi %d\n", argc - 1);
    return 2;
  }

  const uint32_t secuencia = (uint32_t)strtoul(argv[1], NULL, 10);
  const uint32_t tiempo = (uint32_t)strtoul(argv[2], NULL, 10);
  const double temperatura = strtod(argv[3], NULL);
  const double humedad = strtod(argv[4], NULL);
  const double presion = strtod(argv[5], NULL);
  const double bateria = strtod(argv[6], NULL);
  const uint32_t estado = (uint32_t)strtoul(argv[7], NULL, 10);

  uint8_t buf[PAYLOAD_MAX_BYTES];
  payload_writer w;
  payload_init(&w, buf, sizeof(buf));

  // Mismo orden y anchos que ESQUEMA_EJEMPLO en payload.py.
  payload_put(&w, secuencia, 8);
  payload_put(&w, tiempo, 30);
  payload_put_scaled(&w, temperatura, -40.0, 85.0, 11);
  payload_put_scaled(&w, humedad, 0.0, 100.0, 10);
  payload_put_scaled(&w, presion, 300.0, 1100.0, 13);
  payload_put_scaled(&w, bateria, 2000.0, 3600.0, 8);
  payload_put(&w, estado, 4);

  if (!payload_ok(&w)) {
    fprintf(stderr, "payload invalido (overflow)\n");
    return 1;
  }

  const size_t n = payload_size(&w);
  for (size_t i = 0; i < n; i++) printf("%02x", buf[i]);
  printf("\n");
  return 0;
}
