<template>
  <div class="vnnox-screens-control">
    <!-- Cabecera -->
    <div class="control-header">
      <div class="header-main">
        <div class="title-with-pill">
          <h3 class="control-title">Control de Pantallas LED</h3>
          <span class="badge-vnnox">VNNOX EU</span>
        </div>
        <p class="control-subtitle">
          Enciende (Normal) o suspende (Apagado LED) las pantallas en tiempo real desde VNNOX Cloud.
        </p>
      </div>

      <div class="header-stats-actions">
        <div class="stats-pills">
          <span class="stat-pill pill-online inline-flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
            <span>{{ onlineCount }} En línea</span>
          </span>
          <span class="stat-pill pill-offline inline-flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-slate-400"></span>
            <span>{{ offlineCount }} Desconectadas</span>
          </span>
        </div>
        <button
          type="button"
          class="btn-refresh inline-flex items-center gap-1.5"
          @click="loadPlayers"
          :disabled="isLoading"
        >
          <ArrowPathIcon class="w-4 h-4" :class="{ 'animate-spin': isLoading }" />
          <span>{{ isLoading ? 'Cargando...' : 'Actualizar' }}</span>
        </button>
      </div>
    </div>

    <!-- Barra de acciones en bloque + filtro -->
    <div class="toolbar-card">
      <div class="toolbar-filters">
        <input
          v-model="searchQuery"
          type="text"
          class="search-input"
          placeholder="Buscar pantalla (ej. EXT-LAZARILLO, EUC...)"
        />
        <label class="filter-toggle">
          <input type="checkbox" v-model="onlyOnline" />
          <span>Solo en línea</span>
        </label>
      </div>

      <div class="toolbar-bulk">
        <div class="selection-controls">
          <button type="button" class="btn-link" @click="selectAllOnline" :disabled="onlineCount === 0">
            Seleccionar en línea ({{ onlineCount }})
          </button>
          <span class="sep">·</span>
          <button type="button" class="btn-link" @click="clearSelection" :disabled="selectedIds.length === 0">
            Limpiar ({{ selectedIds.length }})
          </button>
        </div>

        <div class="bulk-buttons">
          <button
            type="button"
            class="btn-power btn-open inline-flex items-center gap-1.5"
            :disabled="selectedIds.length === 0 || isSending"
            @click="requestAction(selectedIds, 'OPEN')"
          >
            <PowerIcon class="w-4 h-4" />
            <span>Encender ({{ selectedIds.length }})</span>
          </button>
          <button
            type="button"
            class="btn-power btn-close inline-flex items-center gap-1.5"
            :disabled="selectedIds.length === 0 || isSending"
            title="Apaga ahora; volverá a encenderse sola en el siguiente horario programado"
            @click="requestAction(selectedIds, 'CLOSE')"
          >
            <MoonIcon class="w-4 h-4" />
            <span>Suspender ({{ selectedIds.length }})</span>
          </button>
          <button
            type="button"
            class="btn-power btn-perm-close inline-flex items-center gap-1.5"
            :disabled="selectedIds.length === 0 || isSending"
            title="Apaga ahora y desactiva su encendido automático hasta que vuelvas a enviarle el plan"
            @click="requestAction(selectedIds, 'PERMANENT_CLOSE')"
          >
            <NoSymbolIcon class="w-4 h-4" />
            <span>Apagar Permanente ({{ selectedIds.length }})</span>
          </button>
          <button
            type="button"
            class="btn-power btn-sync-time inline-flex items-center gap-1.5"
            :disabled="(selectedIds.length === 0 && onlineCount === 0) || isSyncingTime"
            title="Sincroniza la hora de las pantallas seleccionadas (o todas las conectadas) por NTP (es.pool.ntp.org)"
            @click="syncScreensTime"
          >
            <ClockIcon class="w-4 h-4" :class="{ 'animate-spin': isSyncingTime }" />
            <span>{{ isSyncingTime ? 'Sincronizando...' : `Sincronizar Hora${selectedIds.length > 0 ? ` (${selectedIds.length})` : ''}` }}</span>
          </button>
        </div>
      </div>
    </div>

    <!-- Estado de carga o error -->
    <div v-if="isLoading && players.length === 0" class="state-box">
      <ArrowPathIcon class="w-7 h-7 text-indigo-500 animate-spin mx-auto mb-2" />
      <p>Consultando pantallas en VNNOX...</p>
    </div>

    <div v-else-if="errorMessage" class="state-box state-error">
      <ExclamationTriangleIcon class="w-7 h-7 text-red-500 mx-auto mb-2" />
      <p>{{ errorMessage }}</p>
      <button type="button" class="btn-refresh" @click="loadPlayers">Reintentar</button>
    </div>

    <!-- Lista de pantallas -->
    <div v-else class="screens-grid">
      <div
        v-for="player in filteredPlayers"
        :key="player.player_id"
        class="screen-card"
        :class="{
          'is-offline': !player.online,
          'is-selected': selectedIds.includes(player.player_id)
        }"
      >
        <div class="card-top">
          <label class="card-check-label">
            <input
              type="checkbox"
              :value="player.player_id"
              v-model="selectedIds"
              :disabled="!player.online"
              class="screen-checkbox"
            />
            <div class="screen-identity">
              <span class="screen-name">{{ player.name }}</span>
              <span class="screen-meta">
                {{ player.product_name || 'VNNOX' }}
                <template v-if="player.width && player.height"> · {{ player.width }}×{{ player.height }}</template>
                · {{ player.player_type_label }}
              </span>
            </div>
          </label>

          <span class="online-badge" :class="player.online ? 'badge-on' : 'badge-off'">
            <span class="dot"></span>
            {{ player.online ? 'En línea' : 'Desconectada' }}
          </span>
        </div>

        <div class="card-bottom">
          <div class="last-info">
            <span v-if="player.permanently_suspended" class="last-cmd-tag cmd-perm inline-flex items-center gap-1">
              <NoSymbolIcon class="w-3.5 h-3.5" />
              <span>Apagado Permanente (sin plan auto)</span>
            </span>
            <span v-else-if="lastCommands[player.player_id]" class="last-cmd-tag inline-flex items-center gap-1" :class="lastCommands[player.player_id].status === 'OPEN' ? 'cmd-open' : 'cmd-close'">
              <PowerIcon v-if="lastCommands[player.player_id].status === 'OPEN'" class="w-3.5 h-3.5" />
              <MoonIcon v-else class="w-3.5 h-3.5" />
              <span>{{ lastCommands[player.player_id].status === 'OPEN' ? 'Normal' : 'Suspendido' }} ({{ lastCommands[player.player_id].time }})</span>
            </span>
            <span v-else class="last-seen">
              Última conexión: {{ player.last_online_time || '—' }}
            </span>
          </div>

          <div class="card-actions">
            <button
              type="button"
              class="btn-sm btn-open-outline inline-flex items-center gap-1"
              :disabled="!player.online || isSending"
              :title="player.online ? 'Poner pantalla en modo Normal (Encendida)' : 'Pantalla desconectada'"
              @click="requestAction([player.player_id], 'OPEN')"
            >
              <PowerIcon class="w-3.5 h-3.5" />
              <span>Normal</span>
            </button>
            <button
              type="button"
              class="btn-sm btn-close-outline inline-flex items-center gap-1"
              :disabled="!player.online || isSending"
              :title="player.online ? 'Suspender temporalmente (se encenderá sola en el siguiente horario programado)' : 'Pantalla desconectada'"
              @click="requestAction([player.player_id], 'CLOSE')"
            >
              <MoonIcon class="w-3.5 h-3.5" />
              <span>Suspender</span>
            </button>
            <button
              type="button"
              class="btn-sm btn-perm-outline inline-flex items-center gap-1"
              :disabled="!player.online || isSending"
              :title="player.online ? 'Apagar permanentemente (borra el horario de encendido automático hasta volver a enviar el plan)' : 'Pantalla desconectada'"
              @click="requestAction([player.player_id], 'PERMANENT_CLOSE')"
            >
              <NoSymbolIcon class="w-3.5 h-3.5" />
              <span>Permanente</span>
            </button>
          </div>
        </div>
      </div>

      <div v-if="filteredPlayers.length === 0" class="state-box">
        <p>No se encontraron pantallas con el filtro actual.</p>
      </div>
    </div>

    <!-- Modal de confirmación de seguridad -->
    <div v-if="confirmModal.open" class="modal-backdrop" @click="cancelConfirm">
      <div class="modal-card" @click.stop>
        <div
          class="modal-header"
          :class="
            confirmModal.status === 'PERMANENT_CLOSE'
              ? 'header-perm'
              : confirmModal.status === 'CLOSE'
              ? 'header-warn'
              : 'header-ok'
          "
        >
          <h4 class="inline-flex items-center gap-2">
            <template v-if="confirmModal.status === 'PERMANENT_CLOSE'">
              <NoSymbolIcon class="w-5 h-5" />
              <span>Confirmar Apagado Permanente</span>
            </template>
            <template v-else-if="confirmModal.status === 'CLOSE'">
              <MoonIcon class="w-5 h-5" />
              <span>Confirmar Suspensión Temporal</span>
            </template>
            <template v-else>
              <PowerIcon class="w-5 h-5" />
              <span>Confirmar Encendido de Pantallas</span>
            </template>
          </h4>
          <button type="button" class="btn-close-modal" @click="cancelConfirm">
            <XMarkIcon class="w-4 h-4" />
          </button>
        </div>

        <div class="modal-body">
          <p class="modal-desc">
            <template v-if="confirmModal.status === 'PERMANENT_CLOSE'">
              Se <strong>apagarán permanentemente</strong> las siguientes
              <strong>{{ confirmModal.names.length }}</strong> pantalla(s), eliminando sus horas de encendido automático en VNNOX y sacándolas del Plan de Pantallas:
            </template>
            <template v-else-if="confirmModal.status === 'CLOSE'">
              Se enviará el comando <strong>Suspendido (Temporal)</strong> en tiempo real a las siguientes
              <strong>{{ confirmModal.names.length }}</strong> pantalla(s):
            </template>
            <template v-else>
              Se enviará el comando <strong>Normal (Encendido)</strong> en tiempo real a las siguientes
              <strong>{{ confirmModal.names.length }}</strong> pantalla(s):
            </template>
          </p>

          <ul class="confirm-list">
            <li v-for="name in confirmModal.names" :key="name" class="inline-flex items-center gap-1.5">
              <TvIcon class="w-4 h-4 text-slate-500 shrink-0" />
              <span>{{ name }}</span>
            </li>
          </ul>

          <p class="modal-note">
            <template v-if="confirmModal.status === 'PERMANENT_CLOSE'">
              <span class="inline-flex items-start gap-1.5">
                <ExclamationTriangleIcon class="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <span>Estas pantallas NO volverán a encenderse solas al día siguiente. Para reactivarlas en automático deberás marcarlas de nuevo en <strong>Plan de Pantallas</strong> y pulsar Sincronizar.</span>
              </span>
            </template>
            <template v-else>
              El comando en tiempo real sobrescribe temporalmente el estado hasta que llegue el siguiente horario programado en VNNOX.
            </template>
          </p>
        </div>

        <div class="modal-footer">
          <button type="button" class="btn-cancel" @click="cancelConfirm" :disabled="isSending">
            Cancelar
          </button>
          <button
            type="button"
            class="btn-confirm"
            :class="
              confirmModal.status === 'PERMANENT_CLOSE'
                ? 'btn-confirm-perm'
                : confirmModal.status === 'CLOSE'
                ? 'btn-confirm-close'
                : 'btn-confirm-open'
            "
            @click="executeConfirmedAction"
            :disabled="isSending"
          >
            <ArrowPathIcon v-if="isSending" class="w-4 h-4 animate-spin inline mr-1" />
            {{
              isSending
                ? 'Enviando...'
                : confirmModal.status === 'PERMANENT_CLOSE'
                ? 'Sí, Apagar Permanente'
                : confirmModal.status === 'CLOSE'
                ? 'Sí, Suspender Temporal'
                : 'Sí, Encender'
            }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useNotifications } from '@/composables'
import { useAuthStore } from '@/stores/auth'
import { getApiBaseUrl } from '@/utils/api'
import {
  ArrowPathIcon,
  PowerIcon,
  MoonIcon,
  NoSymbolIcon,
  ExclamationTriangleIcon,
  XMarkIcon,
  TvIcon,
  ClockIcon
} from '@heroicons/vue/24/outline'

interface VnnoxPlayer {
  player_id: string
  name: string
  sn: string
  player_type: number
  player_type_label: string
  product_name: string
  width: string
  height: string
  ip: string
  version: string
  online: boolean
  last_online_time: string
  permanently_suspended?: boolean
}

type ControlAction = 'OPEN' | 'CLOSE' | 'PERMANENT_CLOSE'

const { showSuccessToast, showErrorToast } = useNotifications()
const authStore = useAuthStore()

const players = ref<VnnoxPlayer[]>([])
const onlineCount = ref(0)
const offlineCount = ref(0)
const isLoading = ref(false)
const isSending = ref(false)
const isSyncingTime = ref(false)
const errorMessage = ref('')

const searchQuery = ref('')
const onlyOnline = ref(false)
const selectedIds = ref<string[]>([])
const lastCommands = ref<Record<string, { status: 'OPEN' | 'CLOSE'; time: string }>>({})

const confirmModal = ref<{
  open: boolean
  playerIds: string[]
  names: string[]
  status: ControlAction
}>({
  open: false,
  playerIds: [],
  names: [],
  status: 'CLOSE'
})

const getAuthHeaders = (): Record<string, string> => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = authStore.tokens?.accessToken
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  return headers
}

const filteredPlayers = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return players.value.filter(p => {
    if (onlyOnline.value && !p.online) return false
    if (!q) return true
    return (
      (p.name || '').toLowerCase().includes(q) ||
      (p.product_name || '').toLowerCase().includes(q) ||
      (p.player_type_label || '').toLowerCase().includes(q)
    )
  })
})

const loadPlayers = async () => {
  isLoading.value = true
  errorMessage.value = ''
  try {
    const response = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/players`, {
      method: 'GET',
      headers: getAuthHeaders()
    })

    if (!response.ok) {
      const err = await response.json().catch(() => ({}))
      throw new Error(err.detail || `Error HTTP ${response.status}`)
    }

    const data = await response.json()
    players.value = data.players || []
    onlineCount.value = data.online_count ?? 0
    offlineCount.value = data.offline_count ?? 0

    // Limpiar de la selección cualquier pantalla que se haya desconectado
    const onlineSet = new Set(players.value.filter(p => p.online).map(p => p.player_id))
    selectedIds.value = selectedIds.value.filter(id => onlineSet.has(id))
  } catch (err: any) {
    console.error('[VnnoxScreensControl] Error cargando pantallas:', err)
    errorMessage.value = err.message || 'No se pudieron cargar las pantallas de VNNOX'
  } finally {
    isLoading.value = false
  }
}

const selectAllOnline = () => {
  selectedIds.value = players.value.filter(p => p.online).map(p => p.player_id)
}

const clearSelection = () => {
  selectedIds.value = []
}

const syncScreensTime = async () => {
  const targetIds = selectedIds.value.length > 0
    ? [...selectedIds.value]
    : players.value.filter(p => p.online).map(p => p.player_id)

  if (targetIds.length === 0) {
    showErrorToast('No hay pantallas en línea para sincronizar la hora')
    return
  }

  isSyncingTime.value = true
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/sync-time`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        player_ids: targetIds,
        server: 'es.pool.ntp.org',
        enable: true
      })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    showSuccessToast(data.message || `Hora NTP sincronizada en ${targetIds.length} pantalla(s)`)
  } catch (err: any) {
    showErrorToast(err?.message || 'Error sincronizando hora NTP en VNNOX')
  } finally {
    isSyncingTime.value = false
  }
}

const requestAction = (ids: string[], status: ControlAction) => {
  if (!ids.length) return
  const names = ids.map(id => players.value.find(p => p.player_id === id)?.name || id)
  confirmModal.value = {
    open: true,
    playerIds: [...ids],
    names,
    status
  }
}

const cancelConfirm = () => {
  if (isSending.value) return
  confirmModal.value.open = false
}

const executeConfirmedAction = async () => {
  const { playerIds, status } = confirmModal.value
  isSending.value = true
  try {
    const isPermanent = status === 'PERMANENT_CLOSE'
    const endpoint = isPermanent
      ? `${getApiBaseUrl()}/api/admin/vnnox/screen-status-permanent`
      : `${getApiBaseUrl()}/api/admin/vnnox/screen-status`

    const bodyPayload = isPermanent
      ? { player_ids: playerIds }
      : { player_ids: playerIds, status }

    const response = await fetch(endpoint, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify(bodyPayload)
    })

    if (!response.ok) {
      const err = await response.json().catch(() => ({}))
      throw new Error(err.detail || `Error HTTP ${response.status}`)
    }

    const result = await response.json()
    const nowTime = new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
    for (const id of playerIds) {
      if (isPermanent) {
        const target = players.value.find(p => p.player_id === id)
        if (target) target.permanently_suspended = true
      } else {
        lastCommands.value[id] = { status, time: nowTime }
      }
    }

    showSuccessToast(result.message || 'Comando enviado correctamente a VNNOX')
    confirmModal.value.open = false
  } catch (err: any) {
    console.error('[VnnoxScreensControl] Error enviando comando:', err)
    showErrorToast(err.message || 'Error al enviar comando a VNNOX')
  } finally {
    isSending.value = false
  }
}

onMounted(() => {
  loadPlayers()
})
</script>

<style scoped>
.vnnox-screens-control {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem;
  background-color: #f1f5f9;
  height: 100%;
  overflow-y: auto;
}

.control-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  background: white;
  padding: 1rem 1.25rem;
  border-radius: 0.75rem;
  border: 1px solid #e2e8f0;
}

.title-with-pill {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.control-title {
  margin: 0;
  font-size: 1.0625rem;
  font-weight: 800;
  color: #0f172a;
}

.badge-vnnox {
  font-size: 0.6875rem;
  font-weight: 800;
  padding: 0.15rem 0.5rem;
  border-radius: 9999px;
  background: #eff6ff;
  color: #1d4ed8;
  border: 1px solid #bfdbfe;
}

.control-subtitle {
  margin: 0.2rem 0 0;
  font-size: 0.8125rem;
  color: #64748b;
}

.header-stats-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.625rem;
}

.stats-pills {
  display: flex;
  gap: 0.4rem;
}

.stat-pill {
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.25rem 0.6rem;
  border-radius: 9999px;
  white-space: nowrap;
}

.pill-online {
  background: #ecfdf5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.pill-offline {
  background: #f1f5f9;
  color: #475569;
  border: 1px solid #cbd5e1;
}

.btn-refresh {
  padding: 0.4rem 0.75rem;
  border-radius: 0.5rem;
  border: 1px solid #cbd5e1;
  background: white;
  color: #1e293b;
  font-size: 0.8125rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.15s;
}

.btn-refresh:hover:not(:disabled) {
  background: #f8fafc;
  border-color: #94a3b8;
}

.btn-refresh:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Toolbar */
.toolbar-card {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  background: white;
  padding: 0.875rem 1rem;
  border-radius: 0.75rem;
  border: 1px solid #e2e8f0;
}

.toolbar-filters {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.search-input {
  flex: 1 1 220px;
  padding: 0.45rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 0.5rem;
  font-size: 0.84375rem;
  color: #0f172a;
}

.search-input:focus {
  outline: none;
  border-color: #2563eb;
}

.filter-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #334155;
  cursor: pointer;
  white-space: nowrap;
}

.toolbar-bulk {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  padding-top: 0.65rem;
  border-top: 1px solid #f1f5f9;
}

.selection-controls {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.8125rem;
}

.btn-link {
  background: none;
  border: none;
  color: #2563eb;
  font-weight: 700;
  cursor: pointer;
  padding: 0;
  font-size: 0.8125rem;
}

.btn-link:disabled {
  color: #94a3b8;
  cursor: not-allowed;
}

.sep {
  color: #cbd5e1;
}

.bulk-buttons {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.btn-power {
  padding: 0.45rem 0.875rem;
  border-radius: 0.5rem;
  border: none;
  font-size: 0.8125rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.15s;
}

.btn-power:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.btn-open {
  background: #16a34a;
  color: white;
}

.btn-open:hover:not(:disabled) {
  background: #15803d;
}

.btn-close {
  background: #d97706;
  color: white;
}

.btn-close:hover:not(:disabled) {
  background: #b45309;
}

.btn-perm-close {
  background: #991b1b;
  color: white;
}

.btn-perm-close:hover:not(:disabled) {
  background: #7f1d1d;
}

.btn-sync-time {
  background: #2563eb;
  color: white;
}

.btn-sync-time:hover:not(:disabled) {
  background: #1d4ed8;
}

/* Screens Grid */
.screens-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
  gap: 0.75rem;
}

.screen-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-left: 4px solid #16a34a;
  border-radius: 0.625rem;
  padding: 0.75rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  transition: border-color 0.15s, box-shadow 0.15s;
}

.screen-card.is-selected {
  border-color: #2563eb;
  background: #f8fbff;
}

.screen-card.is-offline {
  border-left-color: #94a3b8;
  background: #f8fafc;
  opacity: 0.75;
}

.card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.card-check-label {
  display: flex;
  align-items: flex-start;
  gap: 0.625rem;
  cursor: pointer;
  min-width: 0;
  flex: 1;
}

.screen-checkbox {
  margin-top: 0.2rem;
  width: 1rem;
  height: 1rem;
  accent-color: #2563eb;
  cursor: pointer;
}

.screen-identity {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}

.screen-name {
  font-size: 0.9375rem;
  font-weight: 800;
  color: #0f172a;
}

.screen-meta {
  font-size: 0.75rem;
  color: #64748b;
}

.online-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.2rem 0.55rem;
  border-radius: 9999px;
  white-space: nowrap;
}

.badge-on {
  background: #ecfdf5;
  color: #059669;
  border: 1px solid #a7f3d0;
}

.badge-off {
  background: #f1f5f9;
  color: #64748b;
  border: 1px solid #cbd5e1;
}

.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}

.card-bottom {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding-top: 0.5rem;
  border-top: 1px solid #f1f5f9;
}

.last-seen {
  font-size: 0.75rem;
  color: #64748b;
}

.last-cmd-tag {
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.15rem 0.5rem;
  border-radius: 0.375rem;
}

.cmd-open {
  background: #dcfce7;
  color: #166534;
}

.cmd-close {
  background: #fef3c7;
  color: #92400e;
}

.cmd-perm {
  background: #fee2e2;
  color: #7f1d1d;
  border: 1px solid #fca5a5;
}

.card-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.btn-sm {
  padding: 0.3rem 0.65rem;
  border-radius: 0.375rem;
  font-size: 0.75rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.15s;
}

.btn-sm:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.btn-open-outline {
  background: #f0fdf4;
  color: #15803d;
  border: 1px solid #86efac;
}

.btn-open-outline:hover:not(:disabled) {
  background: #16a34a;
  color: white;
  border-color: #16a34a;
}

.btn-close-outline {
  background: #fffbeb;
  color: #b45309;
  border: 1px solid #fcd34d;
}

.btn-close-outline:hover:not(:disabled) {
  background: #d97706;
  color: white;
  border-color: #d97706;
}

.btn-perm-outline {
  background: #fef2f2;
  color: #991b1b;
  border: 1px solid #fca5a5;
}

.btn-perm-outline:hover:not(:disabled) {
  background: #991b1b;
  color: white;
  border-color: #991b1b;
}

.state-box {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 0.75rem;
  padding: 2rem;
  text-align: center;
  color: #64748b;
}

.state-error {
  border-color: #fca5a5;
  color: #b91c1c;
}

.state-icon {
  font-size: 1.75rem;
  display: block;
  margin-bottom: 0.5rem;
}

/* Modal */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.65);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
  padding: 1rem;
}

.modal-card {
  background: white;
  border-radius: 0.75rem;
  width: 100%;
  max-width: 460px;
  overflow: hidden;
  box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.25);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.875rem 1.25rem;
  color: white;
}

.modal-header h4 {
  margin: 0;
  font-size: 1rem;
  font-weight: 800;
}

.header-warn {
  background: #d97706;
}

.header-perm {
  background: #991b1b;
}

.header-ok {
  background: #16a34a;
}

.btn-close-modal {
  background: transparent;
  border: none;
  color: white;
  font-size: 1.125rem;
  cursor: pointer;
}

.modal-body {
  padding: 1.125rem 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.modal-desc {
  margin: 0;
  font-size: 0.875rem;
  color: #1e293b;
}

.confirm-list {
  margin: 0;
  padding: 0.625rem 0.875rem;
  list-style: none;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 0.5rem;
  max-height: 180px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  font-size: 0.84375rem;
  font-weight: 700;
  color: #0f172a;
}

.modal-note {
  margin: 0;
  font-size: 0.75rem;
  color: #64748b;
  font-style: italic;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
  padding: 0.875rem 1.25rem;
  background: #f8fafc;
  border-top: 1px solid #e2e8f0;
}

.btn-cancel {
  padding: 0.45rem 0.9rem;
  border-radius: 0.5rem;
  border: 1px solid #cbd5e1;
  background: white;
  color: #334155;
  font-weight: 700;
  font-size: 0.8125rem;
  cursor: pointer;
}

.btn-confirm {
  padding: 0.45rem 1rem;
  border-radius: 0.5rem;
  border: none;
  color: white;
  font-weight: 700;
  font-size: 0.8125rem;
  cursor: pointer;
}

.btn-confirm-close {
  background: #d97706;
}

.btn-confirm-perm {
  background: #991b1b;
}

.btn-confirm-open {
  background: #16a34a;
}

.btn-confirm:disabled,
.btn-cancel:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
