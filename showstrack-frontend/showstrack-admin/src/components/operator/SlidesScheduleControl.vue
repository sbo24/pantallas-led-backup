<template>
  <div class="slides-schedule-control">
    <!-- Header de control -->
    <div class="control-header">
      <div class="header-main">
        <div class="title-with-pill">
          <h3 class="control-title">Rotación de Pantallas y Diapositivas</h3>
          <span class="badge-system">ShowsTrack LED</span>
        </div>
        <p class="control-subtitle">
          Programa cuándo y cuánto tiempo se muestra cada diapositiva (horarios en iframe e imágenes).
        </p>
      </div>

      <div class="global-toggle">
        <label class="switch-label">
          <input 
            type="checkbox" 
            v-model="config.enabled" 
            class="switch-checkbox"
          />
          <span class="switch-slider"></span>
          <span class="switch-text" :class="config.enabled ? 'status-active' : 'status-paused'">
            {{ config.enabled ? 'Rotación Activa' : 'Rotación Pausada' }}
          </span>
        </label>
      </div>
    </div>

    <!-- Spinner de carga inicial -->
    <div v-if="isLoading" class="loading-state">
      <ArrowPathIcon class="w-7 h-7 text-indigo-500 animate-spin mx-auto mb-2" />
      <p>Cargando configuración de diapositivas...</p>
    </div>

    <div v-else class="control-body">
      <!-- Secuencia en vivo y pipeline -->
      <div class="sequence-panel">
        <div class="sequence-header">
          <span class="sequence-title inline-flex items-center gap-1.5">
            <ArrowPathIcon class="w-4 h-4 text-indigo-600" />
            <span>Secuencia de Emisión en Vivo</span>
          </span>
          <span class="sequence-counter inline-flex items-center gap-1.5" :class="{ 'counter-fixed': !isRotationActiveToday }">
            <template v-if="!isRotationActiveToday">
              <PauseCircleIcon class="w-4 h-4" />
              <span>Rotación Pausada (Solo Horario)</span>
            </template>
            <template v-else-if="scheduleConfig.enabled && enabledImagesCount > 0">
              <ArrowsRightLeftIcon class="w-4 h-4" />
              <span>Intercalado automático ({{ activeSequence.length }} pases)</span>
            </template>
            <template v-else-if="!scheduleConfig.enabled && enabledImagesCount > 0">
              <PhotoIcon class="w-4 h-4" />
              <span>Solo Imágenes ({{ enabledImagesCount }} activa(s))</span>
            </template>
            <template v-else>
              <ClockIcon class="w-4 h-4" />
              <span>Solo Horario (Iframe)</span>
            </template>
          </span>
        </div>

        <div v-if="!isRotationActiveToday" class="pipeline-fixed-banner inline-flex items-start gap-2">
          <PauseCircleIcon class="w-4 h-4 shrink-0 mt-0.5" />
          <span><strong>Rotación Pausada:</strong> La pantalla pública muestra únicamente el Horario (Iframe) de forma permanente. Activa <em>Rotación Activa</em> arriba para emitir las diapositivas programadas.</span>
        </div>

        <div class="sequence-pipeline">
          <template v-for="(item, idx) in activeSequence" :key="(item.id || 'seq') + '-' + idx">
            <div 
              class="pipeline-node"
              :class="{
                'node-schedule': item.type === 'schedule',
                'node-image': item.type === 'image'
              }"
            >
              <ClockIcon v-if="item.type === 'schedule'" class="w-3.5 h-3.5 shrink-0" />
              <PhotoIcon v-else class="w-3.5 h-3.5 shrink-0" />
              <span class="node-title">{{ item.title }}</span>
              <span class="node-duration">{{ item.duration_seconds }}s</span>
            </div>
            <span v-if="idx < activeSequence.length - 1" class="pipeline-arrow">→</span>
          </template>
          <div v-if="activeSequence.length === 0" class="pipeline-empty inline-flex items-center gap-2">
            <ExclamationTriangleIcon class="w-4 h-4 text-amber-600 shrink-0" />
            <span>No hay ninguna diapositiva ni horario activo. Activa el Horario (Iframe) o al menos una imagen.</span>
          </div>
        </div>
      </div>

      <!-- Tarjeta única del Horario (Iframe) -->
      <div class="section-block-label">
        <span class="inline-flex items-center gap-1.5">
          <ClockIcon class="w-4 h-4 text-indigo-600" />
          <span>Horario de Espectáculos (Iframe en Vivo)</span>
        </span>
        <span class="section-block-hint">
          {{ scheduleConfig.enabled
            ? 'Se intercala automáticamente entre cada imagen activa (sin repetirse seguido).'
            : 'Desactivado: la pantalla mostrará únicamente las imágenes activas.' }}
        </span>
      </div>

      <div
        class="item-card card-schedule"
        :class="{ 'card-disabled': !scheduleConfig.enabled }"
      >
        <!-- Miniatura / Identificador visual -->
        <div class="item-visual-column">
          <div class="schedule-visual-box" title="Iframe de Horarios en Vivo">
            <ClockIcon class="w-7 h-7 text-indigo-300" />
            <span class="schedule-pill">IFRAME VIVO</span>
          </div>
        </div>

        <!-- Configuración única del Iframe -->
        <div class="item-main-column">
          <div class="item-card-header">
            <div class="title-editor">
              <span class="type-tag tag-schedule">Horario Iframe</span>
              <input 
                type="text" 
                v-model="scheduleConfig.title" 
                class="title-input"
                placeholder="Nombre del horario..."
              />
            </div>

            <div class="item-card-actions">
              <label class="item-toggle-label">
                <input type="checkbox" v-model="scheduleConfig.enabled" class="checkbox-status" />
                <span class="status-indicator" :class="scheduleConfig.enabled ? 'is-active' : 'is-paused'">
                  {{ scheduleConfig.enabled ? 'Activo (Intercala)' : 'Desactivado (Solo Imágenes)' }}
                </span>
              </label>
            </div>
          </div>

          <div class="item-settings-grid">
            <!-- Duración en segundos -->
            <div class="setting-box duration-box">
              <label class="setting-label inline-flex items-center gap-1">
                <ClockIcon class="w-3.5 h-3.5 text-slate-400" />
                <span>Tiempo Pantalla</span>
              </label>
              <div class="input-unit-wrapper">
                <input 
                  type="number" 
                  v-model.number="scheduleConfig.duration_seconds" 
                  min="5" 
                  max="300"
                  class="number-input"
                />
                <span class="unit-text">segundos</span>
              </div>
            </div>

            <!-- Programación Horaria -->
            <div class="setting-box schedule-hours-box">
              <label class="setting-label inline-flex items-center gap-1">
                <ClockIcon class="w-3.5 h-3.5 text-slate-400" />
                <span>Horario de Emisión</span>
              </label>
              <div class="radio-options-row">
                <label class="radio-chip">
                  <input 
                    type="radio" 
                    name="mode-schedule-master" 
                    value="all_day" 
                    :checked="scheduleHoursMode === 'all_day'"
                    @change="setScheduleHoursMode('all_day')" 
                  />
                  <span>Todo el día</span>
                </label>
                <label class="radio-chip">
                  <input 
                    type="radio" 
                    name="mode-schedule-master" 
                    value="same" 
                    :checked="scheduleHoursMode === 'same'"
                    @change="setScheduleHoursMode('same')" 
                  />
                  <span>Mismo horario</span>
                </label>
                <label class="radio-chip">
                  <input 
                    type="radio" 
                    name="mode-schedule-master" 
                    value="per_day" 
                    :checked="scheduleHoursMode === 'per_day'"
                    @change="setScheduleHoursMode('per_day')" 
                  />
                  <span>Por día</span>
                </label>
              </div>

              <!-- Mismo horario para todos los días activos -->
              <div v-if="scheduleHoursMode === 'same'" class="time-range-group">
                <div class="time-input-group">
                  <span class="time-prefix">Desde</span>
                  <input type="time" v-model="scheduleConfig.start_time" class="time-picker" />
                </div>
                <span class="time-divider">➔</span>
                <div class="time-input-group">
                  <span class="time-prefix">Hasta</span>
                  <input type="time" v-model="scheduleConfig.end_time" class="time-picker" />
                </div>
              </div>

              <!-- Horario diferente por día de la semana -->
              <div v-else-if="scheduleHoursMode === 'per_day'" class="per-day-hours-list">
                <div
                  v-for="day in visibleScheduleDays"
                  :key="'hours-' + day.value"
                  class="per-day-row"
                >
                  <span class="per-day-badge">{{ day.label }}</span>
                  <div class="time-input-group">
                    <span class="time-prefix">Desde</span>
                    <input
                      type="time"
                      v-model="scheduleConfig.day_schedules![String(day.value)].start_time"
                      class="time-picker"
                    />
                  </div>
                  <span class="time-divider">➔</span>
                  <div class="time-input-group">
                    <span class="time-prefix">Hasta</span>
                    <input
                      type="time"
                      v-model="scheduleConfig.day_schedules![String(day.value)].end_time"
                      class="time-picker"
                    />
                  </div>
                </div>
              </div>
            </div>

            <!-- Días específicos de emisión -->
            <div class="setting-box schedule-days-box">
              <label class="setting-label inline-flex items-center gap-1">
                <CalendarDaysIcon class="w-3.5 h-3.5 text-slate-400" />
                <span>Días de Emisión</span>
              </label>
              <div class="radio-options-row">
                <label class="radio-chip">
                  <input 
                    type="radio" 
                    name="days-mode-schedule-master" 
                    value="all" 
                    v-model="scheduleConfig.days_mode" 
                  />
                  <span>Todos los días</span>
                </label>
                <label class="radio-chip">
                  <input 
                    type="radio" 
                    name="days-mode-schedule-master" 
                    value="weekdays" 
                    v-model="scheduleConfig.days_mode" 
                  />
                  <span>Días de semana</span>
                </label>
                <label class="radio-chip">
                  <input 
                    type="radio" 
                    name="days-mode-schedule-master" 
                    value="dates" 
                    v-model="scheduleConfig.days_mode" 
                  />
                  <span>Fechas</span>
                </label>
              </div>

              <div v-if="scheduleConfig.days_mode === 'weekdays'" class="weekdays-strip">
                <button
                  v-for="day in WEEKDAYS"
                  :key="'sched-' + day.value"
                  type="button"
                  class="day-btn"
                  :class="{ selected: isDayActive(scheduleConfig, day.value) }"
                  @click="toggleDay(scheduleConfig, day.value)"
                >
                  {{ day.label }}
                </button>
              </div>

              <div v-if="scheduleConfig.days_mode === 'dates'" class="date-range-group">
                <div class="date-input-group">
                  <span class="date-prefix">Desde</span>
                  <input type="date" v-model="scheduleConfig.start_date" class="date-picker" />
                </div>
                <span class="time-divider">➔</span>
                <div class="date-input-group">
                  <span class="date-prefix">Hasta</span>
                  <input type="date" v-model="scheduleConfig.end_date" class="date-picker" />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Barra de herramientas para imágenes -->
      <div class="action-toolbar">
        <div class="toolbar-left">
          <button 
            type="button" 
            @click="triggerFileUpload" 
            class="btn-action btn-upload inline-flex items-center gap-1.5"
            :disabled="isUploading"
          >
            <ArrowPathIcon v-if="isUploading" class="w-4 h-4 animate-spin" />
            <ArrowUpTrayIcon v-else class="w-4 h-4" />
            <span>{{ isUploading ? 'Subiendo...' : 'Subir Nueva Imagen' }}</span>
          </button>
          <input 
            type="file" 
            ref="fileInputRef"
            accept="image/png, image/jpeg, image/webp" 
            @change="onFileSelected"
            style="display: none;" 
          />

          <button
            type="button"
            @click="exportPlanPDF"
            class="btn-action btn-export-pdf inline-flex items-center gap-1.5"
            title="Generar informe visual en PDF con miniaturas de las imágenes y toda la programación"
          >
            <DocumentArrowDownIcon class="w-4 h-4" />
            <span>Exportar PDF</span>
          </button>

          <button
            type="button"
            @click="exportPlanCSV"
            class="btn-action btn-export-csv inline-flex items-center gap-1.5"
            title="Descargar el plan de rotación completo en formato CSV compatible con Excel"
          >
            <TableCellsIcon class="w-4 h-4" />
            <span>Excel (CSV)</span>
          </button>
        </div>

        <div class="toolbar-right">
          <span class="item-count-label">{{ imageItems.length }} imagen(es) programada(s)</span>
        </div>
      </div>

      <!-- Lista ordenada de imágenes -->
      <div class="items-list">
        <div 
          v-for="(item, index) in imageItems" 
          :key="item.id || index"
          class="item-card card-image"
          :class="{ 'card-disabled': !item.enabled }"
        >
          <!-- Controles de Reordenación (Subir / Bajar) -->
          <div class="reorder-column">
            <button 
              type="button" 
              class="btn-reorder btn-up" 
              :disabled="index === 0"
              @click="moveUp(index)"
              title="Mover arriba"
            >
              ▲
            </button>
            <span class="order-number">#{{ index + 1 }}</span>
            <button 
              type="button" 
              class="btn-reorder btn-down" 
              :disabled="index === imageItems.length - 1"
              @click="moveDown(index)"
              title="Mover abajo"
            >
              ▼
            </button>
          </div>

          <!-- Miniatura -->
          <div class="item-visual-column">
            <div 
              class="image-visual-box"
              @click="openImagePreview(item)"
              title="Clic para ampliar imagen"
            >
              <img :src="item.image_url" :alt="item.title" class="thumbnail-img" />
              <div class="zoom-overlay">
                <MagnifyingGlassPlusIcon class="w-5 h-5 text-white" />
              </div>
            </div>
          </div>

          <!-- Contenido y configuración de la imagen -->
          <div class="item-main-column">
            <div class="item-card-header">
              <div class="title-editor">
                <span class="type-tag tag-image">Imagen</span>
                <input 
                  type="text" 
                  v-model="item.title" 
                  class="title-input"
                  placeholder="Nombre de la diapositiva..."
                />
              </div>

              <div class="item-card-actions">
                <label class="item-toggle-label">
                  <input type="checkbox" v-model="item.enabled" class="checkbox-status" />
                  <span class="status-indicator" :class="item.enabled ? 'is-active' : 'is-paused'">
                    {{ item.enabled ? 'Activa' : 'Pausada' }}
                  </span>
                </label>

                <button 
                  type="button"
                  class="btn-delete inline-flex items-center justify-center"
                  @click="removeItem(index)"
                  title="Eliminar esta imagen de la rotación"
                >
                  <TrashIcon class="w-4 h-4" />
                </button>
              </div>
            </div>

            <!-- Grilla de Ajustes de Tiempo, Horas y Días -->
            <div class="item-settings-grid">
              <!-- Duración en segundos -->
              <div class="setting-box duration-box">
                <label class="setting-label inline-flex items-center gap-1">
                  <ClockIcon class="w-3.5 h-3.5 text-slate-400" />
                  <span>Tiempo Pantalla</span>
                </label>
                <div class="input-unit-wrapper">
                  <input 
                    type="number" 
                    v-model.number="item.duration_seconds" 
                    min="5" 
                    max="300"
                    class="number-input"
                  />
                  <span class="unit-text">segundos</span>
                </div>
              </div>

              <!-- Programación Horaria (Disponible para Iframe e Imágenes) -->
              <div class="setting-box schedule-hours-box">
                <label class="setting-label inline-flex items-center gap-1">
                  <ClockIcon class="w-3.5 h-3.5 text-slate-400" />
                  <span>Horario de Emisión</span>
                </label>
                <div class="radio-options-row">
                  <label class="radio-chip">
                    <input 
                      type="radio" 
                      :name="'mode-' + item.id" 
                      :value="true" 
                      v-model="item.all_day" 
                    />
                    <span>Todo el día</span>
                  </label>
                  <label class="radio-chip">
                    <input 
                      type="radio" 
                      :name="'mode-' + item.id" 
                      :value="false" 
                      v-model="item.all_day" 
                    />
                    <span>Horas específicas</span>
                  </label>
                </div>

                <!-- Rango Horario Desde / Hasta -->
                <div v-if="!item.all_day" class="time-range-group">
                  <div class="time-input-group">
                    <span class="time-prefix">Desde</span>
                    <input type="time" v-model="item.start_time" class="time-picker" />
                  </div>
                  <span class="time-divider">➔</span>
                  <div class="time-input-group">
                    <span class="time-prefix">Hasta</span>
                    <input type="time" v-model="item.end_time" class="time-picker" />
                  </div>
                </div>
              </div>

              <!-- Días específicos de emisión (Disponible para Iframe e Imágenes) -->
              <div class="setting-box schedule-days-box">
                <label class="setting-label inline-flex items-center gap-1">
                  <CalendarDaysIcon class="w-3.5 h-3.5 text-slate-400" />
                  <span>Días de Emisión</span>
                </label>
                <div class="radio-options-row">
                  <label class="radio-chip">
                    <input 
                      type="radio" 
                      :name="'days-mode-' + item.id" 
                      value="all" 
                      v-model="item.days_mode" 
                    />
                    <span>Todos los días</span>
                  </label>
                  <label class="radio-chip">
                    <input 
                      type="radio" 
                      :name="'days-mode-' + item.id" 
                      value="weekdays" 
                      v-model="item.days_mode" 
                    />
                    <span>Días de semana</span>
                  </label>
                  <label class="radio-chip">
                    <input 
                      type="radio" 
                      :name="'days-mode-' + item.id" 
                      value="dates" 
                      v-model="item.days_mode" 
                    />
                    <span>Fechas</span>
                  </label>
                </div>

                <!-- Selector de días de la semana (Lun, Mar, Mié, Jue, Vie, Sáb, Dom) -->
                <div v-if="item.days_mode === 'weekdays'" class="weekdays-strip">
                  <button
                    v-for="day in WEEKDAYS"
                    :key="day.value"
                    type="button"
                    class="day-btn"
                    :class="{ selected: isDayActive(item, day.value) }"
                    @click="toggleDay(item, day.value)"
                  >
                    {{ day.label }}
                  </button>
                </div>

                <!-- Selector de rango de fechas -->
                <div v-if="item.days_mode === 'dates'" class="date-range-group">
                  <div class="date-input-group">
                    <span class="date-prefix">Desde</span>
                    <input type="date" v-model="item.start_date" class="date-picker" />
                  </div>
                  <span class="time-divider">➔</span>
                  <div class="date-input-group">
                    <span class="date-prefix">Hasta</span>
                    <input type="date" v-model="item.end_date" class="date-picker" />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Barra de acciones inferiores fijas -->
      <div class="control-footer">
        <a 
          href="http://172.26.131.240:8081/" 
          target="_blank" 
          rel="noopener noreferrer" 
          class="btn-live-preview inline-flex items-center gap-1.5"
        >
          <EyeIcon class="w-4 h-4" />
          <span>Ver Pantallas Públicas en Vivo</span>
        </a>

        <button 
          @click="requestSaveConfiguration" 
          :disabled="isSaving" 
          class="btn-save-master inline-flex items-center gap-1.5"
        >
          <ArrowPathIcon v-if="isSaving" class="w-4 h-4 animate-spin" />
          <BookmarkSquareIcon v-else class="w-4 h-4" />
          <span>{{ isSaving ? 'Guardando cambios...' : 'Guardar Toda la Programación' }}</span>
        </button>
      </div>
    </div>

    <!-- Modal de vista previa de imagen en grande -->
    <div v-if="previewModalOpen" class="modal-backdrop" @click="closeImagePreview">
      <div class="modal-card" @click.stop>
        <div class="modal-header">
          <h4 class="modal-title">{{ previewModalTitle }}</h4>
          <button type="button" class="btn-close-modal" @click="closeImagePreview">
            <XMarkIcon class="w-4 h-4" />
          </button>
        </div>
        <div class="modal-body">
          <img :src="previewModalUrl" :alt="previewModalTitle" class="modal-img-full" />
        </div>
      </div>
    </div>
    <!-- Modal de confirmación de acciones críticas -->
    <ConfirmActionModal
      :is-open="confirmState.open"
      :title="confirmState.title"
      :message="confirmState.message"
      :details="confirmState.details"
      :confirm-text="confirmState.confirmText"
      :variant="confirmState.variant"
      :loading="isSaving"
      @confirm="executeConfirmAction"
      @cancel="confirmState.open = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useNotifications } from '@/composables'
import { useAuthStore } from '@/stores/auth'
import { getApiBaseUrl } from '@/utils/api'
import ConfirmActionModal from '@/components/ConfirmActionModal.vue'
import {
  ArrowPathIcon,
  PauseCircleIcon,
  ArrowsRightLeftIcon,
  PhotoIcon,
  ClockIcon,
  ExclamationTriangleIcon,
  CalendarDaysIcon,
  ArrowUpTrayIcon,
  DocumentArrowDownIcon,
  TableCellsIcon,
  MagnifyingGlassPlusIcon,
  TrashIcon,
  EyeIcon,
  BookmarkSquareIcon,
  XMarkIcon
} from '@heroicons/vue/24/outline'

export interface DayTimeRange {
  start_time: string
  end_time: string
}

export interface RotationItem {
  id: string
  type: 'schedule' | 'image'
  title: string
  image_url?: string
  duration_seconds: number
  enabled: boolean
  all_day: boolean
  per_day_hours?: boolean
  day_schedules?: Record<string, DayTimeRange>
  start_time?: string
  end_time?: string
  days_mode?: 'all' | 'weekdays' | 'dates'
  active_days?: number[] // 1=Lun, 2=Mar, 3=Mié, 4=Jue, 5=Vie, 6=Sáb, 0=Dom
  start_date?: string
  end_date?: string
}

export interface SlidesConfig {
  enabled: boolean
  rotation_days_mode?: 'always' | 'specific_days' | 'disabled'
  rotation_active_days?: number[]
  rotation_all_day?: boolean
  rotation_start_time?: string
  rotation_end_time?: string
  items: RotationItem[]
  schedule_slide?: {
    title: string
    duration_seconds: number
    enabled: boolean
  }
  slides?: RotationItem[]
}

const { showSuccessToast, showErrorToast } = useNotifications()
const authStore = useAuthStore()

const isLoading = ref(true)
const isSaving = ref(false)
const isUploading = ref(false)
const fileInputRef = ref<HTMLInputElement | null>(null)

// Modal de previsualización
const previewModalOpen = ref(false)
const previewModalUrl = ref('')
const previewModalTitle = ref('')

const openImagePreview = (item: RotationItem) => {
  if (item.image_url) {
    previewModalUrl.value = item.image_url
    previewModalTitle.value = item.title
    previewModalOpen.value = true
  }
}

const closeImagePreview = () => {
  previewModalOpen.value = false
}

const WEEKDAYS = [
  { label: 'Lun', value: 1 },
  { label: 'Mar', value: 2 },
  { label: 'Mié', value: 3 },
  { label: 'Jue', value: 4 },
  { label: 'Vie', value: 5 },
  { label: 'Sáb', value: 6 },
  { label: 'Dom', value: 0 }
]

const isDayActive = (item: RotationItem, dayValue: number): boolean => {
  if (!Array.isArray(item.active_days)) return true
  return item.active_days.includes(dayValue)
}

const toggleDay = (item: RotationItem, dayValue: number) => {
  if (!Array.isArray(item.active_days)) {
    item.active_days = [1, 2, 3, 4, 5, 6, 0]
  }
  const idx = item.active_days.indexOf(dayValue)
  if (idx > -1) {
    if (item.active_days.length > 1) {
      item.active_days.splice(idx, 1)
    }
  } else {
    item.active_days.push(dayValue)
    item.active_days.sort((a, b) => {
      const orderA = a === 0 ? 7 : a
      const orderB = b === 0 ? 7 : b
      return orderA - orderB
    })
  }
}

const isRotationActiveToday = computed(() => config.value.enabled)

const config = ref<SlidesConfig>({
  enabled: true,
  rotation_days_mode: 'always',
  rotation_active_days: [1, 2, 3, 4, 5, 6, 0],
  rotation_all_day: true,
  rotation_start_time: '18:00',
  rotation_end_time: '23:00',
  items: [
    {
      id: 'schedule_1',
      type: 'schedule',
      title: 'Horarios de Espectáculos (Iframe)',
      duration_seconds: 30,
      enabled: true,
      all_day: true,
      days_mode: 'all',
      active_days: [1, 2, 3, 4, 5, 6, 0]
    },
    {
      id: 'sueno_2000',
      type: 'image',
      title: 'El Sueño de Toledo - 20:00H',
      image_url: '/assets/images/slides/sueno-toledo-2000.jpg',
      duration_seconds: 15,
      enabled: true,
      all_day: false,
      start_time: '10:00',
      end_time: '20:00',
      days_mode: 'all',
      active_days: [1, 2, 3, 4, 5, 6, 0]
    },
    {
      id: 'schedule_2',
      type: 'schedule',
      title: 'Horarios de Espectáculos (Iframe)',
      duration_seconds: 30,
      enabled: true,
      all_day: true,
      days_mode: 'all',
      active_days: [1, 2, 3, 4, 5, 6, 0]
    },
    {
      id: 'sueno_2230',
      type: 'image',
      title: 'El Sueño de Toledo - 22:30H',
      image_url: '/assets/images/slides/sueno-toledo-2230.jpg',
      duration_seconds: 15,
      enabled: true,
      all_day: false,
      start_time: '18:00',
      end_time: '22:30',
      days_mode: 'all',
      active_days: [1, 2, 3, 4, 5, 6, 0]
    },
    {
      id: 'schedule_3',
      type: 'schedule',
      title: 'Horarios de Espectáculos (Iframe)',
      duration_seconds: 30,
      enabled: true,
      all_day: true,
      days_mode: 'all',
      active_days: [1, 2, 3, 4, 5, 6, 0]
    },
    {
      id: 'musica_directo',
      type: 'image',
      title: 'Música en Directo',
      image_url: '/assets/images/slides/musica-en-directo.jpg',
      duration_seconds: 15,
      enabled: true,
      all_day: true,
      start_time: '10:00',
      end_time: '23:00',
      days_mode: 'all',
      active_days: [1, 2, 3, 4, 5, 6, 0]
    }
  ]
})

// Construye el mapa de horarios por día (1=Lun..6=Sáb, 0=Dom)
const createDefaultDaySchedules = (
  fallbackStart = '08:00',
  fallbackEnd = '20:00',
  existing?: Record<string, Partial<DayTimeRange>>
): Record<string, DayTimeRange> => {
  const map: Record<string, DayTimeRange> = {}
  for (const d of WEEKDAYS) {
    const key = String(d.value)
    map[key] = {
      start_time: existing?.[key]?.start_time || fallbackStart,
      end_time: existing?.[key]?.end_time || fallbackEnd
    }
  }
  return map
}

// Configuración única del Iframe de Horarios
const createDefaultSchedule = (): RotationItem => ({
  id: 'schedule_master',
  type: 'schedule',
  title: 'Horarios de Espectáculos (Iframe)',
  duration_seconds: 30,
  enabled: true,
  all_day: true,
  per_day_hours: false,
  day_schedules: createDefaultDaySchedules('08:00', '20:00'),
  start_time: '08:00',
  end_time: '20:00',
  days_mode: 'all',
  active_days: [1, 2, 3, 4, 5, 6, 0],
  start_date: '',
  end_date: ''
})

const scheduleConfig = ref<RotationItem>(createDefaultSchedule())
const imageItems = ref<RotationItem[]>([])

const scheduleHoursMode = computed<'all_day' | 'same' | 'per_day'>(() => {
  if (scheduleConfig.value.all_day) return 'all_day'
  return scheduleConfig.value.per_day_hours ? 'per_day' : 'same'
})

const setScheduleHoursMode = (mode: 'all_day' | 'same' | 'per_day') => {
  if (mode === 'all_day') {
    scheduleConfig.value.all_day = true
    scheduleConfig.value.per_day_hours = false
  } else if (mode === 'same') {
    scheduleConfig.value.all_day = false
    scheduleConfig.value.per_day_hours = false
  } else {
    scheduleConfig.value.all_day = false
    scheduleConfig.value.per_day_hours = true
    scheduleConfig.value.day_schedules = createDefaultDaySchedules(
      scheduleConfig.value.start_time || '08:00',
      scheduleConfig.value.end_time || '20:00',
      scheduleConfig.value.day_schedules
    )
  }
}

const visibleScheduleDays = computed(() => {
  if (scheduleConfig.value.days_mode === 'weekdays') {
    const active = scheduleConfig.value.active_days || []
    return WEEKDAYS.filter(d => active.includes(d.value))
  }
  return WEEKDAYS
})

const enabledImagesCount = computed(() => imageItems.value.filter(i => i.enabled).length)

// Genera la lista intercalada final para el rotador (Iframe -> Img1 -> Iframe -> Img2... o Solo Imágenes)
const buildInterleavedItems = (onlyEnabled = false): RotationItem[] => {
  const imgs = onlyEnabled ? imageItems.value.filter(i => i.enabled) : imageItems.value

  if (!scheduleConfig.value.enabled) {
    return imgs.map(img => ({ ...img }))
  }

  if (imgs.length === 0) {
    return [{ ...scheduleConfig.value, id: 'schedule_1', type: 'schedule' }]
  }

  const result: RotationItem[] = []
  imgs.forEach((img, idx) => {
    result.push({
      ...scheduleConfig.value,
      id: `schedule_${idx + 1}`,
      type: 'schedule'
    })
    result.push({ ...img })
  })
  return result
}

// Secuencia activa en tiempo real
const activeSequence = computed(() => {
  if (!isRotationActiveToday.value) {
    return [
      {
        id: 'fixed_schedule_today',
        type: 'schedule' as const,
        title: 'Horarios de Espectáculos (Iframe Solo)',
        duration_seconds: scheduleConfig.value.duration_seconds || 30,
        enabled: true,
        all_day: true
      }
    ]
  }
  return buildInterleavedItems(true)
})

// Mover imagen arriba
const moveUp = (index: number) => {
  if (index <= 0) return
  const items = [...imageItems.value]
  const temp = items[index]
  items[index] = items[index - 1]
  items[index - 1] = temp
  imageItems.value = items
}

// Mover imagen abajo
const moveDown = (index: number) => {
  if (index >= imageItems.value.length - 1) return
  const items = [...imageItems.value]
  const temp = items[index]
  items[index] = items[index + 1]
  items[index + 1] = temp
  imageItems.value = items
}

// Disparar selector de archivos
const triggerFileUpload = () => {
  if (fileInputRef.value) {
    fileInputRef.value.value = ''
    fileInputRef.value.click()
  }
}

// Al seleccionar archivo de imagen
const onFileSelected = async (event: Event) => {
  const target = event.target as HTMLInputElement
  if (!target.files || target.files.length === 0) return

  const file = target.files[0]
  const formData = new FormData()
  formData.append('file', file)

  isUploading.value = true
  try {
    const token = authStore.tokens?.accessToken
    const headers: Record<string, string> = {}
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }

    const response = await fetch(`${getApiBaseUrl()}/api/admin/config/slides/upload`, {
      method: 'POST',
      headers,
      body: formData
    })

    if (!response.ok) {
      const err = await response.json()
      throw new Error(err.detail || 'Error al subir imagen')
    }

    const result = await response.json()
    if (result.success && result.image_url) {
      const cleanName = file.name
        .replace(/\.[^/.]+$/, '')
        .replace(/[_-]/g, ' ')
        .trim()
      const capitalized = cleanName.charAt(0).toUpperCase() + cleanName.slice(1)

      const newSlide: RotationItem = {
        id: `slide_${Date.now()}`,
        type: 'image',
        title: capitalized || 'Nueva Diapositiva',
        image_url: result.image_url,
        duration_seconds: 15,
        enabled: true,
        all_day: true,
        days_mode: 'all',
        active_days: [1, 2, 3, 4, 5, 6, 0]
      }

      imageItems.value.push(newSlide)
      showSuccessToast(`✅ Imagen subida: ${capitalized}`)
    }
  } catch (error: any) {
    console.error('[SlidesScheduleControl] Error subiendo imagen:', error)
    showErrorToast(error.message || 'Error al subir imagen')
  } finally {
    isUploading.value = false
  }
}

// Modal de confirmación para eliminar imagen o guardar programación
const confirmState = ref({
  open: false,
  title: '',
  message: '',
  details: '',
  confirmText: 'Confirmar',
  variant: 'warning' as 'danger' | 'warning' | 'info' | 'success',
  onConfirm: null as null | (() => void | Promise<void>)
})

const executeConfirmAction = async () => {
  const fn = confirmState.value.onConfirm
  if (!fn) {
    confirmState.value.open = false
    return
  }
  await fn()
  confirmState.value.open = false
}

// Eliminar una imagen de la rotación (con confirmación)
const removeItem = (index: number) => {
  const item = imageItems.value[index]
  if (!item) return
  confirmState.value = {
    open: true,
    title: 'Eliminar imagen de la rotación',
    message: `¿Seguro que quieres quitar "${item.title || 'esta imagen'}" de la rotación?`,
    details: 'Recuerda pulsar "Guardar Toda la Programación" después si deseas aplicar el cambio en las pantallas públicas.',
    confirmText: 'Sí, eliminar',
    variant: 'danger',
    onConfirm: () => {
      imageItems.value.splice(index, 1)
      showSuccessToast(`Eliminado: ${item.title}`)
    }
  }
}

const requestSaveConfiguration = () => {
  confirmState.value = {
    open: true,
    title: 'Guardar programación de pantallas',
    message: config.value.enabled
      ? '¿Aplicar esta programación de rotación e imágenes en todas las pantallas públicas?'
      : 'La rotación está PAUSADA. ¿Guardar así (solo se verá el horario en pantalla)?',
    details: `Horario Iframe: ${scheduleConfig.value.enabled ? 'Activo' : 'Desactivado'} · Imágenes activas: ${enabledImagesCount.value} de ${imageItems.value.length}.`,
    confirmText: 'Sí, guardar y aplicar',
    variant: config.value.enabled ? 'info' : 'warning',
    onConfirm: async () => {
      await saveConfiguration()
    }
  }
}

// Formatear días de la semana legibles para exportación
const formatWeekdaysForExport = (days?: number[]): string => {
  if (!Array.isArray(days) || days.length === 0) return 'Todos'
  if (days.length === 7) return 'Lun, Mar, Mié, Jue, Vie, Sáb, Dom'
  const labelMap: Record<number, string> = {
    1: 'Lun',
    2: 'Mar',
    3: 'Mié',
    4: 'Jue',
    5: 'Vie',
    6: 'Sáb',
    0: 'Dom'
  }
  return [...days]
    .sort((a, b) => (a === 0 ? 7 : a) - (b === 0 ? 7 : b))
    .map(d => labelMap[d] ?? String(d))
    .join(', ')
}

const escapeCsvCell = (val: unknown): string => {
  const str = String(val ?? '')
  if (str.includes(';') || str.includes('"') || str.includes('\n')) {
    return `"${str.replace(/"/g, '""')}"`
  }
  return str
}

const triggerDownload = (content: string, filename: string, mimeType: string) => {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

const getExportDateStamp = (): string => {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

// Exportar plan completo en CSV (compatible con Excel en español)
const exportPlanCSV = () => {
  const headers = [
    'Orden',
    'Tipo',
    'Título',
    'Estado',
    'Duración (s)',
    'Modo Horario',
    'Hora Inicio',
    'Hora Fin',
    'Modo Días',
    'Días de Semana',
    'Fecha Inicio',
    'Fecha Fin',
    'URL Imagen'
  ]

  const formatRow = (order: string, item: RotationItem) => {
    const isPerDay = !item.all_day && item.per_day_hours && item.day_schedules
    const modeHours = item.all_day
      ? 'Todo el día'
      : isPerDay
      ? 'Horario por día'
      : 'Horas específicas'
    const modeDays =
      item.days_mode === 'weekdays'
        ? 'Días de semana'
        : item.days_mode === 'dates'
        ? 'Rango de fechas'
        : 'Todos los días'

    const perDaySummary = isPerDay
      ? WEEKDAYS
          .filter(d => item.days_mode !== 'weekdays' || isDayActive(item, d.value))
          .map(d => {
            const ds = item.day_schedules?.[String(d.value)]
            return `${d.label}: ${ds?.start_time || item.start_time || '08:00'}-${ds?.end_time || item.end_time || '20:00'}`
          })
          .join(' | ')
      : ''

    return [
      order,
      item.type === 'schedule' ? 'Horario Iframe' : 'Imagen',
      item.title || '',
      item.enabled ? 'Activa' : 'Pausada',
      item.duration_seconds ?? 15,
      modeHours,
      item.all_day ? '' : (isPerDay ? perDaySummary : (item.start_time || '')),
      item.all_day ? '' : (isPerDay ? '' : (item.end_time || '')),
      modeDays,
      item.days_mode === 'weekdays' ? formatWeekdaysForExport(item.active_days) : (item.days_mode === 'all' ? 'Todos' : ''),
      item.days_mode === 'dates' ? (item.start_date || '') : '',
      item.days_mode === 'dates' ? (item.end_date || '') : '',
      item.image_url || ''
    ].map(escapeCsvCell).join(';')
  }

  const lines: string[] = [
    `Rotación Global;${config.value.enabled ? 'Activa' : 'Pausada'};Exportado;${new Date().toLocaleString('es-ES')}`,
    '',
    headers.map(escapeCsvCell).join(';'),
    formatRow('IFRAME', scheduleConfig.value),
    ...imageItems.value.map((img, idx) => formatRow(`#${idx + 1}`, img))
  ]

  // UTF-8 BOM para que Excel respete acentos y eñes
  const csvContent = '\uFEFF' + lines.join('\r\n')
  triggerDownload(csvContent, `plan-rotacion-imagenes_${getExportDateStamp()}.csv`, 'text/csv;charset=utf-8;')
  showSuccessToast('📊 Plan de rotación exportado en Excel (CSV)')
}

const escapeHtml = (val: unknown): string => {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

const resolveAbsoluteImageUrl = (url?: string): string => {
  if (!url) return ''
  if (/^https?:\/\//i.test(url)) return url
  return `${window.location.origin}${url.startsWith('/') ? '' : '/'}${url}`
}

// Exportar informe visual en PDF con miniaturas, programación de rotación y Plan de Pantallas VNNOX
const exportPlanPDF = async () => {
  const printWindow = window.open('', '_blank', 'width=1024,height=768')
  if (!printWindow) {
    showErrorToast('El navegador bloqueó la ventana emergente. Permite pop-ups para exportar el PDF.')
    return
  }

  // Cargar en paralelo el Plan de Pantallas VNNOX (próximos 14 días) para incluirlo en el PDF
  let vnnoxDays: any[] = []
  let vnnoxPlan: any = null
  let vnnoxPlayersMap: Record<string, string> = {}
  try {
    const token = authStore.tokens?.accessToken
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    if (token) headers['Authorization'] = `Bearer ${token}`

    const [previewResp, playersResp] = await Promise.all([
      fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-preview`, { headers }),
      fetch(`${getApiBaseUrl()}/api/admin/vnnox/players`, { headers })
    ])
    if (previewResp.ok) {
      const pData = await previewResp.json()
      vnnoxDays = pData.days || []
      vnnoxPlan = pData.plan || null
    }
    if (playersResp.ok) {
      const plData = await playersResp.json()
      for (const pl of plData.players || []) {
        vnnoxPlayersMap[pl.player_id] = pl.name
      }
    }
  } catch (err) {
    console.warn('[SlidesScheduleControl] No se pudo adjuntar Plan VNNOX al PDF:', err)
  }

  const nowStr = new Date().toLocaleString('es-ES', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
  const docTitle = `Plan_Rotacion_Imagenes_${getExportDateStamp()}`

  const renderDaysBadges = (item: RotationItem): string => {
    if (item.days_mode === 'dates') {
      const from = item.start_date || '—'
      const to = item.end_date || '—'
      return `<span class="meta-pill pill-blue">📅 Fechas: ${escapeHtml(from)} ➔ ${escapeHtml(to)}</span>`
    }
    if (item.days_mode === 'weekdays') {
      const chips = WEEKDAYS.map(d => {
        const active = isDayActive(item, d.value)
        return `<span class="day-chip ${active ? 'day-on' : 'day-off'}">${d.label}</span>`
      }).join('')
      return `<div class="days-row">${chips}</div>`
    }
    return `<span class="meta-pill pill-green">📅 Todos los días</span>`
  }

  const renderHoursInfo = (item: RotationItem): string => {
    if (item.all_day) {
      return `<span class="meta-pill pill-green">⏰ Todo el día</span>`
    }
    if (item.per_day_hours && item.day_schedules) {
      const targetDays = item.days_mode === 'weekdays'
        ? WEEKDAYS.filter(d => isDayActive(item, d.value))
        : WEEKDAYS
      const itemsHtml = targetDays
        .map(d => {
          const ds = item.day_schedules?.[String(d.value)]
          return `<span class="meta-pill pill-amber" style="margin:1px 3px 1px 0;"><strong>${d.label}:</strong> ${escapeHtml(ds?.start_time || '--:--')}–${escapeHtml(ds?.end_time || '--:--')}</span>`
        })
        .join('')
      return `<div style="display:flex;flex-wrap:wrap;gap:2px;">${itemsHtml}</div>`
    }
    return `<span class="meta-pill pill-amber">⏰ ${escapeHtml(item.start_time || '--:--')} ➔ ${escapeHtml(item.end_time || '--:--')}</span>`
  }

  const renderCard = (item: RotationItem, labelOrder: string): string => {
    const isSchedule = item.type === 'schedule'
    const visualHtml = isSchedule
      ? `<div class="thumb-schedule"><div class="thumb-icon">🕒</div><div class="thumb-tag">IFRAME VIVO</div></div>`
      : `<img class="thumb-img" src="${escapeHtml(resolveAbsoluteImageUrl(item.image_url))}" alt="${escapeHtml(item.title)}" />`

    return `
      <div class="slide-card ${isSchedule ? 'card-schedule' : 'card-image'} ${!item.enabled ? 'card-paused' : ''}">
        <div class="card-order">${escapeHtml(labelOrder)}</div>
        <div class="card-thumb">${visualHtml}</div>
        <div class="card-body">
          <div class="card-top">
            <div class="card-title-group">
              <span class="type-badge ${isSchedule ? 'tb-schedule' : 'tb-image'}">${isSchedule ? 'Horario Iframe' : 'Imagen'}</span>
              <span class="card-title">${escapeHtml(item.title || 'Sin título')}</span>
            </div>
            <span class="status-badge ${item.enabled ? 'sb-on' : 'sb-off'}">${item.enabled ? '✔ Activa' : '⏸ Pausada'}</span>
          </div>
          <div class="card-details">
            <div class="detail-col">
              <div class="detail-label">Tiempo Pantalla</div>
              <div class="detail-val">⏱️ <strong>${item.duration_seconds ?? 15} segundos</strong></div>
            </div>
            <div class="detail-col">
              <div class="detail-label">Horario de Emisión</div>
              <div class="detail-val">${renderHoursInfo(item)}</div>
            </div>
            <div class="detail-col detail-days">
              <div class="detail-label">Días de Emisión</div>
              <div class="detail-val">${renderDaysBadges(item)}</div>
            </div>
          </div>
        </div>
      </div>
    `
  }

  const sequenceHtml = activeSequence.value
    .map(
      (s, i) => `
      <span class="seq-node ${s.type === 'schedule' ? 'seq-sched' : 'seq-img'}">
        ${s.type === 'schedule' ? '🕒' : '🖼️'} ${escapeHtml(s.title)} (${s.duration_seconds}s)
      </span>${i < activeSequence.value.length - 1 ? '<span class="seq-arrow">➔</span>' : ''}
    `
    )
    .join('')

  const formatIsoShort = (iso: string) => {
    if (!iso) return ''
    const [y, m, d] = iso.split('-')
    return `${d}/${m}/${y}`
  }

  let vnnoxSectionHtml = ''
  if (vnnoxDays.length > 0) {
    const selectedIds: string[] = Array.isArray(vnnoxPlan?.player_ids) ? vnnoxPlan.player_ids : []
    const screenNames = selectedIds.map(id => vnnoxPlayersMap[id] || id)
    const screensHtml = screenNames.length > 0
      ? screenNames.map(n => `<span class="meta-pill pill-blue">📺 ${escapeHtml(n)}</span>`).join(' ')
      : '<span class="meta-pill pill-off">Sin pantallas seleccionadas</span>'

    const rowsHtml = vnnoxDays
      .map(d => {
        const showsCol = d.has_shows
          ? `<strong>${d.events_count} pases</strong> · 1º ${escapeHtml(d.first_show_time)} ➔ Últ. fin ${escapeHtml(d.last_show_end_time)}`
          : `<span style="color:#94a3b8;font-style:italic;">Sin espectáculos (Parque cerrado)</span>`
        const openCol = d.active
          ? `<span class="meta-pill pill-green">🟢 ${escapeHtml(d.open_time)}</span>`
          : `<span style="color:#94a3b8;">—</span>`
        const closeCol = d.active
          ? `<span class="meta-pill pill-amber">🌙 ${escapeHtml(d.close_time)}</span>`
          : `<span class="meta-pill pill-off">🌙 Suspendido (${escapeHtml(vnnoxPlan?.closed_day_suspend_time || '00:05')})</span>`
        const originCol = d.is_manual
          ? `<span class="meta-pill pill-amber">Manual</span>`
          : d.has_shows
          ? `<span class="meta-pill pill-green">Auto</span>`
          : `<span class="meta-pill pill-off">Cerrado</span>`

        return `
          <tr class="${!d.active ? 'vnnox-row-closed' : ''}">
            <td><strong>${escapeHtml(d.weekday_name)}</strong> ${formatIsoShort(d.date)}</td>
            <td>${showsCol}</td>
            <td>${openCol}</td>
            <td>${closeCol}</td>
            <td>${originCol}</td>
          </tr>
        `
      })
      .join('')

    vnnoxSectionHtml = `
      <div class="vnnox-section">
        <div class="section-heading">📅 Plan de Encendido y Suspensión de Pantallas (VNNOX)</div>
        <div class="vnnox-meta-box">
          <div style="margin-bottom:5px;"><strong>Pantallas incluidas:</strong> ${screensHtml}</div>
          <div style="font-size:10px;color:#475569;">
            Renovación automática diaria: <strong>${vnnoxPlan?.auto_sync_enabled !== false ? `Activa (${escapeHtml(vnnoxPlan?.auto_sync_time || '00:05')})` : 'Pausada'}</strong>
          </div>
        </div>
        <table class="vnnox-table">
          <thead>
            <tr>
              <th>Fecha</th>
              <th>Espectáculos del día</th>
              <th>Encendido</th>
              <th>Suspensión</th>
              <th>Modo</th>
            </tr>
          </thead>
          <tbody>
            ${rowsHtml}
          </tbody>
        </table>
      </div>
    `
  }

  const html = `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <title>${docTitle}</title>
  <style>
    @page { size: A4 portrait; margin: 12mm; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      color: #0f172a;
      background: #ffffff;
      font-size: 12px;
    }
    .report-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      border-bottom: 2px solid #1e3a8a;
      padding-bottom: 10px;
      margin-bottom: 14px;
    }
    .brand-title { font-size: 18px; font-weight: 800; color: #0f172a; margin: 0; }
    .brand-sub { font-size: 11px; color: #475569; margin: 3px 0 0; }
    .header-meta { text-align: right; font-size: 11px; color: #334155; }
    .global-pill {
      display: inline-block;
      margin-top: 4px;
      padding: 3px 9px;
      border-radius: 999px;
      font-weight: 800;
      font-size: 10px;
    }
    .gp-on { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
    .gp-off { background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }

    .sequence-box {
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 9px 12px;
      margin-bottom: 14px;
      break-inside: avoid;
    }
    .seq-title { font-size: 11px; font-weight: 800; color: #334155; text-transform: uppercase; margin-bottom: 6px; }
    .seq-flow { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }
    .seq-node { padding: 3px 7px; border-radius: 6px; font-size: 10px; font-weight: 700; }
    .seq-sched { background: #e0f2fe; color: #0369a1; border: 1px solid #bae6fd; }
    .seq-img { background: #fef3c7; color: #b45309; border: 1px solid #fde68a; }
    .seq-arrow { color: #94a3b8; font-weight: 800; font-size: 10px; }

    .section-heading {
      font-size: 12px;
      font-weight: 800;
      color: #1e293b;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      margin: 12px 0 8px;
    }

    .slide-card {
      display: flex;
      gap: 10px;
      align-items: center;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 10px;
      margin-bottom: 9px;
      background: #ffffff;
      break-inside: avoid;
    }
    .card-schedule { border-left: 5px solid #0284c7; }
    .card-image { border-left: 5px solid #d97706; }
    .card-paused { opacity: 0.6; background: #f8fafc; }

    .card-order {
      width: 38px;
      text-align: center;
      font-weight: 800;
      font-size: 12px;
      color: #334155;
      flex-shrink: 0;
    }
    .card-thumb {
      width: 150px;
      height: 75px;
      border-radius: 6px;
      overflow: hidden;
      border: 1px solid #cbd5e1;
      background: #0f172a;
      flex-shrink: 0;
    }
    .thumb-img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .thumb-schedule {
      width: 100%; height: 100%;
      background: linear-gradient(135deg, #0369a1, #0f172a);
      color: white;
      display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px;
    }
    .thumb-icon { font-size: 20px; }
    .thumb-tag { font-size: 9px; font-weight: 800; background: rgba(255,255,255,0.2); padding: 2px 6px; border-radius: 4px; }

    .card-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 7px; }
    .card-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .card-title-group { display: flex; align-items: center; gap: 6px; min-width: 0; }
    .type-badge { font-size: 9px; font-weight: 800; text-transform: uppercase; padding: 2px 6px; border-radius: 4px; white-space: nowrap; }
    .tb-schedule { background: #e0f2fe; color: #0369a1; }
    .tb-image { background: #fef3c7; color: #b45309; }
    .card-title { font-size: 13px; font-weight: 800; color: #0f172a; word-break: break-word; }

    .status-badge { font-size: 10px; font-weight: 800; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
    .sb-on { background: #dcfce7; color: #166534; }
    .sb-off { background: #f1f5f9; color: #64748b; }

    .card-details {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 6px 8px;
    }
    .detail-col { flex: 1 1 120px; }
    .detail-days { flex: 1.5 1 200px; }
    .detail-label { font-size: 9px; font-weight: 800; text-transform: uppercase; color: #64748b; margin-bottom: 3px; }
    .detail-val { font-size: 11px; color: #0f172a; }

    .meta-pill { display: inline-block; padding: 2px 7px; border-radius: 4px; font-weight: 700; font-size: 10px; }
    .pill-green { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }
    .pill-amber { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
    .pill-blue { background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; }
    .pill-off { background: #f1f5f9; color: #64748b; border: 1px solid #cbd5e1; }

    .vnnox-section { margin-top: 16px; page-break-before: auto; }
    .vnnox-meta-box {
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 8px 10px;
      margin-bottom: 8px;
      font-size: 11px;
      break-inside: avoid;
    }
    .vnnox-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 10.5px;
      border: 1px solid #cbd5e1;
    }
    .vnnox-table th {
      background: #f1f5f9;
      color: #334155;
      font-size: 9.5px;
      font-weight: 800;
      text-transform: uppercase;
      text-align: left;
      padding: 6px 8px;
      border-bottom: 1px solid #cbd5e1;
    }
    .vnnox-table td {
      padding: 5px 8px;
      border-bottom: 1px solid #e2e8f0;
      vertical-align: middle;
    }
    .vnnox-table tr { break-inside: avoid; }
    .vnnox-row-closed { background: #f8fafc; }

    .days-row { display: flex; flex-wrap: wrap; gap: 3px; }
    .day-chip { font-size: 9px; font-weight: 800; padding: 2px 5px; border-radius: 4px; border: 1px solid #cbd5e1; }
    .day-on { background: #2563eb; color: #ffffff; border-color: #2563eb; }
    .day-off { background: #ffffff; color: #94a3b8; }

    .report-footer {
      margin-top: 14px;
      padding-top: 8px;
      border-top: 1px solid #e2e8f0;
      font-size: 10px;
      color: #64748b;
      display: flex;
      justify-content: space-between;
    }
  </style>
</head>
<body>
  <div class="report-header">
    <div>
      <h1 class="brand-title">Plan de Rotación de Pantallas e Imágenes</h1>
      <p class="brand-sub">Puy du Fou España · ShowsTrack LED</p>
    </div>
    <div class="header-meta">
      <div>Exportado: <strong>${escapeHtml(nowStr)}</strong></div>
      <div>Imágenes programadas: <strong>${imageItems.value.length}</strong> (${enabledImagesCount.value} activas)</div>
      <span class="global-pill ${config.value.enabled ? 'gp-on' : 'gp-off'}">
        ${config.value.enabled ? '🟢 ROTACIÓN ACTIVA' : '⏸️ ROTACIÓN PAUSADA'}
      </span>
    </div>
  </div>

  <div class="sequence-box">
    <div class="seq-title">🔄 Secuencia de Emisión Resultante</div>
    <div class="seq-flow">${sequenceHtml || '<span>Sin elementos activos</span>'}</div>
  </div>

  <div class="section-heading">Horario de Espectáculos (Iframe en Vivo)</div>
  ${renderCard(scheduleConfig.value, 'IFRAME')}

  <div class="section-heading">Imágenes Programadas (${imageItems.value.length})</div>
  ${imageItems.value.length > 0 ? imageItems.value.map((img, i) => renderCard(img, `#${i + 1}`)).join('') : '<p style="color:#64748b;">No hay imágenes programadas.</p>'}

  ${vnnoxSectionHtml}

  <div class="report-footer">
    <span>ShowsTrack Admin · Puy du Fou España</span>
    <span>Pantalla Pública: http://172.26.131.240:8081/</span>
  </div>

  <script>
    window.onload = function() {
      const imgs = Array.from(document.images);
      Promise.all(imgs.map(img => img.complete ? Promise.resolve() : new Promise(res => { img.onload = res; img.onerror = res; })))
        .then(() => setTimeout(() => window.print(), 250));
    };
  <\/script>
</body>
</html>`

  printWindow.document.open()
  printWindow.document.write(html)
  printWindow.document.close()
  showSuccessToast('📑 Vista PDF lista — elige "Guardar como PDF" en el diálogo')
}

const applyLoadedConfig = (raw: any) => {
  config.value.enabled = raw?.enabled !== false
  config.value.rotation_days_mode = 'always'
  config.value.rotation_active_days = [1, 2, 3, 4, 5, 6, 0]
  config.value.rotation_all_day = true

  const rawItems: any[] = Array.isArray(raw?.items) ? raw.items : []
  const firstSchedule = rawItems.find(i => i.type === 'schedule')
  const rawScheduleSlide = raw?.schedule_slide

  // Priorizar el primer schedule de items si existe; si no (ej. modo solo imágenes), usar schedule_slide
  const schedSource = firstSchedule || rawScheduleSlide
  if (schedSource) {
    const startT = schedSource.start_time || '08:00'
    const endT = schedSource.end_time || '20:00'
    scheduleConfig.value = {
      id: 'schedule_master',
      type: 'schedule',
      title: schedSource.title || 'Horarios de Espectáculos (Iframe)',
      duration_seconds: schedSource.duration_seconds || 30,
      enabled: firstSchedule ? firstSchedule.enabled !== false : rawScheduleSlide?.enabled !== false,
      all_day: schedSource.all_day !== false,
      per_day_hours: Boolean(schedSource.per_day_hours),
      day_schedules: createDefaultDaySchedules(startT, endT, schedSource.day_schedules),
      start_time: startT,
      end_time: endT,
      days_mode: schedSource.days_mode || 'all',
      active_days: Array.isArray(schedSource.active_days) ? schedSource.active_days : [1, 2, 3, 4, 5, 6, 0],
      start_date: schedSource.start_date || '',
      end_date: schedSource.end_date || ''
    }
  } else {
    scheduleConfig.value = createDefaultSchedule()
  }

  const rawImages = rawItems.length > 0
    ? rawItems.filter(i => i.type !== 'schedule')
    : (Array.isArray(raw?.slides) ? raw.slides : [])

  imageItems.value = rawImages.map((s: any, idx: number) => ({
    ...s,
    id: s.id || `slide_${idx}_${Date.now()}`,
    type: 'image' as const,
    enabled: s.enabled !== false,
    all_day: s.all_day !== false,
    start_time: s.start_time || '10:00',
    end_time: s.end_time || '20:00',
    days_mode: s.days_mode || 'all',
    active_days: Array.isArray(s.active_days) ? s.active_days : [1, 2, 3, 4, 5, 6, 0],
    start_date: s.start_date || '',
    end_date: s.end_date || ''
  }))
}

const loadConfiguration = async () => {
  isLoading.value = true
  try {
    const token = authStore.tokens?.accessToken
    const headers: Record<string, string> = {
      'Content-Type': 'application/json'
    }
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }

    const response = await fetch(`${getApiBaseUrl()}/api/admin/config/slides`, {
      method: 'GET',
      headers
    })

    if (response.ok) {
      const result = await response.json()
      if (result.success && result.data) {
        applyLoadedConfig(result.data)
        return
      }
    }

    // Fallback a endpoint público
    const pubResp = await fetch(`${getApiBaseUrl()}/api/public/slides-config`)
    if (pubResp.ok) {
      const pubData = await pubResp.json()
      if (pubData.success && pubData.data) {
        applyLoadedConfig(pubData.data)
      }
    }
  } catch (error: any) {
    console.error('[SlidesScheduleControl] Error cargando configuración:', error)
  } finally {
    isLoading.value = false
  }
}

const saveConfiguration = async () => {
  isSaving.value = true
  try {
    const token = authStore.tokens?.accessToken
    if (!token) {
      throw new Error('No se ha encontrado sesión activa de autenticación')
    }

    const interleavedItems = buildInterleavedItems(false)
    const sched = scheduleConfig.value

    const payload = {
      enabled: config.value.enabled,
      rotation_days_mode: 'always',
      rotation_active_days: [1, 2, 3, 4, 5, 6, 0],
      rotation_all_day: true,
      rotation_start_time: config.value.rotation_start_time || '18:00',
      rotation_end_time: config.value.rotation_end_time || '23:00',
      items: interleavedItems,
      schedule_slide: {
        title: sched.title,
        duration_seconds: sched.duration_seconds,
        enabled: sched.enabled,
        all_day: sched.all_day,
        per_day_hours: Boolean(sched.per_day_hours),
        day_schedules: sched.day_schedules,
        start_time: sched.start_time,
        end_time: sched.end_time,
        days_mode: sched.days_mode,
        active_days: sched.active_days,
        start_date: sched.start_date,
        end_date: sched.end_date
      },
      slides: imageItems.value
    }

    const response = await fetch(`${getApiBaseUrl()}/api/admin/config/slides`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(payload)
    })

    if (!response.ok) {
      const err = await response.json()
      throw new Error(err.detail || 'Error al guardar la configuración')
    }

    showSuccessToast('✅ Programación y orden de diapositivas guardados')
  } catch (error: any) {
    console.error('[SlidesScheduleControl] Error guardando configuración:', error)
    showErrorToast(error.message || 'Error al guardar configuración de diapositivas')
  } finally {
    isSaving.value = false
  }
}

onMounted(() => {
  loadConfiguration()
})
</script>

<style scoped>
.slides-schedule-control {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  padding: 1.25rem;
  background-color: #f1f5f9;
  height: 100%;
  overflow-y: auto;
  font-family: inherit;
}

/* Header */
.control-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.125rem 1.25rem;
  background: white;
  border-radius: 0.75rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
  border: 1px solid #e2e8f0;
}

.title-with-pill {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}

.control-title {
  font-size: 1.25rem;
  font-weight: 800;
  color: #0f172a;
  margin: 0;
  letter-spacing: -0.01em;
}

.badge-system {
  font-size: 0.6875rem;
  font-weight: 700;
  text-transform: uppercase;
  background: #f1f5f9;
  color: #475569;
  padding: 0.2rem 0.5rem;
  border-radius: 9999px;
  border: 1px solid #cbd5e1;
}

.control-subtitle {
  font-size: 0.8125rem;
  color: #64748b;
  margin: 0.35rem 0 0 0;
}

/* Switch toggle */
.switch-label {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  cursor: pointer;
  user-select: none;
  background: #f8fafc;
  padding: 0.5rem 0.875rem;
  border-radius: 0.5rem;
  border: 1px solid #e2e8f0;
}

.switch-checkbox {
  width: 1.25rem;
  height: 1.25rem;
  accent-color: #2563eb;
  cursor: pointer;
}

.switch-text {
  font-size: 0.875rem;
  font-weight: 700;
}

.status-active {
  color: #15803d;
}

.status-paused {
  color: #94a3b8;
}

/* Secuencia Pipeline Panel */
.sequence-panel {
  background: white;
  border-radius: 0.75rem;
  padding: 1rem 1.25rem;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

.sequence-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.75rem;
}

.sequence-title {
  font-size: 0.875rem;
  font-weight: 700;
  color: #1e293b;
}

.sequence-counter {
  font-size: 0.75rem;
  font-weight: 600;
  color: #64748b;
  background: #f1f5f9;
  padding: 0.15rem 0.5rem;
  border-radius: 9999px;
}

.sequence-pipeline {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  overflow-x: auto;
  padding-bottom: 0.35rem;
}

.pipeline-node {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  padding: 0.375rem 0.75rem;
  border-radius: 9999px;
  font-size: 0.75rem;
  font-weight: 700;
  white-space: nowrap;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}

.node-schedule {
  background: #e0f2fe;
  color: #0369a1;
  border: 1px solid #bae6fd;
}

.node-image {
  background: #fef3c7;
  color: #92400e;
  border: 1px solid #fde68a;
}

.node-icon {
  font-size: 0.875rem;
}

.node-title {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.node-duration {
  background: rgba(0, 0, 0, 0.08);
  padding: 0.1rem 0.35rem;
  border-radius: 0.25rem;
  font-size: 0.6875rem;
}

.pipeline-arrow {
  color: #94a3b8;
  font-size: 0.875rem;
  font-weight: 800;
}

.pipeline-empty {
  font-size: 0.8125rem;
  color: #d97706;
  font-weight: 600;
}

/* Toolbar */
.action-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.toolbar-left {
  display: flex;
  gap: 0.625rem;
  flex-wrap: wrap;
}

.btn-action {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  padding: 0.5rem 0.875rem;
  font-size: 0.8125rem;
  font-weight: 700;
  border-radius: 0.5rem;
  cursor: pointer;
  transition: all 0.2s ease;
  border: 1px solid transparent;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}

.btn-upload {
  background: #faf5ff;
  color: #7e22ce;
  border-color: #e9d5ff;
}

.btn-upload:hover:not(:disabled) {
  background: #f3e8ff;
  border-color: #d8b4fe;
}

.btn-add-schedule {
  background: #f0fdf4;
  color: #15803d;
  border-color: #bbf7d0;
}

.btn-add-schedule:hover {
  background: #dcfce7;
  border-color: #86efac;
}

.btn-interleave {
  background: #eff6ff;
  color: #1d4ed8;
  border-color: #bfdbfe;
}

.btn-interleave:hover {
  background: #dbeafe;
  border-color: #93c5fd;
}

.item-count-label {
  font-size: 0.8125rem;
  color: #64748b;
  font-weight: 600;
}

/* Lista de diapositivas */
.items-list {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.item-card {
  display: flex;
  align-items: stretch;
  gap: 1rem;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 0.75rem;
  padding: 1rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  transition: all 0.2s ease;
}

.item-card.card-schedule {
  border-left: 5px solid #0284c7;
}

.item-card.card-image {
  border-left: 5px solid #d97706;
}

.item-card.card-disabled {
  opacity: 0.55;
  background: #f8fafc;
}

/* Columna Reordenar */
.reorder-column {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 0.35rem;
  width: 2.25rem;
  flex-shrink: 0;
}

.btn-reorder {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  border-radius: 0.375rem;
  cursor: pointer;
  font-size: 0.75rem;
  color: #334155;
  transition: all 0.15s;
}

.btn-reorder:hover:not(:disabled) {
  background: #2563eb;
  color: white;
  border-color: #2563eb;
}

.btn-reorder:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.order-number {
  font-size: 0.8125rem;
  font-weight: 800;
  color: #0f172a;
}

/* Visual Column */
.item-visual-column {
  width: 140px;
  height: 86px;
  border-radius: 0.5rem;
  overflow: hidden;
  flex-shrink: 0;
  border: 1px solid #cbd5e1;
  background: #0f172a;
  position: relative;
}

.schedule-visual-box {
  width: 100%;
  height: 100%;
  background: linear-gradient(135deg, #0369a1, #0f172a);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: white;
  gap: 0.25rem;
}

.schedule-symbol {
  font-size: 1.625rem;
}

.schedule-pill {
  font-size: 0.625rem;
  font-weight: 800;
  letter-spacing: 0.05em;
  background: rgba(255, 255, 255, 0.2);
  padding: 0.125rem 0.375rem;
  border-radius: 0.25rem;
}

.image-visual-box {
  width: 100%;
  height: 100%;
  position: relative;
  cursor: pointer;
}

.thumbnail-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.2s ease;
}

.image-visual-box:hover .thumbnail-img {
  transform: scale(1.05);
}

.zoom-overlay {
  position: absolute;
  top: 0.25rem;
  right: 0.25rem;
  background: rgba(0, 0, 0, 0.65);
  color: white;
  width: 1.375rem;
  height: 1.375rem;
  border-radius: 0.25rem;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.75rem;
}

/* Main Details Column */
.item-main-column {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  justify-content: center;
}

.item-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.title-editor {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex: 1;
}

.type-tag {
  font-size: 0.6875rem;
  font-weight: 700;
  text-transform: uppercase;
  padding: 0.2rem 0.5rem;
  border-radius: 0.25rem;
  white-space: nowrap;
}

.tag-schedule {
  background: #e0f2fe;
  color: #0284c7;
}

.tag-image {
  background: #fef3c7;
  color: #b45309;
}

.title-input {
  font-size: 0.9375rem;
  font-weight: 700;
  color: #0f172a;
  border: 1px solid transparent;
  border-radius: 0.375rem;
  padding: 0.25rem 0.5rem;
  background: transparent;
  transition: border-color 0.2s, background-color 0.2s;
  flex: 1;
  max-width: 380px;
}

.title-input:hover,
.title-input:focus {
  border-color: #cbd5e1;
  background: #f8fafc;
  outline: none;
}

.item-card-actions {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.item-toggle-label {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  cursor: pointer;
}

.checkbox-status {
  accent-color: #16a34a;
  cursor: pointer;
  width: 1.125rem;
  height: 1.125rem;
}

.status-indicator {
  font-size: 0.8125rem;
  font-weight: 700;
}

.status-indicator.is-active {
  color: #16a34a;
}

.status-indicator.is-paused {
  color: #94a3b8;
}

.btn-delete {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 1.875rem;
  height: 1.875rem;
  border-radius: 0.375rem;
  background: #fee2e2;
  border: 1px solid #fca5a5;
  color: #b91c1c;
  cursor: pointer;
  font-size: 0.8125rem;
  transition: all 0.15s;
}

.btn-delete:hover {
  background: #ef4444;
  color: white;
  border-color: #dc2626;
}

/* Grilla de Ajustes */
.item-settings-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.625rem;
  align-items: stretch;
  background: #f8fafc;
  padding: 0.625rem;
  border-radius: 0.5rem;
  border: 1px solid #e2e8f0;
  min-width: 0;
}

.setting-box {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  min-width: 0;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 0.45rem;
  padding: 0.55rem 0.75rem;
}

.duration-box {
  flex: 0 0 auto;
  min-width: 135px;
}

.schedule-hours-box {
  flex: 1 1 270px;
}

.schedule-days-box {
  flex: 1.3 1 320px;
}

.setting-label {
  font-size: 0.6875rem;
  font-weight: 700;
  color: #475569;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  white-space: nowrap;
}

.input-unit-wrapper {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  white-space: nowrap;
}

.number-input {
  width: 4rem;
  padding: 0.3rem 0.45rem;
  border: 1px solid #cbd5e1;
  border-radius: 0.375rem;
  font-size: 0.875rem;
  font-weight: 700;
  color: #0f172a;
  background: white;
}

.unit-text {
  font-size: 0.75rem;
  color: #64748b;
  font-weight: 600;
}

/* Radio chips */
.radio-options-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem 0.85rem;
  align-items: center;
}

.radio-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #334155;
  cursor: pointer;
  white-space: nowrap;
}

.radio-chip input[type='radio'] {
  accent-color: #2563eb;
  margin: 0;
}

/* Time range input */
.time-range-group,
.date-range-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
  margin-top: 0.15rem;
}

.time-input-group,
.date-input-group {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 0.375rem;
  padding: 0.2rem 0.45rem;
  max-width: 100%;
}

.time-prefix,
.date-prefix {
  font-size: 0.6875rem;
  font-weight: 600;
  color: #64748b;
}

.time-picker,
.date-picker {
  border: none;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #0f172a;
  background: transparent;
  outline: none;
}

.time-divider {
  font-size: 0.75rem;
  color: #94a3b8;
  font-weight: 800;
}

/* Horario distinto por día (Iframe) */
.per-day-hours-list {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  margin-top: 0.25rem;
}

.per-day-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.35rem;
}

.per-day-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 2.4rem;
  padding: 0.2rem 0.45rem;
  border-radius: 0.375rem;
  background: #e0f2fe;
  color: #0369a1;
  font-size: 0.75rem;
  font-weight: 800;
}

/* Weekdays buttons strip */
.weekdays-strip {
  display: flex;
  gap: 0.35rem;
  margin-top: 0.35rem;
  flex-wrap: wrap;
}

.day-btn {
  padding: 0.25rem 0.5rem;
  border-radius: 0.375rem;
  font-size: 0.75rem;
  font-weight: 700;
  border: 1px solid #cbd5e1;
  background: white;
  color: #64748b;
  cursor: pointer;
  transition: all 0.15s ease;
}

.day-btn:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.day-btn.selected {
  background: #2563eb;
  color: white;
  border-color: #2563eb;
  box-shadow: 0 1px 2px rgba(37, 99, 235, 0.2);
}

/* Footer Actions */
.control-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.125rem 1.25rem;
  background: white;
  border-radius: 0.75rem;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

.btn-live-preview {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.875rem;
  font-weight: 700;
  color: #2563eb;
  text-decoration: none;
  padding: 0.5rem 0.875rem;
  border: 1px solid #bfdbfe;
  border-radius: 0.5rem;
  background: #eff6ff;
  transition: all 0.2s;
}

.btn-live-preview:hover {
  background: #dbeafe;
}

.btn-save-master {
  padding: 0.625rem 1.5rem;
  font-size: 0.9375rem;
  font-weight: 800;
  color: white;
  background: #2563eb;
  border: none;
  border-radius: 0.5rem;
  cursor: pointer;
  box-shadow: 0 2px 4px rgba(37, 99, 235, 0.25);
  transition: background 0.2s, transform 0.1s;
}

.btn-save-master:hover:not(:disabled) {
  background: #1d4ed8;
  transform: translateY(-1px);
}

.btn-save-master:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Modal */
.modal-backdrop {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background: rgba(0, 0, 0, 0.8);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
  padding: 2rem;
}

.modal-card {
  background: #0f172a;
  border-radius: 0.75rem;
  overflow: hidden;
  max-width: 90vw;
  max-height: 85vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.5);
  border: 1px solid #334155;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.75rem 1.25rem;
  background: #1e293b;
  color: white;
}

.modal-title {
  margin: 0;
  font-size: 1rem;
  font-weight: 700;
}

.btn-close-modal {
  background: transparent;
  border: none;
  color: #94a3b8;
  font-size: 1.25rem;
  cursor: pointer;
  padding: 0.25rem;
}

.btn-close-modal:hover {
  color: white;
}

.modal-body {
  padding: 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.modal-img-full {
  max-width: 100%;
  max-height: 70vh;
  object-fit: contain;
  border-radius: 0.375rem;
}

.loading-state {
  padding: 3rem;
  text-align: center;
  color: #64748b;
  font-size: 0.9375rem;
}

.spinner-icon {
  font-size: 2rem;
  display: block;
  margin-bottom: 0.5rem;
}

.btn-export-pdf {
  background: #fef2f2;
  color: #b91c1c;
  border-color: #fecaca;
}

.btn-export-pdf:hover {
  background: #fee2e2;
}

.btn-export-csv {
  background: #ecfdf5;
  color: #047857;
  border-color: #a7f3d0;
}

.btn-export-csv:hover {
  background: #d1fae5;
}

/* Etiqueta de sección */
.section-block-label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
  font-size: 0.84375rem;
  font-weight: 800;
  color: #0f172a;
  padding: 0 0.25rem;
}

.section-block-hint {
  font-size: 0.78125rem;
  font-weight: 500;
  color: #64748b;
}

/* Banner de modo horario fijo en la secuencia */
.pipeline-fixed-banner {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-left: 4px solid #64748b;
  padding: 0.625rem 0.875rem;
  border-radius: 0.375rem;
  font-size: 0.84375rem;
  color: #334155;
  margin-bottom: 0.75rem;
}

.counter-fixed {
  background: #f1f5f9 !important;
  color: #475569 !important;
  border: 1px solid #cbd5e1 !important;
}
</style>
