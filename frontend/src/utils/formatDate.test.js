import { describe, expect, it } from 'vitest';
import { aFechaISOLocal, fechaBonitaClinica, fechaBonitaCompleta, fechaBonitaDashboard, horaExacta, parseFechaLocal } from './formatDate';

describe('formatDate — manejo de zona horaria local (Argentina)', () => {
    it('parseFechaLocal interpreta YYYY-MM-DD como medianoche local sin restar un día', () => {
        const d = parseFechaLocal('2026-11-19');
        expect(d).not.toBeNull();
        expect(d.getFullYear()).toBe(2026);
        expect(d.getMonth()).toBe(10); // Noviembre (0-indexed)
        expect(d.getDate()).toBe(19);
    });

    it('aFechaISOLocal devuelve YYYY-MM-DD en fecha local', () => {
        const localDate = new Date(2026, 10, 19, 23, 30, 0);
        expect(aFechaISOLocal(localDate)).toBe('2026-11-19');
        expect(aFechaISOLocal('2026-11-19')).toBe('2026-11-19');
    });

    it('horaExacta devuelve la hora real sin sumar +3 horas artificiales', () => {
        expect(horaExacta('2026-11-19T09:30:00-03:00')).toBe('09:30');
        expect(horaExacta('2026-11-19T14:15:00')).toBe('14:15');
    });

    it('fechaBonitaClinica y fechaBonitaDashboard mantienen el día exacto para YYYY-MM-DD e ISO', () => {
        expect(fechaBonitaClinica('2026-11-19')).toBe('19/11/2026');
        expect(fechaBonitaClinica('2026-11-19T09:30:00-03:00')).toBe('19/11/2026');
        expect(fechaBonitaDashboard('2026-11-19')).toBe('19/11/2026');
    });

    it('fechaBonitaCompleta formatea DD/MM/AAAA HH:MM respetando el offset -03:00', () => {
        expect(fechaBonitaCompleta('2026-11-19T09:30:00-03:00')).toBe('19/11/2026 09:30');
    });
});
