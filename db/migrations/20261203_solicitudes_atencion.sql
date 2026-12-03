CREATE TABLE IF NOT EXISTS solicitudes_atencion (
    id INT AUTO_INCREMENT PRIMARY KEY,
    paciente_id INT NOT NULL,
    especialidad_codigo VARCHAR(40) NULL,
    respuestas_json TEXT NULL,
    horario_preferido_inicio DATETIME NULL,
    horario_preferido_fin DATETIME NULL,
    estado ENUM('pendiente', 'contactada', 'agendada', 'descartada') NOT NULL DEFAULT 'pendiente',
    turno_id INT NULL,
    turno_grupal_id INT NULL,
    visita_token_hash CHAR(64) NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    contactada_por INT NULL,
    agendada_por INT NULL,
    FOREIGN KEY (paciente_id) REFERENCES pacientes(id),
    FOREIGN KEY (turno_id) REFERENCES turnos(id),
    FOREIGN KEY (turno_grupal_id) REFERENCES turnos_grupales(id),
    FOREIGN KEY (contactada_por) REFERENCES usuarios(id),
    FOREIGN KEY (agendada_por) REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS solicitud_atencion_archivos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    solicitud_id INT NOT NULL,
    campo ENUM('orden', 'orden_derivacion', 'estudios_complementarios') NOT NULL,
    nombre_original VARCHAR(255) NOT NULL,
    ruta VARCHAR(512) NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (solicitud_id) REFERENCES solicitudes_atencion(id)
);

INSERT INTO grupos_profesionales (nombre, descripcion, color, es_rehabilitacion)
SELECT 'Laboratorio de Rendimiento Humano', 'Biomecánica y evaluación del rendimiento', '#0F766E', 0
WHERE NOT EXISTS (
    SELECT 1 FROM grupos_profesionales WHERE UPPER(TRIM(nombre)) = 'LABORATORIO DE RENDIMIENTO HUMANO'
);