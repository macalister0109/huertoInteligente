/* Tablero principal: una tarjeta por cama, actualizada en tiempo real (SSE).
 *
 * En la pantalla del huerto se abre con ?kiosco=1. Solo en ese modo se
 * miden las latencias (CQ-02 y CQ-03), porque el navegador usa el reloj de
 * la Raspberry Pi, el mismo que reparte la hora a los nodos.
 */
"use strict";

(() => {
  const H = Huerto;
  const KIOSCO = document.body.dataset.kiosco === "1";
  const RECARGA_MS = 60_000;
  const RECARGA_CLIMA_MS = 5 * 60_000;
  // clima.js es opcional: si no cargó, las tarjetas se ven igual que siempre
  const Clima = typeof HuertoClima === "undefined" ? null : HuertoClima;

  const contenedor = document.getElementById("camas");
  const listaAbiertos = document.getElementById("avisos-abiertos");
  const listaResueltos = document.getElementById("avisos-resueltos");

  const tarjetas = new Map();      // nodo_id -> datos de la tarjeta
  const ultimoSeq = new Map();     // nodo_id -> seq ya mostrado (para medir latencia una vez)
  const avisosConfirmados = new Set();
  const comparaciones = new Map(); // nodo_id -> comparación con el exterior (o null)
  const tendencias = new Map();    // nodo_id -> {etiqueta, estimacion}
  const FLECHA = { "Secándose rápido": "↘↘", "Secándose lento": "↘", "Estable": "→", "Subiendo": "↗",
                   "Bajando": "↘" };
  const SIN_DATOS = "Sin datos suficientes";

  const ICONO = { verde: "✔", rojo: "!", gris: "?", sin_configurar: "⚙" };

  // Microcopy de las tarjetas: qué significa el color y qué hacer, en menos de 5 segundos.
  // Solo traduce el color y los avisos que ya calcula el procesador (no decide nada nuevo).
  const ETIQUETA = {
    verde: "Todo bien · cultivo protegido", rojo: "Acción necesaria",
    gris: "Sin lectura reciente", sin_configurar: "Falta configurar el cultivo",
  };
  const ACCION_AVISO = {
    suelo_seco: "Regar esta cama ahora",
    suelo_encharcado: "No regar hoy: la tierra tiene exceso de agua",
    helada: "Cubre la planta",
    calor: "Dale sombra y revisa la humedad",
    poca_luz: "Considera moverla a un lugar con más sol",
  };
  const ACCION_VERDE = "No hace falta regar ahora";
  const ACCION_GRIS = "Revisa el sensor o la conexión WiFi antes de regar (no decidas a ciegas)";
  // Igual que MINUTOS_SIN_DATOS_GRIS por defecto (120): pasado eso, la señal ya no es reciente
  const MINUTOS_SIN_SENAL = 120;
  // Cada cuánto mide el nodo (INTERVALO_LECTURA_S del servidor). «En vivo» mientras
  // no falten más de dos mediciones (y al menos 5 min).
  const INTERVALO_S = Number(document.body.dataset.intervaloS) || 300;
  const MINUTOS_EN_VIVO = Math.max(5, (2 * INTERVALO_S) / 60);
  const TEXTO_INTERVALO = INTERVALO_S % 60 === 0
    ? `${INTERVALO_S / 60} min` : `${INTERVALO_S} s`;

  const avisosPorCama = new Map(); // cama_id -> tipos de avisos abiertos
  const estadoVivo = document.getElementById("estado-vivo");

  // ------------------------------------------------------------ tarjetas

  function valor(etiqueta, numero, unidad, textoSinDato = "Sin dato", ideal = null) {
    const sinDato = numero === null || numero === undefined;
    return H.el("div", {},
      H.el("dt", {}, etiqueta),
      H.el("dd", { class: sinDato ? "sin-dato" : null }, sinDato ? textoSinDato : `${numero} ${unidad}`),
      // `ideal`: un texto o una lista de textos (cada uno en su línea)
      ...[].concat(ideal || []).filter((t) => t && !sinDato).map((t) => H.el("small", { class: "ideal" }, t)));
  }

  /** «ideal 30–70 %», «ideal desde 30 %» o null si la cama no tiene rango. */
  function textoIdeal(minimo, maximo, unidad) {
    const n = (v) => H.entero(v);
    if (minimo != null && maximo != null) return `ideal ${n(minimo)}–${n(maximo)} ${unidad}`;
    if (minimo != null) return `ideal desde ${n(minimo)} ${unidad}`;
    if (maximo != null) return `ideal hasta ${n(maximo)} ${unidad}`;
    return null;
  }

  /** Qué hacer con una cama en rojo, según sus avisos abiertos. */
  function accionRoja(t) {
    const tipos = avisosPorCama.get(t.cama_id) || [];
    const acciones = [...new Set(tipos.map((tipo) => ACCION_AVISO[tipo]).filter(Boolean))];
    return acciones.length ? acciones.join(" · ") : "Revisa la cama según el aviso";
  }

  function lineaAccion(t) {
    if (t.color === "rojo") {
      return [H.el("p", { class: "accion" }, accionRoja(t)),
        H.el("p", { class: "accion-nota" }, "Este aviso no se repite mientras la condición continúe.")];
    }
    if (t.color === "gris") return H.el("p", { class: "accion" }, ACCION_GRIS);
    return null;
  }

  function textoLuz(t) {
    if (t.horas_luz_hoy !== null && t.horas_luz_hoy !== undefined) return [H.decimal(t.horas_luz_hoy), "h"];
    // El título ya dice «Horas de luz hoy»: basta con «Sin datos» (no se corta en la columna)
    return [null, null, t.texto_luz ? "Sin datos" : "—"];
  }

  function crearTarjeta(t) {
    const l = t.lectura;
    const r = t.rango || {};
    const [luz, unidadLuz, sinLuz] = textoLuz(t);
    const pie = [];
    if (l) {
      const cuando = `${H.hace(l.medido_en)} (${H.hora(l.medido_en)})`;
      pie.push(H.el("span", {}, t.color === "gris" ? `Último dato válido: ${cuando}` : `Medido ${cuando}`));
    } else pie.push(H.el("span", {}, t.texto_lectura || "Sin lecturas"));
    if (t.conexion === "offline") pie.push(H.el("span", { class: "desconectado" }, "Equipo desconectado"));
    pie.push(H.el("a", { href: `/cama/${t.cama_id}` }, "Ver gráficos"));

    // En verde el mensaje del procesador («Todo bien») ya está en la etiqueta: se muestra la acción
    // Espacio duro antes de % y °C: «80 %» nunca se parte en dos líneas
    const mensaje = (t.color === "verde" ? ACCION_VERDE : t.mensaje || "").replace(/ (%|°C)/g, " $1");
    const luzMin = r.horas_luz_min != null ? `mín. ${H.decimal(r.horas_luz_min)} h` : null;

    return H.el("article", { class: `tarjeta estado-${t.color}`, id: `cama-${t.nodo_id}`, "aria-live": "polite" },
      H.el("header", { class: "tarjeta-cabecera" },
        H.el("h2", {}, t.nombre),
        H.el("span", { class: "cultivo" }, t.cultivo ? t.cultivo : "sin cultivo")),
      H.el("p", { class: "etiqueta-estado" }, ETIQUETA[t.color] || ""),
      H.el("p", { class: "mensaje" },
        H.el("span", { class: "icono", "aria-hidden": "true" }, ICONO[t.color] || "?"),
        H.el("span", {}, mensaje)),
      lineaAccion(t),
      H.el("dl", { class: "valores" },
        valor("Humedad del suelo", l ? H.entero(l.suelo_prom) : null, "%",
          (l && l.suelo_aviso) || "Sin dato",
          textoIdeal(r.humedad_min, r.humedad_max, "%")),
        valor("Temperatura", l ? H.entero(l.temp) : null, "°C", "Sin dato",
          textoIdeal(r.temp_min, r.temp_max, "°C")),
        valor("Horas de luz hoy", luz, unidadLuz, sinLuz,
          [luz !== null ? luzMin : null, l && l.lux != null ? `ahora ${H.entero(l.lux)} lx` : null])),
      lineaTendencia(tendencias.get(t.nodo_id)),
      Clima ? Clima.lineaTarjeta(comparaciones.get(t.nodo_id)) : null,
      H.el("p", { class: "pie-tarjeta" }, pie));
  }

  /** «Suelo: ↘ Secándose lento» (con la estimación hasta el mínimo, si hay),
   *  «Temperatura: ↗ Subiendo · sobre lo habitual» y «Luz hoy: similar a lo habitual». */
  function lineaTendencia(t) {
    if (!t) return null;
    const lineas = [];
    if (t.etiqueta && t.etiqueta !== SIN_DATOS) {
      const clase = t.etiqueta.startsWith("Secándose rápido") ? "tendencia rapido" : "tendencia";
      lineas.push(H.el("p", { class: clase },
        H.el("span", { "aria-hidden": "true" }, `${FLECHA[t.etiqueta] || ""} `),
        "Suelo: ", H.el("strong", {}, t.etiqueta)));
      if (t.estimacion) lineas.push(H.el("p", { class: "estimacion" }, t.estimacion));
    }
    const temp = t.temp;
    if (temp && (temp.etiqueta !== SIN_DATOS || temp.dias !== SIN_DATOS)) {
      const partes = [];
      if (temp.etiqueta !== SIN_DATOS) partes.push(temp.etiqueta);
      if (temp.dias !== SIN_DATOS) partes.push(temp.dias.toLowerCase());
      lineas.push(H.el("p", { class: "tendencia" },
        H.el("span", { "aria-hidden": "true" }, `${FLECHA[temp.etiqueta] || ""} `),
        "Temperatura: ", H.el("strong", {}, partes.join(" · "))));
    }
    if (t.luz && t.luz.dias !== SIN_DATOS) {
      lineas.push(H.el("p", { class: "tendencia" },
        `Luz ${t.luz.cuando === "ayer" ? "ayer" : "hoy"}: `, H.el("strong", {}, t.luz.dias.toLowerCase())));
    }
    return lineas.length ? lineas : null;
  }

  function dibujarTodas() {
    const ordenadas = [...tarjetas.values()].sort((a, b) => a.nombre.localeCompare(b.nombre, "es", { numeric: true }));
    contenedor.replaceChildren(...(ordenadas.length
      ? ordenadas.map(crearTarjeta)
      : [H.el("p", { class: "vacio" }, "Todavía no hay camas. Aparecen solas cuando un equipo envía su primera medición.")]));
    actualizarEstadoVivo();
  }

  function actualizarTarjeta(t) {
    const anterior = tarjetas.get(t.nodo_id) || {};
    // La tarjeta del procesador no trae el estado de conexión ni el rango ideal: se conservan
    const datos = { conexion: anterior.conexion, rango: anterior.rango, ...t };
    tarjetas.set(t.nodo_id, datos);
    const nodo = document.getElementById(`cama-${t.nodo_id}`);
    if (nodo && anterior.nombre === datos.nombre) nodo.replaceWith(crearTarjeta(datos));
    else dibujarTodas();
    actualizarEstadoVivo();
  }

  /** Indicador general: «En vivo», «Con retraso» o «Sin señal reciente», según la última medición. */
  function actualizarEstadoVivo() {
    if (!estadoVivo) return;
    const fechas = [...tarjetas.values()]
      .map((t) => t.lectura && t.lectura.medido_en).filter(Boolean)
      .map((iso) => new Date(iso).getTime());
    if (!fechas.length) { estadoVivo.hidden = true; return; }
    const ultima = new Date(Math.max(...fechas)).toISOString();
    const minutos = (Date.now() - Date.parse(ultima)) / 60000;
    let clase, texto;
    if (minutos <= MINUTOS_EN_VIVO) {
      clase = "vivo"; texto = `En vivo · Actualizado ${H.hace(ultima)} (el nodo mide cada ${TEXTO_INTERVALO})`;
    } else if (minutos <= MINUTOS_SIN_SENAL) {
      clase = "retraso"; texto = `Con retraso · Última medición ${H.hace(ultima)}`;
    } else {
      clase = "sin-senal";
      texto = `Sin señal reciente · Última medición ${H.hace(ultima)}. Si el nodo perdió el WiFi, guarda las ` +
        "mediciones y las envía al reconectarse";
    }
    estadoVivo.className = `estado-vivo ${clase}`;
    estadoVivo.textContent = texto;
    estadoVivo.hidden = false;
  }

  // ------------------------------------------------- mediciones de calidad

  function medirLatencia(t) {
    if (!KIOSCO || !t.lectura) return;
    if (ultimoSeq.get(t.nodo_id) === t.lectura.seq) return;
    ultimoSeq.set(t.nodo_id, t.lectura.seq);
    // Después de pintar la pantalla: ese es el momento en que el dato "se ve"
    requestAnimationFrame(() => setTimeout(() => {
      H.enviarJson("/api/latencia", {
        nodo_id: t.nodo_id, seq: t.lectura.seq, medido_en: t.lectura.medido_en,
        mostrado_en: new Date().toISOString(),
      }).catch(() => {});
    }, 0));
  }

  function confirmarAvisosVisibles(abiertos) {
    if (!KIOSCO) return;
    const nuevos = abiertos.map((a) => a.id).filter((id) => !avisosConfirmados.has(id));
    if (!nuevos.length) return;
    requestAnimationFrame(() => setTimeout(() => {
      H.enviarJson("/api/alertas/visibles", { ids: nuevos, visible_en: new Date().toISOString() })
        .then((r) => { if (r.ok) nuevos.forEach((id) => avisosConfirmados.add(id)); })
        .catch(() => {});
    }, 0));
  }

  // ---------------------------------------------------------------- datos

  async function cargarTablero() {
    try {
      const datos = await H.obtenerJson("/api/tablero");
      tarjetas.clear();
      for (const t of datos.camas) {
        tarjetas.set(t.nodo_id, t);
        // Lo que ya estaba al abrir la página no cuenta como latencia
        if (t.lectura && !ultimoSeq.has(t.nodo_id)) ultimoSeq.set(t.nodo_id, t.lectura.seq);
      }
      dibujarTodas();
      H.avisoConexion(datos.central_conectada ? "" : "El equipo central no está recibiendo datos");
    } catch (e) {
      H.avisoConexion("Sin conexión con el equipo central. Reintentando…");
    }
  }

  async function cargarAvisos() {
    try {
      const datos = await H.obtenerJson("/api/alertas");
      // Las tarjetas en rojo dicen qué hacer según sus avisos abiertos
      avisosPorCama.clear();
      for (const a of datos.abiertas) {
        if (!avisosPorCama.has(a.cama_id)) avisosPorCama.set(a.cama_id, []);
        avisosPorCama.get(a.cama_id).push(a.tipo);
      }
      if (tarjetas.size) dibujarTodas();
      H.dibujarAvisos(listaAbiertos, datos.abiertas, "No hay avisos. ¡Todo en orden!");
      H.dibujarAvisos(listaResueltos, datos.resueltas_hoy, "Ninguno por ahora.");
      confirmarAvisosVisibles(datos.abiertas);
    } catch (e) { /* se reintenta en la próxima recarga */ }
  }

  // ------------------------------------- clima exterior (aparte, opcional)

  let ultimaComparacion = 0;

  async function cargarComparaciones() {
    if (!Clima) return;
    ultimaComparacion = Date.now();
    try {
      const datos = await H.obtenerJson("/api/clima/camas");
      comparaciones.clear();
      for (const c of datos.camas) comparaciones.set(c.nodo_id, c.comparacion);
      if (tarjetas.size) dibujarTodas();
    } catch (e) { /* sin clima: las tarjetas quedan como están */ }
  }

  /** Tras una lectura nueva: recalcula la comparación, como máximo una vez por minuto. */
  function compararPronto() {
    if (Date.now() - ultimaComparacion > RECARGA_MS) cargarComparaciones();
  }

  async function cargarTendencias() {
    try {
      const datos = await H.obtenerJson("/api/tendencias");
      tendencias.clear();
      for (const t of datos.camas) tendencias.set(t.nodo_id, t);
      if (tarjetas.size) dibujarTodas();
    } catch (e) { /* sin tendencia: las tarjetas quedan como están */ }
  }

  function cargarClima() {
    if (!Clima) return;
    Clima.cargarResumen(document.getElementById("clima-exterior"));
    cargarComparaciones();
  }

  // -------------------------------------------------- tiempo real (SSE)

  function escucharEventos() {
    const fuente = new EventSource("/api/eventos");
    fuente.addEventListener("open", () => { H.avisoConexion(""); cargarTablero(); cargarAvisos(); });
    fuente.addEventListener("error", () => H.avisoConexion("Sin conexión con el equipo central. Reintentando…"));
    fuente.addEventListener("tarjeta", (e) => {
      const t = JSON.parse(e.data);
      actualizarTarjeta(t);
      medirLatencia(t);
      compararPronto();
      if (t.alertas_nuevas && t.alertas_nuevas.length) cargarAvisos();
    });
    fuente.addEventListener("alertas", cargarAvisos);
    fuente.addEventListener("conexion", (e) => {
      const { nodo_id, estado } = JSON.parse(e.data);
      const t = tarjetas.get(nodo_id);
      if (t) { t.conexion = estado; actualizarTarjeta(t); }
    });
    fuente.addEventListener("central", (e) => {
      const { conectado } = JSON.parse(e.data);
      H.avisoConexion(conectado ? "" : "El equipo central no está recibiendo datos");
    });
  }

  cargarTablero();
  cargarAvisos();
  escucharEventos();
  // El clima se pide DESPUÉS y por separado: nunca retrasa las camas
  setTimeout(cargarClima, 0);
  setInterval(cargarClima, RECARGA_CLIMA_MS);
  // La tendencia también se pide aparte (cambia lento: cada 5 minutos basta)
  setTimeout(cargarTendencias, 0);
  setInterval(cargarTendencias, RECARGA_CLIMA_MS);
  // Respaldo por si se pierde algún evento
  setInterval(cargarTablero, RECARGA_MS);
  setInterval(cargarAvisos, RECARGA_MS);
  // «hace X min» del indicador general avanza aunque no lleguen lecturas
  setInterval(actualizarEstadoVivo, 30_000);
})();
