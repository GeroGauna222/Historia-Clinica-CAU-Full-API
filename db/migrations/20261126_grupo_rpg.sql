INSERT INTO grupos_profesionales (nombre, descripcion, color, es_rehabilitacion)
SELECT 'RPG', 'Reeducación postural global', '#7C3AED', 0
WHERE NOT EXISTS (
    SELECT 1 FROM grupos_profesionales WHERE UPPER(TRIM(nombre)) = 'RPG'
);
