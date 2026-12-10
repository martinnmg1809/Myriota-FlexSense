// Arnes de prueba para payload.h. NO forma parte del firmware del FlexSense:
// lo compila test_payload.py para el host y lo corre contra el decodificador
// de Python. Es lo que detecta si payload.h y payload.py se desincronizan.
//
// Empaqueta ESQUEMA_LLUVIA con los valores recibidos por argv e imprime el
// payload en hexadecimal.
//
//   ./payload_selftest <sec> <tiempo> <acum> <periodo> <pico> <media>
//                      <tipo_wmo> <tipos_vistos> <min_lluvia> <bateria>

#include <stdio.h>
#include <stdlib.h>

#include "payload.h"

int main(int argc, char **argv) {
  if (argc != 11) {
    fprintf(stderr, "argumentos: esperaba 10, recibi %d\n", argc - 1);
    return 2;
  }

  const uint32_t secuencia = (uint32_t)strtoul(argv[1], NULL, 10);
  const uint32_t tiempo = (uint32_t)strtoul(argv[2], NULL, 10);
  const double acumulado = strtod(argv[3], NULL);
  const double periodo = strtod(argv[4], NULL);
  const double pico = strtod(argv[5], NULL);
  const double media = strtod(argv[6], NULL);
  const uint32_t tipo_wmo = (uint32_t)strtoul(argv[7], NULL, 10);
  const uint32_t tipos_vistos = (uint32_t)strtoul(argv[8], NULL, 10);
  const uint32_t minutos = (uint32_t)strtoul(argv[9], NULL, 10);
  const double bateria = strtod(argv[10], NULL);

  uint8_t buf[PAYLOAD_MAX_BYTES];
  payload_writer w;
  payload_init(&w, buf, sizeof(buf));

  // Mismo orden y anchos que ESQUEMA_LLUVIA en payload.py.
  payload_put(&w, secuencia, 8);
  payload_put(&w, tiempo, 30);
  payload_put_scaled(&w, acumulado, 0.0, 26214.3, 18);
  payload_put_scaled(&w, periodo, 0.0, 409.5, 12);
  payload_put_log(&w, pico, 0.1, 300.0, 10);
  payload_put_log(&w, media, 0.1, 300.0, 10);
  payload_put(&w, tipo_wmo, 7);
  payload_put(&w, tipos_vistos, 6);
  payload_put(&w, minutos, 10);
  payload_put_scaled(&w, bateria, 2000.0, 3600.0, 8);

  if (!payload_ok(&w)) {
    fprintf(stderr, "payload invalido (overflow)\n");
    return 1;
  }

  const size_t n = payload_size(&w);
  for (size_t i = 0; i < n; i++) printf("%02x", buf[i]);
  printf("\n");
  return 0;
}
