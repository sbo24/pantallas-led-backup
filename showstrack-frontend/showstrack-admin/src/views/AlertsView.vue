<template>
  <div class="alerts-page">
    <!-- Cabecera -->
    <div class="alerts-header">
      <div class="header-left">
        <div class="title-row">
          <h1 class="page-title">Centro de Alertas Globales</h1>
          <span class="badge-count">Hoy: {{ totalAlertsToday }} alerta(s)</span>
        </div>
        <p class="page-subtitle">
          Emite avisos urgentes a pantalla completa en todos los tótems y pantallas LED del parque.
        </p>
      </div>

      <button type="button" class="btn-refresh" @click="refreshAll" :disabled="loading">
        <ArrowPathIcon class="w-4 h-4" :class="{ 'animate-spin': loading }" />
        <span>{{ loading ? 'Actualizando...' : 'Actualizar' }}</span>
      </button>
    </div>

    <!-- Banner de estado en vivo -->
    <div class="status-banner" :class="hasActiveAlert ? 'banner-danger' : 'banner-ok'">
      <div class="banner-left">
        <span class="status-icon">
          <ExclamationTriangleIcon v-if="hasActiveAlert" class="w-7 h-7 text-red-600" />
          <CheckCircleIcon v-else class="w-7 h-7 text-emerald-600" />
        </span>
        <div>
          <h2 class="banner-title">
            {{ hasActiveAlert ? 'ALERTA GLOBAL ACTIVA EN PANTALLAS' : 'Sin alertas activas — Operación normal' }}
          </h2>
          <p class="banner-sub">
            {{
              hasActiveAlert
                ? 'Las pantallas LED están mostrando únicamente esta alerta en lugar de los horarios.'
                : 'Las pantallas públicas muestran los horarios de espectáculos y la rotación de imágenes con normalidad.'
            }}
          </p>
        </div>
      </div>

      <div class="banner-right">
        <span class="live-dot" :class="hasActiveAlert ? 'dot-red' : 'dot-green'"></span>
        <button
          v-if="hasActiveAlert"
          type="button"
          class="btn-deactivate-top"
          :disabled="submitting"
          @click="showDeactivateConfirm = true"
        >
          <CheckIcon v-if="!submitting" class="w-4 h-4" />
          <ArrowPathIcon v-else class="w-4 h-4 animate-spin" />
          <span>{{ submitting ? 'Desactivando...' : 'Desactivar Alerta y Volver a Horarios' }}</span>
        </button>
      </div>
    </div>

    <!-- Tarjeta de Alerta Activa (si existe) -->
    <div v-if="hasActiveAlert && activeAlert" class="active-alert-card">
      <div class="active-alert-head">
        <span class="severity-pill" :class="'sev-' + activeAlert.alert_type">
          <component :is="getTypeMeta(activeAlert.alert_type).icon" class="w-4 h-4" />
          <span>{{ getTypeMeta(activeAlert.alert_type).label }}</span>
        </span>
        <span class="active-meta">
          Activada: <strong>{{ formatTime(activeAlert.activated_at) }}</strong> · Por: <strong>{{ activeAlert.created_by }}</strong>
        </span>
      </div>

      <div class="active-alert-body">
        <p class="active-message-text">{{ activeAlert.message }}</p>
      </div>

      <div class="active-alert-footer">
        <span class="active-hint">
          Al desactivar, las pantallas volverán automáticamente a mostrar los horarios en menos de 30 segundos.
        </span>
        <button
          type="button"
          class="btn-deactivate-main"
          :disabled="submitting"
          @click="showDeactivateConfirm = true"
        >
          <CheckIcon v-if="!submitting" class="w-4 h-4" />
          <ArrowPathIcon v-else class="w-4 h-4 animate-spin" />
          <span>{{ submitting ? 'Desactivando...' : 'Desactivar Alerta Global' }}</span>
        </button>
      </div>
    </div>

    <!-- Grid principal: Formulario (Izquierda) + Vista Previa 2:1 (Derecha) -->
    <div class="composer-grid">
      <!-- Columna izquierda: Crear / Reemplazar Alerta -->
      <div class="panel-card">
        <div class="panel-header">
          <h3 class="panel-title">
            <ArrowPathIcon v-if="hasActiveAlert" class="w-5 h-5 text-indigo-600" />
            <MegaphoneIcon v-else class="w-5 h-5 text-indigo-600" />
            <span>{{ hasActiveAlert ? 'Reemplazar Alerta Activa' : 'Lanzar Nueva Alerta Global' }}</span>
          </h3>
          <p class="panel-desc">
            Selecciona una plantilla rápida o redacta un mensaje personalizado.
          </p>
        </div>

        <div class="panel-body">
          <!-- Plantillas rápidas -->
          <div class="field-group">
            <label class="field-label">
              <BoltIcon class="w-4 h-4 text-amber-500" />
              <span>Plantillas rápidas (1 clic)</span>
            </label>
            <div class="templates-grid">
              <button
                v-for="tpl in alertTemplates"
                :key="tpl.id"
                type="button"
                class="tpl-chip"
                :class="{ selected: alertMessage.trim() === tpl.message }"
                @click="applyTemplate(tpl)"
              >
                <component :is="tpl.icon" class="w-4 h-4 shrink-0" />
                <span class="tpl-label">{{ tpl.label }}</span>
              </button>
            </div>
          </div>

          <!-- Nivel de gravedad visual -->
          <div class="field-group">
            <label class="field-label">
              <ShieldExclamationIcon class="w-4 h-4 text-slate-500" />
              <span>Nivel de Alerta</span>
            </label>
            <div class="severity-grid">
              <button
                v-for="opt in severityOptions"
                :key="opt.value"
                type="button"
                class="sev-card"
                :class="[
                  'sev-opt-' + opt.value,
                  { 'is-selected': alertType === opt.value }
                ]"
                @click="alertType = opt.value"
              >
                <span class="sev-card-icon">
                  <component :is="opt.icon" class="w-5 h-5" />
                </span>
                <div class="sev-card-text">
                  <span class="sev-card-title">{{ opt.label }}</span>
                  <span class="sev-card-desc">{{ opt.desc }}</span>
                </div>
              </button>
            </div>
          </div>

          <!-- Mensaje -->
          <div class="field-group">
            <div class="label-row">
              <label class="field-label">
                <ChatBubbleLeftEllipsisIcon class="w-4 h-4 text-slate-500" />
                <span>Mensaje en Pantalla</span>
              </label>
              <button
                v-if="alertMessage"
                type="button"
                class="btn-clear-text"
                @click="alertMessage = ''"
              >
                Limpiar
              </button>
            </div>
            <textarea
              v-model="alertMessage"
              rows="4"
              maxlength="300"
              placeholder="Escribe el aviso urgente que aparecerá a pantalla completa en todos los tótems LED..."
              class="alert-textarea"
            ></textarea>
            <div class="textarea-meta">
              <span :class="canActivateAlert ? 'meta-ok' : 'meta-warn'" class="inline-flex items-center gap-1">
                <CheckIcon v-if="canActivateAlert" class="w-3.5 h-3.5" />
                <span>{{ canActivateAlert ? 'Listo para emitir' : 'Mínimo 10 caracteres para activar' }}</span>
              </span>
              <span>{{ alertMessage.length }}/300</span>
            </div>
          </div>

          <!-- Botón de activación -->
          <button
            type="button"
            class="btn-activate"
            :class="'btn-act-' + alertType"
            :disabled="!canActivateAlert || submitting"
            @click="showConfirmation = true"
          >
            <component :is="getTypeMeta(alertType).icon" class="w-5 h-5" />
            <span>{{ hasActiveAlert ? 'REEMPLAZAR ALERTA EN PANTALLAS' : 'ACTIVAR ALERTA GLOBAL EN PANTALLAS' }}</span>
          </button>
        </div>
      </div>

      <!-- Columna derecha: Vista previa realista 2:1 -->
      <div class="panel-card preview-card">
        <div class="panel-header">
          <h3 class="panel-title">
            <TvIcon class="w-5 h-5 text-indigo-600" />
            <span>Vista Previa en Pantalla LED (2:1)</span>
          </h3>
          <p class="panel-desc">Así se mostrará a los visitantes en los tótems del parque.</p>
        </div>

        <div class="preview-stage">
          <div class="led-frame" :class="'led-' + alertType">
            <div class="led-icon">
              <component :is="getTypeMeta(alertType).icon" class="w-10 h-10 mx-auto" />
            </div>
            <div class="led-badge">{{ getTypeMeta(alertType).label.toUpperCase() }}</div>
            <div class="led-message">
              {{ alertMessage.trim() || 'El mensaje de alerta aparecerá aquí en grande y centrado...' }}
            </div>
            <div class="led-timestamp">
              Activada: {{ previewClock }}
            </div>
          </div>
        </div>

        <div class="preview-tips">
          <span class="inline-flex items-start gap-2">
            <LightBulbIcon class="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span><strong>Consejo:</strong> Usa frases cortas y claras para que se lean fácilmente a 5–10 metros de distancia.</span>
          </span>
        </div>
      </div>
    </div>

    <!-- Historial de Alertas Recientes -->
    <div class="panel-card history-card">
      <div class="panel-header history-header">
        <div>
          <h3 class="panel-title">
            <ClipboardDocumentListIcon class="w-5 h-5 text-indigo-600" />
            <span>Historial de Alertas Recientes</span>
          </h3>
          <p class="panel-desc">Últimas alertas emitidas en el parque. Puedes reutilizar cualquiera con un clic.</p>
        </div>
        <span class="history-total">{{ historyTotal }} registro(s)</span>
      </div>

      <div v-if="loadingHistory" class="history-empty">Cargando historial...</div>
      <div v-else-if="alertHistory.length === 0" class="history-empty">
        No hay alertas registradas todavía.
      </div>
      <div v-else class="history-table-wrap">
        <table class="history-table">
          <thead>
            <tr>
              <th>Tipo</th>
              <th>Mensaje</th>
              <th>Activada</th>
              <th>Desactivada</th>
              <th>Usuario</th>
              <th>Acción</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in alertHistory" :key="item.id" :class="{ 'row-active': item.is_active }">
              <td>
                <span class="severity-pill" :class="'sev-' + item.alert_type">
                  <component :is="getTypeMeta(item.alert_type).icon" class="w-3.5 h-3.5" />
                  <span>{{ getTypeMeta(item.alert_type).label }}</span>
                </span>
              </td>
              <td class="col-msg">{{ item.message }}</td>
              <td class="col-nowrap">{{ formatTime(item.activated_at) }}</td>
              <td class="col-nowrap">
                <span v-if="item.is_active" class="pill-live">EN VIVO</span>
                <span v-else-if="item.deactivated_at">{{ formatTime(item.deactivated_at) }}</span>
                <span v-else>—</span>
              </td>
              <td class="col-nowrap">{{ item.created_by }}</td>
              <td class="col-nowrap">
                <button
                  type="button"
                  class="btn-reuse"
                  @click="reuseHistoryAlert(item)"
                  title="Cargar este mensaje en el editor"
                >
                  <ArrowUturnLeftIcon class="w-3.5 h-3.5" />
                  <span>Reutilizar</span>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Modal de confirmación -->
    <div v-if="showConfirmation" class="modal-backdrop" @click="showConfirmation = false">
      <div class="modal-card" @click.stop>
        <div class="modal-head" :class="'mhead-' + alertType">
          <h4 class="inline-flex items-center gap-2">
            <component :is="getTypeMeta(alertType).icon" class="w-5 h-5" />
            <span>Confirmar Emisión de Alerta Global</span>
          </h4>
          <button type="button" class="btn-close-modal" @click="showConfirmation = false">
            <XMarkIcon class="w-4 h-4" />
          </button>
        </div>

        <div class="modal-body">
          <p class="modal-desc">
            Esta acción reemplazará <strong>TODA</strong> la información de horarios en las pantallas públicas del parque por el siguiente mensaje:
          </p>

          <div class="modal-preview-box" :class="'mpb-' + alertType">
            <strong>{{ getTypeMeta(alertType).label }}:</strong>
            <p>{{ alertMessage }}</p>
          </div>

          <p class="modal-note">
            Los visitantes verán únicamente esta alerta hasta que pulses <strong>Desactivar Alerta</strong>.
          </p>
        </div>

        <div class="modal-footer">
          <button type="button" class="btn-cancel" @click="showConfirmation = false" :disabled="submitting">
            Cancelar
          </button>
          <button
            type="button"
            class="btn-confirm"
            :class="'btn-act-' + alertType"
            @click="activateAlert"
            :disabled="submitting"
          >
            <ArrowPathIcon v-if="submitting" class="w-4 h-4 animate-spin" />
            <span>{{ submitting ? 'Activando...' : 'Sí, Activar Alerta Ahora' }}</span>
          </button>
        </div>
      </div>
    </div>
    <!-- Modal confirmación desactivar alerta -->
    <ConfirmActionModal
      :is-open="showDeactivateConfirm"
      title="Desactivar Alerta Global"
      message="¿Seguro que quieres desactivar la alerta global activa y devolver todas las pantallas LED a los horarios habituales?"
      details="Los visitantes dejarán de ver el aviso urgente en menos de 30 segundos."
      confirm-text="Sí, desactivar alerta"
      variant="warning"
      :loading="submitting"
      @confirm="confirmDeactivateAlert"
      @cancel="showDeactivateConfirm = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, type Component } from 'vue'
import { useNotifications } from '@/composables/useNotifications'
import { useAuthStore } from '@/stores/auth'
import { getApiBaseUrl } from '@/utils/api'
import ConfirmActionModal from '@/components/ConfirmActionModal.vue'
import {
  ArrowPathIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  CheckIcon,
  MegaphoneIcon,
  BoltIcon,
  ShieldExclamationIcon,
  ChatBubbleLeftEllipsisIcon,
  TvIcon,
  LightBulbIcon,
  ClipboardDocumentListIcon,
  ArrowUturnLeftIcon,
  XMarkIcon,
  InformationCircleIcon,
  CloudIcon,
  TicketIcon,
  WrenchScrewdriverIcon,
  FireIcon
} from '@heroicons/vue/24/outline'

interface AlertItem {
  id: number
  message: string
  alert_type: 'emergency' | 'warning' | 'info' | string
  is_active: boolean
  activated_at: string
  deactivated_at?: string | null
  created_by: string
  created_at: string
}

const { showSuccessToast, showErrorToast } = useNotifications()
const authStore = useAuthStore()

const loading = ref(false)
const loadingHistory = ref(false)
const submitting = ref(false)

const activeAlert = ref<AlertItem | null>(null)
const totalAlertsToday = ref(0)
const alertHistory = ref<AlertItem[]>([])
const historyTotal = ref(0)

const alertMessage = ref('')
const alertType = ref<'emergency' | 'warning' | 'info'>('warning')
const showConfirmation = ref(false)
const showDeactivateConfirm = ref(false)

const confirmDeactivateAlert = async () => {
  await deactivateAlert()
  showDeactivateConfirm.value = false
}

const hasActiveAlert = computed(() => activeAlert.value !== null)
const canActivateAlert = computed(() => alertMessage.value.trim().length >= 10)
const previewClock = computed(() =>
  new Date().toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
)

const severityOptions: Array<{
  value: 'emergency' | 'warning' | 'info'
  icon: Component
  label: string
  desc: string
}> = [
  {
    value: 'emergency',
    icon: FireIcon,
    label: 'Emergencia',
    desc: 'Tormenta, evacuación o parada general'
  },
  {
    value: 'warning',
    icon: ExclamationTriangleIcon,
    label: 'Advertencia',
    desc: 'Lluvia, retrasos o cambios importantes'
  },
  {
    value: 'info',
    icon: InformationCircleIcon,
    label: 'Información',
    desc: 'Aviso general destacado para visitantes'
  }
]

const alertTemplates = [
  {
    id: 'storm',
    icon: BoltIcon,
    label: 'Tormenta eléctrica',
    type: 'emergency' as const,
    message:
      'Por tormenta eléctrica, todos los espectáculos al aire libre quedan suspendidos temporalmente. Diríjanse a zonas cubiertas.'
  },
  {
    id: 'rain',
    icon: CloudIcon,
    label: 'Lluvia / Meteorología',
    type: 'warning' as const,
    message:
      'Debido a las condiciones meteorológicas adversas, algunos espectáculos pueden sufrir retrasos o modificaciones.'
  },
  {
    id: 'evacuation',
    icon: ShieldExclamationIcon,
    label: 'Evacuación preventiva',
    type: 'emergency' as const,
    message:
      'ATENCIÓN: Evacuación preventiva del parque. Sigan con calma las indicaciones del personal hacia las salidas.'
  },
  {
    id: 'capacity',
    icon: TicketIcon,
    label: 'Aforo completo',
    type: 'info' as const,
    message:
      'Aforo completo en los próximos pases. Consulten los horarios disponibles en la APP oficial de Puy du Fou España.'
  },
  {
    id: 'technical',
    icon: WrenchScrewdriverIcon,
    label: 'Incidencia técnica',
    type: 'warning' as const,
    message:
      'Incidencia técnica temporal. Estamos trabajando para restablecer la programación habitual lo antes posible.'
  }
]

const getAuthHeaders = (): Record<string, string> => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = authStore.tokens?.accessToken
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  return headers
}

const getTypeMeta = (type: string) => {
  switch (type) {
    case 'emergency':
    case 'error':
      return { icon: FireIcon, label: 'Emergencia' }
    case 'warning':
      return { icon: ExclamationTriangleIcon, label: 'Advertencia' }
    default:
      return { icon: InformationCircleIcon, label: 'Información' }
  }
}

const formatTime = (dateString: string) => {
  if (!dateString) return '—'
  return new Date(dateString).toLocaleString('es-ES', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const applyTemplate = (tpl: (typeof alertTemplates)[number]) => {
  alertType.value = tpl.type
  alertMessage.value = tpl.message
}

const reuseHistoryAlert = (item: AlertItem) => {
  alertMessage.value = item.message
  alertType.value =
    item.alert_type === 'emergency' || item.alert_type === 'warning' || item.alert_type === 'info'
      ? item.alert_type
      : 'warning'
  window.scrollTo({ top: 0, behavior: 'smooth' })
  showSuccessToast('Mensaje cargado en el editor')
}

const loadActiveAlert = async () => {
  loading.value = true
  try {
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/alerts/global`, {
      headers: getAuthHeaders()
    })
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
    const data = await resp.json()
    activeAlert.value = data.has_active_alert ? data.active_alert : null
    totalAlertsToday.value = data.total_alerts_today ?? 0
  } catch (err) {
    console.error('[AlertsView] Error cargando alerta activa:', err)
    showErrorToast('Error al consultar el estado de alertas')
  } finally {
    loading.value = false
  }
}

const loadHistory = async () => {
  loadingHistory.value = true
  try {
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/alerts/history?page=1&limit=10`, {
      headers: getAuthHeaders()
    })
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
    const data = await resp.json()
    alertHistory.value = data.alerts || []
    historyTotal.value = data.total_count ?? alertHistory.value.length
  } catch (err) {
    console.error('[AlertsView] Error cargando historial:', err)
  } finally {
    loadingHistory.value = false
  }
}

const refreshAll = async () => {
  await Promise.all([loadActiveAlert(), loadHistory()])
}

const activateAlert = async () => {
  if (!canActivateAlert.value) return
  submitting.value = true
  try {
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/alerts/global`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        message: alertMessage.value.trim(),
        alert_type: alertType.value
      })
    })
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      throw new Error(err.detail || `Error HTTP ${resp.status}`)
    }
    showConfirmation.value = false
    alertMessage.value = ''
    showSuccessToast('🚨 Alerta global activada en las pantallas públicas')
    await refreshAll()
  } catch (err: any) {
    console.error('[AlertsView] Error activando alerta:', err)
    showErrorToast(err.message || 'Error al activar la alerta global')
  } finally {
    submitting.value = false
  }
}

const deactivateAlert = async () => {
  submitting.value = true
  try {
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/alerts/global`, {
      method: 'DELETE',
      headers: getAuthHeaders()
    })
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      throw new Error(err.detail || `Error HTTP ${resp.status}`)
    }
    showSuccessToast('✅ Alerta global desactivada. Las pantallas vuelven a los horarios.')
    await refreshAll()
  } catch (err: any) {
    console.error('[AlertsView] Error desactivando alerta:', err)
    showErrorToast(err.message || 'Error al desactivar la alerta global')
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  refreshAll()
})
</script>

<style scoped>
.alerts-page {
  padding: 1.25rem;
  background-color: #f1f5f9;
  min-height: calc(100vh - 4rem);
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.alerts-header {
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

.title-row {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 800;
  color: #0f172a;
}

.badge-count {
  font-size: 0.72rem;
  font-weight: 700;
  background: #f1f5f9;
  color: #475569;
  border: 1px solid #cbd5e1;
  padding: 0.15rem 0.55rem;
  border-radius: 9999px;
}

.page-subtitle {
  margin: 0.2rem 0 0;
  font-size: 0.84375rem;
  color: #64748b;
}

.btn-refresh {
  padding: 0.45rem 0.85rem;
  border-radius: 0.5rem;
  border: 1px solid #cbd5e1;
  background: white;
  color: #1e293b;
  font-size: 0.8125rem;
  font-weight: 700;
  cursor: pointer;
}

.btn-refresh:hover:not(:disabled) {
  background: #f8fafc;
}

/* Banner de estado */
.status-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  padding: 0.9rem 1.25rem;
  border-radius: 0.75rem;
  border: 1px solid #e2e8f0;
  border-left-width: 5px;
  background: white;
}

.banner-ok {
  border-left-color: #16a34a;
  background: #f0fdf4;
  border-color: #bbf7d0;
}

.banner-danger {
  border-left-color: #dc2626;
  background: #fef2f2;
  border-color: #fecaca;
}

.banner-left {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.status-icon {
  font-size: 1.5rem;
}

.banner-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 800;
  color: #0f172a;
}

.banner-sub {
  margin: 0.15rem 0 0;
  font-size: 0.8125rem;
  color: #475569;
}

.banner-right {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.live-dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
}

.dot-green {
  background: #16a34a;
}

.dot-red {
  background: #dc2626;
  box-shadow: 0 0 0 4px rgba(220, 38, 38, 0.25);
}

.btn-deactivate-top,
.btn-deactivate-main {
  padding: 0.55rem 1rem;
  border-radius: 0.5rem;
  border: none;
  background: #16a34a;
  color: white;
  font-size: 0.84375rem;
  font-weight: 800;
  cursor: pointer;
}

.btn-deactivate-top:hover:not(:disabled),
.btn-deactivate-main:hover:not(:disabled) {
  background: #15803d;
}

/* Alerta activa */
.active-alert-card {
  background: white;
  border-radius: 0.75rem;
  border: 2px solid #fca5a5;
  overflow: hidden;
  box-shadow: 0 4px 10px rgba(220, 38, 38, 0.08);
}

.active-alert-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0.75rem 1.125rem;
  background: #fef2f2;
  border-bottom: 1px solid #fecaca;
}

.active-meta {
  font-size: 0.8125rem;
  color: #475569;
}

.active-alert-body {
  padding: 1rem 1.25rem;
}

.active-message-text {
  margin: 0;
  font-size: 1.0625rem;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.45;
}

.active-alert-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  padding: 0.75rem 1.125rem;
  background: #f8fafc;
  border-top: 1px solid #e2e8f0;
}

.active-hint {
  font-size: 0.78125rem;
  color: #64748b;
}

/* Grid principal */
.composer-grid {
  display: grid;
  grid-template-columns: minmax(340px, 1.15fr) minmax(300px, 1fr);
  gap: 1rem;
  align-items: start;
}

@media (max-width: 1024px) {
  .composer-grid {
    grid-template-columns: 1fr;
  }
}

.panel-card {
  background: white;
  border-radius: 0.75rem;
  border: 1px solid #e2e8f0;
  overflow: hidden;
}

.panel-header {
  padding: 0.875rem 1.125rem;
  border-bottom: 1px solid #e2e8f0;
  background: #f8fafc;
}

.panel-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 800;
  color: #0f172a;
}

.panel-desc {
  margin: 0.15rem 0 0;
  font-size: 0.78125rem;
  color: #64748b;
}

.panel-body {
  padding: 1rem 1.125rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}

.label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.field-label {
  font-size: 0.78125rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.025em;
  color: #475569;
}

.btn-clear-text {
  background: none;
  border: none;
  color: #64748b;
  font-size: 0.75rem;
  font-weight: 700;
  cursor: pointer;
}

.btn-clear-text:hover {
  color: #dc2626;
}

/* Plantillas */
.templates-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.tpl-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.35rem 0.65rem;
  border-radius: 9999px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #1e293b;
  font-size: 0.78125rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.15s;
}

.tpl-chip:hover {
  background: #e2e8f0;
}

.tpl-chip.selected {
  background: #eff6ff;
  border-color: #2563eb;
  color: #1d4ed8;
}

/* Selector de gravedad */
.severity-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.5rem;
}

@media (max-width: 640px) {
  .severity-grid {
    grid-template-columns: 1fr;
  }
}

.sev-card {
  display: flex;
  align-items: flex-start;
  gap: 0.5rem;
  padding: 0.6rem 0.7rem;
  border-radius: 0.5rem;
  border: 2px solid #e2e8f0;
  background: #f8fafc;
  text-align: left;
  cursor: pointer;
  transition: all 0.15s;
}

.sev-card-icon {
  font-size: 1.125rem;
  line-height: 1.1;
}

.sev-card-text {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}

.sev-card-title {
  font-size: 0.8125rem;
  font-weight: 800;
  color: #0f172a;
}

.sev-card-desc {
  font-size: 0.6875rem;
  color: #64748b;
  line-height: 1.25;
}

.sev-opt-emergency.is-selected {
  background: #fef2f2;
  border-color: #dc2626;
}

.sev-opt-warning.is-selected {
  background: #fffbeb;
  border-color: #d97706;
}

.sev-opt-info.is-selected {
  background: #eff6ff;
  border-color: #2563eb;
}

.alert-textarea {
  width: 100%;
  padding: 0.65rem 0.8rem;
  border: 1px solid #cbd5e1;
  border-radius: 0.5rem;
  font-size: 0.9rem;
  color: #0f172a;
  resize: vertical;
  font-family: inherit;
}

.alert-textarea:focus {
  outline: none;
  border-color: #2563eb;
}

.textarea-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: #64748b;
}

.meta-ok {
  color: #15803d;
  font-weight: 700;
}

.meta-warn {
  color: #b45309;
  font-weight: 600;
}

.btn-activate {
  width: 100%;
  padding: 0.75rem 1rem;
  border: none;
  border-radius: 0.5rem;
  color: white;
  font-size: 0.9rem;
  font-weight: 800;
  cursor: pointer;
  transition: opacity 0.15s;
}

.btn-activate:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.btn-act-emergency {
  background: #dc2626;
}

.btn-act-warning {
  background: #d97706;
}

.btn-act-info {
  background: #2563eb;
}

/* Vista previa LED 2:1 */
.preview-stage {
  padding: 1rem;
  background: #0f172a;
  display: flex;
  align-items: center;
  justify-content: center;
}

.led-frame {
  width: 100%;
  aspect-ratio: 2 / 1;
  border-radius: 0.5rem;
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 0.45rem;
  color: white;
  border: 2px solid rgba(255, 255, 255, 0.2);
}

.led-emergency {
  background: linear-gradient(135deg, #7f1d1d, #dc2626);
}

.led-warning {
  background: linear-gradient(135deg, #78350f, #d97706);
}

.led-info {
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
}

.led-icon {
  font-size: 2rem;
  line-height: 1;
}

.led-badge {
  font-size: 0.6875rem;
  font-weight: 800;
  letter-spacing: 0.1em;
  background: rgba(0, 0, 0, 0.28);
  padding: 0.15rem 0.6rem;
  border-radius: 9999px;
}

.led-message {
  font-size: 1rem;
  font-weight: 800;
  line-height: 1.35;
  max-width: 92%;
  word-break: break-word;
}

.led-timestamp {
  font-size: 0.72rem;
  opacity: 0.85;
}

.preview-tips {
  padding: 0.75rem 1rem;
  font-size: 0.78125rem;
  color: #475569;
  background: #f8fafc;
  border-top: 1px solid #e2e8f0;
}

/* Historial */
.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.history-total {
  font-size: 0.75rem;
  font-weight: 700;
  color: #64748b;
}

.history-empty {
  padding: 1.5rem;
  text-align: center;
  color: #64748b;
  font-size: 0.875rem;
}

.history-table-wrap {
  overflow-x: auto;
}

.history-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8125rem;
}

.history-table th {
  background: #f8fafc;
  color: #475569;
  font-size: 0.72rem;
  font-weight: 800;
  text-transform: uppercase;
  text-align: left;
  padding: 0.6rem 0.85rem;
  border-bottom: 1px solid #e2e8f0;
}

.history-table td {
  padding: 0.6rem 0.85rem;
  border-bottom: 1px solid #f1f5f9;
  vertical-align: middle;
}

.history-table tr.row-active {
  background: #fef2f2;
}

.col-msg {
  max-width: 420px;
  color: #0f172a;
  font-weight: 600;
}

.col-nowrap {
  white-space: nowrap;
  color: #475569;
}

.severity-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.72rem;
  font-weight: 800;
  padding: 0.15rem 0.55rem;
  border-radius: 9999px;
  white-space: nowrap;
}

.sev-emergency,
.sev-error {
  background: #fee2e2;
  color: #991b1b;
}

.sev-warning {
  background: #fef3c7;
  color: #92400e;
}

.sev-info {
  background: #dbeafe;
  color: #1e40af;
}

.pill-live {
  background: #dc2626;
  color: white;
  font-size: 0.6875rem;
  font-weight: 800;
  padding: 0.15rem 0.5rem;
  border-radius: 9999px;
}

.btn-reuse {
  padding: 0.25rem 0.6rem;
  border-radius: 0.375rem;
  border: 1px solid #cbd5e1;
  background: white;
  color: #1e293b;
  font-size: 0.75rem;
  font-weight: 700;
  cursor: pointer;
}

.btn-reuse:hover {
  background: #eff6ff;
  border-color: #2563eb;
  color: #1d4ed8;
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

.modal-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.875rem 1.25rem;
  color: white;
}

.modal-head h4 {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 800;
}

.mhead-emergency {
  background: #dc2626;
}

.mhead-warning {
  background: #d97706;
}

.mhead-info {
  background: #2563eb;
}

.btn-close-modal {
  background: none;
  border: none;
  color: white;
  font-size: 1.1rem;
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

.modal-preview-box {
  padding: 0.75rem;
  border-radius: 0.5rem;
  border: 1px solid #e2e8f0;
  font-size: 0.84375rem;
}

.modal-preview-box p {
  margin: 0.25rem 0 0;
}

.mpb-emergency {
  background: #fef2f2;
  border-color: #fecaca;
  color: #7f1d1d;
}

.mpb-warning {
  background: #fffbeb;
  border-color: #fde68a;
  color: #78350f;
}

.mpb-info {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1e3a8a;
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
</style>
