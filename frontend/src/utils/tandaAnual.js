function parseFecha(isoDate) {
    const [anio, mes, dia] = isoDate.split('-').map(Number);
    return new Date(anio, mes - 1, dia);
}

function limiteAnual(fecha) {
    const limite = new Date(fecha.getFullYear() + 1, fecha.getMonth(), fecha.getDate());
    if (limite.getMonth() !== fecha.getMonth()) {
        return new Date(fecha.getFullYear() + 1, 1, 28);
    }
    return limite;
}

function mondayIndex(fecha) {
    return (fecha.getDay() + 6) % 7;
}

function alinearInicio(fecha, slotMinutes = 30) {
    const medianoche = new Date(fecha.getFullYear(), fecha.getMonth(), fecha.getDate());
    const elapsed = fecha.getTime() - medianoche.getTime();
    const slotMs = slotMinutes * 60 * 1000;
    if (elapsed % slotMs === 0) return new Date(fecha.getTime());
    const next = Math.floor(elapsed / slotMs) + 1;
    return new Date(medianoche.getTime() + next * slotMs);
}

function isoLocal(fecha) {
    const pad = (n) => String(n).padStart(2, '0');
    return `${fecha.getFullYear()}-${pad(fecha.getMonth() + 1)}-${pad(fecha.getDate())}T${pad(fecha.getHours())}:${pad(fecha.getMinutes())}:00`;
}

export function generarFechasTandaAnual({ fechaInicio, dias, hora, frecuencia }) {
    const base = parseFecha(fechaInicio);
    const [hh, mm] = hora.split(':').map(Number);
    const limite = limiteAnual(base);
    const baseMonday = new Date(base.getFullYear(), base.getMonth(), base.getDate() - mondayIndex(base));
    const fechas = [];
    for (let cursor = new Date(base); cursor < limite; cursor.setDate(cursor.getDate() + 1)) {
        const dia = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate(), hh, mm, 0, 0);
        if (!dias.includes(mondayIndex(dia))) continue;
        const monday = new Date(dia.getFullYear(), dia.getMonth(), dia.getDate() - mondayIndex(dia));
        const weeks = Math.round((monday - baseMonday) / (7 * 24 * 60 * 60 * 1000));
        if (weeks % frecuencia === 0) fechas.push(dia);
    }
    return fechas;
}

function seSuperponen(inicioA, finA, inicioB, finB) {
    return inicioA < finB && inicioB < finA;
}

export function previewTandaAnual({ fechaInicio, lineas }) {
    const citas = [];
    const porLinea = lineas.map((linea, indice) => {
        const fechas = generarFechasTandaAnual({
            fechaInicio,
            dias: linea.dias,
            hora: linea.hora,
            frecuencia: Number(linea.frecuencia)
        });
        const limite = limiteAnual(parseFecha(fechaInicio));
        const visibles = [];
        fechas.forEach((fecha) => {
            const inicio = alinearInicio(fecha);
            if (inicio >= limite) return;
            const fin = new Date(inicio.getTime() + Number(linea.duracion_minutos) * 60 * 1000);
            citas.push({ linea: indice + 1, grupo_id: Number(linea.grupo_id), inicio, fin });
            visibles.push(inicio);
        });
        return visibles.length;
    });

    const porGrupo = new Map();
    citas.forEach((cita) => {
        const lista = porGrupo.get(cita.grupo_id) || [];
        lista.push(cita);
        porGrupo.set(cita.grupo_id, lista);
    });
    for (const grupo of porGrupo.values()) {
        grupo.sort((a, b) => a.inicio - b.inicio || a.linea - b.linea);
        for (let i = 1; i < grupo.length; i += 1) {
            if (seSuperponen(grupo[i - 1].inicio, grupo[i - 1].fin, grupo[i].inicio, grupo[i].fin)) {
                return { total: 0, porLinea, error: { linea: grupo[i].linea, horario: isoLocal(grupo[i].inicio) } };
            }
        }
    }
    return { total: porLinea.reduce((suma, n) => suma + n, 0), porLinea, error: null };
}
