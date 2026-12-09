from app.atenciones.catalogo import faltantes_ingreso, validar_respuestas


def test_faltantes_ingreso_no_pide_celular_si_ya_hay_telefono():
    faltan = faltantes_ingreso({
        "nombre": "ANA",
        "apellido": "GOMEZ",
        "fecha_nacimiento": "1990-04-12",
        "sexo": "Femenino",
        "celular": "",
        "telefono": "11 4000 0000",
        "email": "ana@example.com",
        "direccion": "Calle 1",
        "codigo_postal": "1870",
        "cobertura": "IOMA",
        "nro_certificado": "123",
    })
    assert faltan == []


def test_faltantes_ingreso_pide_telefono_o_celular_si_no_hay_ninguno():
    faltan = faltantes_ingreso({
        "nombre": "ANA",
        "apellido": "GOMEZ",
        "fecha_nacimiento": "1990-04-12",
        "sexo": "Femenino",
        "celular": "",
        "telefono": " ",
        "email": "ana@example.com",
        "direccion": "Calle 1",
        "codigo_postal": "1870",
        "cobertura": "IOMA",
        "nro_certificado": "123",
    })
    assert faltan == ["telefono_o_celular"]


def test_kinesiologia_sin_orden_no_exige_motivo_ni_archivo():
    assert validar_respuestas("kinesiologia", {"orden_medica": "no"}, set()) is None


def test_kinesiologia_con_orden_exige_archivo():
    error = validar_respuestas("kinesiologia", {"orden_medica": "si"}, set())
    assert error == "Adjuntá la orden médica"


def test_rpg_sin_orden_exige_motivo():
    error = validar_respuestas("rpg", {"orden_medica": "no", "motivo": "  "}, set())
    assert error == "El motivo es obligatorio"


def test_kinesiologia_sin_orden_medica_rechaza_valor_invalido():
    error = validar_respuestas("kinesiologia", {}, set())
    assert error == "orden_medica debe ser si o no"


def test_biomecanica_orden_derivacion_invalida():
    error = validar_respuestas("biomecanica", {
        "estudios": ["marcha_baropodometria_plantillas"],
        "orden_derivacion": "tal vez",
        "experiencia_deportiva": "federada",
        "lesiones_pasadas": "ninguna",
        "frecuencia_entrenamiento": "3 veces",
        "tipo_entrenamiento": "running",
        "estado_actual": "condicion_optima",
    }, set())
    assert error == "orden_derivacion debe ser si o no"


def test_biomecanica_otro_exige_texto_y_complementarios_pueden_faltar():
    error = validar_respuestas("biomecanica", {
        "estudios": ["otro"],
        "otro_estudio": "",
        "orden_derivacion": "no",
        "experiencia_deportiva": "federada",
        "lesiones_pasadas": "ninguna",
        "frecuencia_entrenamiento": "3 veces",
        "tipo_entrenamiento": "running",
        "estado_actual": "condicion_optima",
        "detalles": "",
    }, set())
    assert error == "Describí el otro estudio"