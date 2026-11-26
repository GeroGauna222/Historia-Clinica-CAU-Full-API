// Detecta formato YYYY-MM-DD
function esFechaSimple(f) {
    return /^\d{4}-\d{2}-\d{2}$/.test(f);
}

// Detecta formato MySQL DATETIME (YYYY-MM-DD HH:MM:SS)
function esFechaDateTime(f) {
    return /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}(:\d{2})?$/.test(f);
}

/**
 * Parsea una fecha o fecha/hora sin correr un día hacia atrás cuando viene como YYYY-MM-DD.
 * En JS, `new Date("YYYY-MM-DD")` interpreta medianoche UTC (que en Argentina UTC-3 cae a las 21:00 del día anterior).
 */
export function parseFechaLocal(fecha) {
    if (!fecha) return null;
    if (fecha instanceof Date) {
        return Number.isNaN(fecha.getTime()) ? null : new Date(fecha.getTime());
    }

    const f = String(fecha).trim();
    if (!f) return null;

    if (esFechaSimple(f)) {
        const [y, m, d] = f.split('-').map(Number);
        return new Date(y, m - 1, d);
    }

    if (esFechaDateTime(f)) {
        const d = new Date(f.replace(' ', 'T'));
        return Number.isNaN(d.getTime()) ? null : d;
    }

    const d = new Date(f);
    return Number.isNaN(d.getTime()) ? null : d;
}

/**
 * Devuelve YYYY-MM-DD en la zona horaria local (evitando el desfase UTC de toISOString() después de las 21:00 hs).
 */
export function aFechaISOLocal(fecha = new Date()) {
    const d = parseFechaLocal(fecha);
    if (!d) return '';
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
}

// ✔ Función para fechas CLÍNICAS (sin desfase de timezone)
export function fechaBonitaClinica(fecha) {
    if (!fecha) return '-';

    const f = String(fecha).trim();

    // YYYY-MM-DD o ISO YYYY-MM-DDTHH:MM... o YYYY-MM-DD HH:MM:SS
    if (/^\d{4}-\d{2}-\d{2}/.test(f)) {
        const [y, m, d] = f.slice(0, 10).split('-');
        return `${d}/${m}/${y}`;
    }

    // RFC822 como "Fri, 02 Jan 2026 00:00:00 GMT"
    const partes = f.split(' ');
    if (partes.length >= 4) {
        const d = partes[1];
        const mesStr = partes[2];
        const y = partes[3];

        const meses = {
            Jan: '01',
            Feb: '02',
            Mar: '03',
            Apr: '04',
            May: '05',
            Jun: '06',
            Jul: '07',
            Aug: '08',
            Sep: '09',
            Oct: '10',
            Nov: '11',
            Dec: '12'
        };

        if (meses[mesStr]) {
            return `${d}/${meses[mesStr]}/${y}`;
        }
    }

    const parsed = parseFechaLocal(f);
    if (parsed) {
        const d = String(parsed.getDate()).padStart(2, '0');
        const m = String(parsed.getMonth() + 1).padStart(2, '0');
        const y = parsed.getFullYear();
        return `${d}/${m}/${y}`;
    }

    return '-';
}

// ✔ Función para el DASHBOARD (DD/MM/AAAA local)
export function fechaBonitaDashboard(fecha) {
    const date = parseFechaLocal(fecha);
    if (!date) return '-';

    return date.toLocaleDateString('es-AR', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
    });
}

// ✔ Función para fechas COMPLETAS (DD/MM/AAAA HH:MM)
export function fechaBonitaCompleta(fecha) {
    const date = parseFechaLocal(fecha);
    if (!date) return '-';

    const dia = String(date.getDate()).padStart(2, '0');
    const mes = String(date.getMonth() + 1).padStart(2, '0');
    const año = date.getFullYear();

    const horas = String(date.getHours()).padStart(2, '0');
    const mins = String(date.getMinutes()).padStart(2, '0');

    return `${dia}/${mes}/${año} ${horas}:${mins}`;
}

// ✔ Formato: 08/12/2025 14:00 – 15:00
export function fechaRangoBonito(inicio, fin) {
    if (!inicio || !fin) return '-';

    const d1 = parseFechaLocal(inicio);
    const d2 = parseFechaLocal(fin);

    if (!d1 || !d2) return '-';

    // Extraer partes del inicio
    const dia = String(d1.getDate()).padStart(2, '0');
    const mes = String(d1.getMonth() + 1).padStart(2, '0');
    const año = d1.getFullYear();

    const h1 = String(d1.getHours()).padStart(2, '0');
    const m1 = String(d1.getMinutes()).padStart(2, '0');

    const h2 = String(d2.getHours()).padStart(2, '0');
    const m2 = String(d2.getMinutes()).padStart(2, '0');

    // Si los días son iguales → formato corto
    if (d1.getDate() === d2.getDate() && d1.getMonth() === d2.getMonth() && d1.getFullYear() === d2.getFullYear()) {
        return `${dia}/${mes}/${año} ${h1}:${m1} – ${h2}:${m2}`;
    }

    // Si los días son distintos → mostrar fechas completas
    return `${dia}/${mes}/${año} ${h1}:${m1} – ${d2.toLocaleDateString('es-AR')} ${h2}:${m2}`;
}

export function horaExacta(fecha) {
    const d = parseFechaLocal(fecha);
    if (!d) return '-';

    const h = String(d.getHours()).padStart(2, '0');
    const m = String(d.getMinutes()).padStart(2, '0');

    return `${h}:${m}`;
}
