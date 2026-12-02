// src/service/turnosService.js
import api from '@/api/axios';

export default {
    actualizarPermisoTurnosGrupales(grupoId, usuarioId, puedeGestionar) {
        return api.patch(`/grupos/${grupoId}/miembros/${usuarioId}`, { puede_gestionar_turnos: puedeGestionar }, { withCredentials: true });
    },
    listar() {
        return api.get('/turnos', { withCredentials: true });
    },
    crear(data) {
        return api.post('/turnos', data, { withCredentials: true });
    },
    actualizar(id, data) {
        return api.put(`/turnos/${id}`, data, { withCredentials: true });
    },
    eliminar(id) {
        return api.delete(`/turnos/${id}`, { withCredentials: true });
    },
    actualizarAusencia(id, ausencia) {
        return api.patch(`/turnos/${id}/ausencia`, { ausencia }, { withCredentials: true });
    },
    actualizarAusenciaGrupal(turnoGrupalId, ausencia) {
        return api.patch(`/turnos/grupales/${turnoGrupalId}/ausencia`, { ausencia }, { withCredentials: true });
    },
    llamar(id) {
        return api.post(`/turnos/${id}/llamar`, {}, { withCredentials: true });
    },
    finalizar(id) {
        return api.post(`/turnos/${id}/finalizar`, {}, { withCredentials: true });
    },
    llamarGrupal(turnoGrupalId) {
        return api.post(`/turnos/grupales/${turnoGrupalId}/llamar`, {}, { withCredentials: true });
    },
    listarGrupales(params = {}) {
        return api.get('/turnos/grupales', { params, withCredentials: true });
    },
    crearGrupal(data) {
        return api.post('/turnos/grupales', data, { withCredentials: true });
    },
    actualizarGrupal(id, data) {
        return api.put(`/turnos/grupales/${id}`, data, { withCredentials: true });
    },
    eliminarGrupal(id, data) {
        const config = { withCredentials: true };
        if (data) config.data = data;
        return api.delete(`/turnos/grupales/${id}`, config);
    },
    consultarBajaGrupal(id) {
        return api.get(`/turnos/grupales/${id}/baja`, { withCredentials: true });
    },
    actualizarAsistenciaGrupal(turnoGrupalId, estado_asistencia) {
        return api.patch(`/turnos/grupales/${turnoGrupalId}/asistencia`, { estado_asistencia }, { withCredentials: true });
    },
    obtenerGrupoFkt() {
        return api.get('/grupos/fkt', { withCredentials: true });
    },
    obtenerGrupoRpg() {
        return api.get('/grupos/rpg', { withCredentials: true });
    },
    listarGrupos() {
        return api.get('/grupos', { withCredentials: true });
    },
    obtenerUsuarioActual() {
        return api.get('/usuarios/me', { withCredentials: true });
    },
    obtenerAusenciasPaciente(pacienteId) {
        return api.get(`/pacientes/${pacienteId}/ausencias`, { withCredentials: true });
    },
    buscarPacientes(q) {
        return api.get(`/pacientes/buscar?q=${encodeURIComponent(q)}`, { withCredentials: true });
    }
};
