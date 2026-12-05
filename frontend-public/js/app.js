// Au début de app.js, avant la classe
console.log('🔍 CONFIG loaded:', CONFIG);
console.log('🔍 SHOW_STATES loaded:', SHOW_STATES);

// DETECCIÓN MODO DEMO via URL parameter (?demo=true)
const urlParams = new URLSearchParams(window.location.search);
const DEMO_MODE = urlParams.get('demo') === 'true';

if (DEMO_MODE) {
    console.log('📺 DEMO MODE: Activated via URL parameter (?demo=true)');
} else {
    console.log('🔄 NORMAL MODE: Using real API data');
}

// DATOS DEMO - Se cargan desde archivo JSON centralizado
let DEMO_DATA = null;

// Función para cargar datos demo desde JSON centralizado
async function loadDemoData() {
    try {
        const response = await fetch('./data/demo-data.json');
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        DEMO_DATA = await response.json();
        console.log('📺 DEMO DATA: Cargados desde JSON centralizado:', DEMO_DATA);
    } catch (error) {
        console.error('❌ Error cargando datos demo centralizados:', error);
        // Fallback: datos mínimos en caso de error
        DEMO_DATA = {
            display_mode: "normal",
            current_time: null,
            shows: []
        };
    }
}

// Principal client for Pantallas LED
class ShowsTrackClient {
    constructor() {
        this.currentData = null;
        this.lastValidData = null;
        this.retryCount = 0;
        this.updateTimer = null;
        this.nextUpdateTimer = null;
        this.isOnline = true;
        this.lastRenderedHTML = null;

        // DOM elements
        this.elements = {
            clockHeader: document.getElementById('clock-header'),
            showsTbody: document.getElementById('shows-tbody'),
            showsContainer: document.getElementById('shows-container'),
            alertMode: document.getElementById('alert-mode'),
            alertMessage: document.getElementById('alert-message'),
            alertTimestamp: document.getElementById('alert-timestamp'),
            customMessageText: document.getElementById('custom-message-text')
        };
    }

    async start() {
        console.log('🚀 ShowsTrack Client démarré');

        // Estado de sincronización de reloj con servidor (Europe/Madrid)
        this.serverTimeOffsetMs = 0;
        this.clockSynced = false;

        // Start the clock (immediately synced with server)
        await this.syncServerTime();
        this.startClock();
        setInterval(() => this.syncServerTime(), 5 * 60 * 1000);

        // Load custom message initially (always from API)
        await this.loadCustomMessage();

        // Loading initial
        await this.fetchAndRender();

        // Set up an automatic update cycle
        this.startUpdateCycle();
    }

    async syncServerTime() {
        try {
            const t0 = Date.now();
            const res = await fetch(`${CONFIG.API_URL}/api/public/time`, { cache: 'no-store' });
            const t1 = Date.now();
            if (!res.ok) return;
            const data = await res.json();
            if (typeof data.timestamp_ms === 'number') {
                const rtt = t1 - t0;
                const estimatedServerNow = data.timestamp_ms + Math.round(rtt / 2);
                this.serverTimeOffsetMs = estimatedServerNow - t1;
                this.clockSynced = true;
            }
        } catch (err) {
            console.warn('⚠️ No se pudo sincronizar la hora con el servidor:', err?.message || err);
        }
    }

    getSyncedNow() {
        return new Date(Date.now() + (this.serverTimeOffsetMs || 0));
    }

    startClock() {
        const updateClock = () => {
            const now = this.getSyncedNow();
            const timeString = now.toLocaleTimeString('es-ES', {
                ...CONFIG.TIME_FORMAT,
                timeZone: 'Europe/Madrid'
            });
            this.elements.clockHeader.textContent = timeString;
        };

        updateClock();
        setInterval(updateClock, 1000);
    }

    startUpdateCycle() {
        this.updateTimer = setInterval(() => {
            this.fetchAndRender();
        }, CONFIG.UPDATE_INTERVAL);
    }

    async fetchAndRender() {
        // MODO DEMO MANUAL - Solo si URL contiene ?demo=true
        if (DEMO_MODE) {
            // Cargar datos demo desde JSON centralizado si no están cargados
            if (!DEMO_DATA) {
                await loadDemoData();
            }
            console.log('📺 DEMO MODE: Using centralized demo data');
            this.currentData = DEMO_DATA;
            this.lastValidData = DEMO_DATA;
            this.render(DEMO_DATA);
            return;
        }

        try {
            console.log('🔄 Obteniendo nuevos datos de la API...');
            console.log('📡 URL de conexión:', `${CONFIG.API_URL}/api/public/schedules?include_tomorrow=false`);

            // Actualizar el mensaje personalizado y los shows en paralelo
            const [response] = await Promise.all([
                fetch(`${CONFIG.API_URL}/api/public/schedules?include_tomorrow=false`, {
                    cache: 'no-store'  // Nunca usar caché del navegador
                }),
                this.loadCustomMessage()
            ]);
            console.log('📡 Respuesta recibida, estado:', response.status);

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            const data = await response.json();
            console.log('📦 Datos recibidos:', data);

            // Verificar la estructura de los datos
            if (!this.validateData(data)) {
                console.error('❌ Estructura de datos inválida');
                throw new Error('Estructura de datos inválida');
            }

            // Actualizar datos validados
            this.currentData = data;
            this.lastValidData = data;
            this.retryCount = 0;
            this.isOnline = true;

            this.render(data);

            console.log('✅ Datos reales actualizados exitosamente');
            console.log('🎭 Total de shows encontrados:', data.shows?.length || 0);
        } catch (error) {
            console.error('❌ Error obteniendo datos reales:', error);
            this.handleError(error);
        }
    }

    validateData(data) {
        return data &&
            typeof data === 'object' &&
            Array.isArray(data.shows) &&
            data.current_time &&
            data.display_mode &&
            data.metadata;
    }

    handleError(error) {
        this.isOnline = false;
        this.retryCount++;

        console.warn(`🔄 Tentative ${this.retryCount}/${CONFIG.MAX_RETRIES}`);

        // if we have valid previous data, keep it
        if (this.lastValidData) {
            this.renderWithWarning(this.lastValidData);
        }

        // Schedule a new attempt with exponential backoff
        if (this.retryCount <= CONFIG.MAX_RETRIES) {
            const delay = CONFIG.RETRY_DELAYS[this.retryCount - 1] || CONFIG.RETRY_DELAYS[CONFIG.RETRY_DELAYS.length - 1];
            console.log(`⏰ Nouvelle tentative dans ${delay / 1000}s`);

            setTimeout(() => {
                this.fetchAndRender();
            }, delay);
        } else {
            console.error('💥 Nombre maximum de tentatives atteint');
            this.renderOfflineMode();
        }
    }

    render(data) {
        // Verify the display mode
        if (data.display_mode === 'alert' && data.alert) {
            this.renderAlert(data.alert);
        } else if (data.shows.length === 0) {
            this.renderNoShows();
        } else {
            this.renderShows(data.shows);
        }
    }

    // Function to load custom message from API (same as Vue)
    async loadCustomMessage() {
        try {
            const response = await fetch(`${CONFIG.API_URL}/api/public/custom-message`, {
                cache: 'no-store'  // Nunca usar caché del navegador
            });
            if (response.ok) {
                const data = await response.json();
                if (data.has_message && data.custom_message) {
                    this.elements.customMessageText.textContent = data.custom_message;
                    console.log('📋 Custom message loaded from API:', data.custom_message);
                } else {
                    console.log('📋 No custom message set, keeping default');
                }
            }
        } catch (error) {
            console.warn('❌ Error loading custom message:', error);
            // Keep default message on error
        }
    }

    renderShows(shows) {
        // Afficher la zone "shows"
        this.elements.alertMode.style.display = 'none';
        this.elements.showsContainer.style.display = 'block';

        const now = new Date();
        const baseDate = new Date(now.getFullYear(), now.getMonth(), now.getDate());

        const parseTimeToDate = (timeStr) => {
            if (!timeStr || typeof timeStr !== 'string') return null;
            const [h, m] = timeStr.split(':').map(x => parseInt(x, 10));
            if (Number.isNaN(h) || Number.isNaN(m)) return null;
            const d = new Date(baseDate);
            d.setHours(h, m, 0, 0);
            return d;
        };

        const getStatusRank = (show) => {
            const status = show?.current_pass?.status || show?.status || 'PROGRAMADO';
            // Priority: ABIERTO (0) > CERRADO/CANCELADO (1) > PROGRAMADO (2)
            // CANCELADO tiene misma prioridad que CERRADO (ambos son estados finales)
            switch (status) {
                case 'ABIERTO': return 0;
                case 'CERRADO': return 1;
                case 'CANCELADO': return 1;  // Mismo rank que CERRADO
                case 'PROGRAMADO': return 2;
                default: return 4;
            }
        };

        const sortKey = (show) => {
            const tCurr = parseTimeToDate(show?.current_pass?.start_time);
            // CORREGIDO: Solo usar current_pass para ordenación (consistente con backend)
            const candidate = tCurr;
            const rank = getStatusRank(show);
            if (!candidate) return { rank, past: 1, delta: Number.POSITIVE_INFINITY };
            const deltaMs = candidate - now;
            return { rank, past: deltaMs < 0 ? 1 : 0, delta: Math.abs(deltaMs) };
        };

        const sorted = [...shows].sort((a, b) => {
            const ka = sortKey(a), kb = sortKey(b);
            if (ka.rank !== kb.rank) return ka.rank - kb.rank;
            if (ka.past !== kb.past) return ka.past - kb.past;
            if (ka.delta !== kb.delta) return ka.delta - kb.delta;
            const na = (a.show_name || a.name || ''), nb = (b.show_name || b.name || '');
            return na.localeCompare(nb);
        });

        // Obtener límite dinámico desde backend (Configuración -> max_shows_display)
        const maxShows = Number(this.currentData?.metadata?.max_shows_display) || CONFIG.MAX_SHOWS_DISPLAYED;
        const displayShows = sorted.slice(0, maxShows);

        // Ajustar densidad de tabla si se muestran 6 o 7 filas en pantalla 2:1 (512x256)
        const tableEl = this.elements.showsTbody?.closest('table');
        if (tableEl) {
            tableEl.classList.toggle('compact-6', displayShows.length === 6);
            tableEl.classList.toggle('compact-7', displayShows.length >= 7);
        }

        const rows = displayShows.map((show, index) => {
            const showName = show.show_name || show.name || 'Show desconocido';
            const startTime = show.current_pass?.start_time || '--:--';      // HORA = passe en cours uniquement
            const status = show.current_pass?.status || show.status || 'PROGRAMADO';
            const nextShow = show.next_pass?.start_time || show.next_show || '---';

            // SISTEMA DE ICONOS: Prioridad configuración Vue > mapeo nombre > fallback índice
            const getShowIcon = (show, index) => {
                // PRIORIDAD 1: Si ya tiene icono configurado desde la aplicación Vue admin, usarlo
                if (show.selected_icon_filename) {
                    return show.selected_icon_filename;
                }

                // PRIORIDAD 2: Mapeo de nombres para fallback cuando no hay configuración
                const showIconFallbackMap = {
                    // Shows principales del sistema
                    "El Último Cantar": "show-01.png",
                    "El tambor de la Libertad": "show-06.png",
                    "A Pluma y Espada": "show-02.png",
                    "Cetrería de Reyes": "show-04.png",
                    "El Misterio de Sorbaces": "show-05.png",
                    "Allende la Mar Océana": "show-03.png",
                    "De Tal Palo": "show-03.png",
                    "El Espadero de Vivar": "show-04.png",
                    "El Sueño de Toledo": "night-show.png",

                    // Eventos sistema
                    "Apertura": "show-01.png",
                    "Cierre": "show-06.png",

                    // Nuevos shows
                    "La Alegría de la Navidad": "show-04.png"
                };

                // Normalizar a NFC para manejar acentos consistentemente
                const normalize = (str) => str.normalize('NFC');

                const showName = (show.show_name || show.name || '').trim();
                const normalizedShowName = normalize(showName);

                // PRIORIDAD 3: Usar mapeo fallback por nombre
                // Intento 1: Coincidencia exacta (normalizada)
                // Buscamos si alguna key normalizada coincide
                const exactKey = Object.keys(showIconFallbackMap).find(k => normalize(k) === normalizedShowName);
                if (exactKey) {
                    return showIconFallbackMap[exactKey];
                }

                // Intento 2: Coincidencia insensible a mayúsculas/minúsculas (normalizada)
                const lowerName = normalizedShowName.toLowerCase();
                const mapKey = Object.keys(showIconFallbackMap).find(k => normalize(k).toLowerCase() === lowerName);
                if (mapKey) {
                    return showIconFallbackMap[mapKey];
                }

                // Intento 3: Coincidencia parcial (para casos difíciles como Navidad)
                if (lowerName.includes('navidad')) {
                    return "show-04.png";
                }

                // PRIORIDAD 4: Fallback final por índice para shows nuevos/desconocidos
                const availableIcons = ['show-01.png', 'show-02.png', 'show-03.png', 'show-04.png', 'show-05.png', 'show-06.png'];
                return availableIcons[index % availableIcons.length];
            };

            const iconFilename = getShowIcon(show, index);

            return `
            <tr data-show-id="${show.show_id || show.id}" data-status="${status}">
              <td class="col-show-combined" colspan="2">
                <div class="show-content">
                  <img src="./assets/images/show-icons/${iconFilename}" class="show-icon" alt="${showName}">
                  <span class="show-name">${this.escapeHtml(showName)}</span>
                </div>
              </td>
              <td class="col-time">
                <span class="show-time">${startTime}</span>
              </td>
              <td class="col-status">
                <span class="show-status" data-status="${status}">
                  ${status}
                </span>
              </td>
              <td class="col-next">
                <span class="show-next">${nextShow}</span>
              </td>
            </tr>
          `;
        }).join('');

        this.updateTableWithAnimation(rows);
    }

    renderAlert(alert) {
        this.lastRenderedHTML = null;
        // Mask show container
        this.elements.showsContainer.style.display = 'none';

        // Show alert mode
        this.elements.alertMode.style.display = 'flex';
        this.elements.alertMessage.textContent = alert.message;

        const alertTime = new Date(alert.activated_at);
        this.elements.alertTimestamp.textContent =
            `Activada: ${alertTime.toLocaleTimeString('es-ES', CONFIG.TIME_FORMAT)}`;
    }

    renderNoShows() {
        this.lastRenderedHTML = null;
        // Masquer le mode alerte
        this.elements.alertMode.style.display = 'none';
        this.elements.showsContainer.style.display = 'block';

        // Afficher message "pas de shows"
        this.elements.showsTbody.innerHTML = `
            <tr>
                <td colspan="4" style="text-align: center; padding: 4rem;">
                    <div style="font-size: 3rem; margin-bottom: 1rem;">🎭</div>
                    <div style="font-size: 2rem; font-weight: 600; margin-bottom: 1rem;">
                        No hay espectáculos programados en este momento
                    </div>
                    <div style="font-size: 1.5rem; color: var(--color-text-secondary);">
                        Consulte el programa del día en recepción
                    </div>
                </td>
            </tr>
        `;
    }

    renderWithWarning(data) {
        this.render(data);
        // TODO: Ajouter indicateur de données non actualisées
        console.warn('⚠️ Affichage des dernières données valides');
    }

    renderOfflineMode() {
        if (this.lastValidData) {
            this.renderWithWarning(this.lastValidData);
        } else {
            this.renderNoShows();
        }
        // TODO: Ajouter indicateur hors ligne
        console.error('📵 Mode hors ligne activé');
    }

    updateTableWithAnimation(newHTML) {
        // Si los datos son idénticos a los actuales en pantalla, omitir renderizado DOM (evita parpadeo)
        if (this.lastRenderedHTML === newHTML && this.elements.showsTbody.innerHTML !== '') {
            return;
        }

        // Actualización directa sin bajada de opacidad
        this.elements.showsTbody.innerHTML = newHTML;
        this.elements.showsTbody.style.opacity = '1';
        this.lastRenderedHTML = newHTML;
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // clean when closure
    destroy() {
        if (this.updateTimer) {
            clearInterval(this.updateTimer);
        }
        console.log('🛑 ShowsTrack Client arrêté');
    }
}

// Automatic start when the DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    const client = new ShowsTrackClient();
    client.start();

    // COMUNICACIÓN CON VISTA DE OPERADOR
    // Escuchar mensajes desde la Vista de Operador para refresh forzado
    window.addEventListener('message', (event) => {
        // Verificar origen por seguridad (localhost y IP externa)
        const allowedOrigins = [
            'http://localhost:3000',
            'http://172.26.131.240:3001',
            window.location.origin
        ];
        if (!allowedOrigins.includes(event.origin)) {
            return;
        }

        // Manejar diferentes tipos de mensajes
        switch (event.data?.type) {
            case 'OPERATOR_REFRESH':
                console.log('🔄 Operator triggered refresh - updating display immediately');
                client.fetchAndRender();
                break;
            case 'OPERATOR_PING':
                // Responder que estamos listos para comunicación
                event.source?.postMessage({
                    type: 'FRONTEND_PUBLIC_READY',
                    timestamp: new Date().toISOString()
                }, event.origin);
                break;
        }
    });

    // Notificar que estamos listos (si estamos en un iframe)
    if (window.parent !== window) {
        window.parent.postMessage({
            type: 'FRONTEND_PUBLIC_READY',
            timestamp: new Date().toISOString()
        }, '*');
    }

    // clean up
    window.addEventListener('beforeunload', () => {
        client.destroy();
    });
});
