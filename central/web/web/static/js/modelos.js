// Visor de modelos 3D (/modelos). three.js local (static/vendor), sin CDN: funciona sin internet.
// Los datos (piezas, medidas, material, cantidad, armado) vienen de hardware/3d/modelos.json,
// servido en /modelos/datos.json. Los modelos usan Z hacia arriba (como en el CAD); la escena
// de three.js usa Y hacia arriba, así que todo cuelga de un grupo girado -90° en X.
import * as THREE from '../vendor/three-0.171.0/three.module.min.js';
import { STLLoader } from '../vendor/three-0.171.0/addons/STLLoader.js';
import { OrbitControls } from '../vendor/three-0.171.0/addons/OrbitControls.js';

const contenedor = document.getElementById('modelos-visor');
const estado = document.getElementById('modelos-estado');
const botonesVistas = document.getElementById('modelos-vistas');
const listaPiezas = document.getElementById('modelos-piezas');
const casillaExplosion = document.getElementById('modelos-explosion');

const GRADOS = Math.PI / 180;
const DURACION_EXPLOSION_MS = 450;

function avisar(texto) {
  estado.textContent = texto;
  estado.hidden = !texto;
}

function numero(x) {
  return Number(x).toLocaleString('es-CL', { maximumFractionDigits: 1 });
}

// ------------------------------------------------------------------ escena
const escena = new THREE.Scene();
escena.background = new THREE.Color(0xf1f5f9);
const camara = new THREE.PerspectiveCamera(40, 1, 1, 10000);
const render = new THREE.WebGLRenderer({ antialias: true });
render.setPixelRatio(Math.min(window.devicePixelRatio, 2));
contenedor.appendChild(render.domElement);

const controles = new OrbitControls(camara, render.domElement);
controles.enableDamping = true;
// Celular: un dedo gira, dos dedos acercan (pellizcar) y mueven
controles.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN };

escena.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 2.2));
const sol = new THREE.DirectionalLight(0xffffff, 1.6);
sol.position.set(300, 500, 400);
escena.add(sol);

const mundo = new THREE.Group();          // Z arriba (CAD) -> Y arriba (three.js)
mundo.rotation.x = -Math.PI / 2;
escena.add(mundo);

function ajustarTamano() {
  const ancho = contenedor.clientWidth || 300;
  const alto = contenedor.clientHeight || 300;
  render.setSize(ancho, alto, false);
  camara.aspect = ancho / alto;
  camara.updateProjectionMatrix();
}
new ResizeObserver(ajustarTamano).observe(contenedor);

// ------------------------------------------------------------------ piezas
// Cada instancia: { pieza, objeto (Group con la malla), base (Vector3), explosion (Vector3) }
let instancias = [];
let tubo = null;
let datos = null;
let explosion = 0;          // 0 = armado, 1 = explosionado (se anima)
let explosionMeta = 0;
let animacion = null;

function vector(v) {
  return new THREE.Vector3(v[0], v[1], v[2]);
}

function crearInstancia(pieza, geometria, i) {
  const material = new THREE.MeshStandardMaterial({ color: pieza.color || '#cccccc', roughness: 0.75, metalness: 0.05 });
  const malla = new THREE.Mesh(geometria, material);
  const objeto = new THREE.Group();
  objeto.add(malla);
  const g = pieza.armado.giro_grados;
  objeto.rotation.set(g[0] * GRADOS, g[1] * GRADOS, g[2] * GRADOS, 'XYZ');
  const base = vector(pieza.armado.posicion);
  const despl = vector(pieza.explosion);
  if (pieza.armado.paso) base.addScaledVector(vector(pieza.armado.paso), i);
  if (pieza.explosion_paso) despl.addScaledVector(vector(pieza.explosion_paso), i);
  objeto.position.copy(base);
  mundo.add(objeto);
  return { pieza, objeto, base, explosion: despl };
}

async function cargarGeometria(pieza) {
  const respuesta = await fetch(pieza.url);
  if (!respuesta.ok) throw new Error(`${pieza.archivo}: ${respuesta.status}`);
  const geometria = new STLLoader().parse(await respuesta.arrayBuffer());
  geometria.computeVertexNormals();
  return geometria;
}

function crearTubo(t) {
  const largo = t.hasta_z - t.desde_z;
  const geometria = new THREE.CylinderGeometry(t.diametro_mm / 2, t.diametro_mm / 2, largo, 32);
  geometria.rotateX(Math.PI / 2);         // el cilindro de three.js va en Y; aquí, en Z
  const malla = new THREE.Mesh(geometria, new THREE.MeshStandardMaterial({ color: t.color || '#6f5d48', roughness: 0.9 }));
  malla.position.set(t.centro_xy[0], t.centro_xy[1], t.desde_z + largo / 2);
  mundo.add(malla);
  return malla;
}

// ------------------------------------------------------------------ vistas
function mostrarVista(vista) {
  for (const b of botonesVistas.querySelectorAll('button')) {
    b.setAttribute('aria-pressed', String(b.dataset.vista === vista.id));
  }
  if (vista.pendiente) {
    for (const inst of instancias) inst.objeto.visible = false;
    if (tubo) tubo.visible = false;
    avisar(vista.pendiente);
    pintarPiezas([]);
    return;
  }
  avisar('');
  const visibles = new Set();
  for (const inst of instancias) {
    inst.objeto.visible = inst.pieza.vistas.includes(vista.id);
    if (inst.objeto.visible) visibles.add(inst.pieza);
  }
  if (tubo) tubo.visible = Boolean(vista.con_tubo);
  pintarPiezas(datos.piezas.filter((p) => visibles.has(p)));
  aplicarExplosion();
  encuadrar();
}

function encuadrar() {
  mundo.updateMatrixWorld(true);
  const caja = new THREE.Box3();
  for (const inst of instancias) if (inst.objeto.visible) caja.expandByObject(inst.objeto);
  if (caja.isEmpty()) return;
  const centro = caja.getCenter(new THREE.Vector3());
  const radio = caja.getSize(new THREE.Vector3()).length() / 2;
  const distancia = radio / Math.sin((camara.fov * GRADOS) / 2) * 1.05;
  const direccion = new THREE.Vector3(1, 0.7, 1.2).normalize();
  camara.position.copy(centro).addScaledVector(direccion, distancia);
  camara.near = distancia / 100;
  camara.far = distancia * 10;
  camara.updateProjectionMatrix();
  controles.target.copy(centro);
  controles.update();
}

function aplicarExplosion() {
  for (const inst of instancias) {
    inst.objeto.position.copy(inst.base).addScaledVector(inst.explosion, explosion);
  }
}

function animarExplosion(meta) {
  explosionMeta = meta;
  const desde = explosion;
  const inicio = performance.now();
  if (animacion) cancelAnimationFrame(animacion);
  const paso = (ahora) => {
    const t = Math.min(1, (ahora - inicio) / DURACION_EXPLOSION_MS);
    explosion = desde + (explosionMeta - desde) * (1 - Math.pow(1 - t, 3));
    aplicarExplosion();
    animacion = t < 1 ? requestAnimationFrame(paso) : null;
    if (!animacion) encuadrar();
  };
  animacion = requestAnimationFrame(paso);
}

// ------------------------------------------------------------------ panel
function pintarPiezas(piezas) {
  listaPiezas.replaceChildren();
  for (const p of piezas) {
    const li = document.createElement('li');
    const titulo = document.createElement('strong');
    titulo.textContent = p.nombre;
    const muestra = document.createElement('span');
    muestra.className = 'modelos-muestra';
    muestra.style.backgroundColor = p.color || '#cccccc';   // CSSOM: permitido por la CSP
    titulo.prepend(muestra);
    li.append(titulo);
    const dl = document.createElement('dl');
    const filas = [
      ['Medidas', p.medidas_mm.map(numero).join(' × ') + ' mm'],
      ['Material sugerido', p.material],
      ['Cantidad a imprimir', String(p.cantidad) + (p.cantidad_por_confirmar ? ' (por confirmar)' : '')],
    ];
    for (const [dt, dd] of filas) {
      const t = document.createElement('dt'); t.textContent = dt;
      const d = document.createElement('dd'); d.textContent = dd;
      dl.append(t, d);
    }
    li.append(dl);
    if (p.detalle) {
      const det = document.createElement('p');
      det.textContent = p.detalle;
      li.append(det);
    }
    const enlace = document.createElement('a');
    enlace.href = p.url;
    enlace.download = p.archivo.split('/').pop();
    enlace.textContent = `Descargar ${enlace.download}`;
    li.append(enlace);
    listaPiezas.append(li);
  }
}

// ------------------------------------------------------------------ inicio
async function iniciar() {
  const respuesta = await fetch(contenedor.dataset.datos);
  datos = await respuesta.json();
  if (!respuesta.ok) throw new Error(datos.error || `datos: ${respuesta.status}`);

  const geometrias = await Promise.all(datos.piezas.map(cargarGeometria));
  datos.piezas.forEach((pieza, k) => {
    for (let i = 0; i < pieza.cantidad; i++) instancias.push(crearInstancia(pieza, geometrias[k], i));
  });
  if (datos.tubo) tubo = crearTubo(datos.tubo);

  for (const vista of datos.vistas) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'modelos-boton';
    b.dataset.vista = vista.id;
    b.textContent = vista.nombre;
    b.setAttribute('aria-pressed', 'false');
    if (vista.pendiente) b.title = vista.pendiente;
    b.addEventListener('click', () => mostrarVista(vista));
    botonesVistas.append(b);
  }
  casillaExplosion.addEventListener('change', () => animarExplosion(casillaExplosion.checked ? 1 : 0));
  ajustarTamano();
  mostrarVista(datos.vistas.find((v) => v.id === 'conjunto') || datos.vistas[0]);
}

function dibujar() {
  controles.update();
  render.render(escena, camara);
  requestAnimationFrame(dibujar);
}

iniciar().catch((e) => avisar(`No se pudieron cargar los modelos: ${e.message}`));
dibujar();
