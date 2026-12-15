<script setup lang="ts">
/**
 * SettingsView - Configuración del Sistema (Sincronización Horaria NTP de Pantallas LED)
 */
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useNotifications } from '@/composables'
import { getApiBaseUrl } from '@/utils/api'
import ConfirmActionModal from '@/components/ConfirmActionModal.vue'
import {
  Cog6ToothIcon,
  ClockIcon,
  ArrowPathIcon,
  BookmarkSquareIcon,
  CheckCircleIcon,
  SunIcon,
  MoonIcon,
  CloudArrowUpIcon,
  InformationCircleIcon,
  TvIcon
} from '@heroicons/vue/24/outline'

const authStore = useAuthStore()
const { showSuccessToast, showErrorToast } = useNotifications()

const loading = ref(false)
const savingTimeSync = ref(false)
const syncingNow = ref(false)
const savingBrightness = ref(false)
const applyingBrightness = ref(false)
const applyingRealtimeBrightness = ref(false)
const savingMaxShows = ref(false)
const maxShowsDisplay = ref(5)

const confirmModal = ref({
  open: false,
  title: '',
  message: '',
  details: '',
  confirmText: 'Confirmar',
  variant: 'warning' as 'danger' | 'warning' | 'info' | 'success',
  loading: false,
  action: null as null | (() => Promise<void>)
})

const executeConfirmModal = async () => {
  if (!confirmModal.value.action) {
    confirmModal.value.open = false
    return
  }
  confirmModal.value.loading = true
  try {
    await confirmModal.value.action()
    confirmModal.value.open = false
  } finally {
    confirmModal.value.loading = false
  }
}

const requestRunTimeSyncNow = () => {
  confirmModal.value = {
    open: true,
    title: 'Sincronizar hora en pantallas LED',
    message: '¿Enviar sincronización horaria NTP ahora mismo a las pantallas LED seleccionadas?',
    details: `Alcance: ${timeSync.value.scope === 'all_online' ? 'Todas las conectadas' : 'Solo Plan de Pantallas'} · Servidor: ${timeSync.value.server}.`,
    confirmText: 'Sí, sincronizar hora',
    variant: 'info',
    loading: false,
    action: runTimeSyncNow
  }
}

const requestApplyBrightnessSchedule = () => {
  const activeCount = brightnessConfig.value.slots.filter((s) => s.enabled).length
  confirmModal.value = {
    open: true,
    title: 'Enviar programación de brillo a VNNOX',
    message: `¿Enviar estas ${activeCount} franja(s) de brillo automático a VNNOX?`,
    details: 'Esto sobrescribirá la programación de brillo actual en las pantallas LED conectadas según el alcance elegido.',
    confirmText: 'Sí, enviar a VNNOX',
    variant: 'warning',
    loading: false,
    action: applyBrightnessSchedule
  }
}

const requestApplyRealtimeBrightness = (value?: number) => {
  const targetVal = typeof value === 'number' ? value : realtimeBrightness.value
  confirmModal.value = {
    open: true,
    title: `Aplicar brillo al ${targetVal}% ahora`,
    message: `¿Cambiar inmediatamente el brillo de las pantallas LED al ${targetVal}%?`,
    details: `Se aplicará en tiempo real a: ${brightnessConfig.value.scope === 'all_online' ? 'Todas las pantallas conectadas' : 'Solo las del Plan de Pantallas'}.`,
    confirmText: `Sí, poner al ${targetVal}%`,
    variant: 'warning',
    loading: false,
    action: async () => {
      await applyRealtimeBrightness(targetVal)
    }
  }
}

// Configuración NTP Pantallas VNNOX
const timeSync = ref({
  enabled: true,
  sync_time: '06:00',
  server: 'ntp1.aliyun.com' as 'ntp1.aliyun.com' | 'us.ntp.org.cn',
  scope: 'all_online' as 'all_online' | 'plan_only',
  last_synced_at: null as string | null,
  last_synced_count: 0,
  last_synced_by: null as string | null
})

// Configuración de Brillo (Día / Tarde / Noche)
interface BrightnessSlot {
  id: string
  label: string
  enabled: boolean
  time: string
  value: number
}

const brightnessConfig = ref({
  scope: 'all_online' as 'all_online' | 'plan_only',
  slots: [
    { id: 'day', label: 'Día (Mañana)', enabled: true, time: '09:00', value: 85 },
    { id: 'afternoon', label: 'Tarde (Atardecer)', enabled: true, time: '18:30', value: 50 },
    { id: 'night', label: 'Noche (El Sueño de Toledo)', enabled: true, time: '21:00', value: 25 }
  ] as BrightnessSlot[],
  last_applied_at: null as string | null,
  last_applied_count: 0,
  last_applied_by: null as string | null,
  last_realtime_value: null as number | null,
  last_realtime_at: null as string | null
})

const realtimeBrightness = ref(80)

const getAuthHeaders = (): Record<string, string> => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = authStore.tokens?.accessToken
  if (token) headers['Authorization'] = `Bearer ${token}`
  return headers
}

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

const loadConfig = async () => {
  loading.value = true
  try {
    const [tsRes, brRes, globRes] = await Promise.all([
      fetch(`${getApiBaseUrl()}/api/admin/vnnox/time-sync-config`, { headers: getAuthHeaders() }),
      fetch(`${getApiBaseUrl()}/api/admin/vnnox/brightness-config`, { headers: getAuthHeaders() }),
      fetch(`${getApiBaseUrl()}/api/admin/config/global`, { headers: getAuthHeaders() })
    ])
    if (tsRes.ok) {
      const data = await tsRes.json()
      if (data.config) {
        timeSync.value = { ...timeSync.value, ...data.config }
      }
    }
    if (brRes.ok) {
      const bData = await brRes.json()
      if (bData.config) {
        brightnessConfig.value = { ...brightnessConfig.value, ...bData.config }
        if (typeof bData.config.last_realtime_value === 'number') {
          realtimeBrightness.value = bData.config.last_realtime_value
        }
      }
    }
    if (globRes.ok) {
      const gData = await globRes.json()
      if (typeof gData?.display?.max_shows_display === 'number') {
        maxShowsDisplay.value = gData.display.max_shows_display
      }
    }
  } catch (err) {
    console.error('Error cargando configuración:', err)
    showErrorToast('Error al cargar la configuración')
  } finally {
    loading.value = false
  }
}

const saveMaxShowsDisplay = async () => {
  savingMaxShows.value = true
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/config/global`, {
      method: 'PUT',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        display: {
          max_shows_display: Number(maxShowsDisplay.value)
        }
      })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    showSuccessToast(`Pantallas públicas actualizadas: mostrarán hasta ${maxShowsDisplay.value} espectáculos a la vez`)
  } catch (err: any) {
    showErrorToast(err?.message || 'No se pudo guardar el número de espectáculos')
  } finally {
    savingMaxShows.value = false
  }
}

const saveBrightnessConfig = async () => {
  savingBrightness.value = true
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/brightness-config`, {
      method: 'PUT',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        scope: brightnessConfig.value.scope,
        slots: brightnessConfig.value.slots
      })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    if (data.config) brightnessConfig.value = { ...brightnessConfig.value, ...data.config }
    showSuccessToast(data.message || 'Configuración de brillo guardada')
  } catch (err: any) {
    showErrorToast(err?.message || 'Error guardando configuración de brillo')
  } finally {
    savingBrightness.value = false
  }
}

const applyBrightnessSchedule = async () => {
  applyingBrightness.value = true
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/brightness-apply`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        scope: brightnessConfig.value.scope,
        slots: brightnessConfig.value.slots
      })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    if (data.config) brightnessConfig.value = { ...brightnessConfig.value, ...data.config }
    showSuccessToast(data.message || 'Programación de brillo enviada a VNNOX')
  } catch (err: any) {
    showErrorToast(err?.message || 'Error enviando programación de brillo a VNNOX')
  } finally {
    applyingBrightness.value = false
  }
}

const applyRealtimeBrightness = async (value?: number) => {
  const targetValue = typeof value === 'number' ? value : realtimeBrightness.value
  realtimeBrightness.value = targetValue
  applyingRealtimeBrightness.value = true
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/brightness-realtime`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        value: Number(targetValue),
        scope: brightnessConfig.value.scope
      })
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
    if (data.config) brightnessConfig.value = { ...brightnessConfig.value, ...data.config }
    showSuccessToast(data.message || `Brillo ajustado al ${targetValue}%`)
  } catch (err: any) {
    showErrorToast(err?.message || 'Error ajustando brillo en tiempo real')
  } finally {
    applyingRealtimeBrightness.value = false
  }
}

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

const runTimeSyncNow = async () => {
  syncingNow.value = true
  try {
    const playersRes = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/players`, {
      headers: getAuthHeaders()
    })
    if (!playersRes.ok) throw new Error('No se pudo obtener la lista de pantallas VNNOX')
    const playersData = await playersRes.json()
    let targetIds: string[] = (playersData.players || [])
      .filter((p: any) => p.online)
      .map((p: any) => p.player_id)

    if (timeSync.value.scope === 'plan_only') {
      const planRes = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-plan`, {
        headers: getAuthHeaders()
      })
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
    await loadConfig()
  } catch (err: any) {
    showErrorToast(err?.message || 'Error al sincronizar la hora en VNNOX')
  } finally {
    syncingNow.value = false
  }
}

onMounted(async () => {
  await authStore.initializeAuth()
  await loadConfig()
})
</script>

<template>
  <div class="min-h-screen w-full bg-slate-50/70 p-4 sm:p-6">
    <div class="w-full space-y-6">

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
            Sincronización horaria automática, control de brillo (Día / Tarde / Noche) y visualización en pantallas LED.
          </p>
        </div>

        <button
          type="button"
          @click="loadConfig"
          :disabled="loading"
          class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition disabled:opacity-50 shrink-0"
        >
          <ArrowPathIcon :class="['w-4 h-4', { 'animate-spin': loading }]" />
          <span>Recargar</span>
        </button>
      </div>

      <!-- Sincronización Horaria de Pantallas LED (NTP VNNOX) -->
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
            @click="requestRunTimeSyncNow"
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

      <!-- Control de Brillo (Día / Tarde / Noche) -->
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center shrink-0">
              <SunIcon class="w-5 h-5" />
            </div>
            <div>
              <h2 class="text-base font-bold text-slate-900">Control de Brillo de Pantallas LED (Día / Tarde / Noche)</h2>
              <p class="text-xs text-slate-500">
                Ajusta el brillo al instante o programa franjas automáticas diarias en VNNOX para evitar deslumbramientos al anochecer.
              </p>
            </div>
          </div>

          <div class="flex items-center gap-2 shrink-0">
            <label class="text-xs font-semibold text-slate-600">Aplicar a:</label>
            <select
              v-model="brightnessConfig.scope"
              class="px-3 py-1.5 text-xs font-medium border border-slate-300 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
            >
              <option value="all_online">Todas las conectadas</option>
              <option value="plan_only">Solo Plan de Pantallas</option>
            </select>
          </div>
        </div>

        <div class="p-5 space-y-6">
          <!-- Ajuste instantáneo -->
          <div class="p-4 rounded-xl bg-slate-50/80 border border-slate-200/80 space-y-3.5">
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 class="text-xs font-bold uppercase tracking-wider text-slate-700">Ajuste Instantáneo (Tiempo Real)</h3>
                <p class="text-[11px] text-slate-500">
                  Cambia el brillo en este mismo momento
                  <template v-if="brightnessConfig.last_realtime_value !== null">
                    · Último ajuste: <strong>{{ brightnessConfig.last_realtime_value }}%</strong> ({{ formatDateTime(brightnessConfig.last_realtime_at) }})
                  </template>
                </p>
              </div>

              <!-- Presets rápidos -->
              <div class="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  @click="requestApplyRealtimeBrightness(85)"
                  :disabled="applyingRealtimeBrightness"
                  class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-amber-200 bg-amber-50 text-amber-800 text-xs font-semibold hover:bg-amber-100 transition disabled:opacity-50"
                >
                  <SunIcon class="w-3.5 h-3.5" />
                  <span>Día 85%</span>
                </button>
                <button
                  type="button"
                  @click="requestApplyRealtimeBrightness(50)"
                  :disabled="applyingRealtimeBrightness"
                  class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-orange-200 bg-orange-50 text-orange-800 text-xs font-semibold hover:bg-orange-100 transition disabled:opacity-50"
                >
                  <span>Tarde 50%</span>
                </button>
                <button
                  type="button"
                  @click="requestApplyRealtimeBrightness(25)"
                  :disabled="applyingRealtimeBrightness"
                  class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-800 text-xs font-semibold hover:bg-indigo-100 transition disabled:opacity-50"
                >
                  <MoonIcon class="w-3.5 h-3.5" />
                  <span>Noche 25%</span>
                </button>
              </div>
            </div>

            <div class="flex flex-col sm:flex-row sm:items-center gap-3">
              <div class="flex items-center gap-3 flex-1">
                <input
                  v-model.number="realtimeBrightness"
                  type="range"
                  min="5"
                  max="100"
                  step="5"
                  class="flex-1 accent-indigo-600 cursor-pointer"
                />
                <span class="w-14 text-center px-2 py-1 rounded-lg bg-white border border-slate-200 text-sm font-bold text-slate-900">
                  {{ realtimeBrightness }}%
                </span>
              </div>

              <button
                type="button"
                @click="requestApplyRealtimeBrightness()"
                :disabled="applyingRealtimeBrightness"
                class="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 transition disabled:opacity-50 shrink-0"
              >
                <ArrowPathIcon v-if="applyingRealtimeBrightness" class="w-4 h-4 animate-spin" />
                <SunIcon v-else class="w-4 h-4" />
                <span>{{ applyingRealtimeBrightness ? 'Aplicando...' : 'Aplicar Brillo Ahora' }}</span>
              </button>
            </div>
          </div>

          <!-- Programación automática diaria Día / Tarde / Noche -->
          <div class="space-y-3">
            <div>
              <h3 class="text-xs font-bold uppercase tracking-wider text-slate-700">Programación Automática Diaria (VNNOX)</h3>
              <p class="text-[11px] text-slate-500 mt-0.5">
                Define a qué hora cambia el brillo automáticamente cada día.
              </p>
            </div>

            <div class="space-y-2.5">
              <div
                v-for="slot in brightnessConfig.slots"
                :key="slot.id"
                :class="[
                  'p-3.5 rounded-xl border flex flex-col md:flex-row md:items-center justify-between gap-3 transition',
                  slot.enabled ? 'bg-white border-slate-200' : 'bg-slate-50/60 border-slate-200/60 opacity-60'
                ]"
              >
                <label class="flex items-center gap-3 min-w-[200px] cursor-pointer">
                  <input
                    v-model="slot.enabled"
                    type="checkbox"
                    class="w-4 h-4 rounded text-indigo-600 focus:ring-indigo-500"
                  />
                  <span
                    :class="[
                      'w-8 h-8 rounded-lg flex items-center justify-center shrink-0',
                      slot.id === 'day' ? 'bg-amber-50 text-amber-600' :
                      slot.id === 'afternoon' ? 'bg-orange-50 text-orange-600' :
                      'bg-indigo-50 text-indigo-600'
                    ]"
                  >
                    <MoonIcon v-if="slot.id === 'night'" class="w-4 h-4" />
                    <SunIcon v-else class="w-4 h-4" />
                  </span>
                  <span class="text-sm font-semibold text-slate-900">{{ slot.label }}</span>
                </label>

                <div class="flex flex-wrap items-center gap-3 flex-1 justify-end">
                  <div class="flex items-center gap-1.5">
                    <span class="text-xs text-slate-500 font-medium">Hora:</span>
                    <input
                      v-model="slot.time"
                      type="time"
                      :disabled="!slot.enabled"
                      class="px-2.5 py-1.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500 disabled:bg-slate-100"
                    />
                  </div>

                  <div class="flex items-center gap-2.5 min-w-[180px]">
                    <input
                      v-model.number="slot.value"
                      type="range"
                      min="5"
                      max="100"
                      step="5"
                      :disabled="!slot.enabled"
                      class="w-28 accent-indigo-600 cursor-pointer"
                    />
                    <span class="w-12 text-center px-2 py-1 rounded-lg bg-slate-100 text-xs font-bold text-slate-800">
                      {{ slot.value }}%
                    </span>
                  </div>
                </div>
              </div>
            </div>

            <!-- Nota informativa sobre lectura VNNOX -->
            <div class="p-3 rounded-xl bg-blue-50/70 border border-blue-200/70 text-[11px] text-blue-900 flex items-start gap-2">
              <InformationCircleIcon class="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
              <span>
                VNNOX Cloud no permite leer las reglas de brillo previas por API; tu configuración actual en VNNOX no se modifica hasta que pulses <strong>Enviar Programación a VNNOX</strong> o <strong>Aplicar Brillo Ahora</strong>.
              </span>
            </div>
          </div>

          <!-- Pie con última aplicación y botones -->
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <div class="text-xs text-slate-500 flex items-center gap-2">
              <CheckCircleIcon class="w-4 h-4 text-emerald-600 shrink-0" />
              <span>
                Último envío a VNNOX: <strong class="text-slate-800">{{ formatDateTime(brightnessConfig.last_applied_at) }}</strong>
                <template v-if="brightnessConfig.last_applied_count > 0">
                  · {{ brightnessConfig.last_applied_count }} pantalla(s) ({{ brightnessConfig.last_applied_by || 'admin' }})
                </template>
              </span>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <button
                type="button"
                @click="saveBrightnessConfig"
                :disabled="savingBrightness || applyingBrightness"
                class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-semibold hover:bg-slate-50 transition disabled:opacity-50"
              >
                <BookmarkSquareIcon class="w-4 h-4" />
                <span>{{ savingBrightness ? 'Guardando...' : 'Solo Guardar' }}</span>
              </button>
              <button
                type="button"
                @click="requestApplyBrightnessSchedule"
                :disabled="applyingBrightness || savingBrightness"
                class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 shadow-sm transition disabled:opacity-50"
              >
                <ArrowPathIcon v-if="applyingBrightness" class="w-4 h-4 animate-spin" />
                <CloudArrowUpIcon v-else class="w-4 h-4" />
                <span>{{ applyingBrightness ? 'Enviando...' : 'Enviar Programación a VNNOX' }}</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- Espectáculos Simultáneos en Pantalla Pública -->
      <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-100 flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
            <TvIcon class="w-5 h-5" />
          </div>
          <div>
            <h2 class="text-base font-bold text-slate-900">Espectáculos Simultáneos en Pantalla Pública</h2>
            <p class="text-xs text-slate-500">
              Elige cuántas filas de espectáculos aparecen a la vez en las pantallas LED (se ajusta el tamaño de letra automáticamente).
            </p>
          </div>
        </div>

        <div class="p-5 space-y-4">
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <button
              v-for="opt in [
                { value: 4, title: '4 espectáculos', desc: 'Letra extra grande' },
                { value: 5, title: '5 espectáculos', desc: 'Recomendado (512×256)' },
                { value: 6, title: '6 espectáculos', desc: 'Compacto (ideal Navidad)' },
                { value: 7, title: '7 espectáculos', desc: 'Máxima densidad' }
              ]"
              :key="opt.value"
              type="button"
              @click="maxShowsDisplay = opt.value"
              :class="[
                'text-left p-3.5 rounded-xl border-2 transition',
                maxShowsDisplay === opt.value
                  ? 'border-indigo-600 bg-indigo-50/70 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              ]"
            >
              <div class="flex items-center justify-between">
                <span class="text-sm font-bold text-slate-900">{{ opt.title }}</span>
                <span
                  v-if="maxShowsDisplay === opt.value"
                  class="w-2.5 h-2.5 rounded-full bg-indigo-600"
                ></span>
              </div>
              <div class="text-[11px] text-slate-500 mt-1">{{ opt.desc }}</div>
            </button>
          </div>

          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <span class="text-xs text-slate-500">
              Se aplica automáticamente a todas las pantallas LED en menos de 30 segundos (sin reiniciar).
            </span>
            <button
              type="button"
              @click="saveMaxShowsDisplay"
              :disabled="savingMaxShows"
              class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 transition disabled:opacity-50"
            >
              <BookmarkSquareIcon class="w-4 h-4" />
              <span>{{ savingMaxShows ? 'Guardando...' : 'Guardar Límite de Espectáculos' }}</span>
            </button>
          </div>
        </div>
      </div>

    </div>

    <ConfirmActionModal
      :is-open="confirmModal.open"
      :title="confirmModal.title"
      :message="confirmModal.message"
      :details="confirmModal.details"
      :confirm-text="confirmModal.confirmText"
      :variant="confirmModal.variant"
      :loading="confirmModal.loading"
      @confirm="executeConfirmModal"
      @cancel="confirmModal.open = false"
    />
  </div>
</template>
