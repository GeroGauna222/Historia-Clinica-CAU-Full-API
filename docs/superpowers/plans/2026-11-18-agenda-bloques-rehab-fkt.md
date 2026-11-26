# Agenda por Bloques (Módulo de Rehabilitación y Grupo FKT) — Plan de Implementación

**Objetivo:** Reemplazar el calendario tradicional en Módulo de Rehabilitación por una agenda operativa por bloques (Franja Horaria / Por Equipo) con asistencia en 1 clic, e incorporar la sección dedicada **Grupo FKT** desde la barra lateral con el grupo `"FKT"` garantizado en base de datos y backend.

**Documentos de referencia:**
- Especificación: [`docs/superpowers/specs/2026-11-18-agenda-bloques-rehab-fkt-design.md`](../specs/2026-11-18-agenda-bloques-rehab-fkt-design.md)
- Vocabulario: [`GLOSSARY.md`](../../../GLOSSARY.md) y [`CONTEXT.md`](../../../CONTEXT.md)
- Prototipo interactivo validado: [`prototipo_agenda_rehab_fkt.html`](../../../prototipo_agenda_rehab_fkt.html)

---

## Mapa de archivos

**Crear**
- `db/migrations/20261118_grupo_fkt.sql` — Semilla idempotente del grupo `'FKT'` (`es_rehabilitacion = 0`, `color = '#0891B2'`).
- `frontend/src/components/turnos/AgendaBloquesGrupales.vue` — Componente compartido de agenda por bloques (tira semanal Lun–Vie + salto a fecha, KPIs/filtros rápidos por estado, buscador, selector de agrupamiento Franja Horaria / Equipo, tarjetas de franjas con asistencia en 1 clic y modales `<Dialog modal>` centrados con fondo blurred para Nuevo/Tanda, Detalle y Edición).
- `frontend/src/views/pages/turnos/GrupoFkt.vue` — Vista dedicada para el grupo FKT que consume `AgendaBloquesGrupales.vue`.
- `frontend/src/components/turnos/AgendaBloquesGrupales.test.js` — Tests unitarios (Vitest) de agrupamiento por franja horaria, filtrado por día/estado/búsqueda, precarga de hora al tocar `+ Sumar a las HH:MM` y cambio rápido de asistencia.
- `backend_flask/tests/test_grupo_fkt.py` — Tests backend (pytest) que verifican el endpoint `/api/grupos/fkt` (auto-creación idempotente y exclusión de `es_rehabilitacion`).

**Modificar**
- `db/init.sql` — Semilla inicial del grupo `'FKT'` en `grupos_profesionales`.
- `backend_flask/app/routes/grupos_routes.py` — Agregar `GET /api/grupos/fkt` (`@login_required`) que devuelve el grupo `'FKT'` (creándolo con `es_rehabilitacion = 0` si aún no existe en la DB).
- `frontend/src/service/turnosService.js` — Agregar métodos de servicio para listar/crear/editar/eliminar turnos grupales, actualizar asistencia grupal (`PATCH /turnos/grupales/:id/asistencia`), consultar ausencias de paciente y obtener el grupo FKT (`/grupos/fkt`).
- `frontend/src/views/pages/turnos/ModuloRehabilitacion.vue` — Reemplazar `FullCalendar` por `AgendaBloquesGrupales.vue` configurado en modo Rehabilitación.
- `frontend/src/router/index.js` — Registrar la ruta `/grupo-fkt` (`name: 'GrupoFkt'`, `meta: { requiresAuth: true }`).
- `frontend/src/layout/AppMenu.vue` — Agregar el ítem `{ label: 'Grupo FKT', icon: 'pi pi-fw pi-bolt', to: '/grupo-fkt' }` dentro de **Agendas Grupales** debajo de **Modulo de Rehabilitacion**.

---

## Tareas paso a paso

### Tarea 1: Semilla SQL y Endpoint Backend para el Grupo FKT (`TDD`)
1. **Test (`backend_flask/tests/test_grupo_fkt.py`)**:
   - Probar que `GET /api/grupos/fkt` devuelve el grupo `"FKT"` cuando ya existe (`es_rehabilitacion = False`).
   - Probar que si no existe en `grupos_profesionales`, `GET /api/grupos/fkt` lo inserta con `nombre = 'FKT'`, `es_rehabilitacion = 0`, `color = '#0891B2'` y lo devuelve con status `200`.
2. **Implementación Backend (`backend_flask/app/routes/grupos_routes.py`)**:
   - Implementar `@bp_grupos.route("/api/grupos/fkt", methods=["GET"])` con `@login_required` y cierre seguro `try/finally`.
3. **Base de datos (`db/init.sql` y `db/migrations/20261118_grupo_fkt.sql`)**:
   - Agregar `INSERT INTO grupos_profesionales (nombre, descripcion, color, es_rehabilitacion) SELECT 'FKT', 'Fisio-Kinesioterapia', '#0891B2', 0 WHERE NOT EXISTS (SELECT 1 FROM grupos_profesionales WHERE UPPER(TRIM(nombre)) = 'FKT');`.
4. **Verificación**:
   - Ejecutar `cd backend_flask && python -m pytest tests/ -q`.

### Tarea 2: Servicio Frontend (`turnosService.js`)
1. Ampliar [`frontend/src/service/turnosService.js`](file:///C:/Users/gerog/Historia-Clinica-CAU-Full-API/frontend/src/service/turnosService.js) con las llamadas HTTP necesarias para la agenda grupal por bloques:
   - `listarGrupales(params)` → `GET /turnos/grupales`
   - `crearGrupal(data)` → `POST /turnos/grupales`
   - `actualizarGrupal(id, data)` → `PUT /turnos/grupales/${id}`
   - `eliminarGrupal(id)` → `DELETE /turnos/grupales/${id}`
   - `actualizarAsistenciaGrupal(id, estado_asistencia)` → `PATCH /turnos/grupales/${id}/asistencia`
   - `obtenerGrupoFkt()` → `GET /grupos/fkt`
   - `listarGrupos()` → `GET /grupos`
   - `obtenerAusenciasPaciente(pacienteId)` → `GET /pacientes/${pacienteId}/ausencias`
   - `buscarPacientes(q)` → `GET /pacientes/buscar?q=...`

### Tarea 3: Componente `AgendaBloquesGrupales.vue` + Tests (`TDD`)
1. **Tests (`frontend/src/components/turnos/AgendaBloquesGrupales.test.js`)**:
   - Renderiza únicamente las **Franjas horarias** con turnos cargados en el día seleccionado, ordenadas por hora.
   - Muestra los 5 días hábiles (Lun–Vie) de la semana activa con el conteo de pacientes de cada día y permite cambiar de día o saltar a una fecha puntual.
   - Filtra en vivo por los 4 KPIs (`Total del día`, `Presentes`, `Pendientes`, `Ausentes`), por equipo (en modo Rehab) y por texto (nombre, DNI, cobertura, motivo).
   - Al hacer clic en un botón rápido de asistencia (`Prog.`, `✓ Presente`, `C/Aviso`, `S/Aviso`), invoca `PATCH /turnos/grupales/:id/asistencia` sin abrir el modal de detalle.
   - Al hacer clic en `+ Sumar a las HH:MM`, abre el `<Dialog modal>` centrado con la fecha del día activo y la hora `HH:MM` precargadas.
   - Al hacer clic sobre la fila del paciente, abre el `<Dialog modal>` de detalle con auditoría de creación y botones de Editar/Eliminar.
2. **Implementación (`frontend/src/components/turnos/AgendaBloquesGrupales.vue`)**:
   - Usar exclusivamente tokens semánticos del tema (`bg-card`, `bg-surface-50`, `text-color`, `text-muted-color`, `border-surface`, `bg-status-presente-bg`, etc.) para pasar `npm run check:tokens`.
   - Mantener íntegramente la lógica de creación Simple y por Tanda (días de la semana, frecuencia cada 1/2/3/4 semanas, cantidad de sesiones, alerta de 3+ ausencias sin aviso).

### Tarea 4: Vistas `ModuloRehabilitacion.vue`, `GrupoFkt.vue`, Router y Sidebar
1. **`ModuloRehabilitacion.vue`**:
   - Reemplazar el uso de `FullCalendar` por `<AgendaBloquesGrupales modo="rehab" />` (con selector de equipos de rehabilitación y alternador **Por Franja Horaria / Por Equipo**).
2. **`GrupoFkt.vue`**:
   - Crear vista dedicada que renderiza `<AgendaBloquesGrupales modo="fkt" />` apuntando automáticamente al grupo único `FKT`.
3. **Router (`frontend/src/router/index.js`) y Menú (`frontend/src/layout/AppMenu.vue`)**:
   - Agregar ruta `/grupo-fkt` y entrada **Grupo FKT** en **Agendas Grupales** debajo de **Modulo de Rehabilitacion**.
4. **Verificación integral**:
   - `cd frontend && npm test`
   - `cd frontend && npm run check:tokens`
   - `cd frontend && npm run lint`
   - `cd frontend && npm run build`
   - `cd backend_flask && python -m pytest tests/ -q`
