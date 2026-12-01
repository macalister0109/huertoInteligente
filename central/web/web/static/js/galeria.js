/* Galería de /contexto: carrusel de fotos y visor con la foto completa y su descripción.
   Sin dependencias. Sin JavaScript, el carrusel se desliza igual y cada foto abre su imagen. */
"use strict";

(() => {
  const carrusel = document.querySelector(".carrusel");
  const visor = document.querySelector(".visor");
  if (!carrusel || !visor) return;

  // ------------------------------------------------------------- carrusel
  const pista = carrusel.querySelector(".carrusel-pista");
  const anterior = carrusel.querySelector(".carrusel-anterior");
  const siguiente = carrusel.querySelector(".carrusel-siguiente");

  function paso() {
    const foto = pista.querySelector(".carrusel-foto");
    const hueco = parseFloat(getComputedStyle(pista).columnGap) || 0;
    return foto ? foto.getBoundingClientRect().width + hueco : pista.clientWidth;
  }

  function actualizarBotones() {
    const max = pista.scrollWidth - pista.clientWidth - 8;
    anterior.disabled = pista.scrollLeft <= 8;  // margen: el «snap» puede dejarla a unos píxeles del borde
    siguiente.disabled = pista.scrollLeft >= max;
  }

  anterior.hidden = false;
  siguiente.hidden = false;
  anterior.addEventListener("click", () => pista.scrollBy({ left: -paso() }));
  siguiente.addEventListener("click", () => pista.scrollBy({ left: paso() }));
  pista.addEventListener("scroll", actualizarBotones, { passive: true });
  window.addEventListener("resize", actualizarBotones);
  actualizarBotones();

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
    enlace.closest(".carrusel-foto").scrollIntoView({ block: "nearest", inline: "nearest" });
    enlace.focus({ preventScroll: true });
  });
})();
