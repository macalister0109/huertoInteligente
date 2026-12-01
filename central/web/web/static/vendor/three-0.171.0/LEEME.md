# three.js 0.171.0 (copia local, sin CDN)

Sirve al visor de modelos 3D (`/modelos`), que debe funcionar sin internet.

- `three.module.min.js` y `three.core.min.js`: `build/` del paquete npm `three@0.171.0`.
- `addons/STLLoader.js` y `addons/OrbitControls.js`: `examples/jsm/` del mismo paquete.
  **Único cambio:** `from 'three'` pasó a `from '../three.module.min.js'`, porque la política
  de seguridad del sitio (`script-src 'self'`) no permite el import map en línea que haría falta
  para el nombre `three`.
- Licencia MIT: `LICENSE`.

Para actualizar: `npm pack three@<versión>`, copiar los mismos archivos y repetir el cambio del import.
