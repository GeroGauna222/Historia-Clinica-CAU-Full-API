let contexto = null;

function obtenerContexto() {
    if (contexto) return contexto;
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return null;
    contexto = new AudioCtx();
    return contexto;
}

/**
 * Intenta dejar el audio habilitado. El navegador lo bloquea hasta que haya un gesto del usuario
 * (o hasta que se lo lance con `--autoplay-policy=no-user-gesture-required`).
 * Resuelve `true` si el audio quedó funcionando.
 */
export async function desbloquearAudio() {
    try {
        const ctx = obtenerContexto();
        if (!ctx) return false;
        if (ctx.state !== 'running') await ctx.resume();
        return ctx.state === 'running';
    } catch {
        return false;
    }
}

function tocar(ctx) {
    const now = ctx.currentTime;

    const osc1 = ctx.createOscillator();
    const gain1 = ctx.createGain();
    osc1.type = 'sine';
    osc1.frequency.setValueAtTime(659.25, now);
    gain1.gain.setValueAtTime(0.12, now);
    gain1.gain.exponentialRampToValueAtTime(0.001, now + 0.35);
    osc1.connect(gain1);
    gain1.connect(ctx.destination);
    osc1.start(now);
    osc1.stop(now + 0.35);

    const osc2 = ctx.createOscillator();
    const gain2 = ctx.createGain();
    osc2.type = 'sine';
    osc2.frequency.setValueAtTime(880, now + 0.18);
    gain2.gain.setValueAtTime(0.15, now + 0.18);
    gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.65);
    osc2.connect(gain2);
    gain2.connect(ctx.destination);
    osc2.start(now + 0.18);
    osc2.stop(now + 0.65);
}

let reanudacion = null;

export function reproducirAvisoSonoro() {
    try {
        const ctx = obtenerContexto();
        if (!ctx) return;
        if (ctx.state === 'running') {
            tocar(ctx);
            return;
        }
        // Suspendido por la política de autoplay: un solo intento de reanudar, para no acumular tonos.
        if (reanudacion) return;
        reanudacion = ctx
            .resume()
            .then(() => {
                if (ctx.state === 'running') tocar(ctx);
            })
            .catch(() => {})
            .finally(() => {
                reanudacion = null;
            });
    } catch {
        // Ignorar restricciones de audio del navegador sin interacción de usuario
    }
}
