// Prueba de transmision satelital - Myriota FlexSense
// Objetivo: verificar que el modulo encola y transmite mensajes a la constelacion.
//
// Que hace:
//   1. Al arrancar, programa el job de envio "lo antes posible" (ASAP).
//   2. Cada MINUTOS_ENTRE_ENVIOS arma un paquete de 8 bytes y lo encola.
//   3. Guarda la cola en memoria persistente (sobrevive a un reset / desconexion USB).
//   4. Imprime por el puerto serie (115200 8N1) el estado de cada mensaje de la cola.
//
// La transmision real no ocurre al encolar: el mensaje queda PENDING y se envia
// cuando pasa un satelite por encima. Los horarios de paso se consultan en
// Device Manager -> Access Times.

#include <stdio.h>
#include "flex.h"

#define APPLICATION_NAME "Prueba de envio FlexSense v1"

// Intervalo corto a proposito: para un test queremos varios mensajes en la cola
// antes del siguiente paso satelital. En produccion esto serian horas, no minutos.
#define MINUTOS_ENTRE_ENVIOS 15

// Payload de 8 bytes. Myriota cobra y limita por bytes, asi que se envia binario
// empaquetado, no texto. El decodificado se hace del lado del servidor.
typedef struct {
  uint16_t secuencia;   // contador incremental: detecta mensajes perdidos
  uint32_t tiempo;      // timestamp Unix tomado del reloj sincronizado por GNSS
  uint16_t bateria_mv;  // voltaje de bateria en mV (0 si esta con alimentacion externa)
} __attribute__((packed)) mensaje_prueba;

static const char *TextoEstado(const FLEX_MessageTransmitStatus estado) {
  switch (estado) {
    case FLEX_MSG_TRANSMIT_PENDING:
      return "PENDIENTE";
    case FLEX_MSG_TRANSMIT_ONGOING:
      return "TRANSMITIENDO";
    case FLEX_MSG_TRANSMIT_COMPLETE:
      return "ENVIADO";
    case FLEX_MSG_TRANSMIT_EXPIRED:
      return "EXPIRADO";
  }
  return "DESCONOCIDO";
}

static void ImprimirCola(void) {
  const int slots_totales = FLEX_MessageSlotsMax();
  FLEX_MessageStatus estados[slots_totales];

  const int cantidad = FLEX_MessageQueueStatus(estados, slots_totales);

  printf("\n==== Cola de mensajes ====\n");
  printf("Slots libres: %d / %d\n", FLEX_MessageSlotsFree(), slots_totales);
  printf("Bytes libres: %d\n", (int)FLEX_MessageBytesFree());

  if (cantidad < 0) {
    printf("ERROR: no se pudo leer el estado de la cola (%d)\n\n", cantidad);
    return;
  }
  if (cantidad == 0) {
    printf("La cola esta vacia.\n\n");
    return;
  }

  printf("\n %-10s | %-14s\n", "ID", "Estado");
  printf("-----------------------------\n");
  for (int i = 0; i < cantidad; i++) {
    printf(" %-10u | %-14s\n", estados[i].id, TextoEstado(estados[i].status));
  }
  printf("==========================\n\n");
}

static time_t EnviarMensaje(void) {
  static uint16_t secuencia = 0;
  mensaje_prueba msg;

  int32_t bateria = 0;
  if (FLEX_GetBatteryVoltage(&bateria) != FLEX_SUCCESS) {
    printf("AVISO: no se pudo leer la bateria, se envia 0\n");
    bateria = 0;
  }

  msg.secuencia = secuencia;
  msg.tiempo = FLEX_TimeGet();
  msg.bateria_mv = (uint16_t)bateria;

  // Chequeos de capacidad: si la cola esta llena, FLEX_MessageSchedule reemplaza
  // un mensaje viejo sin avisar. Preferimos saltar este envio y no perder datos.
  if (FLEX_MessageSlotsFree() == 0) {
    printf("AVISO: no hay slots libres, se saltea este envio\n");
    goto proximo;
  }
  if (FLEX_MessageBytesFree() < sizeof(msg)) {
    printf("AVISO: no hay bytes libres para %d bytes, se saltea este envio\n", (int)sizeof(msg));
    goto proximo;
  }

  const int id = FLEX_MessageSchedule((const uint8_t *)&msg, sizeof(msg));
  if (id < 0) {
    printf("ERROR: fallo al encolar el mensaje (%d)\n", id);
    goto proximo;
  }

  printf("\n--> Mensaje encolado OK | ID=%d sec=%u t=%lu bat=%umV (%d bytes)\n", id, msg.secuencia,
    (unsigned long)msg.tiempo, msg.bateria_mv, (int)sizeof(msg));
  secuencia++;

  // Persiste la cola: si se resetea o se desconecta el USB antes del paso
  // satelital, los mensajes no se pierden.
  FLEX_MessageSave();

  // Parpadeo de confirmacion visual. Breve, el LED consume bateria.
  FLEX_LEDGreenStateSet(FLEX_LED_ON);
  FLEX_Sleep(1);
  FLEX_LEDGreenStateSet(FLEX_LED_OFF);

proximo:
  ImprimirCola();
  return FLEX_MinutesFromNow(MINUTOS_ENTRE_ENVIOS);
}

// Punto de entrada de la aplicacion de usuario. Debe existir o el link falla.
void FLEX_AppInit() {
  printf("\n=== %s ===\n", APPLICATION_NAME);
  printf("Flex SDK: %s\n", FLEX_VersionString());
  printf("Un mensaje cada %d minutos. Esperando sincronizacion GNSS...\n", MINUTOS_ENTRE_ENVIOS);

  FLEX_JobSchedule(EnviarMensaje, FLEX_ASAP());
}
