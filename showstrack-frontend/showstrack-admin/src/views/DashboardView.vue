<script setup lang="ts">
/**
 * DashboardView - Centro de mando y resumen ejecutivo en tiempo real
 */
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useShowsStore } from '@/stores/shows'
import { useEventsStore } from '@/stores/events'
import { getApiBaseUrl } from '@/utils/api'
import {
  TvIcon,
  CalendarDaysIcon,
  PhotoIcon,
  SparklesIcon,
  ArrowPathIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  ChatBubbleLeftEllipsisIcon,
  ServerIcon,
  BoltIcon,
  PauseCircleIcon,
  NoSymbolIcon,
  ArrowTopRightOnSquareIcon,
  MegaphoneIcon,
  CommandLineIcon,
  ChevronRightIcon,
  SignalIcon,
  HandRaisedIcon
} from '@heroicons/vue/24/outline'

const router = useRouter()
const authStore = useAuthStore()
const showsStore = useShowsStore()
const eventsStore = useEventsStore()

// Reloj en vivo
const now = ref(new Date())
let clockTimer: number | null = null
let refreshTimer: number | null = null

const liveTime = computed(() =>
  now.value.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
)
const liveDate = computed(() => {
  const s = now.value.toLocaleDateString('es-ES', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  })
  return s.charAt(0).toUpperCase() + s.slice(1)
})

const publicDisplayUrl = computed(() => {
  if (typeof window === 'undefined') return 'http://172.26.131.240:8081/'
  const hostname = window.location.hostname
  const port = hostname === '172.26.131.240' || window.location.port === '3001' ? '8081' : '8080'
  return `${window.location.protocol}//${hostname}:${port}/`
})

// Estado de carga
const isRefreshing = ref(false)
const lastUpdatedAt = ref<string>('')

// Datos en vivo de módulos
interface SystemHealth {
  status: 'healthy' | 'unhealthy' | 'error'
  uptime?: number
  database?: { status?: string; response_time_ms?: number }
  system?: {
    cpu_percent?: number
    memory?: { percent?: number }
    disk?: { percent?: number }
  }
}

interface GlobalAlertStatus {
  has_active_alert: boolean
  active_alert: {
    id: number
    message: string
    alert_type: string
    activated_at: string
    created_by: string
  } | null
  total_alerts_today: number
}

interface VnnoxPlayerSummary {
  player_id: string
  name: string
  online: boolean
  permanently_suspended?: boolean
  product_name?: string
}

const systemHealth = ref<SystemHealth | null>(null)
const globalAlert = ref<GlobalAlertStatus>({
  has_active_alert: false,
  active_alert: null,
  total_alerts_today: 0
})
const customMessage = ref('')
const operationMode = ref<'automatic' | 'manual' | string>('automatic')

// Slides / Rotación
const slidesEnabled = ref(true)
const slidesScheduleEnabled = ref(true)
const slidesActiveImages = ref(0)
const slidesTotalImages = ref(0)

// VNNOX Pantallas
const vnnoxLoading = ref(false)
const vnnoxError = ref('')
const vnnoxPlayers = ref<VnnoxPlayerSummary[]>([])
const vnnoxOnlineCount = ref(0)
const vnnoxOfflineCount = ref(0)

// VNNOX Plan de Pantallas
const vnnoxPlanAutoEnabled = ref(true)
const vnnoxPlanAutoTime = ref('00:05')
const vnnoxPlanSelectedCount = ref(0)
const vnnoxPlanLastApplied = ref<string | null>(null)

// Helpers auth
const getAuthHeaders = (): Record<string, string> => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = authStore.tokens?.accessToken
  if (token) headers['Authorization'] = `Bearer ${token}`
  return headers
}

// Icono real por nombre de show
const DEFAULT_ICON_BY_NAME: Record<string, string> = {
  'el último cantar': 'show-01.png',
  'el ultimo cantar': 'show-01.png',
  'a pluma y espada': 'show-02.png',
  'allende la mar océana': 'show-03.png',
  'allende la mar oceana': 'show-03.png',
  'cetrería de reyes': 'show-04.png',
  'cetreria de reyes': 'show-04.png',
  'el misterio de sorbaces': 'show-05.png',
  'el tambor de la libertad': 'show-06.png',
  'el sueño de toledo': 'night-show.png',
  'el sueno de toledo': 'night-show.png'
}

const getShowIconUrl = (showName?: string, selectedFilename?: string | null): string => {
  if (selectedFilename) return `/assets/images/show-icons/${selectedFilename}`
  const key = (showName || '').normalize('NFC').trim().toLowerCase()
  if (DEFAULT_ICON_BY_NAME[key]) return `/assets/images/show-icons/${DEFAULT_ICON_BY_NAME[key]}`
  if (key.includes('cantar')) return '/assets/images/show-icons/show-01.png'
  if (key.includes('pluma') || key.includes('espada')) return '/assets/images/show-icons/show-02.png'
  if (key.includes('allende')) return '/assets/images/show-icons/show-03.png'
  if (key.includes('cetrer') || key.includes('navidad')) return '/assets/images/show-icons/show-04.png'
  if (key.includes('sorbaces')) return '/assets/images/show-icons/show-05.png'
  if (key.includes('tambor')) return '/assets/images/show-icons/show-06.png'
  if (key.includes('toledo')) return '/assets/images/show-icons/night-show.png'
  return ''
}

// Computed métricas (compatible con snake_case real de la API y camelCase del store)
const rawShows = computed<any[]>(() => (showsStore.shows as any[]) || [])
const totalShowsCount = computed(() => rawShows.value.length)
const visibleShowsCount = computed(() => rawShows.value.filter((s) => (s.is_visible ?? s.isActive) === true).length)

const todayIso = computed(() => {
  const d = now.value
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
})

interface NormalizedEvent {
  id: string | number
  event_date: string
  start_time: string
  calculated_status: string
  show_name: string
  selected_icon_filename?: string | null
  has_override: boolean
  override_reason?: string
}

const todayEvents = computed<NormalizedEvent[]>(() => {
  const rawEvents = (eventsStore.events as any[]) || []
  return rawEvents
    .map((ev): NormalizedEvent => ({
      id: ev.id,
      event_date: ev.event_date || ev.date || '',
      start_time: ev.start_time || ev.startTime || '',
      calculated_status: (ev.calculated_status || ev.calculatedStatus || ev.status || 'PROGRAMADO').toUpperCase(),
      show_name: ev.show?.name || ev.showName || 'Espectáculo',
      selected_icon_filename: ev.show?.selected_icon_filename || null,
      has_override: Boolean(ev.override?.is_active || ev.hasOverride),
      override_reason: ev.override?.reason || ev.overrideReason || ''
    }))
    .filter((ev) => ev.event_date === todayIso.value)
    .sort((a, b) => a.start_time.localeCompare(b.start_time))
})

const todayStats = computed(() => {
  const list = todayEvents.value
  return {
    total: list.length,
    open: list.filter((e) => e.calculated_status === 'ABIERTO').length,
    scheduled: list.filter((e) => e.calculated_status === 'PROGRAMADO').length,
    closed: list.filter((e) => e.calculated_status === 'CERRADO').length,
    cancelled: list.filter((e) => e.calculated_status === 'CANCELADO').length,
    manual: list.filter((e) => e.has_override).length
  }
})

const vnnoxTotalCount = computed(() => vnnoxPlayers.value.length)
const vnnoxOnlinePercent = computed(() => {
  if (vnnoxTotalCount.value === 0) return 0
  return Math.round((vnnoxOnlineCount.value / vnnoxTotalCount.value) * 100)
})
const vnnoxPermanentPlayers = computed(() =>
  vnnoxPlayers.value.filter((p) => p.permanently_suspended)
)
const vnnoxOfflinePlayers = computed(() =>
  vnnoxPlayers.value.filter((p) => !p.online)
)

const formatShortTime = (t?: string) => (t && t.length >= 5 ? t.slice(0, 5) : '--:--')

const formatDateTime = (iso?: string | null) => {
  if (!iso) return 'Sin registro'
  try {
    return new Date(iso).toLocaleString('es-ES', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    })
  } catch {
    return iso
  }
}

const getStatusBadge = (status?: string) => {
  const s = (status || 'PROGRAMADO').toUpperCase()
  if (s === 'ABIERTO') return { label: 'Abierto', cls: 'bg-emerald-100 text-emerald-800 border-emerald-200', dot: 'bg-emerald-500' }
  if (s === 'CERRADO') return { label: 'Cerrado', cls: 'bg-red-100 text-red-800 border-red-200', dot: 'bg-red-500' }
  if (s === 'CANCELADO') return { label: 'Cancelado', cls: 'bg-amber-100 text-amber-800 border-amber-200', dot: 'bg-amber-500' }
  return { label: 'Programado', cls: 'bg-blue-50 text-blue-700 border-blue-200', dot: 'bg-blue-500' }
}

// Fetchers individuales (resilientes: si uno falla no rompe el resto)
const fetchSystemHealth = async () => {
  try {
    const res = await fetch(`${getApiBaseUrl()}/health`)
    if (res.ok) systemHealth.value = await res.json()
    else systemHealth.value = { status: 'unhealthy' }
  } catch {
    systemHealth.value = { status: 'error' }
  }
}

const fetchGlobalAlert = async () => {
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/alerts/global`, { headers: getAuthHeaders() })
    if (res.ok) {
      const data = await res.json()
      globalAlert.value = {
        has_active_alert: Boolean(data.has_active_alert),
        active_alert: data.active_alert || null,
        total_alerts_today: data.total_alerts_today ?? 0
      }
    }
  } catch {
    // silencioso
  }
}

const fetchPublicInfo = async () => {
  try {
    const [schedRes, slidesRes] = await Promise.all([
      fetch(`${getApiBaseUrl()}/api/public/schedules?include_tomorrow=false`, { cache: 'no-store' }),
      fetch(`${getApiBaseUrl()}/api/public/slides-config`, { cache: 'no-store' })
    ])
    if (schedRes.ok) {
      const schedData = await schedRes.json()
      customMessage.value = schedData?.metadata?.custom_message || ''
    }
    if (slidesRes.ok) {
      const slidesData = await slidesRes.json()
      const cfg = slidesData?.data || slidesData
      slidesEnabled.value = cfg?.enabled !== false
      const items: any[] = Array.isArray(cfg?.items) ? cfg.items : []
      const schedItem = items.find((i) => i.type === 'schedule')
      slidesScheduleEnabled.value = schedItem ? schedItem.enabled !== false : true
      const imgs = items.filter((i) => i.type === 'image')
      slidesTotalImages.value = imgs.length
      slidesActiveImages.value = imgs.filter((i) => i.enabled !== false).length
    }
  } catch {
    // silencioso
  }
}

const fetchOperationMode = async () => {
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/admin/config/operation-mode`, { headers: getAuthHeaders() })
    if (res.ok) {
      const data = await res.json()
      operationMode.value = data.operation_mode || data.mode || 'automatic'
    }
  } catch {
    // silencioso
  }
}

const fetchVnnoxData = async () => {
  vnnoxLoading.value = true
  vnnoxError.value = ''
  try {
    const [playersRes, planRes] = await Promise.all([
      fetch(`${getApiBaseUrl()}/api/admin/vnnox/players`, { headers: getAuthHeaders() }),
      fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-plan`, { headers: getAuthHeaders() })
    ])

    if (playersRes.ok) {
      const pData = await playersRes.json()
      const list: VnnoxPlayerSummary[] = pData.players || []
      vnnoxPlayers.value = list
      vnnoxOnlineCount.value = pData.online_count ?? list.filter((p) => p.online).length
      vnnoxOfflineCount.value = pData.offline_count ?? list.filter((p) => !p.online).length
    } else {
      vnnoxError.value = 'No se pudo consultar VNNOX Cloud'
    }

    if (planRes.ok) {
      const plData = await planRes.json()
      const plan = plData.plan || plData
      vnnoxPlanAutoEnabled.value = plan?.rules?.auto_sync_enabled !== false
      vnnoxPlanAutoTime.value = plan?.rules?.auto_sync_time || '00:05'
      vnnoxPlanSelectedCount.value = Array.isArray(plan?.selected_player_ids)
        ? plan.selected_player_ids.length
        : 0
      vnnoxPlanLastApplied.value = plan?.last_applied_at || null
    }
  } catch {
    vnnoxError.value = 'Sin conexión con VNNOX'
  } finally {
    vnnoxLoading.value = false
  }
}

const refreshAll = async () => {
  if (isRefreshing.value) return
  isRefreshing.value = true
  try {
    await Promise.all([
      showsStore.fetchShows(),
      eventsStore.fetchEvents(),
      fetchSystemHealth(),
      fetchGlobalAlert(),
      fetchPublicInfo(),
      fetchOperationMode(),
      fetchVnnoxData()
    ])
    lastUpdatedAt.value = new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } finally {
    isRefreshing.value = false
  }
}

onMounted(async () => {
  await authStore.initializeAuth()
  await refreshAll()
  clockTimer = window.setInterval(() => {
    now.value = new Date()
  }, 1000)
  refreshTimer = window.setInterval(() => {
    refreshAll()
  }, 60000)
})

onUnmounted(() => {
  if (clockTimer) clearInterval(clockTimer)
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<template>
  <div class="min-h-screen bg-slate-50/70 p-4 sm:p-6">
    <div class="max-w-7xl mx-auto space-y-5">

      <!-- Cabecera Ejecutiva -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div class="flex flex-wrap items-center gap-2.5">
            <h1 class="text-2xl font-bold text-slate-900">Panel General de ShowsTrack</h1>
            <span
              :class="[
                'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border',
                systemHealth?.status === 'healthy'
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : systemHealth
                  ? 'bg-red-50 text-red-700 border-red-200'
                  : 'bg-slate-100 text-slate-600 border-slate-200'
              ]"
            >
              <span
                :class="[
                  'w-2 h-2 rounded-full',
                  systemHealth?.status === 'healthy'
                    ? 'bg-emerald-500 animate-pulse'
                    : systemHealth
                    ? 'bg-red-500'
                    : 'bg-slate-400'
                ]"
              ></span>
              {{ systemHealth?.status === 'healthy' ? 'Sistema Operativo' : systemHealth ? 'Revisar Servicios' : 'Comprobando...' }}
            </span>
          </div>
          <p class="mt-1 text-sm text-slate-500">
            {{ liveDate }} · Resumen en vivo de pantallas LED, espectáculos y programación de Puy du Fou España.
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-3 shrink-0">
          <div class="px-3.5 py-1.5 rounded-xl bg-slate-900 text-white font-mono text-base font-bold tracking-wider">
            {{ liveTime }}
          </div>
          <button
            type="button"
            @click="refreshAll"
            :disabled="isRefreshing"
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition disabled:opacity-50"
          >
            <ArrowPathIcon :class="['w-4 h-4', { 'animate-spin': isRefreshing }]" />
            <span>Actualizar</span>
          </button>
          <a
            :href="publicDisplayUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition"
          >
            <ArrowTopRightOnSquareIcon class="w-4 h-4" />
            <span>Pantalla Pública</span>
          </a>
        </div>
      </div>

      <!-- Banner de Alerta Global (si está activa) -->
      <div
        v-if="globalAlert.has_active_alert && globalAlert.active_alert"
        class="bg-red-50 border-2 border-red-300 rounded-2xl p-4 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4"
      >
        <div class="flex items-start gap-3">
          <div class="w-10 h-10 rounded-xl bg-red-100 text-red-600 flex items-center justify-center shrink-0">
            <ExclamationTriangleIcon class="w-6 h-6" />
          </div>
          <div>
            <div class="flex items-center gap-2">
              <span class="text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-red-600 text-white">
                Alerta Global Activa
              </span>
              <span class="text-xs text-red-700">
                Emitida por {{ globalAlert.active_alert.created_by }} · {{ formatDateTime(globalAlert.active_alert.activated_at) }}
              </span>
            </div>
            <p class="mt-1 text-sm font-semibold text-red-950">
              {{ globalAlert.active_alert.message }}
            </p>
          </div>
        </div>

        <button
          type="button"
          @click="router.push('/alerts')"
          class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-600 text-white text-sm font-semibold hover:bg-red-700 transition shrink-0"
        >
          <MegaphoneIcon class="w-4 h-4" />
          <span>Gestionar Alerta</span>
        </button>
      </div>

      <!-- 4 KPIs Principales Clicables -->
      <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <!-- KPI 1: Pantallas VNNOX -->
        <button
          type="button"
          @click="router.push('/vnnox')"
          class="text-left bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-indigo-300 hover:shadow-md transition group"
        >
          <div class="flex items-center justify-between mb-3">
            <div class="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <TvIcon class="w-6 h-6" />
            </div>
            <ChevronRightIcon class="w-4 h-4 text-slate-300 group-hover:text-indigo-500 transition" />
          </div>
          <div class="text-2xl font-bold text-slate-900">
            <template v-if="vnnoxLoading && vnnoxTotalCount === 0">...</template>
            <template v-else>{{ vnnoxOnlineCount }} <span class="text-base font-medium text-slate-400">/ {{ vnnoxTotalCount }}</span></template>
          </div>
          <div class="text-xs font-semibold text-slate-600 mt-0.5">Pantallas LED en línea</div>
          <div class="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
            <span v-if="vnnoxOfflineCount > 0" class="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 font-medium">
              {{ vnnoxOfflineCount }} desconectada(s)
            </span>
            <span v-if="vnnoxPermanentPlayers.length > 0" class="px-2 py-0.5 rounded-md bg-red-50 text-red-700 font-semibold">
              {{ vnnoxPermanentPlayers.length }} permanente(s)
            </span>
            <span v-if="vnnoxOfflineCount === 0 && vnnoxTotalCount > 0" class="px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 font-medium">
              100% conectadas
            </span>
          </div>
        </button>

        <!-- KPI 2: Pases de Hoy -->
        <button
          type="button"
          @click="router.push('/events')"
          class="text-left bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-indigo-300 hover:shadow-md transition group"
        >
          <div class="flex items-center justify-between mb-3">
            <div class="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <CalendarDaysIcon class="w-6 h-6" />
            </div>
            <ChevronRightIcon class="w-4 h-4 text-slate-300 group-hover:text-indigo-500 transition" />
          </div>
          <div class="text-2xl font-bold text-slate-900">{{ todayStats.total }}</div>
          <div class="text-xs font-semibold text-slate-600 mt-0.5">Pases programados hoy</div>
          <div class="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
            <span v-if="todayStats.open > 0" class="px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 font-semibold">
              {{ todayStats.open }} abierto(s)
            </span>
            <span v-if="todayStats.scheduled > 0" class="px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 font-medium">
              {{ todayStats.scheduled }} programado(s)
            </span>
            <span v-if="todayStats.manual > 0" class="px-2 py-0.5 rounded-md bg-purple-50 text-purple-700 font-semibold">
              {{ todayStats.manual }} manual(es)
            </span>
            <span v-if="todayStats.total === 0" class="px-2 py-0.5 rounded-md bg-slate-100 text-slate-500 font-medium">
              Sin pases hoy
            </span>
          </div>
        </button>

        <!-- KPI 3: Rotación e Imágenes -->
        <button
          type="button"
          @click="router.push('/operator')"
          class="text-left bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-indigo-300 hover:shadow-md transition group"
        >
          <div class="flex items-center justify-between mb-3">
            <div :class="['w-11 h-11 rounded-xl flex items-center justify-center', slidesEnabled ? 'bg-amber-50 text-amber-600' : 'bg-slate-100 text-slate-500']">
              <PhotoIcon class="w-6 h-6" />
            </div>
            <ChevronRightIcon class="w-4 h-4 text-slate-300 group-hover:text-indigo-500 transition" />
          </div>
          <div class="text-2xl font-bold text-slate-900">
            {{ slidesEnabled ? 'Activa' : 'Pausada' }}
          </div>
          <div class="text-xs font-semibold text-slate-600 mt-0.5">Rotación de pantallas</div>
          <div class="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
            <span class="px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 font-medium">
              Iframe {{ slidesScheduleEnabled ? 'Activo' : 'Off' }}
            </span>
            <span class="px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 font-medium">
              {{ slidesActiveImages }}/{{ slidesTotalImages }} imágenes activas
            </span>
          </div>
        </button>

        <!-- KPI 4: Shows Visibles -->
        <button
          type="button"
          @click="router.push('/shows')"
          class="text-left bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-indigo-300 hover:shadow-md transition group"
        >
          <div class="flex items-center justify-between mb-3">
            <div class="w-11 h-11 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center">
              <SparklesIcon class="w-6 h-6" />
            </div>
            <ChevronRightIcon class="w-4 h-4 text-slate-300 group-hover:text-indigo-500 transition" />
          </div>
          <div class="text-2xl font-bold text-slate-900">
            {{ visibleShowsCount }} <span class="text-base font-medium text-slate-400">/ {{ totalShowsCount }}</span>
          </div>
          <div class="text-xs font-semibold text-slate-600 mt-0.5">Espectáculos visibles</div>
          <div class="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
            <span class="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 font-medium">
              {{ totalShowsCount - visibleShowsCount }} oculto(s)
            </span>
            <span
              :class="[
                'px-2 py-0.5 rounded-md font-medium',
                globalAlert.has_active_alert ? 'bg-red-100 text-red-700' : 'bg-emerald-50 text-emerald-700'
              ]"
            >
              {{ globalAlert.has_active_alert ? 'Alerta activa' : 'Sin alertas' }}
            </span>
          </div>
        </button>
      </div>

      <!-- Grid Principal 2 Columnas -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">

        <!-- COLUMNA IZQUIERDA (7 cols): Espectáculos de Hoy + Mensaje en Pie -->
        <div class="lg:col-span-7 space-y-5">
          <!-- Pases de Hoy -->
          <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
            <div class="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
              <div>
                <h2 class="text-base font-bold text-slate-900 flex items-center gap-2">
                  <ClockIcon class="w-5 h-5 text-indigo-600" />
                  <span>Pases de Hoy en Directo</span>
                </h2>
                <p class="text-xs text-slate-500 mt-0.5">
                  Estado actual calculado automáticamente según la hora del parque
                </p>
              </div>
              <button
                type="button"
                @click="router.push('/operator')"
                class="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100 transition"
              >
                <span>Ir a Operador</span>
                <ChevronRightIcon class="w-3.5 h-3.5" />
              </button>
            </div>

            <div v-if="todayEvents.length === 0" class="p-10 text-center">
              <div class="w-12 h-12 rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
                <CalendarDaysIcon class="w-6 h-6" />
              </div>
              <p class="text-sm font-semibold text-slate-800">Hoy no hay espectáculos programados</p>
              <p class="text-xs text-slate-500 mt-1">
                Si el parque está cerrado hoy, las pantallas siguen el horario de suspensión del Plan de Pantallas.
              </p>
              <button
                type="button"
                @click="router.push('/vnnox-schedule')"
                class="mt-4 inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 transition"
              >
                <span>Ver Plan de Pantallas</span>
                <ChevronRightIcon class="w-3.5 h-3.5" />
              </button>
            </div>

            <div v-else class="divide-y divide-slate-100 max-h-[380px] overflow-y-auto">
              <div
                v-for="ev in todayEvents"
                :key="ev.id"
                class="px-5 py-3 flex items-center justify-between gap-3 hover:bg-slate-50/70 transition"
              >
                <div class="flex items-center gap-3.5 min-w-0">
                  <div class="px-2.5 py-1.5 rounded-lg bg-slate-900 text-white font-mono text-xs font-bold shrink-0">
                    {{ formatShortTime(ev.start_time) }}
                  </div>
                  <div class="w-9 h-9 rounded-lg bg-amber-50 border border-amber-200/70 flex items-center justify-center shrink-0 overflow-hidden">
                    <img
                      v-if="getShowIconUrl(ev.show_name, ev.selected_icon_filename)"
                      :src="getShowIconUrl(ev.show_name, ev.selected_icon_filename)"
                      :alt="ev.show_name"
                      class="w-7 h-7 object-contain"
                    />
                    <SparklesIcon v-else class="w-4 h-4 text-amber-500" />
                  </div>
                  <div class="min-w-0">
                    <div class="text-sm font-semibold text-slate-900 truncate">
                      {{ ev.show_name }}
                    </div>
                    <div v-if="ev.has_override" class="text-[11px] text-purple-700 font-medium truncate">
                      Manual: {{ ev.override_reason || 'Estado forzado por operador' }}
                    </div>
                  </div>
                </div>

                <div class="flex items-center gap-2 shrink-0">
                  <span
                    :class="[
                      'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold border',
                      getStatusBadge(ev.calculated_status).cls
                    ]"
                  >
                    <span :class="['w-1.5 h-1.5 rounded-full', getStatusBadge(ev.calculated_status).dot]"></span>
                    <span>{{ getStatusBadge(ev.calculated_status).label }}</span>
                  </span>
                </div>
              </div>
            </div>
          </div>

          <!-- Mensaje Actual en Pie de Pantalla -->
          <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm">
            <div class="flex items-center justify-between gap-3 mb-2.5">
              <h3 class="text-sm font-bold text-slate-900 flex items-center gap-2">
                <ChatBubbleLeftEllipsisIcon class="w-4 h-4 text-indigo-600" />
                <span>Mensaje Actual en Pantallas Públicas</span>
              </h3>
              <button
                type="button"
                @click="router.push('/operator')"
                class="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
              >
                Cambiar mensaje →
              </button>
            </div>
            <div class="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200/80 text-sm font-medium text-amber-950">
              "{{ customMessage || 'Sin mensaje personalizado configurado' }}"
            </div>
          </div>
        </div>

        <!-- COLUMNA DERECHA (5 cols): VNNOX + Plan Automático + Salud Técnica -->
        <div class="lg:col-span-5 space-y-5">

          <!-- Estado de Pantallas VNNOX -->
          <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-4">
            <div class="flex items-center justify-between gap-2">
              <h2 class="text-base font-bold text-slate-900 flex items-center gap-2">
                <SignalIcon class="w-5 h-5 text-emerald-600" />
                <span>Pantallas LED (VNNOX)</span>
              </h2>
              <button
                type="button"
                @click="router.push('/vnnox')"
                class="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
              >
                Controlar →
              </button>
            </div>

            <div v-if="vnnoxError" class="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-800">
              {{ vnnoxError }}
            </div>

            <template v-else>
              <!-- Barra de conectividad -->
              <div>
                <div class="flex items-center justify-between text-xs font-semibold mb-1.5">
                  <span class="text-emerald-700">{{ vnnoxOnlineCount }} En línea ({{ vnnoxOnlinePercent }}%)</span>
                  <span class="text-slate-500">{{ vnnoxOfflineCount }} Desconectadas</span>
                </div>
                <div class="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    class="h-full bg-emerald-500 rounded-full transition-all duration-500"
                    :style="{ width: vnnoxOnlinePercent + '%' }"
                  ></div>
                </div>
              </div>

              <!-- Aviso de pantallas apagadas permanentemente -->
              <div v-if="vnnoxPermanentPlayers.length > 0" class="p-3 rounded-xl bg-red-50 border border-red-200/80">
                <div class="flex items-center gap-1.5 text-xs font-bold text-red-800 mb-1">
                  <NoSymbolIcon class="w-4 h-4" />
                  <span>{{ vnnoxPermanentPlayers.length }} en Apagado Permanente</span>
                </div>
                <p class="text-[11px] text-red-700 truncate">
                  {{ vnnoxPermanentPlayers.map(p => p.name).join(', ') }}
                </p>
              </div>

              <!-- Aviso de pantallas desconectadas -->
              <div v-if="vnnoxOfflinePlayers.length > 0" class="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                <div class="text-xs font-semibold text-slate-700 mb-1">
                  Pantallas sin conexión ({{ vnnoxOfflinePlayers.length }}):
                </div>
                <div class="flex flex-wrap gap-1.5">
                  <span
                    v-for="p in vnnoxOfflinePlayers.slice(0, 6)"
                    :key="p.player_id"
                    class="text-[11px] px-2 py-0.5 rounded-md bg-white border border-slate-200 text-slate-600"
                  >
                    {{ p.name }}
                  </span>
                  <span v-if="vnnoxOfflinePlayers.length > 6" class="text-[11px] text-slate-400 self-center">
                    +{{ vnnoxOfflinePlayers.length - 6 }} más
                  </span>
                </div>
              </div>
            </template>

            <!-- Plan de Pantallas Automático -->
            <div class="pt-3 border-t border-slate-100 flex items-center justify-between gap-3">
              <div class="flex items-center gap-2.5 min-w-0">
                <div :class="['w-9 h-9 rounded-xl flex items-center justify-center shrink-0', vnnoxPlanAutoEnabled ? 'bg-indigo-50 text-indigo-600' : 'bg-slate-100 text-slate-400']">
                  <BoltIcon v-if="vnnoxPlanAutoEnabled" class="w-5 h-5" />
                  <PauseCircleIcon v-else class="w-5 h-5" />
                </div>
                <div class="min-w-0">
                  <div class="text-xs font-bold text-slate-900">
                    Plan Automático: {{ vnnoxPlanAutoEnabled ? `Activo (${vnnoxPlanAutoTime})` : 'Pausado' }}
                  </div>
                  <div class="text-[11px] text-slate-500 truncate">
                    {{ vnnoxPlanSelectedCount }} pantalla(s) · Último envío: {{ formatDateTime(vnnoxPlanLastApplied) }}
                  </div>
                </div>
              </div>
              <button
                type="button"
                @click="router.push('/vnnox-schedule')"
                class="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 shrink-0"
              >
                Ver Plan
              </button>
            </div>
          </div>

          <!-- Salud Técnica del Servidor -->
          <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-3.5">
            <div class="flex items-center justify-between">
              <h2 class="text-base font-bold text-slate-900 flex items-center gap-2">
                <ServerIcon class="w-5 h-5 text-slate-600" />
                <span>Estado Técnico del Sistema</span>
              </h2>
              <span v-if="lastUpdatedAt" class="text-[11px] text-slate-400">
                Act. {{ lastUpdatedAt }}
              </span>
            </div>

            <div class="grid grid-cols-2 gap-2.5 text-xs">
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <div class="text-slate-500">Base de Datos</div>
                <div class="mt-1 font-bold flex items-center gap-1.5" :class="systemHealth?.database?.status === 'healthy' ? 'text-emerald-700' : 'text-red-600'">
                  <CheckCircleIcon v-if="systemHealth?.database?.status === 'healthy'" class="w-4 h-4" />
                  <ExclamationTriangleIcon v-else class="w-4 h-4" />
                  <span>{{ systemHealth?.database?.status === 'healthy' ? 'Conectada' : 'Error' }}</span>
                </div>
              </div>

              <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <div class="text-slate-500">Sincronización API</div>
                <div class="mt-1 font-bold flex items-center gap-1.5" :class="operationMode === 'automatic' ? 'text-emerald-700' : 'text-amber-700'">
                  <BoltIcon v-if="operationMode === 'automatic'" class="w-4 h-4" />
                  <HandRaisedIcon v-else class="w-4 h-4" />
                  <span>{{ operationMode === 'automatic' ? 'Automática' : 'Manual' }}</span>
                </div>
              </div>

              <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <div class="text-slate-500">Memoria RAM</div>
                <div class="mt-1 font-bold text-slate-800">
                  {{ systemHealth?.system?.memory?.percent !== undefined ? `${systemHealth.system.memory.percent.toFixed(0)}%` : '—' }}
                </div>
              </div>

              <div class="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <div class="text-slate-500">Espacio en Disco</div>
                <div class="mt-1 font-bold text-slate-800">
                  {{ systemHealth?.system?.disk?.percent !== undefined ? `${systemHealth.system.disk.percent.toFixed(0)}%` : '—' }}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Barra de Accesos Rápidos -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm">
        <div class="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3">Accesos Rápidos</div>
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <button
            type="button"
            @click="router.push('/operator')"
            class="flex items-center gap-2.5 p-3 rounded-xl border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50/40 transition text-left"
          >
            <CommandLineIcon class="w-5 h-5 text-indigo-600 shrink-0" />
            <div>
              <div class="text-xs font-bold text-slate-900">Vista de Operador</div>
              <div class="text-[11px] text-slate-500">Shows y rotación</div>
            </div>
          </button>

          <button
            type="button"
            @click="router.push('/alerts')"
            class="flex items-center gap-2.5 p-3 rounded-xl border border-slate-200 hover:border-red-300 hover:bg-red-50/40 transition text-left"
          >
            <MegaphoneIcon class="w-5 h-5 text-red-600 shrink-0" />
            <div>
              <div class="text-xs font-bold text-slate-900">Centro de Alertas</div>
              <div class="text-[11px] text-slate-500">Avisos urgentes</div>
            </div>
          </button>

          <button
            type="button"
            @click="router.push('/vnnox')"
            class="flex items-center gap-2.5 p-3 rounded-xl border border-slate-200 hover:border-emerald-300 hover:bg-emerald-50/40 transition text-left"
          >
            <TvIcon class="w-5 h-5 text-emerald-600 shrink-0" />
            <div>
              <div class="text-xs font-bold text-slate-900">Pantallas VNNOX</div>
              <div class="text-[11px] text-slate-500">Encender / Apagar</div>
            </div>
          </button>

          <button
            type="button"
            @click="router.push('/vnnox-schedule')"
            class="flex items-center gap-2.5 p-3 rounded-xl border border-slate-200 hover:border-amber-300 hover:bg-amber-50/40 transition text-left"
          >
            <CalendarDaysIcon class="w-5 h-5 text-amber-600 shrink-0" />
            <div>
              <div class="text-xs font-bold text-slate-900">Plan de Pantallas</div>
              <div class="text-[11px] text-slate-500">Horarios 7 días</div>
            </div>
          </button>
        </div>
      </div>

    </div>
  </div>
</template>
