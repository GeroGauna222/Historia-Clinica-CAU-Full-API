import api from '@/api/axios';

export const CABECERA_VISITA = 'X-Atencion-Visita';

function conVisita(token) {
    if (!token) return {};
    return { headers: { [CABECERA_VISITA]: token } };
}

export default {
    consultarDni(dni) {
        return api.post('/atenciones/identidad', { dni });
    },
    confirmarIdentidad(datos) {
        return api.post('/atenciones/identidad/confirmar', datos);
    },
    listarEspecialidades(token) {
        return api.get('/atenciones/especialidades', conVisita(token));
    },
    listarHuecos(codigo, semana, token) {
        return api.get(`/atenciones/especialidades/${codigo}/huecos`, {
            params: { semana },
            ...conVisita(token)
        });
    },
    enviar(solicitudId, formData, token) {
        return api.post(`/atenciones/solicitudes/${solicitudId}`, formData, conVisita(token));
    },
    listar() {
        return api.get('/atenciones/solicitudes');
    },
    contactar(id) {
        return api.post(`/atenciones/solicitudes/${id}/contacto`);
    },
    descartar(id) {
        return api.post(`/atenciones/solicitudes/${id}/descarte`);
    },
    agendar(id, horarioInicio) {
        return api.post(`/atenciones/solicitudes/${id}/agenda`, { horario_inicio: horarioInicio });
    },
    descargarArchivo(id) {
        return api.get(`/atenciones/archivos/${id}`, { responseType: 'blob' });
    }
};
