-- Semilla idempotente del grupo fijo FKT (Fisio-Kinesioterapia)
-- Fecha: 2026-11-18

INSERT INTO grupos_profesionales (nombre, descripcion, color, es_rehabilitacion)
SELECT 'FKT', 'Fisio-Kinesioterapia', '#0891B2', 0
WHERE NOT EXISTS (
    SELECT 1 FROM grupos_profesionales WHERE UPPER(TRIM(nombre)) = 'FKT'
);
