# Agenda por Bloques (Módulo de Rehabilitación y Grupo FKT) — Diseño

Fecha: 2026-11-18 · Estado: aprobado en entrevista (`grill-with-docs`)

Vocabulario canónico en [`GLOSSARY.md`](../../../GLOSSARY.md) y [`CONTEXT.md`](../../../CONTEXT.md) (*Turno grupal*, *Franja horaria*, *Módulo de Rehabilitación*, *FKT*).

## Objetivo

Reemplazar la grilla tradicional de calendario (`FullCalendar`) en **Módulo de Rehabilitación** por una **agenda operativa por bloques**, pensada para el flujo diario del equipo administrativo, y sumar en la barra lateral el acceso directo **Grupo FKT** con su propia agenda por bloques dedicada e independiente de Rehabilitación.

## Decisiones de dominio cerradas

1. **Separación entre Rehabilitación y FKT:**
   - **Módulo de Rehabilitación** reúne exclusivamente los **Turnos grupales** de los grupos con `es_rehabilitacion = 1`.
   - **FKT** es un único grupo fijo en `grupos_profesionales` (`nombre = 'FKT'`, `es_rehabilitacion = 0`), garantizado en base de datos (`db/init.sql`, migración SQL y auto-creación idempotente en backend), con su propia entrada en la barra lateral (**Agendas Grupales → Grupo FKT**, ruta `/grupo-fkt`).
   - Los turnos de FKT no aparecen en Módulo de Rehabilitación ni los grupos de Rehabilitación aparecen en FKT.
2. **Vista por bloques como única vista de estas dos secciones:**
   - Reemplaza por completo a `FullCalendar` en `ModuloRehabilitacion.vue` y en la nueva vista `GrupoFkt.vue`.
   - Permite alternar entre dos modos de agrupamiento para el día seleccionado:
     - **Por Franja Horaria** (predeterminado): tarjetas sólo para las **Franjas horarias** que tienen al menos un turno cargado ese día, ordenadas cronológicamente, con el botón `+ Sumar a las HH:MM` en la cabecera de cada bloque.
     - **Por Equipo / Grupo** (visible en Rehabilitación cuando hay múltiples grupos): columnas por equipo con sus turnos ordenados por hora.
3. **Navegación semanal de días hábiles:**
   - Tira rápida de **Lunes a Viernes** (5 días hábiles) mostrando fecha corta y contador de pacientes de cada día, más botones `◀ Semana anterior`, `Hoy`, `Semana siguiente ▶` y un `<input type="date">` para saltar a cualquier fecha puntual (incluyendo sábado o domingo si se selecciona explícitamente).
4. **Acciones rápidas y modales centrados con fondo difuminado:**
   - Cada fila de paciente muestra avatar con color del grupo, nombre, etiqueta de grupo, DNI, cobertura, motivo y **4 botones rápidos de asistencia en 1 clic** (`Prog.`, `✓ Presente`, `C/Aviso`, `S/Aviso`) que actualizan `PATCH /api/turnos/grupales/<id>/asistencia`.
   - Hacer clic sobre el paciente abre el `<Dialog modal>` centrado de **Detalle de turno** (con historial de ausencias, observaciones, auditoría `"Cargado por X el..."` y botones `Editar` / `Eliminar` si `canEdit()`).
   - Tanto `+ Nuevo turno` como `+ Sumar a las HH:MM` abren el `<Dialog modal>` centrado de **Nuevo turno**, precargando la fecha activa y la hora de la franja seleccionada. El turno simple, en Rehabilitación y en **FKT**, pide un grupo, una fecha y hora, motivo, duración y observaciones. La tanda de **FKT** pide cantidad de sesiones.
   - La tanda del **Módulo de Rehabilitación** es la tanda anual de [`2026-11-24-tanda-anual-rehab-design.md`](2026-11-24-tanda-anual-rehab-design.md).
5. **Permisos (RBAC):**
   - Visible en el menú lateral para todos los usuarios autenticados (`requiresAuth: true`).
   - Pueden crear, editar y eliminar turnos grupales los roles `director`, `administrativo` y `area` (`ROLES_TURNOS_GRUPALES`). La marcación de asistencia usa el endpoint existente.
6. **Tokens semánticos:**
   - Todo componente nuevo cumple `npm run check:tokens` (sin clases `bg-white`, `gray-*`, `dark:*` ni hex literales en `<template>`/`<style>`).
