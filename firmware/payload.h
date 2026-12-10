// Empaquetador de bits para payloads satelitales.
//
// El limite duro de un mensaje Myriota son 20 bytes. Un struct de C alineado
// desperdicia mucho: un float son 4 bytes y una temperatura con 0.1 grados de
// resolucion entra en 11 bits. Esto escribe campos de ancho arbitrario, pegados,
// sin respetar limites de byte.
//
// Portable: no depende de flex.h, asi que compila igual para el ARM del FlexSense
// y para el host (lo que permite testearlo contra el decodificador de Python).
//
// Orden de bits: MSB primero dentro del stream. El decodificador de Python usa
// el mismo orden; test_payload.py lo verifica.

#ifndef PAYLOAD_H
#define PAYLOAD_H

#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define PAYLOAD_MAX_BYTES 20

typedef struct {
  uint8_t *buf;
  size_t capacity_bits;
  size_t bit_pos;
  bool overflow;  // true si algun put no entro: el payload NO es valido
} payload_writer;

static inline void payload_init(payload_writer *w, uint8_t *buf, size_t capacity_bytes) {
  w->buf = buf;
  w->capacity_bits = capacity_bytes * 8;
  w->bit_pos = 0;
  w->overflow = false;
  for (size_t i = 0; i < capacity_bytes; i++) buf[i] = 0;
}

// Escribe los 'bits' menos significativos de 'value'. Hasta 32 bits por llamada.
// Si no entra, marca overflow y no escribe nada.
static inline void payload_put(payload_writer *w, uint32_t value, unsigned bits) {
  if (bits == 0 || bits > 32) {
    w->overflow = true;
    return;
  }
  if (w->bit_pos + bits > w->capacity_bits) {
    w->overflow = true;
    return;
  }
  // Descarta bits altos fuera de rango en vez de corromper campos vecinos.
  if (bits < 32) value &= (((uint32_t)1 << bits) - 1);

  for (unsigned i = 0; i < bits; i++) {
    const unsigned bit = (value >> (bits - 1 - i)) & 1u;
    const size_t p = w->bit_pos + i;
    if (bit) w->buf[p / 8] |= (uint8_t)(0x80u >> (p % 8));
  }
  w->bit_pos += bits;
}

// Cuantiza un valor real a 'bits' dentro de [min, max] y lo escribe.
// Satura en los extremos: un sensor fuera de rango da el tope, no basura.
static inline void payload_put_scaled(
  payload_writer *w, double value, double min, double max, unsigned bits) {
  if (bits == 0 || bits > 32 || !(max > min)) {
    w->overflow = true;
    return;
  }
  const uint32_t niveles = (bits == 32) ? 0xFFFFFFFFu : ((uint32_t)1 << bits) - 1u;
  if (value < min) value = min;
  if (value > max) value = max;
  const double norm = (value - min) / (max - min);
  payload_put(w, (uint32_t)(norm * (double)niveles + 0.5), bits);
}

// Cuantiza en escala logaritmica. Para magnitudes que abarcan varios ordenes
// de magnitud (intensidad de lluvia: 0.1 a 300 mm/h) el escalado lineal
// desperdicia casi toda la resolucion en valores altos y raros. En log, el paso
// es un porcentaje constante del valor, asi que una llovizna de 0.2 mm/h se
// resuelve tan bien como un chaparron de 100.
//
// El valor crudo 0 se reserva para el cero exacto: "no llovio" es el caso mas
// frecuente y tiene que viajar sin error de cuantizacion. El rango [min, max]
// se mapea a los crudos 1..(2^bits - 1).
//
// Requiere min > 0.
static inline void payload_put_log(
  payload_writer *w, double value, double min, double max, unsigned bits) {
  if (bits < 2 || bits > 32 || !(min > 0.0) || !(max > min)) {
    w->overflow = true;
    return;
  }
  if (value <= 0.0) {
    payload_put(w, 0, bits);
    return;
  }
  const uint32_t niveles = ((uint32_t)1 << bits) - 1u;  // crudos utiles: 1..niveles
  if (value < min) value = min;
  if (value > max) value = max;
  const double norm = log(value / min) / log(max / min);
  payload_put(w, 1u + (uint32_t)(norm * (double)(niveles - 1u) + 0.5), bits);
}

// Bytes ocupados, redondeando hacia arriba. Es lo que se le pasa a
// FLEX_MessageSchedule(). Los bits sobrantes del ultimo byte quedan en cero.
static inline size_t payload_size(const payload_writer *w) {
  return (w->bit_pos + 7) / 8;
}

static inline size_t payload_bits_used(const payload_writer *w) { return w->bit_pos; }

static inline bool payload_ok(const payload_writer *w) {
  return !w->overflow && payload_size(w) <= PAYLOAD_MAX_BYTES;
}

#endif  // PAYLOAD_H
