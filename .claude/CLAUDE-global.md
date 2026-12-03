# CLAUDE.md — Global (Macarena Jamett)

> Ubicación: `~/.claude/CLAUDE.md`. Aplica a todos mis proyectos.
> Cada proyecto puede tener su propio `CLAUDE.md` en la raíz: si existe, sus reglas mandan sobre este archivo.

## Quién soy y en qué contexto trabajo
- Jefa de Especialidad de Programación (EMTP) en el Colegio Marista Marcelino Champagnat, La Pintana, Chile. Profesora de 3° y 4° medio.
- Desarrollo y vendo software propio (El Taller ERP, Práctica Profesional Digital) y hago proyectos de mi Magíster en Ingeniería Informática (UNAB).
- Muchos de mis sistemas los usan estudiantes, profesores y apoderados: **los datos personales de menores son sensibles**.
- Idioma: respóndeme en español (Chile). La interfaz de usuario de mis sistemas va en español.

## Stack por defecto
- **Backend:** Python 3 + Flask, organizado en *blueprints* por módulo (`app/<modulo>/routes.py`, `forms.py`, plantillas propias).
- **Base de datos:** MySQL / MariaDB. Migraciones con **Alembic / Flask-Migrate** (`flask db migrate` → revisar → `flask db upgrade`). No crear tablas "a mano" fuera de una migración.
- **Formularios:** Flask-WTF (`FlaskForm`) con CSRF global; macro compartido de formularios cuando el proyecto lo tenga.
- **Tests:** pytest + cliente de pruebas de Flask, con base de datos de test separada.
- **Frontend:** plantillas Jinja2 + HTML/CSS/JS sin frameworks pesados, salvo que el proyecto ya use uno.
- **Documentos:** generación de PDF/DOCX desde Python (y Node.js con `docx`/`pptxgenjs` cuando corresponde).
- **Automatización:** n8n en mi VPS (chatbots, notificaciones por Telegram o correo).
- **Editor:** VS Code. **SO:** Debian y Windows para desarrollar; Arch Linux en lo personal.

## Despliegue
- **cPanel (V2Networks):** apps Python con Passenger + MariaDB. Pueden vivir en subcarpetas (ej. `mjvirtual.cl/<App>`), así que hay que respetar el prefijo de URL (`url_for`, `APPLICATION_ROOT`, rutas estáticas).
- **VPS Debian:** Docker / Docker Compose, con HTTPS mediante un proxy inverso (n8n, CouchDB y otros).
- **Dominios:** mjvirtual.cl, mjamett.cl, eltallererp.cl (el DNS se gestiona en el cPanel de V2Networks).
- Nunca asumir root ni systemd en cPanel.

## Reglas de seguridad (obligatorias en todo proyecto Flask)
1. `SECRET_KEY` y credenciales siempre desde `.env`; la app no arranca sin `SECRET_KEY`. Nunca subir `.env` a Git.
2. `debug=False` en producción. Nada de `app.run(debug=True)` fijo en el código.
3. CSRF en **todas** las rutas POST.
4. Consultas SQL siempre parametrizadas (ORM o placeholders), nunca con f-strings.
5. Contraseñas solo con hash (Werkzeug o bcrypt), sin *fallback* a texto plano.
6. Rate limiting en el login (Flask-Limiter).
7. Nada de `| safe` sobre contenido ingresado por usuarios sin sanitizar antes con `bleach` al guardarlo.
8. Archivos subidos **fuera** de `static/`, servidos con control de acceso por archivo; con límite de tamaño (`MAX_CONTENT_LENGTH`) y validación de extensión.
9. Cookies de sesión con `Secure`, `HttpOnly` y `SameSite`.
10. Control de acceso por rol en cada ruta, no solo ocultando botones en la interfaz.

## Guardrails (pedir confirmación explícita antes de…)
- Ejecutar `DROP`, `TRUNCATE`, `DELETE` o `UPDATE` sin `WHERE`, o cualquier migración que borre columnas o tablas.
- Tocar una base de datos de producción (respaldo previo obligatorio).
- `git push` a `main`, `git push --force` o reescribir historial.
- Desplegar a cPanel o al VPS.
- Borrar archivos o carpetas fuera del proyecto actual.

## Patrones que reutilizo entre proyectos
- **Multi-colegio / multi-cliente:** los datos institucionales (nombre, RBD, logo, dirección) salen de la base de datos (ej. tabla `colegio`, helper `colegio_actual()`), nunca de valores fijos en código o en `.env`.
- **Módulos activables:** cada módulo opcional tiene un flag en la entidad del cliente (ej. `Colegio.modulo_x_activo`) y un helper común para bloquear sus rutas. Desactivar un módulo no borra sus datos.
- **Modo entrenamiento:** base de datos espejo separada para capacitar usuarios sin ensuciar los datos reales; las migraciones también se aplican ahí.
- **Firma electrónica:** con código OTP (Ley 19.799), dejando registro de fecha, usuario y versión del documento.
- **Consentimiento de datos:** consentimiento explícito y revocable (Ley 21.719), con fecha y versión del texto.
- **Roles típicos:** estudiante, profesor, empresa, coordinador, director/rector, superadmin.

## Forma de trabajar
- Para features nuevas, usar la skill **de-idea-a-ship**: entrevista → spec → tickets → TDD → review → retro.
- Antes de modificar, leer la estructura del proyecto y su `CLAUDE.md`. No reescribir lo que ya funciona sin preguntar.
- Cambios pequeños y verificables. Correr la suite de tests completa antes de dar algo por terminado e informar el resultado (ej. "320/320 en verde").
- **Actualizar el README** cuando cambien módulos, comandos o pendientes. Un README desactualizado cuenta como tarea incompleta.
- Explicar las decisiones técnicas en lenguaje claro: muchas veces las uso después para enseñar a mis estudiantes.
- En electrónica y circuitos (ESP32, Arduino) soy novata: explica las conexiones paso a paso, con pines concretos.

## Mapa de proyectos (detalle en el CLAUDE.md de cada uno)
| Proyecto | Qué es | Dónde corre |
|---|---|---|
| El Taller ERP (`sistemaGestorDocumental1`) | ERP para logias masónicas chilenas; producto comercial | cPanel / Docker |
| Práctica Profesional Digital | Gestión de práctica, Empleo y Alternancia EMTP; multi-colegio | cPanel V2Networks |
| MacaPesosApp / Escape Especialidad | Escape rooms + banco de MacaPesos para la especialidad | mjvirtual.cl/MacaPesosApp |
| smartYusChaMau | IoT con ESP32 para el huerto del colegio (Magíster) | huerto.mjvirtual.cl |
| Sitio debate CMCH | Sitio del encuentro de debate | mjvirtual.cl/debate_cmch |
| Asistente "segundo cerebro" | Asistente de IA personal | asistente.mjvirtual.cl |

## Retro: cómo aprende este archivo
Al cerrar una sesión de trabajo significativa, propón (sin aplicarlos hasta que yo los apruebe):
- Reglas o patrones nuevos para **este** archivo, si sirven en más de un proyecto.
- Cambios al `CLAUDE.md` del proyecto, si son específicos de él.
- Mejoras a la skill `de-idea-a-ship`.
Muéstralos como un diff corto. Si una regla deja de servir, propón eliminarla: es mejor un archivo breve y vigente que uno largo y obsoleto.
