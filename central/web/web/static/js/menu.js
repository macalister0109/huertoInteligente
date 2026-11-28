/* Submenús del menú principal (<details class="submenu">): abrir uno cierra los otros,
   y se cierran al hacer clic afuera, al elegir un enlace o con Esc. Sin dependencias. */
"use strict";

(() => {
  const submenus = [...document.querySelectorAll("details.submenu")];
  if (!submenus.length) return;

  const cerrar = (excepto) => submenus.forEach((d) => { if (d !== excepto) d.open = false; });

  submenus.forEach((d) => {
    d.addEventListener("toggle", () => { if (d.open) cerrar(d); });
    d.querySelectorAll("a").forEach((a) => a.addEventListener("click", () => { d.open = false; }));
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest("details.submenu")) cerrar(null);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    const abierto = submenus.find((d) => d.open);
    if (abierto) {
      abierto.open = false;
      abierto.querySelector("summary").focus();
    }
  });
})();
