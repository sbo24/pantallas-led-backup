<script setup lang="ts">
/**
 * EventsView - Eventos y Horarios (versión intuitiva por pestañas)
 */
import { ref, computed, onMounted } from 'vue'
import { useEventsView } from '@/composables/useEventsView'
import { useImportValidation } from '@/composables/useImportValidation'
import { ImportApiService } from '@/services/api/import'
import { importHistoryColumns, pendingChangesColumns } from '@/utils/tableColumns'
import BaseButton from '@/components/BaseButton.vue'
import BaseTable from '@/components/BaseTable.vue'
import BaseModal from '@/components/BaseModal.vue'
import FileUpload from '@/components/FileUpload.vue'
import OverrideModal from '@/components/OverrideModal.vue'
import ChangePreviewModal from '@/components/ChangePreviewModal.vue'
import ConfirmActionModal from '@/components/ConfirmActionModal.vue'
import {
  CheckCircleIcon,
  ExclamationTriangleIcon,
  EyeIcon,
  CalendarDaysIcon,
  ArrowPathIcon,
  ArrowUpTrayIcon,
  TicketIcon,
  BoltIcon,
  HandRaisedIcon,
  BellAlertIcon,
  ClockIcon,
  ClipboardDocumentListIcon,
  MagnifyingGlassIcon,
  XMarkIcon,
  LockClosedIcon,
  LockOpenIcon,
  NoSymbolIcon,
  TrashIcon,
  CheckIcon
} from '@heroicons/vue/24/outline'

const {
  loading, historyLoading, syncInProgress, eventsLoading,
  operationMode, pendingChanges, importHistory, todayEvents,
  lastSyncTime, selectedChanges, selectiveActionInProgress,
  hasPendingSync, pendingChangesCount, selectedChangesCount,
  hasSelectedChanges, allChangesSelected,
  loadOperationMode, loadPendingChanges, loadImportHistory, loadTodayEvents,
  executeSyncManual, cleanSkippedChanges, changeOperationMode, createOverride, revertOverride,
  toggleChangeSelection, toggleAllChanges, applySelectedChanges, discardSelectedChanges,
  startAutoRefresh
} = useEventsView()

const {
  isValidating,
  isImporting,
  hasValidationResults,
  canImport,
  validationStats,
  validationStatus,
  validateImport,
  executeImport,
  clearValidation
} = useImportValidation()

// ==========================================
// NAVEGACIÓN POR PESTAÑAS Y FILTROS
// ==========================================
const activeTab = ref<'today' | 'sync' | 'history'>('today')
const searchToday = ref('')
const statusFilter = ref<'ALL' | 'ABIERTO' | 'PROGRAMADO' | 'CERRADO' | 'CANCELADO'>('ALL')
const refreshingAll = ref(false)

// Modales
const showOverrideModal = ref(false)
const showImportModal = ref(false)
const selectedEvent = ref<any>(null)
const overrideStatus = ref<'ABIERTO' | 'CERRADO' | 'CANCELADO'>('CERRADO')
const showPreviewModal = ref(false)
const selectedChange = ref<any>(null)
const uploadedFile = ref<File | null>(null)

// ==========================================
// COMPUTED - PASES DE HOY
// ==========================================
const getEventShowName = (ev: any): string => {
  return ev?.show?.name || ev?.show_name || 'Espectáculo'
}

const getEventStatus = (ev: any): string => {
  return (ev?.calculated_status || 'PROGRAMADO').toUpperCase()
}

const formatTime = (t?: string): string => {
  if (!t) return '--:--'
  return t.length >= 5 ? t.slice(0, 5) : t
}

const todayStats = computed(() => {
  const list = todayEvents.value || []
  return {
    total: list.length,
    abiertos: list.filter((e: any) => getEventStatus(e) === 'ABIERTO').length,
    programados: list.filter((e: any) => getEventStatus(e) === 'PROGRAMADO').length,
    cerrados: list.filter((e: any) => getEventStatus(e) === 'CERRADO').length,
    cancelados: list.filter((e: any) => getEventStatus(e) === 'CANCELADO').length
  }
})

const filteredTodayEvents = computed(() => {
  const list = [...(todayEvents.value || [])]
  return list
    .filter((ev: any) => {
      const st = getEventStatus(ev)
      if (statusFilter.value !== 'ALL' && st !== statusFilter.value) return false
      if (searchToday.value.trim()) {
        const q = searchToday.value.trim().toLowerCase()
        const name = getEventShowName(ev).toLowerCase()
        const time = formatTime(ev.start_time).toLowerCase()
        if (!name.includes(q) && !time.includes(q)) return false
      }
      return true
    })
    .sort((a: any, b: any) => (a.start_time || '').localeCompare(b.start_time || ''))
})

// ==========================================
// ACCIONES SOBRE PASES DE HOY
// ==========================================
const openOverrideModal = (event: any, status: 'ABIERTO' | 'CERRADO' | 'CANCELADO') => {
  selectedEvent.value = event
  overrideStatus.value = status
  showOverrideModal.value = true
}

const confirmOverride = async (reason: string) => {
  const success = await createOverride(selectedEvent.value, overrideStatus.value, reason)
  if (success) showOverrideModal.value = false
}

const confirmDialog = ref({
  open: false,
  title: '',
  message: '',
  details: '',
  confirmText: 'Confirmar',
  variant: 'warning' as 'danger' | 'warning' | 'info' | 'success',
  loading: false,
  action: null as null | (() => Promise<void>)
})

const executeConfirmDialog = async () => {
  if (!confirmDialog.value.action) {
    confirmDialog.value.open = false
    return
  }
  confirmDialog.value.loading = true
  try {
    await confirmDialog.value.action()
    confirmDialog.value.open = false
  } finally {
    confirmDialog.value.loading = false
  }
}

const deletePassQuick = (event: any) => {
  const showName = getEventShowName(event)
  const startTime = formatTime(event.start_time)
  confirmDialog.value = {
    open: true,
    title: 'Quitar pase de pantallas',
    message: `¿Seguro que quieres quitar el pase de las ${startTime} de "${showName}"?`,
    details: 'Permanecerá CERRADO aunque se recarguen datos de la API. Podrás devolverlo al horario normal con el botón "Auto".',
    confirmText: 'Sí, quitar pase',
    variant: 'danger',
    loading: false,
    action: async () => {
      await createOverride(event, 'CERRADO', 'Pase eliminado manualmente por operador')
    }
  }
}

const requestRevertOverride = (event: any) => {
  const showName = getEventShowName(event)
  const startTime = formatTime(event.start_time)
  confirmDialog.value = {
    open: true,
    title: 'Volver a horario automático',
    message: `¿Restablecer el pase de las ${startTime} de "${showName}" al modo automático?`,
    details: 'Se eliminará el estado manual y volverá a calcularse según la hora del parque.',
    confirmText: 'Sí, pasar a Auto',
    variant: 'info',
    loading: false,
    action: async () => {
      await revertOverride(event)
    }
  }
}

const requestChangeOperationMode = (mode: 'automatic' | 'manual') => {
  if (operationMode.value === mode) return
  confirmDialog.value = {
    open: true,
    title: mode === 'automatic' ? 'Activar Modo Automático' : 'Activar Modo Manual',
    message: mode === 'automatic'
      ? '¿Cambiar la sincronización de horarios a Modo Automático?'
      : '¿Cambiar la sincronización de horarios a Modo Manual (Revisión)?',
    details: mode === 'automatic'
      ? 'Los nuevos horarios de la API se publicarán automáticamente en las pantallas.'
      : 'Los nuevos cambios de la API quedarán retenidos hasta que los apruebes manualmente.',
    confirmText: mode === 'automatic' ? 'Sí, pasar a Automático' : 'Sí, pasar a Manual',
    variant: mode === 'automatic' ? 'success' : 'warning',
    loading: false,
    action: async () => {
      await changeOperationMode(mode)
    }
  }
}

const requestDiscardSelected = () => {
  confirmDialog.value = {
    open: true,
    title: 'Descartar cambios pendientes',
    message: `¿Seguro que quieres descartar ${selectedChangesCount.value} cambio(s) seleccionado(s)?`,
    details: 'Estos cambios no se aplicarán a los horarios de las pantallas públicas.',
    confirmText: 'Sí, descartar',
    variant: 'danger',
    loading: false,
    action: async () => {
      await discardSelectedChanges()
    }
  }
}

const showChangePreview = (change: any) => {
  selectedChange.value = change
  showPreviewModal.value = true
}

const refreshAll = async () => {
  refreshingAll.value = true
  try {
    await Promise.all([
      loadOperationMode(),
      loadPendingChanges(),
      loadImportHistory(),
      loadTodayEvents()
    ])
  } finally {
    refreshingAll.value = false
  }
}

// ==========================================
// IMPORTACIÓN JSON
// ==========================================
const openImportModal = () => {
  showImportModal.value = true
  clearValidation()
}

const closeImportModal = () => {
  showImportModal.value = false
  uploadedFile.value = null
  clearValidation()
}

const handleFileSelected = async (file: File) => {
  uploadedFile.value = file
  try {
    const reader = new FileReader()
    const content = await new Promise<string>((resolve, reject) => {
      reader.onload = (e) => resolve(e.target?.result as string)
      reader.onerror = () => reject(new Error('Error reading file'))
      reader.readAsText(file)
    })

    const fileContent = JSON.parse(content)
    await validateImport(fileContent)

    if (validationStatus.value === 'valid') {
      await handleAutoImportValid(fileContent, file.name)
    } else if (validationStatus.value === 'warnings') {
      await handleStoreFileForConfirmation(fileContent, file.name)
    }
  } catch (error) {
    console.error('Error processing file:', error)
  }
}

const handleAutoImportValid = async (fileContent: any, filename: string) => {
  try {
    await ImportApiService.storeFile(fileContent, filename, 'valid')
    const success = await executeImport(fileContent)
    if (success) {
      await Promise.all([
        loadPendingChanges(),
        loadImportHistory(),
        loadTodayEvents()
      ])
    }
  } catch (error) {
    console.error('Error in auto-import flow:', error)
  }
}

const handleStoreFileForConfirmation = async (fileContent: any, filename: string) => {
  try {
    await ImportApiService.storeFile(fileContent, filename, 'warnings')
  } catch (error) {
    console.error('Error storing file with warnings:', error)
  }
}

const handleStopProcess = () => {
  closeImportModal()
}

const handleImportConfirm = async () => {
  if (!uploadedFile.value || !canImport.value) return
  try {
    const reader = new FileReader()
    const content = await new Promise<string>((resolve, reject) => {
      reader.onload = (e) => resolve(e.target?.result as string)
      reader.onerror = () => reject(new Error('Error reading file'))
      reader.readAsText(uploadedFile.value!)
    })

    const fileContent = JSON.parse(content)
    const success = await executeImport(fileContent)
    if (success) {
      await Promise.all([
        loadPendingChanges(),
        loadImportHistory(),
        loadTodayEvents()
      ])
      closeImportModal()
    }
  } catch (error) {
    console.error('Error importing file:', error)
  }
}

const getStatusBadgeClasses = (status: string) => {
  switch (status) {
    case 'ABIERTO':
      return 'bg-emerald-100 text-emerald-800 border-emerald-200'
    case 'CERRADO':
      return 'bg-red-100 text-red-800 border-red-200'
    case 'CANCELADO':
      return 'bg-amber-100 text-amber-800 border-amber-200'
    default:
      return 'bg-blue-50 text-blue-700 border-blue-200'
  }
}

const getStatusLabel = (status: string) => {
  switch (status) {
    case 'ABIERTO': return 'Abierto'
    case 'CERRADO': return 'Cerrado'
    case 'CANCELADO': return 'Cancelado'
    default: return 'Programado'
  }
}

const getStatusDotClasses = (status: string) => {
  switch (status) {
    case 'ABIERTO': return 'bg-emerald-500'
    case 'CERRADO': return 'bg-red-500'
    case 'CANCELADO': return 'bg-amber-500'
    default: return 'bg-blue-500'
  }
}

const getHistoryStatusLabel = (status: string) => {
  switch (status) {
    case 'SUCCESS':
    case 'COMPLETED': return 'Completado'
    case 'PARTIAL': return 'Parcial'
    case 'FAILED': return 'Error'
    case 'PENDING': return 'Pendiente'
    default: return status
  }
}

onMounted(async () => {
  await refreshAll()
  startAutoRefresh()
})
</script>

<template>
  <div class="min-h-screen w-full bg-slate-50/70 p-4 sm:p-6">
    <div class="w-full space-y-6">

      <!-- Cabecera -->
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm">
        <div>
          <h1 class="text-2xl font-bold text-slate-900 flex items-center gap-2.5">
            <span class="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
              <CalendarDaysIcon class="w-5 h-5" />
            </span>
            <span>Eventos y Horarios</span>
          </h1>
          <p class="mt-1 text-sm text-slate-500">
            Consulta los pases de hoy, gestiona cierres o cancelaciones de última hora y controla la sincronización de horarios.
          </p>
        </div>

        <div class="flex items-center gap-2.5 shrink-0">
          <button
            @click="refreshAll"
            :disabled="refreshingAll"
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition disabled:opacity-50"
          >
            <ArrowPathIcon :class="['w-4 h-4', { 'animate-spin': refreshingAll }]" />
            <span>Actualizar</span>
          </button>
          <button
            @click="openImportModal"
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition"
          >
            <ArrowUpTrayIcon class="w-4 h-4" />
            <span>Importar JSON</span>
          </button>
        </div>
      </div>

      <!-- KPIs compactos -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <!-- Pases hoy -->
        <button
          type="button"
          @click="activeTab = 'today'"
          class="text-left bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm hover:border-indigo-300 transition flex items-center gap-3"
        >
          <div class="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
            <TicketIcon class="w-5 h-5" />
          </div>
          <div>
            <div class="text-xl font-bold text-slate-900 leading-tight">{{ todayStats.total }}</div>
            <div class="text-xs text-slate-500 font-medium">Pases hoy</div>
          </div>
        </button>

        <!-- Modo de sincronización -->
        <button
          type="button"
          @click="activeTab = 'sync'"
          class="text-left bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm hover:border-indigo-300 transition flex items-center gap-3"
        >
          <div
            :class="[
              'w-10 h-10 rounded-xl flex items-center justify-center shrink-0',
              operationMode === 'automatic' ? 'bg-emerald-50 text-emerald-600' : 'bg-amber-50 text-amber-600'
            ]"
          >
            <BoltIcon v-if="operationMode === 'automatic'" class="w-5 h-5" />
            <HandRaisedIcon v-else class="w-5 h-5" />
          </div>
          <div>
            <div
              :class="[
                'text-base font-bold leading-tight',
                operationMode === 'automatic' ? 'text-emerald-700' : 'text-amber-700'
              ]"
            >
              {{ operationMode === 'automatic' ? 'Automático' : 'Manual' }}
            </div>
            <div class="text-xs text-slate-500 font-medium">Sincronización</div>
          </div>
        </button>

        <!-- Cambios pendientes -->
        <button
          type="button"
          @click="activeTab = 'sync'"
          :class="[
            'text-left rounded-2xl border p-4 shadow-sm transition flex items-center gap-3',
            hasPendingSync
              ? 'bg-amber-50/70 border-amber-300 hover:border-amber-400'
              : 'bg-white border-slate-200/80 hover:border-indigo-300'
          ]"
        >
          <div
            :class="[
              'w-10 h-10 rounded-xl flex items-center justify-center shrink-0',
              hasPendingSync ? 'bg-amber-100 text-amber-700' : 'bg-emerald-50 text-emerald-600'
            ]"
          >
            <BellAlertIcon v-if="hasPendingSync" class="w-5 h-5" />
            <CheckCircleIcon v-else class="w-5 h-5" />
          </div>
          <div>
            <div
              :class="[
                'text-xl font-bold leading-tight',
                hasPendingSync ? 'text-amber-800' : 'text-slate-700'
              ]"
            >
              {{ pendingChangesCount }}
            </div>
            <div class="text-xs text-slate-500 font-medium">Cambios pendientes</div>
          </div>
        </button>

        <!-- Última sincronización -->
        <button
          type="button"
          @click="activeTab = 'history'"
          class="text-left bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm hover:border-indigo-300 transition flex items-center gap-3"
        >
          <div class="w-10 h-10 rounded-xl bg-slate-100 text-slate-600 flex items-center justify-center shrink-0">
            <ClockIcon class="w-5 h-5" />
          </div>
          <div class="min-w-0">
            <div class="text-xs font-bold text-slate-800 truncate">
              {{ lastSyncTime || 'Sin registro' }}
            </div>
            <div class="text-xs text-slate-500 font-medium">Última sync</div>
          </div>
        </button>
      </div>

      <!-- Pestañas principales -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-1.5 shadow-sm flex flex-wrap gap-1.5">
        <button
          type="button"
          @click="activeTab = 'today'"
          :class="[
            'flex-1 min-w-[160px] flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition',
            activeTab === 'today'
              ? 'bg-indigo-600 text-white shadow-sm'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          ]"
        >
          <CalendarDaysIcon class="w-4 h-4" />
          <span>Pases de Hoy</span>
          <span
            :class="[
              'text-xs px-2 py-0.5 rounded-full font-bold',
              activeTab === 'today' ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-600'
            ]"
          >
            {{ todayStats.total }}
          </span>
        </button>

        <button
          type="button"
          @click="activeTab = 'sync'"
          :class="[
            'flex-1 min-w-[180px] flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition',
            activeTab === 'sync'
              ? 'bg-indigo-600 text-white shadow-sm'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          ]"
        >
          <ArrowPathIcon class="w-4 h-4" />
          <span>Sincronización y Cambios</span>
          <span
            v-if="pendingChangesCount > 0"
            :class="[
              'text-xs px-2 py-0.5 rounded-full font-bold',
              activeTab === 'sync' ? 'bg-amber-400 text-amber-950' : 'bg-amber-100 text-amber-800'
            ]"
          >
            {{ pendingChangesCount }}
          </span>
        </button>

        <button
          type="button"
          @click="activeTab = 'history'"
          :class="[
            'flex-1 min-w-[160px] flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition',
            activeTab === 'history'
              ? 'bg-indigo-600 text-white shadow-sm'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          ]"
        >
          <ClipboardDocumentListIcon class="w-4 h-4" />
          <span>Historial</span>
          <span
            :class="[
              'text-xs px-2 py-0.5 rounded-full font-bold',
              activeTab === 'history' ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-600'
            ]"
          >
            {{ importHistory.length }}
          </span>
        </button>
      </div>

      <!-- ========================================================= -->
      <!-- PESTAÑA 1: PASES DE HOY                                   -->
      <!-- ========================================================= -->
      <div v-if="activeTab === 'today'" class="space-y-4">
        <!-- Filtros rápidos -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-3.5 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              v-for="pill in [
                { key: 'ALL', label: `Todos (${todayStats.total})`, dot: '' },
                { key: 'ABIERTO', label: `Abiertos (${todayStats.abiertos})`, dot: 'bg-emerald-500' },
                { key: 'PROGRAMADO', label: `Programados (${todayStats.programados})`, dot: 'bg-blue-500' },
                { key: 'CERRADO', label: `Cerrados (${todayStats.cerrados})`, dot: 'bg-red-500' },
                { key: 'CANCELADO', label: `Cancelados (${todayStats.cancelados})`, dot: 'bg-amber-500' }
              ]"
              :key="pill.key"
              type="button"
              @click="statusFilter = pill.key as any"
              :class="[
                'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold transition border',
                statusFilter === pill.key
                  ? 'bg-indigo-50 border-indigo-300 text-indigo-700'
                  : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
              ]"
            >
              <span v-if="pill.dot" :class="['w-2 h-2 rounded-full', pill.dot]"></span>
              <span>{{ pill.label }}</span>
            </button>
          </div>

          <div class="relative w-full md:w-64">
            <MagnifyingGlassIcon class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              v-model="searchToday"
              type="text"
              placeholder="Buscar show u hora..."
              class="w-full pl-9 pr-8 py-1.5 text-sm border border-slate-200 rounded-xl bg-slate-50/70 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
            />
            <button
              v-if="searchToday"
              @click="searchToday = ''"
              class="absolute inset-y-0 right-2.5 flex items-center text-slate-400 hover:text-slate-600"
            >
              <XMarkIcon class="w-4 h-4" />
            </button>
          </div>
        </div>

        <!-- Lista de pases -->
        <div v-if="eventsLoading && todayEvents.length === 0" class="bg-white rounded-2xl border border-slate-200/80 p-12 text-center shadow-sm">
          <div class="inline-block w-8 h-8 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mb-3"></div>
          <p class="text-sm text-slate-500">Cargando pases de hoy...</p>
        </div>

        <div v-else-if="filteredTodayEvents.length === 0" class="bg-white rounded-2xl border border-slate-200/80 p-12 text-center shadow-sm">
          <div class="w-12 h-12 rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
            <CalendarDaysIcon class="w-6 h-6" />
          </div>
          <h3 class="text-base font-semibold text-slate-800">
            {{ todayEvents.length === 0 ? 'No hay pases programados para hoy' : 'Ningún pase coincide con ese filtro' }}
          </h3>
          <p class="mt-1 text-sm text-slate-500">
            {{ todayEvents.length === 0 ? 'Cuando haya espectáculos programados o importes horarios, aparecerán aquí.' : 'Prueba a seleccionar "Todos" o limpiar la búsqueda.' }}
          </p>
        </div>

        <div v-else class="space-y-2.5">
          <div
            v-for="ev in filteredTodayEvents"
            :key="ev.id"
            class="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm hover:shadow-md transition flex flex-col lg:flex-row lg:items-center justify-between gap-4"
          >
            <!-- Hora + Show + Estado -->
            <div class="flex items-center gap-4 min-w-0">
              <div class="w-16 h-14 rounded-xl bg-slate-900 text-white flex flex-col items-center justify-center shrink-0">
                <span class="text-lg font-bold leading-none">{{ formatTime(ev.start_time) }}</span>
                <span class="text-[10px] text-slate-300 mt-0.5 uppercase">Hora</span>
              </div>

              <div class="min-w-0">
                <div class="flex flex-wrap items-center gap-2">
                  <h3 class="text-base font-bold text-slate-900 truncate">
                    {{ getEventShowName(ev) }}
                  </h3>
                  <span
                    :class="[
                      'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold border',
                      getStatusBadgeClasses(getEventStatus(ev))
                    ]"
                  >
                    <span :class="['w-1.5 h-1.5 rounded-full', getStatusDotClasses(getEventStatus(ev))]"></span>
                    <span>{{ getStatusLabel(getEventStatus(ev)) }}</span>
                  </span>
                  <span
                    v-if="ev.override?.is_active"
                    class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-purple-100 text-purple-700"
                    :title="ev.override?.reason || 'Estado modificado manualmente'"
                  >
                    <HandRaisedIcon class="w-3 h-3" />
                    <span>Manual</span>
                  </span>
                </div>
                <p v-if="ev.override?.is_active && ev.override?.reason" class="text-xs text-slate-500 mt-1">
                  Motivo: {{ ev.override.reason }}
                </p>
              </div>
            </div>

            <!-- Botones de acción claros -->
            <div class="flex flex-wrap items-center gap-2 pt-3 lg:pt-0 border-t lg:border-t-0 border-slate-100 shrink-0">
              <button
                type="button"
                @click="openOverrideModal(ev, 'ABIERTO')"
                :disabled="getEventStatus(ev) === 'ABIERTO'"
                class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-emerald-200 bg-emerald-50/70 text-emerald-700 text-xs font-semibold hover:bg-emerald-100 transition disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <LockOpenIcon class="w-3.5 h-3.5" />
                <span>Abrir</span>
              </button>

              <button
                type="button"
                @click="openOverrideModal(ev, 'CERRADO')"
                :disabled="getEventStatus(ev) === 'CERRADO'"
                class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-red-200 bg-red-50/70 text-red-700 text-xs font-semibold hover:bg-red-100 transition disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <LockClosedIcon class="w-3.5 h-3.5" />
                <span>Cerrar</span>
              </button>

              <button
                type="button"
                @click="openOverrideModal(ev, 'CANCELADO')"
                :disabled="getEventStatus(ev) === 'CANCELADO'"
                class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-amber-200 bg-amber-50/70 text-amber-800 text-xs font-semibold hover:bg-amber-100 transition disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <NoSymbolIcon class="w-3.5 h-3.5" />
                <span>Cancelar</span>
              </button>

              <button
                v-if="getEventStatus(ev) === 'CERRADO' || getEventStatus(ev) === 'CANCELADO' || ev.override?.is_active"
                type="button"
                @click="requestRevertOverride(ev)"
                class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 transition shadow-sm"
                title="Quitar estado manual y volver al horario automático"
              >
                <CheckCircleIcon class="w-3.5 h-3.5" />
                <span>Auto</span>
              </button>

              <button
                type="button"
                @click="deletePassQuick(ev)"
                class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 text-slate-600 text-xs font-medium hover:bg-purple-50 hover:text-purple-700 hover:border-purple-200 transition"
                title="Quitar este pase (seguirá cerrado aunque se sincronice la API)"
              >
                <TrashIcon class="w-3.5 h-3.5" />
                <span>Quitar pase</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- ========================================================= -->
      <!-- PESTAÑA 2: SINCRONIZACIÓN Y CAMBIOS                       -->
      <!-- ========================================================= -->
      <div v-else-if="activeTab === 'sync'" class="space-y-5">
        <!-- Selector visual de modo -->
        <div class="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm">
          <h2 class="text-base font-bold text-slate-900 mb-1">¿Cómo quieres recibir los cambios de horarios?</h2>
          <p class="text-xs text-slate-500 mb-4">
            Elige si los horarios nuevos que llegan de la API del parque se publican solos o esperan tu aprobación.
          </p>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <button
              type="button"
              @click="requestChangeOperationMode('automatic')"
              :class="[
                'text-left p-4 rounded-xl border-2 transition flex items-start gap-3',
                operationMode === 'automatic'
                  ? 'border-emerald-500 bg-emerald-50/60'
                  : 'border-slate-200 hover:border-slate-300 bg-white'
              ]"
            >
              <div class="w-10 h-10 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0">
                <BoltIcon class="w-5 h-5" />
              </div>
              <div class="flex-1">
                <div class="flex items-center justify-between">
                  <span class="font-bold text-sm text-slate-900">Modo Automático</span>
                  <span
                    v-if="operationMode === 'automatic'"
                    class="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-600 text-white"
                  >
                    Activo
                  </span>
                </div>
                <p class="text-xs text-slate-600 mt-1">
                  Recomendado. Los horarios se actualizan solos en las pantallas sin intervención manual.
                </p>
              </div>
            </button>

            <button
              type="button"
              @click="requestChangeOperationMode('manual')"
              :class="[
                'text-left p-4 rounded-xl border-2 transition flex items-start gap-3',
                operationMode === 'manual'
                  ? 'border-amber-500 bg-amber-50/60'
                  : 'border-slate-200 hover:border-slate-300 bg-white'
              ]"
            >
              <div class="w-10 h-10 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center shrink-0">
                <HandRaisedIcon class="w-5 h-5" />
              </div>
              <div class="flex-1">
                <div class="flex items-center justify-between">
                  <span class="font-bold text-sm text-slate-900">Modo Manual (Revisión)</span>
                  <span
                    v-if="operationMode === 'manual'"
                    class="text-[11px] font-bold px-2 py-0.5 rounded-full bg-amber-600 text-white"
                  >
                    Activo
                  </span>
                </div>
                <p class="text-xs text-slate-600 mt-1">
                  Los cambios quedan retenidos abajo para que decidas cuáles aplicar y cuáles descartar.
                </p>
              </div>
            </button>
          </div>
        </div>

        <!-- Cambios pendientes -->
        <div class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
          <div class="p-5 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 class="text-base font-bold text-slate-900">
                Cambios Pendientes de Revisión
              </h2>
              <p class="text-xs text-slate-500 mt-0.5">
                {{ hasPendingSync ? `Tienes ${pendingChangesCount} cambio(s) esperando confirmación.` : 'Todo está al día.' }}
              </p>
            </div>

            <div v-if="hasPendingSync" class="flex flex-wrap items-center gap-2">
              <BaseButton
                @click="executeSyncManual"
                :loading="syncInProgress"
                variant="primary"
                size="sm"
              >
                <CheckCircleIcon class="w-4 h-4 mr-1.5" />
                Aplicar Todos ({{ pendingChangesCount }})
              </BaseButton>

              <BaseButton
                v-if="hasSelectedChanges"
                @click="applySelectedChanges"
                :loading="selectiveActionInProgress"
                variant="primary"
                size="sm"
                class="bg-emerald-600 hover:bg-emerald-700"
              >
                <CheckIcon class="w-4 h-4 mr-1" />
                Aplicar ({{ selectedChangesCount }})
              </BaseButton>

              <BaseButton
                v-if="hasSelectedChanges"
                @click="requestDiscardSelected"
                :loading="selectiveActionInProgress"
                variant="outline"
                size="sm"
                class="text-red-600 border-red-300 hover:bg-red-50"
              >
                <XMarkIcon class="w-4 h-4 mr-1" />
                Descartar ({{ selectedChangesCount }})
              </BaseButton>

              <BaseButton
                @click="cleanSkippedChanges"
                variant="outline"
                size="sm"
              >
                Forzar Aplicación
              </BaseButton>
            </div>
          </div>

          <div v-if="!hasPendingSync && !loading" class="p-10 text-center">
            <div class="w-12 h-12 rounded-2xl bg-emerald-50 text-emerald-600 flex items-center justify-center mx-auto mb-2.5">
              <CheckCircleIcon class="w-6 h-6" />
            </div>
            <p class="text-sm font-semibold text-slate-800">No hay cambios pendientes</p>
            <p class="text-xs text-slate-500 mt-1">
              Los horarios están sincronizados con las pantallas.
            </p>
          </div>

          <div v-else>
            <div v-if="hasPendingSync" class="px-5 py-2.5 bg-slate-50 border-b border-slate-100 flex items-center justify-between text-xs">
              <label class="inline-flex items-center gap-2 font-medium text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  :checked="allChangesSelected"
                  @change="toggleAllChanges"
                  class="w-4 h-4 text-indigo-600 border-slate-300 rounded focus:ring-indigo-500"
                />
                <span>Seleccionar todos ({{ pendingChangesCount }})</span>
              </label>
              <button
                v-if="hasSelectedChanges"
                type="button"
                @click="selectedChanges.clear()"
                class="text-indigo-600 hover:underline font-medium"
              >
                Limpiar selección
              </button>
            </div>

            <BaseTable
              :columns="pendingChangesColumns"
              :data="pendingChanges"
              :loading="loading"
              :show-actions="false"
              empty-message="No hay cambios pendientes"
            >
              <template #cell-select="{ row }">
                <input
                  type="checkbox"
                  :checked="selectedChanges.has(row.id)"
                  @change="toggleChangeSelection(row.id)"
                  class="w-4 h-4 text-indigo-600 border-slate-300 rounded focus:ring-indigo-500"
                />
              </template>

              <template #cell-type="{ row }">
                <span :class="[
                  'px-2.5 py-0.5 text-xs font-bold rounded-full',
                  row.type === 'CREATE' ? 'bg-blue-100 text-blue-800' :
                  row.type === 'UPDATE' ? 'bg-amber-100 text-amber-800' :
                  'bg-red-100 text-red-800'
                ]">
                  {{ row.type === 'CREATE' ? 'Nuevo' : row.type === 'UPDATE' ? 'Modificado' : row.type }}
                </span>
              </template>

              <template #cell-preview="{ row }">
                <BaseButton
                  @click="showChangePreview(row)"
                  variant="outline"
                  size="sm"
                  class="text-indigo-600 border-indigo-200 hover:bg-indigo-50"
                >
                  <EyeIcon class="w-4 h-4 mr-1" />
                  Ver
                </BaseButton>
              </template>
            </BaseTable>
          </div>
        </div>
      </div>

      <!-- ========================================================= -->
      <!-- PESTAÑA 3: HISTORIAL DE IMPORTACIONES                     -->
      <!-- ========================================================= -->
      <div v-else class="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div class="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 class="text-base font-bold text-slate-900">Historial de Sincronizaciones e Importaciones</h2>
            <p class="text-xs text-slate-500 mt-0.5">Registro de las últimas actualizaciones de horarios</p>
          </div>
        </div>

        <BaseTable
          :columns="importHistoryColumns"
          :data="importHistory"
          :loading="historyLoading"
          :show-actions="false"
          empty-message="Todavía no hay historial de importaciones"
        >
          <template #cell-status="{ row }">
            <span :class="[
              'px-2.5 py-0.5 text-xs font-bold rounded-full',
              row.status === 'SUCCESS' || row.status === 'COMPLETED' ? 'bg-emerald-100 text-emerald-800' :
              row.status === 'PARTIAL' ? 'bg-amber-100 text-amber-800' :
              row.status === 'FAILED' ? 'bg-red-100 text-red-800' :
              row.status === 'PENDING' ? 'bg-blue-100 text-blue-800' :
              'bg-slate-100 text-slate-800'
            ]">
              {{ getHistoryStatusLabel(row.status) }}
            </span>
          </template>
        </BaseTable>
      </div>
    </div>

    <!-- Modales existentes -->
    <OverrideModal
      :show="showOverrideModal"
      :selectedEvent="selectedEvent"
      :overrideStatus="overrideStatus"
      @confirm="confirmOverride"
      @close="showOverrideModal = false"
    />

    <ChangePreviewModal
      :show="showPreviewModal"
      :selectedChange="selectedChange"
      @close="showPreviewModal = false"
    />

    <ConfirmActionModal
      :is-open="confirmDialog.open"
      :title="confirmDialog.title"
      :message="confirmDialog.message"
      :details="confirmDialog.details"
      :confirm-text="confirmDialog.confirmText"
      :variant="confirmDialog.variant"
      :loading="confirmDialog.loading"
      @confirm="executeConfirmDialog"
      @cancel="confirmDialog.open = false"
    />

    <!-- Modal Importar JSON -->
    <BaseModal
      :isOpen="showImportModal"
      @close="closeImportModal"
      title="Importar Horarios (JSON)"
      size="xl"
    >
      <div class="space-y-6">
        <div>
          <h3 class="text-base font-semibold text-slate-900 mb-3">Seleccionar Archivo JSON</h3>
          <FileUpload
            @fileCleared="clearValidation"
            @proceed="handleFileSelected"
          />
        </div>

        <div v-if="hasValidationResults" class="space-y-4">
          <div class="border-t pt-4">
            <h3 class="text-base font-semibold text-slate-900 mb-3">Resultados de Validación</h3>

            <div class="mb-4">
              <span
                v-if="validationStatus === 'valid'"
                class="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-emerald-100 text-emerald-800"
              >
                <CheckCircleIcon class="w-4 h-4 mr-1" />
                Válido - Importado correctamente
              </span>
              <span
                v-else-if="validationStatus === 'warnings'"
                class="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-amber-100 text-amber-800"
              >
                <ExclamationTriangleIcon class="w-4 h-4 mr-1" />
                Advertencias - Se puede importar con confirmación
              </span>
              <span
                v-else
                class="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-red-100 text-red-800"
              >
                <ExclamationTriangleIcon class="w-4 h-4 mr-1" />
                Errores - No se puede importar
              </span>
            </div>

            <div v-if="validationStats" class="bg-slate-50 rounded-xl p-4">
              <div class="grid grid-cols-3 gap-4 text-sm text-center">
                <div>
                  <div class="text-2xl font-bold text-slate-900">{{ validationStats.totalEvents }}</div>
                  <div class="text-slate-500">Total eventos</div>
                </div>
                <div>
                  <div class="text-2xl font-bold text-emerald-600">{{ validationStats.newEvents }}</div>
                  <div class="text-slate-500">Nuevos</div>
                </div>
                <div>
                  <div class="text-2xl font-bold text-blue-600">{{ validationStats.updatedEvents }}</div>
                  <div class="text-slate-500">Actualizaciones</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div v-if="isValidating" class="flex items-center justify-center py-6">
          <div class="animate-spin rounded-full h-7 w-7 border-b-2 border-indigo-600"></div>
          <span class="ml-3 text-sm text-slate-600">Validando archivo...</span>
        </div>

        <div v-if="isImporting" class="flex items-center justify-center py-6">
          <div class="animate-spin rounded-full h-7 w-7 border-b-2 border-emerald-600"></div>
          <span class="ml-3 text-sm text-slate-600">Importando datos...</span>
        </div>
      </div>

      <template #footer>
        <BaseButton
          @click="closeImportModal"
          variant="secondary"
          :disabled="isValidating || isImporting"
        >
          Cerrar
        </BaseButton>

        <BaseButton
          v-if="hasValidationResults && validationStatus === 'warnings'"
          @click="handleStopProcess"
          variant="secondary"
          :disabled="isValidating || isImporting"
          class="border-red-300 text-red-600 hover:bg-red-50"
        >
          Detener proceso
        </BaseButton>

        <BaseButton
          v-if="hasValidationResults && validationStatus === 'warnings'"
          @click="handleImportConfirm"
          variant="primary"
          :disabled="isValidating || isImporting"
          :loading="isImporting"
          class="bg-amber-600 hover:bg-amber-700"
        >
          Continuar a pesar de advertencias
        </BaseButton>

        <div
          v-if="hasValidationResults && validationStatus === 'valid'"
          class="inline-flex items-center gap-1.5 text-sm text-emerald-600 font-semibold"
        >
          <CheckCircleIcon class="w-4 h-4" />
          <span>Importación completada</span>
        </div>
      </template>
    </BaseModal>
  </div>
</template>
