<script setup lang="ts">
/**
 * SettingsView - Configuración del Sistema (NTP Pantallas, Tiempos de Shows, Display y Parque)
 */
import { ref, computed, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useNotifications } from '@/composables'
import { getApiBaseUrl } from '@/utils/api'
import {
  Cog6ToothIcon,
  ClockIcon,
  TvIcon,
  BuildingLibraryIcon,
  ShieldCheckIcon,
  ArrowPathIcon,
  BookmarkSquareIcon,
  BoltIcon,
  HandRaisedIcon,
  CheckCircleIcon,
  InformationCircleIcon
} from '@heroicons/vue/24/outline'

const authStore = useAuthStore()
const { showSuccessToast, showErrorToast } = useNotifications()

const loading = ref(false)
const savingGlobal = ref(false)
const savingTimeSync = ref(false)
const syncingNow = ref(false)

// 1. Configuración NTP Pantallas VNNOX
const timeSync = ref({
  enabled: true,
  sync_time: '06:00',
  server: 'ntp1.aliyun.com' as 'ntp1.aliyun.com' | 'us.ntp.org.cn',
  scope: 'all_online' as 'all_online' | 'plan_only',
  last_synced_at: null as string | null,
  last_synced_count: 0,
  last_synced_by: null as string | null
})

// 2. Configuración Global de ShowsTrack
const globalConfig = ref({
  lead_times: {
    default_lead_time_access_minutes: 30,
    default_lead_time_finalized_minutes: 0
  },
  display: {
    max_shows_display: 5,
    display_refresh_seconds: 30,
    display_post_start_minutes: 5,
    forced_closure_minutes: 5,
    custom_message: 'Consulte toda la información a tiempo real en la APP oficial'
  },
  venue: {
    venue_name: 'Puy du Fou España',
    venue_timezone: 'Europe/Madrid',
    park_opening_time: '10:00',
    park_closing_time: '22:00'
  },
  operation_mode: 'automatic' as 'automatic' | 'manual'
})

const getAuthHeaders = (): Record<string, string> => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = authStore.tokens?.accessToken
  if (token) headers['Authorization'] = `Bearer ${token}`
  return headers
}

// Simulador visual en directo para un pase de las 12:00
const formatOffsetFromNoon = (offsetMinutes: number): string => {
  const total = 12 * 60 + offsetMinutes
  const hh = Math.floor(((total % 1440) + 1440) % 1440 / 60)
  const mm = ((total % 60) + 60) % 60
  return `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`
}

const previewOpenAt = computed(() =>
  formatOffsetFromNoon(-(Number(globalConfig.value.lead_times.default_lead_time_access_minutes) || 0))
)
const previewCloseAt = computed(() =>
  formatOffsetFromNoon(-(Number(globalConfig.value.display.forced_closure_minutes) || 0))
)
const previewHideAt = computed(() =>
  formatOffsetFromNoon(Number(globalConfig.value.display.display_post_start_minutes) || 0)
)

const formatDateTime = (iso?: string | null) => {
  if (!iso) return 'Nunca'
  try {
    return new Date(iso).toLocaleString('es-ES', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  } catch {
    return iso
  }
}

// Cargar todo
const loadAll = async () => {
  loading.value = true
  try {
    const [globalRes, tsRes] = await Promise.all([
      fetch(`${getApiBaseUrl()}/api/admin/config/global`, { headers: getAuthHeaders() }),
      fetch(`${getApiBaseUrl()}/api/admin/vnnox/time-sync-config`, { headers: getAuthHeaders() })
    ])

    if (globalRes.ok) {
      const data = await globalRes.json()
      if (data.lead_times) globalConfig.value.lead_times = { ...globalConfig.value.lead_times, ...data.lead_times }
      if (data.display) {
        globalConfig.value.display = {
          ...globalConfig.value.display,
          ...data.display,
          custom_message: data.display.custom_message ?? globalConfig.value.display.custom_message
        }
      }
      if (data.venue) globalConfig.value.venue = { ...globalConfig.value.venue, ...data.venue }
      if (data.operation_mode) globalConfig.value.operation_mode = data.operation_mode
    }

    if (tsRes.ok) {
      const tsData = await tsRes.json()
      if (tsData.config) {
        timeSync.value = { ...timeSync.value, ...tsData.config }
      }
    }
  } catch (err) {
    console.error('Error cargando configuración:', err)
    showErrorToast('Error al cargar la configuración del sistema')
  } finally {
    loading.value = false
  }
}

// Guardar configuración NTP
const saveTimeSyncConfig = async () => {
  savingTimeSync.value = true
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/time-sync-config`, {
      method: 'PUT',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        enabled: timeSync.value.enabled,
        sync_time: timeSync.value.sync_time,
        server: timeSync.value.server,
        scope: timeSync.value.scope
      })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    if (data.config) timeSync.value = { ...timeSync.value, ...data.config }
    showSuccessToast(data.message || 'Sincronización horaria guardada correctamente')
  } catch (err: any) {
    showErrorToast(err?.message || 'No se pudo guardar la sincronización horaria')
  } finally {
    savingTimeSync.value = false
  }
}

// Ejecutar sincronización NTP ahora mismo
const runTimeSyncNow = async () => {
  syncingNow.value = true
  try {
    // 1. Obtener pantallas según alcance
    const playersRes = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/players`, { headers: getAuthHeaders() })
    if (!playersRes.ok) throw new Error('No se pudo obtener la lista de pantallas VNNOX')
    const playersData = await playersRes.json()
    let targetIds: string[] = (playersData.players || [])
      .filter((p: any) => p.online)
      .map((p: any) => p.player_id)

    if (timeSync.value.scope === 'plan_only') {
      const planRes = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-plan`, { headers: getAuthHeaders() })
      if (planRes.ok) {
        const planData = await planRes.json()
        const planIds: string[] = planData?.plan?.player_ids || planData?.plan?.selected_player_ids || []
        if (planIds.length > 0) {
          targetIds = targetIds.filter((id) => planIds.includes(id))
        }
      }
    }

    if (targetIds.length === 0) {
      showErrorToast('No hay pantallas en línea para sincronizar ahora mismo')
      return
    }

    const res = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/sync-time`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        player_ids: targetIds,
        server: timeSync.value.server,
        enable: true
      })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    showSuccessToast(data.message || `Hora sincronizada en ${targetIds.length} pantalla(s)`)
    await loadAll()
  } catch (err: any) {
    showErrorToast(err?.message || 'Error al sincronizar la hora en VNNOX')
  } finally {
    syncingNow.value = false
  }
}

// Guardar configuración global
const saveGlobalConfig = async () => {
  savingGlobal.value = true
  try {
    const payload = {
      lead_times: {
        default_lead_time_access_minutes: Number(globalConfig.value.lead_times.default_lead_time_access_minutes),
        default_lead_time_finalized_minutes: Number(globalConfig.value.lead_times.default_lead_time_finalized_minutes)
      },
      display: {
        max_shows_display: Number(globalConfig.value.display.max_shows_display),
        display_refresh_seconds: Number(globalConfig.value.display.display_refresh_seconds),
        display_post_start_minutes: Number(globalConfig.value.display.display_post_start_minutes),
        forced_closure_minutes: Number(globalConfig.value.display.forced_closure_minutes),
        custom_message: globalConfig.value.display.custom_message || ''
      },
      venue: {
        venue_name: globalConfig.value.venue.venue_name,
        venue_timezone: globalConfig.value.venue.venue_timezone,
        park_opening_time: globalConfig.value.venue.park_opening_time,
        park_closing_time: globalConfig.value.venue.park_closing_time
      },
      operation_mode: globalConfig.value.operation_mode
    }

    const res = await fetch(`${getApiBaseUrl()}/api/admin/config/global`, {
      method: 'PUT',
      headers: getAuthHeaders(),
      body: JSON.stringify(payload)
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    showSuccessToast('Configuración general guardada correctamente')
  } catch (err: any) {
    showErrorToast(err?.message || 'Error al guardar la configuración general')
  } finally {
    savingGlobal.value = false
  }
}

onMounted(async () => {
  await authStore.initializeAuth()
  await loadAll()
})
</script>

<template>
  <div class="min-h-screen bg-slate-50/70 p-4 sm:p-6">
    <div class="max-w-6xl mx-auto space-y-6">

      <!-- Cabecera -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-slate-900 flex items-center gap-2.5">
            <span class="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
              <Cog6ToothIcon class="w-5 h-5" />
            </span>
            <span>Configuración del Sistema</span>
          </h1>
          <p class="mt-1 text-sm text-slate-500">
            Ajusta la sincronización horaria de las pantallas LED, los tiempos automáticos de los espectáculos y los parámetros generales del parque.
          </p>
        </div>

        <button
          type="button"
          @click="loadAll"
          :disabled="loading"
          class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition disabled:opacity-50 shrink-0"
        >
          <ArrowPathIcon :class="['w-4 h-4', { 'animate-spin': loading }]" />
          <span>Recargar</span>
        </button>
      </div>

      <!-- =============================================================== -->
      <!-- 1. SINCRONIZACIÓN HORARIA DE PANTALLAS LED (NTP VNNOX)          -->
      <!-- =============================================================== -->
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
              <ClockIcon class="w-5 h-5" />
            </div>
            <div>
              <h2 class="text-base font-bold text-slate-900">Sincronización Horaria de Pantallas LED (NTP)</h2>
              <p class="text-xs text-slate-500">
                Mantiene la hora de los reproductores VNNOX y de la pantalla pública siempre exacta en hora de España (Europe/Madrid).
              </p>
            </div>
          </div>

          <button
            type="button"
            @click="runTimeSyncNow"
            :disabled="syncingNow"
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 shadow-sm transition disabled:opacity-50 shrink-0"
          >
            <ArrowPathIcon v-if="syncingNow" class="w-4 h-4 animate-spin" />
            <ClockIcon v-else class="w-4 h-4" />
            <span>{{ syncingNow ? 'Sincronizando...' : 'Sincronizar Hora Ahora' }}</span>
          </button>
        </div>

        <div class="p-5 space-y-5">
          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <!-- Activar/Desactivar -->
            <div class="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 flex flex-col justify-between">
              <label class="flex items-center justify-between gap-2 cursor-pointer">
                <span class="text-xs font-bold text-slate-800">Auto-sincronización diaria</span>
                <input
                  v-model="timeSync.enabled"
                  type="checkbox"
                  class="w-4 h-4 rounded text-indigo-600 focus:ring-indigo-500"
                />
              </label>
              <p class="text-[11px] text-slate-500 mt-2">
                {{ timeSync.enabled ? 'Activa cada día a la hora indicada' : 'Pausada (solo sincronización manual)' }}
              </p>
            </div>

            <!-- Hora diaria -->
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Hora diaria (Europe/Madrid)
              </label>
              <input
                v-model="timeSync.sync_time"
                type="time"
                :disabled="!timeSync.enabled"
                class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500 disabled:bg-slate-100 disabled:text-slate-400"
              />
              <p class="text-[11px] text-slate-500 mt-1">Recomendado antes de abrir el parque (ej. 06:00).</p>
            </div>

            <!-- Alcance -->
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Pantallas a sincronizar
              </label>
              <select
                v-model="timeSync.scope"
                class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
              >
                <option value="all_online">Todas las conectadas</option>
                <option value="plan_only">Solo las del Plan de Pantallas</option>
              </select>
              <p class="text-[11px] text-slate-500 mt-1">Se aplica a las pantallas que estén en línea.</p>
            </div>

            <!-- Servidor NTP VNNOX -->
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Servidor NTP (VNNOX Cloud)
              </label>
              <select
                v-model="timeSync.server"
                class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
              >
                <option value="ntp1.aliyun.com">ntp1.aliyun.com (Recomendado)</option>
                <option value="us.ntp.org.cn">us.ntp.org.cn (Alternativo)</option>
              </select>
              <p class="text-[11px] text-slate-500 mt-1">NTP envía UTC universal; el player aplica hora España.</p>
            </div>
          </div>

          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <div class="text-xs text-slate-500 flex items-center gap-2">
              <CheckCircleIcon class="w-4 h-4 text-emerald-600 shrink-0" />
              <span>
                Última sincronización: <strong class="text-slate-800">{{ formatDateTime(timeSync.last_synced_at) }}</strong>
                <template v-if="timeSync.last_synced_count > 0">
                  · {{ timeSync.last_synced_count }} pantalla(s) ({{ timeSync.last_synced_by || 'sistema' }})
                </template>
              </span>
            </div>

            <button
              type="button"
              @click="saveTimeSyncConfig"
              :disabled="savingTimeSync"
              class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 transition disabled:opacity-50"
            >
              <BookmarkSquareIcon class="w-4 h-4" />
              <span>{{ savingTimeSync ? 'Guardando...' : 'Guardar Sincronización Horaria' }}</span>
            </button>
          </div>
        </div>
      </div>

      <!-- =============================================================== -->
      <!-- 2. TIEMPOS AUTOMÁTICOS DE ESPECTÁCULOS + SIMULADOR EN VIVO      -->
      <!-- =============================================================== -->
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-100 flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0">
            <BoltIcon class="w-5 h-5" />
          </div>
          <div>
            <h2 class="text-base font-bold text-slate-900">Tiempos Automáticos de Espectáculos</h2>
            <p class="text-xs text-slate-500">
              Define cuándo cambia cada pase de PROGRAMADO a ABIERTO, cuándo cierra puertas (CERRADO) y cuándo pasa al siguiente pase.
            </p>
          </div>
        </div>

        <div class="p-5 space-y-5">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Abrir puertas (minutos antes)
              </label>
              <input
                v-model.number="globalConfig.lead_times.default_lead_time_access_minutes"
                type="number"
                min="0"
                max="120"
                class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
              />
              <p class="text-[11px] text-slate-500 mt-1">Pasa de PROGRAMADO a <strong>ABIERTO</strong> (por defecto 30 min).</p>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Cerrar puertas (minutos antes)
              </label>
              <input
                v-model.number="globalConfig.display.forced_closure_minutes"
                type="number"
                min="0"
                max="30"
                class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
              />
              <p class="text-[11px] text-slate-500 mt-1">Pasa de ABIERTO a <strong>CERRADO</strong> antes de empezar (por defecto 5 min).</p>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Visible tras empezar (minutos)
              </label>
              <input
                v-model.number="globalConfig.display.display_post_start_minutes"
                type="number"
                min="0"
                max="30"
                class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
              />
              <p class="text-[11px] text-slate-500 mt-1">Tiempo visible como CERRADO antes de pasar al siguiente pase.</p>
            </div>
          </div>

          <!-- Simulador visual en directo -->
          <div class="p-4 rounded-xl bg-slate-50 border border-slate-200/80">
            <div class="text-xs font-bold text-slate-700 mb-2.5 flex items-center gap-1.5">
              <InformationCircleIcon class="w-4 h-4 text-indigo-600" />
              <span>Ejemplo en directo con un espectáculo a las 12:00:</span>
            </div>
            <div class="grid grid-cols-2 lg:grid-cols-4 gap-2 text-xs">
              <div class="p-2.5 rounded-lg bg-blue-50 border border-blue-200 text-blue-900">
                <div class="font-bold">PROGRAMADO</div>
                <div class="text-[11px] text-blue-700">Hasta las {{ previewOpenAt }}</div>
              </div>
              <div class="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-900">
                <div class="font-bold">ABIERTO</div>
                <div class="text-[11px] text-emerald-700">{{ previewOpenAt }} → {{ previewCloseAt }}</div>
              </div>
              <div class="p-2.5 rounded-lg bg-red-50 border border-red-200 text-red-900">
                <div class="font-bold">CERRADO</div>
                <div class="text-[11px] text-red-700">{{ previewCloseAt }} → {{ previewHideAt }}</div>
              </div>
              <div class="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-900">
                <div class="font-bold">SIGUIENTE PASE</div>
                <div class="text-[11px] text-amber-800">A partir de las {{ previewHideAt }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- =============================================================== -->
      <!-- 3. PANTALLAS PÚBLICAS + PARQUE Y MODO DE SINCRONIZACIÓN         -->
      <!-- =============================================================== -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <!-- Pantallas Públicas -->
        <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
          <div class="px-5 py-4 border-b border-slate-100 flex items-center gap-3">
            <div class="w-9 h-9 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center shrink-0">
              <TvIcon class="w-5 h-5" />
            </div>
            <div>
              <h2 class="text-sm font-bold text-slate-900">Pantallas Públicas (Display 2:1)</h2>
              <p class="text-xs text-slate-500">Visualización y frecuencia de actualización</p>
            </div>
          </div>

          <div class="p-5 space-y-4">
            <div class="grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">
                  Máximo shows visibles
                </label>
                <input
                  v-model.number="globalConfig.display.max_shows_display"
                  type="number"
                  min="1"
                  max="10"
                  class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                />
              </div>

              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">
                  Refresco (segundos)
                </label>
                <input
                  v-model.number="globalConfig.display.display_refresh_seconds"
                  type="number"
                  min="10"
                  max="300"
                  class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                />
              </div>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Mensaje por defecto en pie de pantalla
              </label>
              <input
                v-model="globalConfig.display.custom_message"
                type="text"
                maxlength="100"
                class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
              />
              <p class="text-[11px] text-slate-400 mt-1 text-right">
                {{ (globalConfig.display.custom_message || '').length }}/100 caracteres
              </p>
            </div>
          </div>
        </div>

        <!-- Parque y Sincronización -->
        <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
          <div class="px-5 py-4 border-b border-slate-100 flex items-center gap-3">
            <div class="w-9 h-9 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center shrink-0">
              <BuildingLibraryIcon class="w-5 h-5" />
            </div>
            <div>
              <h2 class="text-sm font-bold text-slate-900">Parque y Modo de Sincronización</h2>
              <p class="text-xs text-slate-500">Horario base y actualización de horarios API</p>
            </div>
          </div>

          <div class="p-5 space-y-4">
            <div class="grid grid-cols-2 gap-4">
              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">
                  Apertura del parque
                </label>
                <input
                  v-model="globalConfig.venue.park_opening_time"
                  type="time"
                  class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                />
              </div>

              <div>
                <label class="block text-xs font-bold text-slate-700 mb-1.5">
                  Cierre del parque
                </label>
                <input
                  v-model="globalConfig.venue.park_closing_time"
                  type="time"
                  class="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
                />
              </div>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 mb-1.5">
                Modo de sincronización de horarios
              </label>
              <div class="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  @click="globalConfig.operation_mode = 'automatic'"
                  :class="[
                    'flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-semibold transition',
                    globalConfig.operation_mode === 'automatic'
                      ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
                      : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                  ]"
                >
                  <BoltIcon class="w-4 h-4" />
                  <span>Automático</span>
                </button>
                <button
                  type="button"
                  @click="globalConfig.operation_mode = 'manual'"
                  :class="[
                    'flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-semibold transition',
                    globalConfig.operation_mode === 'manual'
                      ? 'border-amber-500 bg-amber-50 text-amber-800'
                      : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                  ]"
                >
                  <HandRaisedIcon class="w-4 h-4" />
                  <span>Manual</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Barra de guardado de Configuración General -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <span class="text-xs text-slate-500">
          Zona horaria fija del sistema: <strong class="text-slate-800">{{ globalConfig.venue.venue_timezone }}</strong> (Puy du Fou España).
        </span>
        <button
          type="button"
          @click="saveGlobalConfig"
          :disabled="savingGlobal"
          class="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition disabled:opacity-50"
        >
          <BookmarkSquareIcon class="w-4 h-4" />
          <span>{{ savingGlobal ? 'Guardando...' : 'Guardar Configuración General' }}</span>
        </button>
      </div>

      <!-- =============================================================== -->
      <!-- 4. USUARIOS Y PERMISOS (INFORMATIVO)                            -->
      <!-- =============================================================== -->
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-100 flex items-center gap-3">
          <div class="w-9 h-9 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center shrink-0">
            <ShieldCheckIcon class="w-5 h-5" />
          </div>
          <div>
            <h2 class="text-sm font-bold text-slate-900">Usuarios y Permisos Activos</h2>
            <p class="text-xs text-slate-500">División de accesos del panel de administración</p>
          </div>
        </div>

        <div class="p-5 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div class="p-4 rounded-xl border border-indigo-200/80 bg-indigo-50/40">
            <div class="flex items-center justify-between mb-1.5">
              <span class="font-bold text-sm text-slate-900">admin</span>
              <span class="px-2 py-0.5 rounded-full bg-indigo-600 text-white font-semibold text-[11px]">Acceso Total</span>
            </div>
            <p class="text-slate-600 leading-relaxed">
              Acceso completo a Dashboard, Espectáculos, Rotación e Imágenes, Centro de Alertas, Pantallas VNNOX, Plan de Pantallas y Configuración.
            </p>
          </div>

          <div class="p-4 rounded-xl border border-emerald-200/80 bg-emerald-50/40">
            <div class="flex items-center justify-between mb-1.5">
              <span class="font-bold text-sm text-slate-900">cecom</span>
              <span class="px-2 py-0.5 rounded-full bg-emerald-600 text-white font-semibold text-[11px]">Operador CECOM</span>
            </div>
            <p class="text-slate-600 leading-relaxed">
              Acceso a <strong>Vista de Operador</strong> (Preview 2:1, abrir/cerrar/cancelar espectáculos y mensaje personalizado con plantillas) y <strong>Pantallas VNNOX</strong> (encender, suspender, apagar permanente y sincronizar hora).
            </p>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>
