# Nota para continuar el lunes 30-11-2026

> **Actualización del 30-11-2026:** la sonda YL-69 estaba corroída y se **reemplazó** por una
> DFRobot Moisture Sensor V2 (ver [hallazgo_corrosion_y_voltaje.md](hallazgo_corrosion_y_voltaje.md)). Los
> pasos 3 y 4 de esta nota quedaron superados: seguir los de
> [ESTADO_DESPLIEGUE.md](ESTADO_DESPLIEGUE.md#cambio-de-sonda-de-la-cama-a-pendiente-30-11-2026).

**Escrita:** sábado 28-11-2026, 11:20 · **actualizada** a las 12:50  ·  **Versión en el servidor:**
`502664a` (migración 008 aplicada; todo lo del sábado ya está subido y desplegado)  ·  Estado completo en [ESTADO_DESPLIEGUE.md](ESTADO_DESPLIEGUE.md).

## Dónde quedamos

- La Cama A envía lecturas cada 30 s a https://huerto.mjvirtual.cl sin cortes importantes.
- **El % de humedad lo calcula el servidor**, con una calibración **provisional**:
  seco 3160 mV = 0 %, mojado 980 mV = 100 %. El sábado a las 11:16 marcaba 1422 mV → 79,7 %, y a las 12:45,
  1441 mV → 78,9 % (una diferencia pequeña, dentro del ruido de la sonda).
- El «mojado» de 980 mV es el valor más bajo registrado (27-11, 17:42), no una medición con la
  tierra saturada. Por eso los % todavía no son confiables: sirven para ver si la humedad sube o
  baja.
- En esta sonda, **menos mV = más húmedo**. Del viernes en la noche al sábado en la mañana bajó de
  1700 a 1422 mV: la sonda indica que la tierra **se humedeció**, aunque no se regó (por confirmar).

- **Hecho el sábado en la tarde:** el formulario de la portada envía de verdad el correo a
  macarena@mjamett.cl, y la portada tiene la historia del prototipo y el equipo, con el menú
  actualizado.

## Lunes: pasos en orden

### 1. Revisar el fin de semana (antes de tocar nada)

- En https://huerto.mjvirtual.cl/cama/1, gráfico de 7 días: ¿la humedad bajó de día y subió de
  noche? ¿Siguió subiendo sin riego?
  - Si **sube sin riego todo el tiempo**, sospechar de la sonda (corrosión o deriva): revisar la
    sonda YL-69 al sacarla.
- Anotar los mV de ahora en `/api/camas/cama-a/ultima` (`suelo_mv`), para comparar después del
  riego.
- **Visto el sábado 28-11 a las 19:11:** en 24 h la humedad pasó de 67 % a 79 % **sin riego**,
  casi siempre subiendo y sin ciclo de día y noche. Se sospecha de la sonda: está alimentada a
  3,3 V las 24 horas (`SUELO_ALIM_GPIO -1` en `config.h`). Con corriente continua, una sonda
  resistiva como la YL-69 sufre **electrólisis**: un diente se corroe, se acumulan iones y la
  tierra conduce cada vez mejor. Eso baja los mV, y en esta sonda menos mV significa «más húmeda».
  Por eso ya aparece un aviso **falso** de «exceso de agua: no riegues hoy». No hacerle caso:
  revisar la tierra con el dedo.

### 2. Probar la sonda al aire (antes de regar y antes de recablear)

1. Sacar la sonda de la maceta, sin desconectar nada, y dejarla **al aire**, sin tocar los dientes.
2. Esperar **2 a 3 minutos** (el nodo envía cada 30 s) y anotar `suelo_mv` en
   `/api/camas/cama-a/ultima`.
3. Comparar con el «seco» original de **3160 mV**:
   - Si da **cerca de 3160 mV**, la sonda y el módulo están bien al aire. La deriva viene del
     contacto con la tierra y la electrólisis, y el paso 3 debería frenarla.
   - Si da **bastante menos** (unos 200 mV menos o más), el módulo o la sonda ya derivaron.
4. Mirar los dos dientes de la sonda: si uno está **oscuro, comido o sin la capa metálica**, la
   sonda está corroída. Conviene cambiarla por una nueva (y, más adelante, por una capacitiva,
   que no tiene metal expuesto a la corriente).

### 3. Encender la sonda solo al medir (cableado al GPIO 25 y subir el programa)

Esta vez **sí hay que conectar la placa al PC**. El firmware ya está preparado: solo cambian un
cable y una línea.

1. Desconectar el cargador USB de la placa.
2. Mover el cable **VCC del módulo de la sonda** (el LM393): sacarlo de 3,3 V y conectarlo al
   **pin S (señal) del GPIO 25** en la placa de expansión, **no** al pin V. El cable AO sigue en el
   GPIO 34 y GND sigue igual.
3. En `firmware/nodo/config.h`, cambiar `#define SUELO_ALIM_GPIO -1` por
   `#define SUELO_ALIM_GPIO 25`. `SUELO_ESPERA_ALIM_MS` queda en 100.
4. Subir el programa desde el PC y volver a dejar la placa con su cargador en la sala.
5. Comprobar en el monitor serie, o en `/api/camas/cama-a/ultima`, que siguen llegando lecturas
   y que `suelo_mv` tiene un valor razonable. Ahora la sonda recibe corriente unos 100 ms cada
   30 s, en lugar de las 24 horas.
6. Si en el paso 2 la sonda se veía corroída, cambiarla ahora, antes de calibrar.

### 4. Recalibrar «seco» y «mojado» (desde la web, con el cableado nuevo)

Se calibra **después** del paso 3: con la sonda alimentada de otra forma, los mV pueden cambiar
un poco, y una calibración hecha antes quedaría mal.

1. **Seco:** con la sonda al aire, esperar 2 a 3 minutos, entrar a
   https://huerto.mjvirtual.cl/configuracion/ con el PIN y, en «Calibración de la sonda de suelo
   de Cama A», apretar **«Usar la lectura actual como seco»**.
2. Enterrar la sonda de nuevo junto a las plantas, en el mismo lugar, y apretar la tierra
   alrededor.
3. **Mojado:** regar bien alrededor de la sonda hasta que la tierra quede **saturada** (que no
   absorba más) y esperar **unos 5 minutos** para que la lectura se estabilice.
4. Dejar marcada **«Aplicar también a las lecturas ya guardadas»** y apretar **«Usar la lectura
   actual como mojado»**.
5. Comprobar el mensaje verde: dice cuántos mV se usaron (el promedio de las últimas lecturas) y
   cuántas lecturas del historial cambiaron. Ahora la cama debería marcar cerca de 100 %.
6. Ojo: recalcular el historial no corrige la deriva del fin de semana. Esas lecturas
   seguirán mostrando la subida falsa, porque la deriva cambió con el tiempo.

### 5. Revisar en los días siguientes

- Que la curva **baje entre riegos** (la tierra se seca) y que los riegos aparezcan como
  «Riego detectado».
- Que la tendencia diga «Bajando» y estime las horas hasta el mínimo cuando se está secando.
- Que no vuelva el aviso falso de «exceso de agua» sin riego. Si la curva sigue subiendo sin riego
  con el cableado nuevo, la sonda está dañada: cambiarla.
- La Cama A ya tiene cultivo (tomate): sus avisos están activos.

### 6. Cuando haya tiempo (no urgente)

- Copiar los valores finales del paso 4 en `firmware/nodo/config.h` (`SUELO_MV_SECO` y
  `SUELO_MV_MOJADO`) y volver a subir el programa: la OLED y el LED de la placa siguen con
  mojado 2042 mV y muestran 100 %. Es una segunda subida, porque en el paso 3 todavía no se
  conocen esos valores.
- Formulario de la portada: ✅ listo el sábado (llega a macarena@mjamett.cl). Si quieres, revisa
  en cPanel → «Consultar Email» de la cuenta del sistema `qdvpctdb` los correos que quedaron
  atrapados ahí antes del arreglo del enrutamiento (pruebas del formulario y otros a @mjamett.cl).
- Revisar los registros del procesador: `docker compose logs --tail 50 procesador` (sin `ERROR`).
- La instalación del 27-11 (la sonda al aire, de 0 % a 100 %) aparece como un «Riego detectado»
  falso. Si molesta, se puede marcar ese tramo como «instalación» para que no cuente.

### 7. Portada (cuando haya material nuevo)

- Todo lo que diga la portada tiene que ser real: antes de agregar datos, confirmarlos.
- Ideas que quedaron abiertas: fotos del huerto completo y del espacio Yuschamau, fotos del equipo,
  y una actualización de la historia del prototipo después de la recalibración del lunes (por
  ejemplo, cómo se ve la curva de humedad entre riegos).
