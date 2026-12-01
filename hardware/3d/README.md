# Modelos 3D del Huerto Inteligente

| Carpeta | Qué hay | Estado |
| --- | --- | --- |
| [caja_nodo/](caja_nodo/) | Caja del nodo (base y tapa) y protector solar (sombrero y platos), en STL | ✅ Lista para imprimir. Revisión de medidas y compatibilidad en su README |
| `cama/` | Modelo de la cama del huerto para el piloto | ⏳ **Pendiente:** el archivo no está en el repositorio. Al agregarlo, crear `cama/` con los archivos y un README con las medidas, el material, la cantidad de piezas y dónde van el nodo y la sonda |

## `modelos.json`

Lo lee la página **Modelos 3D** del sitio (`/modelos`), un visor hecho con three.js que funciona
sin internet. El archivo trae cada pieza con:
- archivo, nombre, medidas, material sugerido, cantidad a imprimir y un detalle;
- la posición y el giro de la pieza en el conjunto armado (Z hacia arriba, en mm);
- su desplazamiento en la vista explosionada;
- las vistas en que aparece: caja, protector, cama y conjunto.

Para agregar una pieza (por ejemplo, la cama), copia el STL a su carpeta y súmala a `piezas` (y
`vistas`, si es una vista nueva). Un test revisa que cada archivo de `modelos.json` exista y pese
menos de 5 MB. Si un STL pasa de 5 MB, conviértelo a GLB comprimido (por ejemplo, con Blender o
`gltf-transform`). Ojo: el visor todavía no carga GLB, así que habría que agregar el cargador.

En el servidor, Docker monta esta carpeta en el contenedor web (`/app/modelos`, solo lectura): los
STL no se copian a `static/`, y basta un `git pull` para publicar un modelo nuevo.
