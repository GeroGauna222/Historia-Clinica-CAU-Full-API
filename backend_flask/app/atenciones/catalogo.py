CAMPOS_INGRESO: tuple[str, ...] = (
    "nombre",
    "apellido",
    "fecha_nacimiento",
    "sexo",
    "celular",
    "email",
    "direccion",
    "codigo_postal",
    "cobertura",
    "nro_certificado",
)

ESPECIALIDADES: tuple[dict, ...] = (
    {
        "codigo": "traumatologia",
        "nombre": "Traumatología",
        "destino_tipo": "profesional",
        "destino_nombre": "Claudia Singal",
    },
    {
        "codigo": "clinica_medica",
        "nombre": "Clínica médica",
        "destino_tipo": "profesional",
        "destino_nombre": "Claudio del Prete",
    },
    {
        "codigo": "cardiologia_manana",
        "nombre": "Cardiología turno mañana",
        "destino_tipo": "profesional",
        "destino_nombre": "Claudio del Prete",
    },
    {
        "codigo": "cardiologia_tarde",
        "nombre": "Cardiología turno tarde",
        "destino_tipo": "profesional",
        "destino_nombre": "Gustavo Bernal",
    },
    {
        "codigo": "fisiatria",
        "nombre": "Fisiatría",
        "destino_tipo": "profesional",
        "destino_nombre": "JM Queirolo",
    },
    {
        "codigo": "neuropediatria",
        "nombre": "Neuropediatría",
        "destino_tipo": "profesional",
        "destino_nombre": "Gorga",
    },
    {
        "codigo": "ginecologia",
        "nombre": "Ginecología",
        "destino_tipo": "profesional",
        "destino_nombre": "Natalia Gómez",
    },
    {
        "codigo": "oftalmologia",
        "nombre": "Oftalmología",
        "destino_tipo": "profesional",
        "destino_nombre": "Verónica López",
    },
    {
        "codigo": "plantillas",
        "nombre": "Plantillas",
        "destino_tipo": "grupo",
        "destino_nombre": "Laboratorio de Rendimiento Humano",
    },
    {
        "codigo": "biomecanica",
        "nombre": "Biomecánica",
        "destino_tipo": "grupo",
        "destino_nombre": "Laboratorio de Rendimiento Humano",
    },
    {
        "codigo": "kinesiologia",
        "nombre": "Kinesiología",
        "destino_tipo": "grupo",
        "destino_nombre": "FKT",
    },
    {
        "codigo": "rpg",
        "nombre": "RPG",
        "destino_tipo": "grupo",
        "destino_nombre": "RPG",
    },
)

_CODIGOS_MOTIVO = frozenset({
    "traumatologia",
    "clinica_medica",
    "cardiologia_manana",
    "cardiologia_tarde",
    "fisiatria",
    "neuropediatria",
    "ginecologia",
    "oftalmologia",
})

_ESTUDIOS_BIOMECANICA = frozenset({
    "marcha_baropodometria_plantillas",
    "evaluacion_deportiva",
    "otro",
})

_ESTADOS_ACTUAL = frozenset({
    "con_dolor",
    "compitiendo_con_dolor",
    "rehabilitacion",
    "condicion_optima",
})

_ESPECIALIDAD_POR_CODIGO = {e["codigo"]: e for e in ESPECIALIDADES}


def _texto_vacio(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, str):
        return not valor.strip()
    return False


def especialidad_por_codigo(codigo: str) -> dict | None:
    return _ESPECIALIDAD_POR_CODIGO.get(codigo)


def faltantes_ingreso(paciente: dict) -> list[str]:
    faltan: list[str] = []
    for campo in CAMPOS_INGRESO:
        if campo == "celular":
            continue
        valor = paciente.get(campo)
        if valor is None:
            faltan.append(campo)
        elif isinstance(valor, str) and not valor.strip():
            faltan.append(campo)
    if _texto_vacio(paciente.get("telefono")) and _texto_vacio(paciente.get("celular")):
        faltan.append("telefono_o_celular")
    return faltan


def campos_formulario_nuevo() -> tuple[str, ...]:
    return tuple("telefono_o_celular" if campo == "celular" else campo for campo in CAMPOS_INGRESO)


def validar_respuestas(
    codigo: str,
    respuestas: dict,
    archivos: set[str],
) -> str | None:
    if codigo not in _ESPECIALIDAD_POR_CODIGO:
        return "Especialidad desconocida"

    if codigo in _CODIGOS_MOTIVO:
        if _texto_vacio(respuestas.get("motivo")):
            return "El motivo es obligatorio"
        return None

    if codigo in ("kinesiologia", "plantillas"):
        orden = respuestas.get("orden_medica")
        if orden == "si":
            if "orden" not in archivos:
                return "Adjuntá la orden médica"
            return None
        if orden == "no":
            return None
        return "orden_medica debe ser si o no"

    if codigo == "rpg":
        orden = respuestas.get("orden_medica")
        if orden == "si":
            if "orden" not in archivos:
                return "Adjuntá la orden médica"
            return None
        if orden == "no":
            if _texto_vacio(respuestas.get("motivo")):
                return "El motivo es obligatorio"
            return None
        return "orden_medica debe ser si o no"

    if codigo == "biomecanica":
        estudios = respuestas.get("estudios")
        if not estudios or not isinstance(estudios, list):
            return "Seleccioná al menos un estudio"
        for item in estudios:
            if item not in _ESTUDIOS_BIOMECANICA:
                return "Estudio no válido"
        if "otro" in estudios and _texto_vacio(respuestas.get("otro_estudio")):
            return "Describí el otro estudio"
        orden_derivacion = respuestas.get("orden_derivacion")
        if orden_derivacion == "si":
            if "orden_derivacion" not in archivos:
                return "Adjuntá la orden de derivación"
        elif orden_derivacion != "no":
            return "orden_derivacion debe ser si o no"
        for campo in (
            "experiencia_deportiva",
            "lesiones_pasadas",
            "frecuencia_entrenamiento",
            "tipo_entrenamiento",
        ):
            if _texto_vacio(respuestas.get(campo)):
                return f"Completá {campo.replace('_', ' ')}"
        estado = respuestas.get("estado_actual")
        if estado not in _ESTADOS_ACTUAL:
            return "Seleccioná el estado actual"
        return None

    return None