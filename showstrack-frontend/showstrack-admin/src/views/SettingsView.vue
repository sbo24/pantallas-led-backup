<script setup lang="ts">
/**
 * SettingsView - Configuración del Sistema (Sincronización Horaria NTP de Pantallas LED)
 */
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useNotifications } from '@/composables'
import { getApiBaseUrl } from '@/utils/api'
import {
  Cog6ToothIcon,
  ClockIcon,
  ArrowPathIcon,
  BookmarkSquareIcon,
  CheckCircleIcon
} from '@heroicons/vue/24/outline'

const authStore = useAuthStore()
const { showSuccessToast, showErrorToast } = useNotifications()

const loading = ref(false)
const savingTimeSync = ref(false)
const syncingNow = ref(false)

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
    const res = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/time-sync-config`, {
      headers: getAuthHeaders()
    })
    if (res.ok) {
      const data = await res.json()
      if (data.config) {
        timeSync.value = { ...timeSync.value, ...data.config }
      }
    }
  } catch (err) {
    console.error('Error cargando configuración:', err)
    showErrorToast('Error al cargar la configuración')
  } finally {
    loading.value = false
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
  <div class="min-h-screen bg-slate-50/70 p-4 sm:p-6">
    <div class="max-w-5xl mx-auto space-y-6">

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
            Programación de sincronización horaria automática de las pantallas LED.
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

    </div>
  </div>
</template>
