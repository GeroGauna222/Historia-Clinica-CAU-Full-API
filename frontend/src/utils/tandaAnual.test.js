import { describe, expect, it } from 'vitest';
import { generarFechasTandaAnual, previewTandaAnual } from './tandaAnual';

function iso(fecha) {
    const mes = String(fecha.getMonth() + 1).padStart(2, '0');
    const dia = String(fecha.getDate()).padStart(2, '0');
    return `${fecha.getFullYear()}-${mes}-${dia}`;
}

describe('generarFechasTandaAnual', () => {
    it('empieza el 25/11/2026 y termina el 22/11/2027', () => {
        const fechas = generarFechasTandaAnual({
            fechaInicio: '2026-11-24',
            dias: [0, 2],
            hora: '09:00',
            frecuencia: 1
        });

        expect(iso(fechas[0])).toBe('2026-11-25');
        expect(iso(fechas[fechas.length - 1])).toBe('2027-11-22');
        expect(fechas).toHaveLength(104);
        expect(fechas.some((fecha) => iso(fecha) === '2027-11-24')).toBe(false);
    });
});

describe('previewTandaAnual', () => {
    it('suma las líneas y frena si el mismo grupo se superpone', () => {
        const ok = previewTandaAnual({
            fechaInicio: '2026-11-24',
            lineas: [
                { grupo_id: 3, dias: [2], hora: '09:00', frecuencia: 1, duracion_minutos: 45 },
                { grupo_id: 5, dias: [0], hora: '11:00', frecuencia: 2, duracion_minutos: 30 }
            ]
        });
        expect(ok.error).toBeNull();
        expect(ok.porLinea).toHaveLength(2);
        expect(ok.total).toBe(ok.porLinea[0] + ok.porLinea[1]);

        const choque = previewTandaAnual({
            fechaInicio: '2026-11-24',
            lineas: [
                { grupo_id: 3, dias: [2], hora: '09:00', frecuencia: 1, duracion_minutos: 45 },
                { grupo_id: 3, dias: [2], hora: '09:30', frecuencia: 1, duracion_minutos: 30 }
            ]
        });
        expect(choque.error.linea).toBe(2);
        expect(choque.error.horario.startsWith('2026-11-25T09:30')).toBe(true);
    });

    it('no cuenta el turno que la grilla empuja al aniversario', () => {
        const preview = previewTandaAnual({
            fechaInicio: '2026-11-24',
            lineas: [{ grupo_id: 3, dias: [1], hora: '23:45', frecuencia: 1, duracion_minutos: 30 }]
        });
        const fechas = generarFechasTandaAnual({
            fechaInicio: '2026-11-24',
            dias: [1],
            hora: '23:45',
            frecuencia: 1
        });
        expect(fechas.some((fecha) => iso(fecha) === '2027-11-23')).toBe(true);
        expect(preview.total).toBe(fechas.length - 1);
    });
});
