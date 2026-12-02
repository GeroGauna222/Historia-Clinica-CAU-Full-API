ALTER TABLE grupo_miembros
    ADD COLUMN puede_gestionar_turnos TINYINT(1) NOT NULL DEFAULT 0
    AFTER usuario_id;
