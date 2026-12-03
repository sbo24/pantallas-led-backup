<template>
  <div class="vnnox-schedule-planner">
    <!-- Cabecera -->
    <div class="planner-header">
      <div class="header-main">
        <div class="title-with-pill">
          <h2 class="planner-title">Plan de Encendido y Suspensión de Pantallas</h2>
          <span class="badge-auto">VNNOX · Espectáculos</span>
        </div>
        <p class="planner-subtitle">
          Programa automáticamente cuándo se encienden y suspenden las pantallas LED en función de los espectáculos de cada día.
        </p>
      </div>

      <div class="header-actions">
        <div v-if="lastAppliedText" class="last-sync-pill" :title="lastAppliedDetail">
          ✅ Último envío: {{ lastAppliedText }}
        </div>
        <button
          type="button"
          class="btn-secondary btn-pdf"
          :disabled="days.length === 0"
          @click="exportSchedulePDF"
          title="Exportar informe visual en PDF con el plan de encendido y suspensión de pantallas"
        >
          📑 Exportar PDF
        </button>
        <button
          type="button"
          class="btn-secondary"
          :disabled="isSaving || isApplying"
          @click="savePlanOnly"
        >
          {{ isSaving ? '⏳ Guardando...' : '💾 Guardar Plan' }}
        </button>
        <button
          type="button"
          class="btn-primary"
          :disabled="isApplying || selectedPlayerIds.length === 0 || weeklyGroupedRules.length === 0"
          @click="openApplyModal"
        >
          {{ isApplying ? '⏳ Sincronizando...' : `🚀 Sincronizar 7 días con VNNOX (${weeklyGroupedRules.length} reglas)` }}
        </button>
      </div>
    </div>

    <!-- Banner de sincronización diaria automática -->
    <div class="autosync-banner" :class="{ 'is-paused': !rules.auto_sync_enabled }">
      <label class="autosync-toggle">
        <input type="checkbox" v-model="rules.auto_sync_enabled" />
        <span class="autosync-title">
          {{ rules.auto_sync_enabled ? '🤖 Renovación automática diaria ACTIVA' : '⏸️ Renovación automática diaria PAUSADA' }}
        </span>
      </label>
      <div class="autosync-meta">
        <span>Cada madrugada a las</span>
        <input type="time" v-model="rules.auto_sync_time" class="input-clean" :disabled="!rules.auto_sync_enabled" />
        <span>ShowsTrack renovará automáticamente en VNNOX los <strong>próximos 7 días agrupados por día de la semana</strong> (sin duplicados).</span>
      </div>
    </div>

    <!-- Sección 1: Pantallas objetivo -->
    <div class="section-card">
      <div class="section-header-row">
        <div>
          <h3 class="section-title">1. Pantallas incluidas en el plan</h3>
          <p class="section-hint">Selecciona las pantallas de VNNOX que recibirán esta programación.</p>
        </div>
        <div class="quick-links">
          <button type="button" class="btn-link" @click="selectOnlinePlayers" :disabled="onlinePlayersCount === 0">
            Seleccionar en línea ({{ onlinePlayersCount }})
          </button>
          <span class="sep">·</span>
          <button type="button" class="btn-link" @click="selectAllPlayers" :disabled="players.length === 0">
            Todas ({{ players.length }})
          </button>
          <span class="sep">·</span>
          <button type="button" class="btn-link" @click="selectedPlayerIds = []" :disabled="selectedPlayerIds.length === 0">
            Limpiar
          </button>
        </div>
      </div>

      <div v-if="isLoadingPlayers" class="inline-loading">⏳ Cargando pantallas de VNNOX...</div>
      <div v-else class="players-chips-grid">
        <label
          v-for="player in players"
          :key="player.player_id"
          class="player-chip"
          :class="{
            'is-selected': selectedPlayerIds.includes(player.player_id),
            'is-offline': !player.online
          }"
        >
          <input
            type="checkbox"
            :value="player.player_id"
            v-model="selectedPlayerIds"
          />
          <span class="status-dot" :class="player.online ? 'dot-on' : 'dot-off'"></span>
          <span class="chip-name">{{ player.name }}</span>
          <span class="chip-model">{{ player.product_name || 'VNNOX' }}</span>
        </label>
      </div>
    </div>

    <!-- Sección 2: Reglas automáticas basadas en espectáculos -->
    <div class="section-card">
      <div class="section-header-row">
        <div>
          <h3 class="section-title">2. Reglas de horario (en base a los espectáculos del día)</h3>
          <p class="section-hint">Define el rango de fechas y los márgenes antes del primer pase y después del último.</p>
        </div>
        <div class="preset-buttons">
          <button type="button" class="btn-preset" @click="setDatePreset(7)">Próximos 7 días</button>
          <button type="button" class="btn-preset" @click="setDatePreset(14)">Próximos 14 días</button>
          <button type="button" class="btn-preset" @click="setDatePreset(30)">Próximos 30 días</button>
        </div>
      </div>

      <div class="rules-grid">
        <!-- Rango de fechas -->
        <div class="rule-box">
          <span class="rule-label">📆 Rango de fechas</span>
          <div class="date-pair">
            <label class="field-inline">
              <span>Desde</span>
              <input type="date" v-model="startDate" @change="loadPreview" class="input-clean" />
            </label>
            <label class="field-inline">
              <span>Hasta</span>
              <input type="date" v-model="endDate" @change="loadPreview" class="input-clean" />
            </label>
          </div>
        </div>

        <!-- Regla de Encendido -->
        <div class="rule-box">
          <span class="rule-label">🟢 Encendido (Normal / OPEN)</span>
          <div class="radio-stack">
            <label class="radio-line">
              <input type="radio" value="before_first_show" v-model="rules.open_mode" @change="loadPreview" />
              <span>Automático:</span>
              <input
                type="number"
                v-model.number="rules.open_before_minutes"
                min="0"
                max="360"
                class="input-num"
                :disabled="rules.open_mode !== 'before_first_show'"
                @change="loadPreview"
              />
              <span>min antes del 1er show</span>
            </label>
            <label v-if="rules.open_mode === 'before_first_show'" class="sub-line">
              <span>No encender antes de:</span>
              <input type="time" v-model="rules.min_open_time" class="input-clean" @change="loadPreview" />
            </label>
            <label class="radio-line">
              <input type="radio" value="fixed" v-model="rules.open_mode" @change="loadPreview" />
              <span>Hora fija:</span>
              <input
                type="time"
                v-model="rules.open_fixed_time"
                class="input-clean"
                :disabled="rules.open_mode !== 'fixed'"
                @change="loadPreview"
              />
            </label>
          </div>
        </div>

        <!-- Regla de Suspensión -->
        <div class="rule-box">
          <span class="rule-label">🌙 Suspensión (Apagado / CLOSE)</span>
          <div class="radio-stack">
            <label class="radio-line">
              <input type="radio" value="after_last_show" v-model="rules.close_mode" @change="loadPreview" />
              <span>Automático:</span>
              <input
                type="number"
                v-model.number="rules.close_after_minutes"
                min="0"
                max="360"
                class="input-num"
                :disabled="rules.close_mode !== 'after_last_show'"
                @change="loadPreview"
              />
              <span>min tras finalizar último show</span>
            </label>
            <label class="radio-line">
              <input type="radio" value="fixed" v-model="rules.close_mode" @change="loadPreview" />
              <span>Hora fija:</span>
              <input
                type="time"
                v-model="rules.close_fixed_time"
                class="input-clean"
                :disabled="rules.close_mode !== 'fixed'"
                @change="loadPreview"
              />
            </label>
            <label class="checkbox-line">
              <input type="checkbox" v-model="rules.suspend_closed_days" />
              <span>Días sin espectáculos: suspender a las</span>
              <input
                type="time"
                v-model="rules.closed_day_suspend_time"
                class="input-clean"
                :disabled="!rules.suspend_closed_days"
              />
            </label>
          </div>
        </div>
      </div>
    </div>

    <!-- Sección 3: Calendario día a día -->
    <div class="section-card calendar-card">
      <div class="section-header-row">
        <div>
          <h3 class="section-title">3. Programación día a día ({{ days.length }} días)</h3>
          <p class="section-hint">
            Los días con espectáculos se activan automáticamente. Puedes marcar/desmarcar cualquier día o ajustar sus horas a mano.
          </p>
        </div>

        <div class="calendar-summary">
          <span class="sum-pill pill-green">🟢 {{ activeDaysCount }} activos</span>
          <span class="sum-pill pill-gray">🌙 {{ closedDaysCount }} cerrados</span>
          <button type="button" class="btn-preset" @click="resetAllManualOverrides" v-if="manualOverridesCount > 0">
            ↩ Restaurar automáticos ({{ manualOverridesCount }})
          </button>
          <button type="button" class="btn-preset" @click="loadPreview" :disabled="isLoadingPreview">
            {{ isLoadingPreview ? '⏳...' : '🔄 Recalcular' }}
          </button>
        </div>
      </div>

      <div v-if="isLoadingPreview && days.length === 0" class="state-box">
        ⏳ Calculando horarios según los espectáculos en base de datos...
      </div>

      <div v-else class="table-wrapper">
        <table class="schedule-table">
          <thead>
            <tr>
              <th class="col-active">Activa</th>
              <th class="col-date">Fecha</th>
              <th class="col-shows">Espectáculos del día</th>
              <th class="col-time">🟢 Encender</th>
              <th class="col-time">🌙 Suspender</th>
              <th class="col-origin">Origen</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="day in days"
              :key="day.date"
              :class="{
                'row-today': day.is_today,
                'row-closed': !day.active
              }"
            >
              <td class="col-active">
                <input
                  type="checkbox"
                  v-model="day.active"
                  @change="markDayManual(day)"
                  class="row-checkbox"
                />
              </td>

              <td class="col-date">
                <div class="date-cell">
                  <span class="weekday-text">{{ day.weekday_name }}</span>
                  <span class="date-text">{{ formatDateShort(day.date) }}</span>
                  <span v-if="day.is_today" class="today-badge">HOY</span>
                </div>
              </td>

              <td class="col-shows">
                <div v-if="day.has_shows" class="shows-info">
                  <span class="shows-count-pill">🎭 {{ day.events_count }} pases</span>
                  <span class="shows-span">
                    1º <strong>{{ day.first_show_time }}</strong> ({{ day.first_show_name }})
                    ➔ Últ. fin <strong>{{ day.last_show_end_time }}</strong> ({{ day.last_show_name }})
                  </span>
                </div>
                <div v-else class="no-shows-info">
                  🔒 Sin espectáculos programados (Parque cerrado)
                </div>
              </td>

              <td class="col-time">
                <input
                  v-if="day.active"
                  type="time"
                  v-model="day.open_time"
                  @change="markDayManual(day)"
                  class="table-time-input"
                />
                <span v-else class="muted-dash">—</span>
              </td>

              <td class="col-time">
                <input
                  v-if="day.active"
                  type="time"
                  v-model="day.close_time"
                  @change="markDayManual(day)"
                  class="table-time-input"
                />
                <span v-else class="closed-tag">
                  {{ rules.suspend_closed_days ? `Suspendido (${rules.closed_day_suspend_time})` : 'Sin regla' }}
                </span>
              </td>

              <td class="col-origin">
                <div class="origin-cell">
                  <span v-if="day.is_manual" class="origin-pill pill-manual">✏️ Manual</span>
                  <span v-else-if="day.has_shows" class="origin-pill pill-auto">⚡ Auto</span>
                  <span v-else class="origin-pill pill-off">Cerrado</span>

                  <button
                    v-if="day.is_manual"
                    type="button"
                    class="btn-reset-row"
                    title="Volver al cálculo automático"
                    @click="resetDayToAuto(day)"
                  >
                    ↩
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Modal de confirmación antes de enviar a VNNOX -->
    <div v-if="showApplyModal" class="modal-backdrop" @click="showApplyModal = false">
      <div class="modal-card" @click.stop>
        <div class="modal-header">
          <h4>🚀 Sincronizar Próximos 7 Días con VNNOX</h4>
          <button type="button" class="btn-close-modal" @click="showApplyModal = false">✕</button>
        </div>

        <div class="modal-body">
          <p class="modal-desc">
            Se guardará el calendario completo en ShowsTrack y se enviarán a VNNOX <strong>{{ weeklyGroupedRules.length }} reglas agrupadas</strong> para los próximos 7 días (sobrescribiendo las reglas anteriores):
          </p>

          <div class="today-rules-box">
            <div v-for="(r, idx) in weeklyGroupedRules" :key="idx" class="today-rule-row">
              <span class="rule-badge" :class="r.status === 'OPEN' ? 'rb-open' : 'rb-close'">
                {{ r.status === 'OPEN' ? '🟢 Normal' : '🌙 Suspendido' }}
              </span>
              <strong>{{ r.time }}</strong>
              <span class="rule-days-pill">{{ r.daysText }}</span>
            </div>
          </div>

          <ul class="confirm-players-list">
            <li v-for="name in selectedPlayerNames" :key="name">📺 {{ name }}</li>
          </ul>

          <p class="modal-note">
            {{ rules.auto_sync_enabled
              ? `Cada madrugada a las ${rules.auto_sync_time} ShowsTrack renovará automáticamente la ventana de los próximos 7 días en VNNOX.`
              : 'La renovación automática diaria está pausada.' }}
          </p>
        </div>

        <div class="modal-footer">
          <button type="button" class="btn-secondary" @click="showApplyModal = false" :disabled="isApplying">
            Cancelar
          </button>
          <button type="button" class="btn-primary" @click="executeApplyToVnnox" :disabled="isApplying">
            {{ isApplying ? '⏳ Sincronizando VNNOX...' : 'Sí, Sincronizar 7 Días' }}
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

interface VnnoxPlayer {
  player_id: string
  name: string
  product_name: string
  online: boolean
}

interface PreviewDay {
  date: string
  weekday_index: number
  weekday_name: string
  is_today: boolean
  has_shows: boolean
  events_count: number
  shows_count: number
  first_show_time: string | null
  first_show_name: string | null
  last_show_time: string | null
  last_show_end_time: string | null
  last_show_name: string | null
  active: boolean
  open_time: string
  close_time: string
  auto_open_time: string | null
  auto_close_time: string | null
  is_manual: boolean
}

const { showSuccessToast, showErrorToast } = useNotifications()
const authStore = useAuthStore()

const players = ref<VnnoxPlayer[]>([])
const selectedPlayerIds = ref<string[]>([])
const days = ref<PreviewDay[]>([])

const isLoadingPlayers = ref(false)
const isLoadingPreview = ref(false)
const isSaving = ref(false)
const isApplying = ref(false)
const showApplyModal = ref(false)

const toIsoDate = (d: Date) => {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

const todayDate = new Date()
const todayIso = toIsoDate(todayDate)
const defaultEnd = new Date(todayDate)
defaultEnd.setDate(todayDate.getDate() + 13)

const startDate = ref(todayIso)
const endDate = ref(toIsoDate(defaultEnd))

const rules = ref({
  auto_sync_enabled: true,
  auto_sync_time: '00:05',
  open_mode: 'before_first_show' as 'before_first_show' | 'fixed',
  open_before_minutes: 60,
  open_fixed_time: '09:00',
  min_open_time: '07:30',
  close_mode: 'after_last_show' as 'after_last_show' | 'fixed',
  close_after_minutes: 30,
  close_fixed_time: '22:00',
  suspend_closed_days: true,
  closed_day_suspend_time: '00:05'
})

const dayOverrides = ref<Record<string, { active: boolean; open_time?: string; close_time?: string }>>({})
const lastAppliedAt = ref<string | null>(null)
const lastAppliedBy = ref<string | null>(null)
const lastAppliedSummary = ref<any>(null)

const getAuthHeaders = (): Record<string, string> => {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = authStore.tokens?.accessToken
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }
  return headers
}

const onlinePlayersCount = computed(() => players.value.filter(p => p.online).length)
const activeDaysCount = computed(() => days.value.filter(d => d.active).length)
const closedDaysCount = computed(() => days.value.filter(d => !d.active).length)
const manualOverridesCount = computed(() => days.value.filter(d => d.is_manual).length)

const WEEKDAY_SHORT: Record<number, string> = {
  0: 'Lun',
  1: 'Mar',
  2: 'Mié',
  3: 'Jue',
  4: 'Vie',
  5: 'Sáb',
  6: 'Dom'
}

// Próximos 7 días a partir de hoy (o los primeros 7 de la tabla si el rango es otro)
const nextSevenDays = computed(() => {
  const fromToday = days.value.filter(d => d.date >= todayIso).slice(0, 7)
  return fromToday.length > 0 ? fromToday : days.value.slice(0, 7)
})

const weeklyGroupedRules = computed(() => {
  const groups = new Map<string, { status: 'OPEN' | 'CLOSE'; time: string; weekdays: number[] }>()

  const add = (status: 'OPEN' | 'CLOSE', time: string, weekdayIdx: number) => {
    const key = `${status}|${time}`
    const existing = groups.get(key)
    if (existing) {
      if (!existing.weekdays.includes(weekdayIdx)) {
        existing.weekdays.push(weekdayIdx)
      }
    } else {
      groups.set(key, { status, time, weekdays: [weekdayIdx] })
    }
  }

  for (const d of nextSevenDays.value) {
    if (d.active) {
      add('OPEN', d.open_time || rules.value.open_fixed_time, d.weekday_index)
      add('CLOSE', d.close_time || rules.value.close_fixed_time, d.weekday_index)
    } else if (rules.value.suspend_closed_days) {
      add('CLOSE', rules.value.closed_day_suspend_time || '00:05', d.weekday_index)
    }
  }

  return Array.from(groups.values())
    .sort((a, b) => {
      if (a.status !== b.status) return a.status === 'OPEN' ? -1 : 1
      return a.time.localeCompare(b.time)
    })
    .map(g => {
      const sortedWds = [...g.weekdays].sort((a, b) => a - b)
      return {
        status: g.status,
        time: g.time,
        daysText: sortedWds.length === 7 ? 'Todos los días' : sortedWds.map(w => WEEKDAY_SHORT[w]).join(', ')
      }
    })
})

const selectedPlayerNames = computed(() =>
  selectedPlayerIds.value.map(id => players.value.find(p => p.player_id === id)?.name || id)
)

const lastAppliedText = computed(() => {
  if (!lastAppliedAt.value) return ''
  try {
    const dt = new Date(lastAppliedAt.value)
    return dt.toLocaleString('es-ES', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
  } catch {
    return lastAppliedAt.value
  }
})

const lastAppliedDetail = computed(() => {
  if (!lastAppliedSummary.value) return ''
  const s = lastAppliedSummary.value
  return `Por ${lastAppliedBy.value || 'operador'} · ${s.schedules_count} reglas · ${s.success_count} OK / ${s.fail_count} fallo`
})

const formatDateShort = (iso: string) => {
  if (!iso) return ''
  const [y, m, d] = iso.split('-')
  return `${d}/${m}/${y}`
}

const selectOnlinePlayers = () => {
  selectedPlayerIds.value = players.value.filter(p => p.online).map(p => p.player_id)
}

const selectAllPlayers = () => {
  selectedPlayerIds.value = players.value.map(p => p.player_id)
}

const setDatePreset = (numDays: number) => {
  const s = new Date()
  const e = new Date()
  e.setDate(s.getDate() + numDays - 1)
  startDate.value = toIsoDate(s)
  endDate.value = toIsoDate(e)
  loadPreview()
}

const markDayManual = (day: PreviewDay) => {
  day.is_manual = true
  dayOverrides.value[day.date] = {
    active: day.active,
    open_time: day.open_time,
    close_time: day.close_time
  }
}

const resetDayToAuto = (day: PreviewDay) => {
  delete dayOverrides.value[day.date]
  day.is_manual = false
  day.active = day.has_shows
  day.open_time = day.auto_open_time || rules.value.open_fixed_time
  day.close_time = day.auto_close_time || rules.value.close_fixed_time
}

const resetAllManualOverrides = () => {
  dayOverrides.value = {}
  days.value.forEach(d => {
    d.is_manual = false
    d.active = d.has_shows
    d.open_time = d.auto_open_time || rules.value.open_fixed_time
    d.close_time = d.auto_close_time || rules.value.close_fixed_time
  })
}

const buildPlanPayload = () => ({
  player_ids: selectedPlayerIds.value,
  ...rules.value,
  day_overrides: dayOverrides.value
})

const loadPlayers = async () => {
  isLoadingPlayers.value = true
  try {
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/players`, {
      headers: getAuthHeaders()
    })
    if (!resp.ok) throw new Error('Error cargando pantallas de VNNOX')
    const data = await resp.json()
    players.value = data.players || []
  } catch (err: any) {
    console.error('[VnnoxSchedulePlanner] Error players:', err)
    showErrorToast(err.message || 'No se pudieron cargar las pantallas VNNOX')
  } finally {
    isLoadingPlayers.value = false
  }
}

const loadSavedPlan = async () => {
  try {
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-plan`, {
      headers: getAuthHeaders()
    })
    if (!resp.ok) return
    const data = await resp.json()
    const plan = data.plan
    if (!plan) return

    rules.value = {
      auto_sync_enabled: plan.auto_sync_enabled !== false,
      auto_sync_time: plan.auto_sync_time || '00:05',
      open_mode: plan.open_mode || 'before_first_show',
      open_before_minutes: plan.open_before_minutes ?? 60,
      open_fixed_time: plan.open_fixed_time || '09:00',
      min_open_time: plan.min_open_time || '07:30',
      close_mode: plan.close_mode || 'after_last_show',
      close_after_minutes: plan.close_after_minutes ?? 30,
      close_fixed_time: plan.close_fixed_time || '22:00',
      suspend_closed_days: plan.suspend_closed_days !== false,
      closed_day_suspend_time: plan.closed_day_suspend_time || '00:05'
    }
    dayOverrides.value = plan.day_overrides || {}
    selectedPlayerIds.value = Array.isArray(plan.player_ids) ? plan.player_ids : []
    lastAppliedAt.value = plan.last_applied_at || null
    lastAppliedBy.value = plan.last_applied_by || null
    lastAppliedSummary.value = plan.last_applied_summary || null
  } catch (err) {
    console.error('[VnnoxSchedulePlanner] Error cargando plan:', err)
  }
}

const loadPreview = async () => {
  isLoadingPreview.value = true
  try {
    const params = new URLSearchParams({
      start_date: startDate.value,
      end_date: endDate.value,
      open_mode: rules.value.open_mode,
      open_before_minutes: String(rules.value.open_before_minutes),
      open_fixed_time: rules.value.open_fixed_time,
      min_open_time: rules.value.min_open_time,
      close_mode: rules.value.close_mode,
      close_after_minutes: String(rules.value.close_after_minutes),
      close_fixed_time: rules.value.close_fixed_time
    })
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-preview?${params.toString()}`, {
      headers: getAuthHeaders()
    })
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      throw new Error(err.detail || 'Error calculando programación')
    }
    const data = await resp.json()
    const serverDays: PreviewDay[] = data.days || []

    // Aplicar overrides locales no guardados aún
    days.value = serverDays.map(d => {
      const localOv = dayOverrides.value[d.date]
      if (localOv) {
        return {
          ...d,
          is_manual: true,
          active: localOv.active,
          open_time: localOv.open_time || d.open_time,
          close_time: localOv.close_time || d.close_time
        }
      }
      return d
    })
  } catch (err: any) {
    console.error('[VnnoxSchedulePlanner] Error preview:', err)
    showErrorToast(err.message || 'Error calculando horarios')
  } finally {
    isLoadingPreview.value = false
  }
}

const savePlanOnly = async () => {
  isSaving.value = true
  try {
    const resp = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-plan`, {
      method: 'PUT',
      headers: getAuthHeaders(),
      body: JSON.stringify(buildPlanPayload())
    })
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      throw new Error(err.detail || 'Error guardando plan')
    }
    showSuccessToast('✅ Reglas y excepciones del plan guardadas')
  } catch (err: any) {
    showErrorToast(err.message || 'No se pudo guardar el plan')
  } finally {
    isSaving.value = false
  }
}

const openApplyModal = () => {
  if (selectedPlayerIds.value.length === 0) {
    showErrorToast('Selecciona al menos una pantalla')
    return
  }
  showApplyModal.value = true
}

const escapeHtml = (val: unknown): string =>
  String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')

const exportSchedulePDF = () => {
  const printWindow = window.open('', '_blank', 'width=1024,height=768')
  if (!printWindow) {
    showErrorToast('El navegador bloqueó la ventana emergente. Permite pop-ups para exportar el PDF.')
    return
  }

  const nowStr = new Date().toLocaleString('es-ES', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })

  const screensHtml = selectedPlayerNames.value.length > 0
    ? selectedPlayerNames.value.map(n => `<span class="pill pill-blue">📺 ${escapeHtml(n)}</span>`).join(' ')
    : '<span class="pill pill-gray">Sin pantallas seleccionadas</span>'

  const groupedHtml = weeklyGroupedRules.value
    .map(
      r => `
      <div class="rule-row">
        <span class="pill ${r.status === 'OPEN' ? 'pill-green' : 'pill-red'}">${r.status === 'OPEN' ? '🟢 Normal (Encender)' : '🌙 Suspendido (Apagar)'}</span>
        <strong>${escapeHtml(r.time)}</strong>
        <span class="pill pill-blue">${escapeHtml(r.daysText)}</span>
      </div>
    `
    )
    .join('')

  const rowsHtml = days.value
    .map(d => {
      const showsCol = d.has_shows
        ? `<strong>${d.events_count} pases</strong> · 1º ${escapeHtml(d.first_show_time)} (${escapeHtml(d.first_show_name)}) ➔ Últ. fin ${escapeHtml(d.last_show_end_time)}`
        : `<span style="color:#94a3b8;font-style:italic;">Sin espectáculos (Parque cerrado)</span>`
      const openCol = d.active
        ? `<span class="pill pill-green">🟢 ${escapeHtml(d.open_time)}</span>`
        : `<span style="color:#94a3b8;">—</span>`
      const closeCol = d.active
        ? `<span class="pill pill-amber">🌙 ${escapeHtml(d.close_time)}</span>`
        : `<span class="pill pill-gray">🌙 Suspendido (${escapeHtml(rules.value.closed_day_suspend_time)})</span>`
      const originCol = d.is_manual
        ? `<span class="pill pill-amber">Manual</span>`
        : d.has_shows
        ? `<span class="pill pill-green">Auto</span>`
        : `<span class="pill pill-gray">Cerrado</span>`

      return `
        <tr class="${!d.active ? 'row-closed' : ''}">
          <td><strong>${escapeHtml(d.weekday_name)}</strong> ${formatDateShort(d.date)}</td>
          <td>${showsCol}</td>
          <td>${openCol}</td>
          <td>${closeCol}</td>
          <td>${originCol}</td>
        </tr>
      `
    })
    .join('')

  const html = `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <title>Plan_Pantallas_VNNOX_${startDate.value}_a_${endDate.value}</title>
  <style>
    @page { size: A4 portrait; margin: 12mm; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
    body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; color: #0f172a; font-size: 11.5px; }
    .header { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #1e3a8a; padding-bottom: 10px; margin-bottom: 14px; }
    .title { margin: 0; font-size: 18px; font-weight: 800; }
    .sub { margin: 3px 0 0; font-size: 11px; color: #475569; }
    .meta { text-align: right; font-size: 11px; color: #334155; }
    .box { background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 9px 12px; margin-bottom: 12px; break-inside: avoid; }
    .box-title { font-size: 11px; font-weight: 800; text-transform: uppercase; color: #334155; margin-bottom: 6px; }
    .pill { display: inline-block; padding: 2px 7px; border-radius: 999px; font-weight: 700; font-size: 10px; margin: 2px 2px 2px 0; }
    .pill-blue { background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; }
    .pill-green { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }
    .pill-amber { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
    .pill-red { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
    .pill-gray { background: #f1f5f9; color: #64748b; border: 1px solid #cbd5e1; }
    .rule-row { display: flex; justify-content: space-between; align-items: center; padding: 4px 0; border-bottom: 1px solid #e2e8f0; }
    .rule-row:last-child { border-bottom: none; }
    table { width: 100%; border-collapse: collapse; font-size: 10.5px; border: 1px solid #cbd5e1; }
    th { background: #f1f5f9; color: #334155; font-size: 9.5px; font-weight: 800; text-transform: uppercase; text-align: left; padding: 6px 8px; border-bottom: 1px solid #cbd5e1; }
    td { padding: 6px 8px; border-bottom: 1px solid #e2e8f0; vertical-align: middle; }
    tr { break-inside: avoid; }
    .row-closed { background: #f8fafc; }
    .footer { margin-top: 14px; padding-top: 8px; border-top: 1px solid #e2e8f0; font-size: 10px; color: #64748b; display: flex; justify-content: space-between; }
  </style>
</head>
<body>
  <div class="header">
    <div>
      <h1 class="title">Plan de Encendido y Suspensión de Pantallas</h1>
      <p class="sub">Puy du Fou España · ShowsTrack + VNNOX</p>
    </div>
    <div class="meta">
      <div>Rango: <strong>${formatDateShort(startDate.value)} – ${formatDateShort(endDate.value)}</strong></div>
      <div>Exportado: <strong>${escapeHtml(nowStr)}</strong></div>
      <div>Días activos: <strong>${activeDaysCount.value}</strong> · Cerrados: <strong>${closedDaysCount.value}</strong></div>
    </div>
  </div>

  <div class="box">
    <div class="box-title">📺 Pantallas incluidas (${selectedPlayerIds.value.length})</div>
    <div>${screensHtml}</div>
    <div style="margin-top:6px;font-size:10px;color:#475569;">
      Renovación automática diaria: <strong>${rules.value.auto_sync_enabled ? `Activa (${escapeHtml(rules.value.auto_sync_time)})` : 'Pausada'}</strong>
    </div>
  </div>

  <div class="box">
    <div class="box-title">⚡ Reglas agrupadas de los próximos 7 días (VNNOX)</div>
    ${groupedHtml || '<span style="color:#64748b;">Sin reglas</span>'}
  </div>

  <table>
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

  <div class="footer">
    <span>ShowsTrack Admin · Puy du Fou España</span>
    <span>Control Programado VNNOX</span>
  </div>

  <script>
    window.onload = function() { setTimeout(() => window.print(), 200); };
  <\/script>
</body>
</html>`

  printWindow.document.open()
  printWindow.document.write(html)
  printWindow.document.close()
  showSuccessToast('📑 Vista PDF lista — elige "Guardar como PDF" en el diálogo')
}

const executeApplyToVnnox = async () => {
  isApplying.value = true
  try {
    const payload = {
      player_ids: selectedPlayerIds.value,
      days: nextSevenDays.value.map(d => ({
        date: d.date,
        active: d.active,
        open_time: d.open_time,
        close_time: d.close_time
      })),
      suspend_closed_days: rules.value.suspend_closed_days,
      closed_day_suspend_time: rules.value.closed_day_suspend_time,
      plan_config: buildPlanPayload()
    }

    const resp = await fetch(`${getApiBaseUrl()}/api/admin/vnnox/schedule-apply`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify(payload)
    })

    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      throw new Error(err.detail || 'Error enviando programación a VNNOX')
    }

    const result = await resp.json()
    if (result.plan) {
      lastAppliedAt.value = result.plan.last_applied_at || null
      lastAppliedBy.value = result.plan.last_applied_by || null
      lastAppliedSummary.value = result.plan.last_applied_summary || null
    }
    showApplyModal.value = false
    showSuccessToast(result.message || '🚀 Plan programado correctamente en VNNOX')
  } catch (err: any) {
    console.error('[VnnoxSchedulePlanner] Error apply:', err)
    showErrorToast(err.message || 'Error al enviar plan a VNNOX')
  } finally {
    isApplying.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadPlayers(), loadSavedPlan()])
  // Si no había pantallas guardadas, preseleccionar las que estén en línea
  if (selectedPlayerIds.value.length === 0 && players.value.length > 0) {
    selectOnlinePlayers()
  }
  await loadPreview()
})
</script>

<style scoped>
.vnnox-schedule-planner {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem;
  background-color: #f1f5f9;
  height: 100%;
  overflow-y: auto;
}

.planner-header {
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
  flex-wrap: wrap;
}

.planner-title {
  margin: 0;
  font-size: 1.125rem;
  font-weight: 800;
  color: #0f172a;
}

.badge-auto {
  font-size: 0.6875rem;
  font-weight: 800;
  padding: 0.15rem 0.55rem;
  border-radius: 9999px;
  background: #eff6ff;
  color: #1d4ed8;
  border: 1px solid #bfdbfe;
}

.planner-subtitle {
  margin: 0.25rem 0 0;
  font-size: 0.8125rem;
  color: #64748b;
}

.header-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.last-sync-pill {
  font-size: 0.75rem;
  font-weight: 700;
  color: #065f46;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  padding: 0.35rem 0.65rem;
  border-radius: 9999px;
}

.btn-primary {
  padding: 0.5rem 1rem;
  border-radius: 0.5rem;
  border: none;
  background: #2563eb;
  color: white;
  font-size: 0.8125rem;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s;
}

.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-secondary {
  padding: 0.5rem 0.9rem;
  border-radius: 0.5rem;
  border: 1px solid #cbd5e1;
  background: white;
  color: #1e293b;
  font-size: 0.8125rem;
  font-weight: 700;
  cursor: pointer;
}

.btn-secondary:hover:not(:disabled) {
  background: #f8fafc;
}

.btn-pdf {
  background: #fef2f2;
  color: #b91c1c;
  border-color: #fecaca;
}

.btn-pdf:hover:not(:disabled) {
  background: #fee2e2;
}

/* Auto-sync banner */
.autosync-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  border-left: 4px solid #16a34a;
  border-radius: 0.625rem;
  padding: 0.75rem 1.125rem;
}

.autosync-banner.is-paused {
  background: #f8fafc;
  border-color: #cbd5e1;
  border-left-color: #64748b;
}

.autosync-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
}

.autosync-toggle input {
  width: 1.05rem;
  height: 1.05rem;
  accent-color: #16a34a;
}

.autosync-title {
  font-size: 0.875rem;
  font-weight: 800;
  color: #065f46;
}

.autosync-banner.is-paused .autosync-title {
  color: #475569;
}

.autosync-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.45rem;
  font-size: 0.8125rem;
  color: #334155;
}

.today-rules-box {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 0.5rem;
  padding: 0.75rem;
}

.today-rule-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.875rem;
}

.rule-badge {
  font-size: 0.78125rem;
  font-weight: 700;
  padding: 0.2rem 0.55rem;
  border-radius: 9999px;
}

.rb-open {
  background: #dcfce7;
  color: #166534;
}

.rb-close {
  background: #fee2e2;
  color: #991b1b;
}

.rule-days-pill {
  font-size: 0.75rem;
  font-weight: 700;
  color: #1e40af;
  background: #dbeafe;
  padding: 0.15rem 0.5rem;
  border-radius: 0.375rem;
}

/* Cards */
.section-card {
  background: white;
  border-radius: 0.75rem;
  border: 1px solid #e2e8f0;
  padding: 1rem 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
}

.section-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.section-title {
  margin: 0;
  font-size: 0.9375rem;
  font-weight: 800;
  color: #0f172a;
}

.section-hint {
  margin: 0.15rem 0 0;
  font-size: 0.78125rem;
  color: #64748b;
}

.quick-links {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.btn-link {
  background: none;
  border: none;
  color: #2563eb;
  font-size: 0.8125rem;
  font-weight: 700;
  cursor: pointer;
  padding: 0;
}

.btn-link:disabled {
  color: #94a3b8;
  cursor: not-allowed;
}

.sep {
  color: #cbd5e1;
}

/* Player chips */
.players-chips-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.player-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.4rem 0.7rem;
  border-radius: 0.5rem;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  cursor: pointer;
  font-size: 0.8125rem;
  transition: all 0.15s;
}

.player-chip.is-selected {
  background: #eff6ff;
  border-color: #2563eb;
}

.player-chip.is-offline {
  opacity: 0.7;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot-on {
  background: #16a34a;
}

.dot-off {
  background: #94a3b8;
}

.chip-name {
  font-weight: 700;
  color: #0f172a;
}

.chip-model {
  font-size: 0.7rem;
  color: #64748b;
}

/* Rules grid */
.preset-buttons {
  display: flex;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.btn-preset {
  padding: 0.35rem 0.65rem;
  border-radius: 0.375rem;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  font-size: 0.75rem;
  font-weight: 700;
  cursor: pointer;
}

.btn-preset:hover {
  background: #e2e8f0;
}

.rules-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
  gap: 0.75rem;
}

.rule-box {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 0.625rem;
  padding: 0.75rem 0.9rem;
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}

.rule-label {
  font-size: 0.75rem;
  font-weight: 800;
  text-transform: uppercase;
  color: #475569;
  letter-spacing: 0.025em;
}

.date-pair {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

.field-inline {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  font-size: 0.75rem;
  font-weight: 600;
  color: #475569;
}

.radio-stack {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}

.radio-line,
.checkbox-line,
.sub-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.4rem;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #1e293b;
}

.sub-line {
  padding-left: 1.35rem;
  font-size: 0.75rem;
  color: #475569;
}

.input-clean,
.input-num {
  padding: 0.25rem 0.45rem;
  border: 1px solid #cbd5e1;
  border-radius: 0.375rem;
  background: white;
  font-size: 0.8125rem;
  font-weight: 700;
  color: #0f172a;
}

.input-num {
  width: 3.75rem;
}

.input-clean:disabled,
.input-num:disabled {
  background: #f1f5f9;
  color: #94a3b8;
}

/* Table */
.calendar-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.sum-pill {
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.25rem 0.6rem;
  border-radius: 9999px;
}

.pill-green {
  background: #ecfdf5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.pill-gray {
  background: #f1f5f9;
  color: #475569;
  border: 1px solid #cbd5e1;
}

.table-wrapper {
  overflow-x: auto;
  border: 1px solid #e2e8f0;
  border-radius: 0.5rem;
}

.schedule-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8125rem;
}

.schedule-table th {
  background: #f8fafc;
  color: #475569;
  font-size: 0.72rem;
  font-weight: 800;
  text-transform: uppercase;
  text-align: left;
  padding: 0.65rem 0.75rem;
  border-bottom: 1px solid #e2e8f0;
}

.schedule-table td {
  padding: 0.6rem 0.75rem;
  border-bottom: 1px solid #f1f5f9;
  vertical-align: middle;
}

.schedule-table tr.row-today {
  background: #eff6ff;
}

.schedule-table tr.row-closed {
  background: #f8fafc;
  color: #64748b;
}

.row-checkbox {
  width: 1rem;
  height: 1rem;
  accent-color: #2563eb;
  cursor: pointer;
}

.date-cell {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  white-space: nowrap;
}

.weekday-text {
  font-weight: 800;
  color: #0f172a;
}

.date-text {
  color: #475569;
}

.today-badge {
  font-size: 0.625rem;
  font-weight: 800;
  background: #2563eb;
  color: white;
  padding: 0.1rem 0.4rem;
  border-radius: 9999px;
}

.shows-info {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.shows-count-pill {
  font-size: 0.72rem;
  font-weight: 700;
  background: #e0f2fe;
  color: #0369a1;
  padding: 0.15rem 0.5rem;
  border-radius: 9999px;
  white-space: nowrap;
}

.shows-span {
  color: #334155;
  font-size: 0.78125rem;
}

.no-shows-info {
  font-size: 0.78125rem;
  color: #94a3b8;
  font-style: italic;
}

.table-time-input {
  padding: 0.25rem 0.45rem;
  border: 1px solid #cbd5e1;
  border-radius: 0.375rem;
  font-size: 0.8125rem;
  font-weight: 700;
  color: #0f172a;
  background: white;
}

.muted-dash {
  color: #cbd5e1;
}

.closed-tag {
  font-size: 0.75rem;
  color: #64748b;
  font-weight: 600;
}

.origin-cell {
  display: flex;
  align-items: center;
  gap: 0.35rem;
}

.origin-pill {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 0.15rem 0.45rem;
  border-radius: 0.375rem;
  white-space: nowrap;
}

.pill-auto {
  background: #ecfdf5;
  color: #047857;
}

.pill-manual {
  background: #fef3c7;
  color: #b45309;
}

.pill-off {
  background: #f1f5f9;
  color: #64748b;
}

.btn-reset-row {
  border: 1px solid #cbd5e1;
  background: white;
  border-radius: 0.25rem;
  padding: 0.1rem 0.35rem;
  cursor: pointer;
  font-size: 0.75rem;
}

.inline-loading,
.state-box {
  padding: 1.5rem;
  text-align: center;
  color: #64748b;
  font-size: 0.875rem;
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
  max-width: 480px;
  overflow: hidden;
  box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.25);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.875rem 1.25rem;
  background: #1e3a8a;
  color: white;
}

.modal-header h4 {
  margin: 0;
  font-size: 1rem;
  font-weight: 800;
}

.btn-close-modal {
  background: none;
  border: none;
  color: white;
  font-size: 1.125rem;
  cursor: pointer;
}

.modal-body {
  padding: 1.125rem 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
}

.modal-desc {
  margin: 0;
  font-size: 0.875rem;
  color: #1e293b;
}

.modal-summary-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.5rem;
}

.ms-item {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 0.5rem;
  padding: 0.5rem;
  text-align: center;
  display: flex;
  flex-direction: column;
}

.ms-val {
  font-size: 1.125rem;
  font-weight: 800;
  color: #1d4ed8;
}

.ms-lbl {
  font-size: 0.7rem;
  font-weight: 600;
  color: #64748b;
}

.confirm-players-list {
  margin: 0;
  padding: 0.6rem 0.85rem;
  list-style: none;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 0.5rem;
  max-height: 150px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-size: 0.8125rem;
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
</style>
