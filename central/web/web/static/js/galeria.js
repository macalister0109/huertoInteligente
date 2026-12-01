/* Galería de /contexto: carrusel de fotos y visor con la foto completa y su descripción.
   Sin dependencias. Sin JavaScript, la caja se desliza igual y cada foto abre su imagen. */
"use strict";

(() => {
  const carrusel = document.querySelector(".carrusel");
  const visor = document.querySelector(".visor");
  if (!carrusel || !visor) return;

  // ------------------------------------------------------------- carrusel
  const pista = carrusel.querySelector(".carrusel-pista");
  const anterior = carrusel.querySelector(".carrusel-anterior");
  const siguiente = carrusel.querySelector(".carrusel-siguiente");
  const contadorCarrusel = carrusel.querySelector(".carrusel-contador");
  const total = pista.querySelectorAll(".carrusel-foto").length;

  // Una foto ocupa todo el ancho de la caja: la foto visible sale de la posición del scroll
  const fotoVisible = () => Math.round(pista.scrollLeft / (pista.clientWidth || 1));

  // Al pasar la última se vuelve a la primera (y al revés)
  function irA(i) {
    const destino = (i + total) % total;
    pista.scrollTo({ left: destino * pista.clientWidth });
    actualizarContador(destino);   // sin esperar a que termine el desplazamiento suave
  }

  // Al deslizar con el dedo o el trackpad, el contador sigue al scroll
  function actualizarContador(i = fotoVisible()) {
    contadorCarrusel.textContent = `${i + 1} / ${total}`;
  }

  anterior.hidden = false;
  siguiente.hidden = false;
  contadorCarrusel.hidden = false;
  anterior.addEventListener("click", () => irA(fotoVisible() - 1));
  siguiente.addEventListener("click", () => irA(fotoVisible() + 1));
  pista.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") { e.preventDefault(); irA(fotoVisible() - 1); }
    else if (e.key === "ArrowRight") { e.preventDefault(); irA(fotoVisible() + 1); }
  });
  pista.addEventListener("scroll", () => actualizarContador(), { passive: true });
  actualizarContador();

  // ---------------------------------------------------------------- visor
  const enlaces = [...carrusel.querySelectorAll(".carrusel-abrir")];
  const fotos = enlaces.map((a) => ({
    src: a.getAttribute("href"),
    alt: a.querySelector("img").alt,
    texto: a.closest("figure").querySelector("figcaption").textContent.trim(),
  }));
  const imagen = visor.querySelector(".visor-imagen");
  const texto = visor.querySelector(".visor-texto");
  const contador = visor.querySelector(".visor-contador");
  let actual = 0;

  function mostrar(i) {
    actual = (i + fotos.length) % fotos.length;
    const f = fotos[actual];
    imagen.src = f.src;
    imagen.alt = f.alt;
    texto.textContent = f.texto;
    contador.textContent = `${actual + 1} / ${fotos.length}`;
  }

  enlaces.forEach((a, i) => a.addEventListener("click", (e) => {
    if (typeof visor.showModal !== "function") return;  // navegador antiguo: abre la imagen
    e.preventDefault();
    mostrar(i);
    visor.showModal();
  }));

  visor.querySelector(".visor-cerrar").addEventListener("click", () => visor.close());
  visor.querySelector(".visor-anterior").addEventListener("click", () => mostrar(actual - 1));
  visor.querySelector(".visor-siguiente").addEventListener("click", () => mostrar(actual + 1));
  // Clic fuera de la foto (en el fondo oscuro) cierra el visor
  visor.addEventListener("click", (e) => { if (e.target === visor) visor.close(); });
  visor.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") mostrar(actual - 1);
    else if (e.key === "ArrowRight") mostrar(actual + 1);
  });
  // Al cerrar, el carrusel queda en la foto que se estaba viendo y el foco vuelve a ella
  visor.addEventListener("close", () => {
    const enlace = enlaces[actual];
    irA(actual);
    enlace.focus({ preventScroll: true });
  });
})();
