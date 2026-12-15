<script setup lang="ts">
/**
 * ShowsView - Gestión intuitiva de espectáculos
 */
import { computed, ref, onMounted } from 'vue'
import { useShows, useNotifications } from '@/composables'
import BaseModal from '@/components/BaseModal.vue'
import ConfirmActionModal from '@/components/ConfirmActionModal.vue'
import type { Show } from '@/types'
import { apiPost, apiPut } from '@/services/api/client'
import {
  SparklesIcon,
  ArrowPathIcon,
  PlusIcon,
  EyeIcon,
  EyeSlashIcon,
  MagnifyingGlassIcon,
  XMarkIcon,
  CalendarDaysIcon,
  ClockIcon,
  PencilSquareIcon,
  TrashIcon,
  LightBulbIcon,
  NoSymbolIcon,
  ExclamationTriangleIcon,
  TicketIcon
} from '@heroicons/vue/24/outline'

const {
  shows,
  loading: showsLoading,
  deleteShow,
  fetchShows
} = useShows()

const { showSuccessToast, showErrorToast } = useNotifications()

// ==========================================
// ICONOS DISPONIBLES
// ==========================================
const AVAILABLE_ICONS = [
  { filename: '', label: 'Sin icono' },
  { filename: 'show-01.png', label: 'El Último Cantar' },
  { filename: 'show-02.png', label: 'A Pluma y Espada' },
  { filename: 'show-03.png', label: 'Allende la Mar Océana' },
  { filename: 'show-04.png', label: 'Cetrería de Reyes' },
  { filename: 'show-05.png', label: 'El Misterio de Sorbaces' },
  { filename: 'show-06.png', label: 'El Tambor de la Libertad' },
  { filename: 'night-show.png', label: 'El Sueño de Toledo' }
]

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
  'el sueno de toledo': 'night-show.png',
  'la alegría de la navidad': 'show-04.png',
  'la alegria de la navidad': 'show-04.png',
  'mercadillo de navidad': 'show-04.png'
}

const resolveShowIconFilename = (show: Pick<Show, 'name' | 'selected_icon_filename'>): string => {
  if (show.selected_icon_filename) return show.selected_icon_filename
  const key = (show.name || '').normalize('NFC').trim().toLowerCase()
  if (DEFAULT_ICON_BY_NAME[key]) return DEFAULT_ICON_BY_NAME[key]
  if (key.includes('cantar')) return 'show-01.png'
  if (key.includes('pluma') || key.includes('espada')) return 'show-02.png'
  if (key.includes('allende') || key.includes('océana') || key.includes('oceana')) return 'show-03.png'
  if (key.includes('cetrería') || key.includes('cetreria') || key.includes('navidad')) return 'show-04.png'
  if (key.includes('sorbaces')) return 'show-05.png'
  if (key.includes('tambor')) return 'show-06.png'
  if (key.includes('sueño') || key.includes('sueno') || key.includes('toledo')) return 'night-show.png'
  return ''
}

const getIconUrl = (filename?: string | null) => {
  if (!filename) return ''
  return `/assets/images/show-icons/${filename}`
}

const getShowIconUrl = (show: Pick<Show, 'name' | 'selected_icon_filename'>) => {
  const filename = resolveShowIconFilename(show)
  return filename ? `/assets/images/show-icons/${filename}` : ''
}

// ==========================================
// FILTROS Y BÚSQUEDA
// ==========================================
const searchQuery = ref('')
const visibilityFilter = ref<'all' | 'visible' | 'hidden'>('all')
const togglingId = ref<number | null>(null)
const saving = ref(false)
const deleting = ref(false)

// Modal único Crear / Editar
const showFormModal = ref(false)
const isEditMode = ref(false)
const editingShow = ref<Show | null>(null)

const form = ref({
  name: '',
  description: '',
  custom_lead_time_access_minutes: '' as string | number,
  display_order: 1,
  is_visible: true,
  selected_icon_filename: ''
})

// Modal Eliminar
const showDeleteModal = ref(false)
const deletingShow = ref<Show | null>(null)

// Modal Confirmar cambio de visibilidad ("En pantalla")
const showToggleModal = ref(false)
const togglingShow = ref<Show | null>(null)

// ==========================================
// COMPUTED
// ==========================================
const showsEnriched = computed(() => {
  const today = new Date().toISOString().split('T')[0]
  return shows.value
    .map((show) => {
      const apiTodayCount = (show as any).today_events_count
      let todayPasses = typeof apiTodayCount === 'number' ? apiTodayCount : 0
      if (todayPasses === 0) {
        if (show.current_pass && show.current_pass.event_date === today) todayPasses++
        if (
          show.next_pass &&
          show.next_pass.event_date === today &&
          (!show.current_pass || show.next_pass.start_time !== show.current_pass.start_time)
        ) {
          todayPasses++
        }
      }
      const apiTodayTimes: string[] = Array.isArray((show as any).today_pass_times)
        ? (show as any).today_pass_times
        : []
      return {
        ...show,
        todayPasses,
        todayPassTimes: apiTodayTimes
      }
    })
    .sort((a, b) => {
      const orderDiff = (a.display_order ?? 999) - (b.display_order ?? 999)
      if (orderDiff !== 0) return orderDiff
      return a.name.localeCompare(b.name, 'es')
    })
})

const filteredShows = computed(() => {
  return showsEnriched.value.filter((show) => {
    if (visibilityFilter.value === 'visible' && !show.is_visible) return false
    if (visibilityFilter.value === 'hidden' && show.is_visible) return false
    if (searchQuery.value.trim()) {
      const q = searchQuery.value.trim().toLowerCase()
      const matchName = show.name.toLowerCase().includes(q)
      const matchDesc = (show.description || '').toLowerCase().includes(q)
      if (!matchName && !matchDesc) return false
    }
    return true
  })
})

const stats = computed(() => ({
  total: shows.value.length,
  visible: shows.value.filter((s) => s.is_visible).length,
  hidden: shows.value.filter((s) => !s.is_visible).length
}))

// ==========================================
// ACCIONES
// ==========================================
const openCreateModal = () => {
  isEditMode.value = false
  editingShow.value = null
  const nextOrder = shows.value.length > 0
    ? Math.max(...shows.value.map((s) => s.display_order || 0)) + 1
    : 1
  form.value = {
    name: '',
    description: '',
    custom_lead_time_access_minutes: 30,
    display_order: nextOrder,
    is_visible: true,
    selected_icon_filename: ''
  }
  showFormModal.value = true
}

const openEditModal = (show: Show) => {
  isEditMode.value = true
  editingShow.value = show
  form.value = {
    name: show.name,
    description: show.description || '',
    custom_lead_time_access_minutes: show.custom_lead_time_access_minutes ?? '',
    display_order: show.display_order ?? 1,
    is_visible: show.is_visible,
    selected_icon_filename: resolveShowIconFilename(show)
  }
  showFormModal.value = true
}

const closeFormModal = () => {
  showFormModal.value = false
  editingShow.value = null
}

const handleSaveShow = async () => {
  if (!form.value.name.trim()) {
    showErrorToast('El nombre del espectáculo es obligatorio')
    return
  }

  saving.value = true
  const leadTimeRaw = form.value.custom_lead_time_access_minutes
  const leadTimeParsed =
    leadTimeRaw === '' || leadTimeRaw === null || leadTimeRaw === undefined
      ? null
      : Number(leadTimeRaw)

  try {
    if (isEditMode.value && editingShow.value) {
      const payload = {
        name: form.value.name.trim(),
        description: form.value.description.trim(),
        is_visible: form.value.is_visible,
        display_order: Number(form.value.display_order) || 1,
        custom_lead_time_access_minutes: Number.isFinite(leadTimeParsed) ? leadTimeParsed : null,
        selected_icon_filename: form.value.selected_icon_filename || null
      }
      await apiPut(`/api/admin/shows/${editingShow.value.id}`, payload)
      showSuccessToast(`"${payload.name}" actualizado correctamente`)
    } else {
      const payload = {
        name: form.value.name.trim(),
        description: form.value.description.trim(),
        is_visible: form.value.is_visible,
        display_order: Number(form.value.display_order) || 1,
        custom_lead_time_access_minutes: Number.isFinite(leadTimeParsed) ? leadTimeParsed : null,
        custom_lead_time_finalized_minutes: null,
        selected_icon_filename: form.value.selected_icon_filename || null
      }
      await apiPost('/api/admin/shows', payload)
      showSuccessToast(`"${payload.name}" creado correctamente`)
    }
    await fetchShows()
    closeFormModal()
  } catch (error) {
    console.error('Error guardando show:', error)
    showErrorToast(isEditMode.value ? 'Error al actualizar el espectáculo' : 'Error al crear el espectáculo')
  } finally {
    saving.value = false
  }
}

const requestToggleVisibility = (show: Show) => {
  if (togglingId.value === show.id) return
  togglingShow.value = show
  showToggleModal.value = true
}

const confirmToggleVisibility = async () => {
  if (!togglingShow.value) return
  const show = togglingShow.value
  if (togglingId.value === show.id) return
  togglingId.value = show.id
  const nextVisible = !show.is_visible
  try {
    await apiPut(`/api/admin/shows/${show.id}`, {
      name: show.name,
      description: show.description || '',
      is_visible: nextVisible,
      custom_lead_time_access_minutes: show.custom_lead_time_access_minutes ?? null,
      selected_icon_filename: show.selected_icon_filename || null
    })
    await fetchShows()
    showSuccessToast(
      nextVisible
        ? `"${show.name}" ahora es visible en pantallas`
        : `"${show.name}" ocultado de las pantallas`
    )
    showToggleModal.value = false
    togglingShow.value = null
  } catch (error) {
    console.error('Error cambiando visibilidad:', error)
    showErrorToast('No se pudo cambiar la visibilidad del espectáculo')
  } finally {
    togglingId.value = null
  }
}

const openDeleteModal = (show: Show) => {
  deletingShow.value = show
  showDeleteModal.value = true
}

const confirmDeleteShow = async () => {
  if (!deletingShow.value) return
  const target = deletingShow.value

  const eventsCount = target.current_events_count ?? 0
  if (eventsCount > 0) {
    showDeleteModal.value = false
    deletingShow.value = null
    showErrorToast(`No se puede eliminar "${target.name}" porque tiene ${eventsCount} eventos asociados. Puedes ocultarlo con el interruptor.`)
    return
  }

  deleting.value = true
  try {
    await deleteShow(target.id.toString())
    await fetchShows()
    showSuccessToast(`"${target.name}" eliminado correctamente`)
    showDeleteModal.value = false
    deletingShow.value = null
  } catch (error: any) {
    console.error('Error eliminando show:', error)
    showErrorToast(error?.details?.detail || 'No se pudo eliminar el espectáculo')
  } finally {
    deleting.value = false
  }
}

onMounted(async () => {
  await fetchShows()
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
              <SparklesIcon class="w-5 h-5" />
            </span>
            <span>Gestión de Shows</span>
          </h1>
          <p class="mt-1 text-sm text-slate-500">
            Activa o desactiva qué espectáculos se ven en las pantallas públicas, cambia su icono y configura cuándo abren puertas.
          </p>
        </div>

        <div class="flex items-center gap-2.5 shrink-0">
          <button
            @click="() => fetchShows()"
            :disabled="showsLoading"
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition disabled:opacity-50"
          >
            <ArrowPathIcon :class="['w-4 h-4', { 'animate-spin': showsLoading }]" />
            <span>Actualizar</span>
          </button>
          <button
            @click="openCreateModal"
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition"
          >
            <PlusIcon class="w-4 h-4" />
            <span>Nuevo Espectáculo</span>
          </button>
        </div>
      </div>

      <!-- KPIs compactos -->
      <div class="grid grid-cols-3 gap-3 sm:gap-4">
        <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm flex items-center gap-3.5">
          <div class="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
            <TicketIcon class="w-5 h-5" />
          </div>
          <div>
            <div class="text-2xl font-bold text-slate-900 leading-tight">{{ stats.total }}</div>
            <div class="text-xs font-medium text-slate-500">Total espectáculos</div>
          </div>
        </div>

        <div class="bg-white rounded-2xl border border-emerald-200/80 p-4 shadow-sm flex items-center gap-3.5">
          <div class="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0">
            <EyeIcon class="w-5 h-5" />
          </div>
          <div>
            <div class="text-2xl font-bold text-emerald-700 leading-tight">{{ stats.visible }}</div>
            <div class="text-xs font-medium text-slate-500">Visibles en pantallas</div>
          </div>
        </div>

        <div class="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm flex items-center gap-3.5">
          <div class="w-11 h-11 rounded-xl bg-slate-100 text-slate-500 flex items-center justify-center shrink-0">
            <EyeSlashIcon class="w-5 h-5" />
          </div>
          <div>
            <div class="text-2xl font-bold text-slate-600 leading-tight">{{ stats.hidden }}</div>
            <div class="text-xs font-medium text-slate-500">Ocultos</div>
          </div>
        </div>
      </div>

      <!-- Barra de búsqueda + filtros rápidos -->
      <div class="bg-white rounded-2xl border border-slate-200/80 p-3.5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <!-- Pills de filtro -->
        <div class="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl w-fit">
          <button
            @click="visibilityFilter = 'all'"
            :class="[
              'px-3.5 py-1.5 rounded-lg text-xs font-semibold transition',
              visibilityFilter === 'all'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            ]"
          >
            Todos ({{ stats.total }})
          </button>
          <button
            @click="visibilityFilter = 'visible'"
            :class="[
              'inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition',
              visibilityFilter === 'visible'
                ? 'bg-white text-emerald-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            ]"
          >
            <EyeIcon class="w-3.5 h-3.5" />
            <span>Visibles ({{ stats.visible }})</span>
          </button>
          <button
            @click="visibilityFilter = 'hidden'"
            :class="[
              'inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition',
              visibilityFilter === 'hidden'
                ? 'bg-white text-slate-800 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            ]"
          >
            <EyeSlashIcon class="w-3.5 h-3.5" />
            <span>Ocultos ({{ stats.hidden }})</span>
          </button>
        </div>

        <!-- Buscador -->
        <div class="relative w-full sm:w-72">
          <MagnifyingGlassIcon class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Buscar espectáculo..."
            class="w-full pl-9 pr-8 py-2 text-sm border border-slate-200 rounded-xl bg-slate-50/70 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500 transition"
          />
          <button
            v-if="searchQuery"
            @click="searchQuery = ''"
            class="absolute inset-y-0 right-2.5 flex items-center text-slate-400 hover:text-slate-600"
            title="Limpiar búsqueda"
          >
            <XMarkIcon class="w-4 h-4" />
          </button>
        </div>
      </div>

      <!-- Lista de espectáculos -->
      <div v-if="showsLoading && shows.length === 0" class="bg-white rounded-2xl border border-slate-200/80 p-12 text-center shadow-sm">
        <div class="inline-block w-8 h-8 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mb-3"></div>
        <p class="text-sm text-slate-500">Cargando espectáculos...</p>
      </div>

      <div v-else-if="filteredShows.length === 0" class="bg-white rounded-2xl border border-slate-200/80 p-12 text-center shadow-sm">
        <div class="w-12 h-12 rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto mb-3">
          <TicketIcon class="w-6 h-6" />
        </div>
        <h3 class="text-base font-semibold text-slate-800">
          {{ searchQuery || visibilityFilter !== 'all' ? 'No se encontraron espectáculos con ese filtro' : 'Todavía no hay espectáculos' }}
        </h3>
        <p class="mt-1 text-sm text-slate-500">
          {{ searchQuery || visibilityFilter !== 'all' ? 'Prueba a limpiar el buscador o cambiar el filtro.' : 'Crea tu primer espectáculo para mostrarlo en las pantallas.' }}
        </p>
        <div class="mt-4">
          <button
            v-if="searchQuery || visibilityFilter !== 'all'"
            @click="searchQuery = ''; visibilityFilter = 'all'"
            class="px-4 py-2 rounded-xl bg-slate-100 text-slate-700 text-sm font-medium hover:bg-slate-200 transition"
          >
            Ver todos los espectáculos
          </button>
          <button
            v-else
            @click="openCreateModal"
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition"
          >
            <PlusIcon class="w-4 h-4" />
            <span>Crear primer espectáculo</span>
          </button>
        </div>
      </div>

      <div v-else class="space-y-2.5">
        <div
          v-for="show in filteredShows"
          :key="show.id"
          :class="[
            'bg-white rounded-2xl border p-4 shadow-sm transition hover:shadow-md flex flex-col md:flex-row md:items-center justify-between gap-4',
            show.is_visible ? 'border-slate-200/90' : 'border-slate-200/60 bg-slate-50/60 opacity-80'
          ]"
        >
          <!-- Izquierda: Icono + Info -->
          <div class="flex items-center gap-4 min-w-0 flex-1">
            <!-- Icono -->
            <div class="w-14 h-14 rounded-xl bg-amber-50/70 border border-amber-200/70 flex items-center justify-center shrink-0 overflow-hidden">
              <img
                v-if="getShowIconUrl(show)"
                :src="getShowIconUrl(show)"
                :alt="show.name"
                class="w-11 h-11 object-contain"
              />
              <TicketIcon v-else class="w-6 h-6 text-amber-500/70" />
            </div>

            <!-- Nombre, descripción y detalles claros -->
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <span class="text-xs font-bold px-2 py-0.5 rounded-md bg-slate-100 text-slate-600">
                  #{{ show.display_order ?? 1 }}
                </span>
                <h3 class="text-base font-bold text-slate-900 truncate">
                  {{ show.name }}
                </h3>
                <span
                  v-if="show.is_visible"
                  class="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700"
                >
                  Visible
                </span>
                <span
                  v-else
                  class="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-slate-200 text-slate-600"
                >
                  Oculto
                </span>
              </div>

              <p v-if="show.description" class="text-xs text-slate-500 mt-0.5 truncate">
                {{ show.description }}
              </p>

              <!-- Etiquetas humanas -->
              <div class="flex flex-wrap items-center gap-2 mt-2">
                <span class="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-lg bg-blue-50 text-blue-700">
                  <ClockIcon class="w-3.5 h-3.5" />
                  <span v-if="show.custom_lead_time_access_minutes">
                    Abre puertas {{ show.custom_lead_time_access_minutes }} min antes
                  </span>
                  <span v-else>
                    Apertura por defecto
                  </span>
                </span>

                <span
                  :class="[
                    'inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-lg',
                    show.todayPasses > 0
                      ? 'bg-amber-50 text-amber-800'
                      : 'bg-slate-100 text-slate-500'
                  ]"
                >
                  <CalendarDaysIcon class="w-3.5 h-3.5" />
                  <span v-if="show.todayPasses > 0">
                    {{ show.todayPasses }} pase(s) hoy<template v-if="show.todayPassTimes.length > 0">: {{ show.todayPassTimes.join(' · ') }}</template>
                  </span>
                  <span v-else>
                    Sin pases hoy
                  </span>
                </span>
              </div>
            </div>
          </div>

          <!-- Derecha: Switch directo + Editar / Eliminar -->
          <div class="flex items-center justify-between md:justify-end gap-3 pt-3 md:pt-0 border-t md:border-t-0 border-slate-100 shrink-0">
            <!-- Interruptor directo de visibilidad -->
            <button
              type="button"
              @click="requestToggleVisibility(show)"
              :disabled="togglingId === show.id"
              class="flex items-center gap-2.5 px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 transition disabled:opacity-50"
              :title="show.is_visible ? 'Pulsar para ocultar en pantallas' : 'Pulsar para mostrar en pantallas'"
            >
              <span class="text-xs font-medium text-slate-700">En pantalla</span>
              <span
                :class="[
                  'relative inline-flex h-5 w-9 items-center rounded-full transition-colors',
                  show.is_visible ? 'bg-emerald-500' : 'bg-slate-300'
                ]"
              >
                <span
                  :class="[
                    'inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow transition-transform',
                    show.is_visible ? 'translate-x-4.5' : 'translate-x-1'
                  ]"
                />
              </span>
            </button>

            <div class="flex items-center gap-1.5">
              <button
                type="button"
                @click="openEditModal(show)"
                class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-indigo-200 bg-indigo-50/60 text-indigo-700 text-xs font-semibold hover:bg-indigo-100 transition"
              >
                <PencilSquareIcon class="w-3.5 h-3.5" />
                <span>Editar</span>
              </button>
              <button
                type="button"
                @click="openDeleteModal(show)"
                class="inline-flex items-center justify-center w-8 h-8 rounded-xl border border-slate-200 text-slate-400 hover:text-red-600 hover:border-red-200 hover:bg-red-50 transition"
                title="Eliminar espectáculo"
              >
                <TrashIcon class="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- Nota de ayuda -->
      <div class="bg-blue-50/70 border border-blue-200/70 rounded-2xl p-4 text-xs text-blue-900 flex items-start gap-3">
        <LightBulbIcon class="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
        <div>
          <strong class="font-semibold">Consejo rápido:</strong>
          Si solo quieres que un espectáculo deje de aparecer temporalmente en las pantallas LED, desactiva su interruptor <strong>"En pantalla"</strong> sin necesidad de eliminarlo.
        </div>
      </div>
    </div>

    <!-- Modal Crear / Editar Espectáculo -->
    <BaseModal
      :is-open="showFormModal"
      :title="isEditMode ? `Editar: ${editingShow?.name || ''}` : 'Nuevo Espectáculo'"
      size="lg"
      @close="closeFormModal"
    >
      <form @submit.prevent="handleSaveShow" class="p-5 space-y-5">
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div class="sm:col-span-2">
            <label class="block text-sm font-semibold text-slate-700 mb-1">
              Nombre del espectáculo *
            </label>
            <input
              v-model="form.name"
              type="text"
              required
              placeholder="Ej. El Último Cantar"
              class="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
            />
          </div>

          <div>
            <label class="block text-sm font-semibold text-slate-700 mb-1">
              Orden en pantalla
            </label>
            <input
              v-model.number="form.display_order"
              type="number"
              min="1"
              class="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
            />
          </div>
        </div>

        <div>
          <label class="block text-sm font-semibold text-slate-700 mb-1">
            Descripción <span class="text-slate-400 font-normal">(opcional)</span>
          </label>
          <textarea
            v-model="form.description"
            rows="2"
            placeholder="Nota breve interna sobre este espectáculo..."
            class="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
          />
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="flex items-center gap-1.5 text-sm font-semibold text-slate-700 mb-1">
              <ClockIcon class="w-4 h-4 text-slate-500" />
              <span>¿Cuántos minutos antes abre puertas?</span>
            </label>
            <input
              v-model="form.custom_lead_time_access_minutes"
              type="number"
              min="0"
              max="180"
              placeholder="Ej. 30 (vacío = valor por defecto)"
              class="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500"
            />
            <p class="mt-1 text-xs text-slate-500">
              Antes del inicio, el pase pasará automáticamente a estado <strong>ABIERTO</strong>.
            </p>
          </div>

          <div class="flex flex-col justify-center">
            <label class="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 bg-slate-50 cursor-pointer hover:bg-slate-100/70 transition">
              <input
                v-model="form.is_visible"
                type="checkbox"
                class="w-4 h-4 rounded text-indigo-600 focus:ring-indigo-500"
              />
              <div>
                <div class="text-sm font-semibold text-slate-800">Mostrar en pantallas públicas</div>
                <div class="text-xs text-slate-500">Si se desmarca, quedará oculto al público.</div>
              </div>
            </label>
          </div>
        </div>

        <!-- Selector visual de icono -->
        <div>
          <label class="block text-sm font-semibold text-slate-700 mb-2">
            Icono en pantallas públicas
          </label>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
            <button
              v-for="icon in AVAILABLE_ICONS"
              :key="icon.filename"
              type="button"
              @click="form.selected_icon_filename = icon.filename"
              :class="[
                'flex flex-col items-center justify-center p-2.5 rounded-xl border text-center transition gap-1.5',
                form.selected_icon_filename === icon.filename
                  ? 'border-indigo-500 bg-indigo-50 ring-2 ring-indigo-500/20'
                  : 'border-slate-200 bg-white hover:bg-slate-50'
              ]"
            >
              <div class="w-10 h-10 flex items-center justify-center">
                <img
                  v-if="icon.filename"
                  :src="getIconUrl(icon.filename)"
                  :alt="icon.label"
                  class="w-9 h-9 object-contain"
                />
                <NoSymbolIcon v-else class="w-5 h-5 text-slate-400" />
              </div>
              <span class="text-[11px] font-medium text-slate-700 leading-tight line-clamp-1">
                {{ icon.label }}
              </span>
            </button>
          </div>
        </div>

        <!-- Botones -->
        <div class="flex justify-end gap-2.5 pt-3 border-t border-slate-100">
          <button
            type="button"
            @click="closeFormModal"
            :disabled="saving"
            class="px-4 py-2 rounded-xl border border-slate-200 text-slate-700 text-sm font-medium hover:bg-slate-50 transition"
          >
            Cancelar
          </button>
          <button
            type="submit"
            :disabled="saving"
            class="px-5 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition disabled:opacity-50"
          >
            {{ saving ? 'Guardando...' : (isEditMode ? 'Guardar cambios' : 'Crear espectáculo') }}
          </button>
        </div>
      </form>
    </BaseModal>

    <!-- Modal Confirmación Visibilidad ("En pantalla") -->
    <ConfirmActionModal
      :is-open="showToggleModal"
      :title="togglingShow?.is_visible ? 'Ocultar espectáculo de pantallas' : 'Mostrar espectáculo en pantallas'"
      :message="togglingShow?.is_visible
        ? `¿Seguro que quieres desactivar &quot;${togglingShow?.name}&quot; de las pantallas públicas?`
        : `¿Seguro que quieres activar &quot;${togglingShow?.name}&quot; para que aparezca en las pantallas públicas?`"
      :details="togglingShow?.is_visible
        ? 'Dejará de mostrarse en los tótems LED en menos de 30 segundos. Podrás volver a activarlo cuando quieras.'
        : 'Si tiene pases programados hoy, empezará a mostrarse en las pantallas LED automáticamente.'"
      :confirm-text="togglingShow?.is_visible ? 'Sí, ocultar' : 'Sí, mostrar'"
      :variant="togglingShow?.is_visible ? 'warning' : 'success'"
      :loading="togglingId !== null"
      @confirm="confirmToggleVisibility"
      @cancel="showToggleModal = false; togglingShow = null"
    />

    <!-- Modal Confirmación Eliminar -->
    <BaseModal
      :is-open="showDeleteModal"
      title="Eliminar Espectáculo"
      size="md"
      variant="warning"
      @close="showDeleteModal = false; deletingShow = null"
    >
      <div v-if="deletingShow" class="p-5 space-y-4">
        <div class="flex items-start gap-3.5">
          <div class="w-10 h-10 rounded-full bg-red-100 text-red-600 flex items-center justify-center shrink-0">
            <ExclamationTriangleIcon class="w-5 h-5" />
          </div>
          <div>
            <p class="text-sm text-slate-800 font-medium">
              ¿Seguro que quieres eliminar <strong>"{{ deletingShow.name }}"</strong>?
            </p>
            <p v-if="(deletingShow.current_events_count ?? 0) > 0" class="mt-2 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-xl p-2.5">
              Este espectáculo tiene <strong>{{ deletingShow.current_events_count }} eventos asociados</strong> y no se podrá eliminar. Si quieres quitarlo de las pantallas, simplemente desactiva su interruptor <strong>"En pantalla"</strong>.
            </p>
            <p v-else class="mt-1 text-xs text-slate-500">
              Esta acción no se puede deshacer.
            </p>
          </div>
        </div>

        <div class="flex justify-end gap-2.5 pt-2">
          <button
            type="button"
            @click="showDeleteModal = false; deletingShow = null"
            class="px-4 py-2 rounded-xl border border-slate-200 text-slate-700 text-sm font-medium hover:bg-slate-50"
          >
            Cancelar
          </button>
          <button
            v-if="(deletingShow.current_events_count ?? 0) === 0"
            type="button"
            @click="confirmDeleteShow"
            :disabled="deleting"
            class="px-4 py-2 rounded-xl bg-red-600 text-white text-sm font-semibold hover:bg-red-700 disabled:opacity-50"
          >
            {{ deleting ? 'Eliminando...' : 'Sí, eliminar' }}
          </button>
        </div>
      </div>
    </BaseModal>
  </div>
</template>
