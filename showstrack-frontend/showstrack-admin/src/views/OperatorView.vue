<template>
  <div class="operator-view">
    <!-- Header con título, selector de distribución y reloj -->
    <div class="operator-header">
      <div class="header-branding">
        <div class="brand-row">
          <h1 class="operator-title">Panel de Control de Operador</h1>
          <span class="badge-brand">Puy du Fou España</span>
        </div>
        <p class="operator-tagline">Supervisión en directo de pantallas LED y control de espectáculos</p>
      </div>

      <div class="header-actions">
        <!-- Selector de Modo de Visualización / Distribución -->
        <div class="layout-switcher">
          <span class="switcher-label">Vista:</span>
          <div class="mode-buttons-group">
            <button 
              type="button" 
              class="btn-mode"
              :class="{ active: layoutMode === 'split' }"
              @click="layoutMode = 'split'"
              title="Vista balanceada (Preview + Controles en paralelo)"
            >
              <Squares2X2Icon class="w-4 h-4" />
              <span class="btn-text">Dividida</span>
            </button>
            <button 
              type="button" 
              class="btn-mode"
              :class="{ active: layoutMode === 'controls_only' }"
              @click="layoutMode = 'controls_only'"
              title="Expandir controles a pantalla completa (Ideal para configurar y ver todo sin reducir zoom)"
            >
              <ComputerDesktopIcon class="w-4 h-4" />
              <span class="btn-text">Solo Controles</span>
            </button>
            <button 
              type="button" 
              class="btn-mode"
              :class="{ active: layoutMode === 'preview_only' }"
              @click="layoutMode = 'preview_only'"
              title="Ver solo la pantalla pública en gran tamaño"
            >
              <TvIcon class="w-4 h-4" />
              <span class="btn-text">Solo Preview</span>
            </button>
          </div>
        </div>

        <ClockDisplay />
      </div>
    </div>

    <!-- Layout principal adaptable -->
    <div class="operator-main" :class="['layout-' + layoutMode]">
      <!-- Columna izquierda: Preview de pantallas públicas -->
      <div v-show="layoutMode !== 'controls_only'" class="preview-section">
        <div class="section-card-header">
          <div class="title-with-pill">
            <h2 class="section-title inline-flex items-center gap-2">
              <TvIcon class="w-4 h-4 text-indigo-600" />
              <span>Preview Pantallas Públicas</span>
            </h2>
            <span class="badge-status-live">EN VIVO</span>
          </div>
          <button 
            type="button" 
            class="btn-panel-toggle inline-flex items-center gap-1.5"
            @click="layoutMode = layoutMode === 'preview_only' ? 'split' : 'preview_only'"
            :title="layoutMode === 'preview_only' ? 'Volver a vista dividida' : 'Maximizar preview'"
          >
            <Squares2X2Icon v-if="layoutMode === 'preview_only'" class="w-3.5 h-3.5" />
            <ArrowsPointingOutIcon v-else class="w-3.5 h-3.5" />
            <span>{{ layoutMode === 'preview_only' ? 'Dividir' : 'Maximizar' }}</span>
          </button>
        </div>

        <div class="preview-wrapper">
          <div class="preview-container">
            <iframe 
              ref="publicPreviewFrame"
              :src="publicDisplayUrl"
              class="public-display-iframe"
              title="Preview Pantallas Públicas en Vivo"
              loading="eager"
            ></iframe>
          </div>
        </div>
        
        <!-- Controles del preview -->
        <div class="preview-controls">
          <label v-if="authStore.isAdmin" class="demo-toggle">
            <input 
              type="checkbox" 
              v-model="demoMode"
              @change="onDemoModeChange"
            />
            <span>Modo Demo</span>
          </label>
          <span v-else class="cecom-role-note inline-flex items-center gap-1.5">
            <EyeIcon class="w-4 h-4 text-indigo-600" />
            <span>Modo CECOM (espectáculos, mensaje y pantallas)</span>
          </span>
          
          <div class="preview-action-links">
            <a 
              :href="publicDisplayUrl" 
              target="_blank" 
              rel="noopener noreferrer" 
              class="link-open-screen inline-flex items-center gap-1.5"
            >
              <ArrowTopRightOnSquareIcon class="w-3.5 h-3.5" />
              <span>Abrir Pantalla Completa</span>
            </a>
            <BaseButton 
              @click="refreshPreview"
              variant="secondary"
              size="sm"
            >
              <ArrowPathIcon class="w-3.5 h-3.5 mr-1 inline" />
              Refrescar
            </BaseButton>
          </div>
        </div>
      </div>

      <!-- Columna derecha: Controles de operador -->
      <div v-show="layoutMode !== 'preview_only'" class="controls-section">
        <div class="section-card-header tabs-header">
          <div class="section-tabs">
            <button 
              type="button"
              class="tab-btn inline-flex items-center gap-1.5" 
              :class="{ active: activeTab === 'shows' }"
              @click="activeTab = 'shows'"
            >
              <SparklesIcon class="w-4 h-4" />
              <span>Espectáculos en Vivo</span>
            </button>
            <button 
              v-if="authStore.isAdmin"
              type="button"
              class="tab-btn inline-flex items-center gap-1.5" 
              :class="{ active: activeTab === 'slides' }"
              @click="activeTab = 'slides'"
            >
              <PhotoIcon class="w-4 h-4" />
              <span>Rotación e Imágenes</span>
            </button>
          </div>

          <button 
            type="button" 
            class="btn-panel-toggle inline-flex items-center gap-1.5"
            @click="layoutMode = layoutMode === 'controls_only' ? 'split' : 'controls_only'"
            :title="layoutMode === 'controls_only' ? 'Volver a vista dividida' : 'Expandir controles a pantalla completa'"
          >
            <Squares2X2Icon v-if="layoutMode === 'controls_only'" class="w-3.5 h-3.5" />
            <ArrowsPointingOutIcon v-else class="w-3.5 h-3.5" />
            <span>{{ layoutMode === 'controls_only' ? 'Dividir' : 'Ancho Completo' }}</span>
          </button>
        </div>

        <template v-if="activeTab === 'shows'">
          <div class="shows-tab-content">
            <ShowsControlGrid 
              :demo-mode="demoMode"
              :shows="uniqueShows"
              :is-loading="isLoadingShows"
              :error="showsError"
              @override-applied="onOverrideApplied"
              class="control-grid"
            />
            
            <!-- Mensaje personalizado -->
            <div class="message-section">
              <h3 class="subsection-title inline-flex items-center gap-1.5">
                <ChatBubbleLeftEllipsisIcon class="w-4 h-4 text-indigo-600" />
                <span>Mensaje Personalizado en Pantalla</span>
              </h3>
              <div class="preset-messages-row">
                <button
                  v-for="preset in presetMessages"
                  :key="preset.label"
                  type="button"
                  class="preset-msg-chip inline-flex items-center gap-1.5"
                  :class="{ active: customMessage.trim() === preset.text }"
                  @click="customMessage = preset.text"
                  :title="preset.text"
                >
                  <component :is="preset.icon" class="w-3.5 h-3.5 shrink-0" />
                  <span>{{ preset.label }}</span>
                </button>
              </div>
              <div class="message-editor">
                <textarea
                  v-model="customMessage"
                  placeholder="Mensaje que aparecerá en el pie de las pantallas públicas..."
                  class="message-input"
                  rows="2"
                  maxlength="100"
                ></textarea>
                <div class="message-actions">
                  <span class="char-count">{{ customMessage.length }}/100</span>
                  <BaseButton 
                    @click="showPublishMessageModal = true"
                    :disabled="!customMessage.trim()"
                    variant="primary"
                    size="sm"
                  >
                    <PaperAirplaneIcon class="w-3.5 h-3.5 mr-1 inline" />
                    Publicar Mensaje
                  </BaseButton>
                </div>
              </div>
            </div>
          </div>
        </template>

        <template v-else-if="activeTab === 'slides' && authStore.isAdmin">
          <div class="slides-tab-content">
            <SlidesScheduleControl />
          </div>
        </template>
      </div>
    </div>

    <ConfirmActionModal
      :is-open="showPublishMessageModal"
      title="Publicar mensaje en pantallas LED"
      :message="`¿Publicar el siguiente mensaje en el pie de todas las pantallas públicas?\n\n&quot;${customMessage.trim()}&quot;`"
      details="Se mostrará a los visitantes en todas las pantallas públicas del parque en menos de 30 segundos."
      confirm-text="Sí, publicar mensaje"
      variant="info"
      @confirm="confirmPublishMessage"
      @cancel="showPublishMessageModal = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useNotifications } from '@/composables'
import { useAuthStore } from '@/stores/auth'
import { getApiBaseUrl } from '@/utils/api'
import ClockDisplay from '@/components/operator/ClockDisplay.vue'
import ShowsControlGrid from '@/components/operator/ShowsControlGrid.vue'
import SlidesScheduleControl from '@/components/operator/SlidesScheduleControl.vue'
import BaseButton from '@/components/BaseButton.vue'
import ConfirmActionModal from '@/components/ConfirmActionModal.vue'
import {
  Squares2X2Icon,
  ComputerDesktopIcon,
  TvIcon,
  ArrowsPointingOutIcon,
  EyeIcon,
  ArrowTopRightOnSquareIcon,
  ArrowPathIcon,
  SparklesIcon,
  PhotoIcon,
  ChatBubbleLeftEllipsisIcon,
  PaperAirplaneIcon,
  DevicePhoneMobileIcon,
  CloudIcon,
  ClockIcon,
  MoonIcon,
  ArrowRightOnRectangleIcon
} from '@heroicons/vue/24/outline'

// Estado reactivo
const activeTab = ref<'shows' | 'slides'>('shows')
const layoutMode = ref<'split' | 'controls_only' | 'preview_only'>('split')
const demoMode = ref(false)
const customMessage = ref('')
const showPublishMessageModal = ref(false)

const confirmPublishMessage = async () => {
  showPublishMessageModal.value = false
  await saveCustomMessage()
}

// Mensajes predeterminados rápidos (máx. 100 caracteres)
const presetMessages = [
  {
    icon: DevicePhoneMobileIcon,
    label: 'APP Oficial',
    text: 'Consulte toda la información a tiempo real en la APP oficial'
  },
  {
    icon: CloudIcon,
    label: 'Meteorología',
    text: 'Por condiciones meteorológicas, algunos horarios pueden sufrir cambios'
  },
  {
    icon: ClockIcon,
    label: 'Antelación',
    text: 'Recomendamos acudir a los espectáculos con 30 minutos de antelación'
  },
  {
    icon: MoonIcon,
    label: 'Últimos pases',
    text: 'Últimos pases del día. Gracias por su visita a Puy du Fou España'
  },
  {
    icon: ArrowRightOnRectangleIcon,
    label: 'Cierre del parque',
    text: 'El parque cerrará próximamente. Les deseamos un feliz regreso'
  }
]
const publicPreviewFrame = ref<HTMLIFrameElement>()
const iframeReloadKey = ref(0)

// URL de la pantalla pública adaptada dinámicamente al host de la red interna o localhost
const publicDisplayUrl = computed(() => {
  const t = iframeReloadKey.value
  if (typeof window === 'undefined') {
    return 'http://172.26.131.240:8081/'
  }
  const hostname = window.location.hostname
  const port = (hostname === '172.26.131.240' || window.location.port === '3001') ? '8081' : '8080'
  const protocol = window.location.protocol
  const baseUrl = `${protocol}//${hostname}:${port}/`
  
  const params = new URLSearchParams()
  if (demoMode.value) {
    params.set('demo', 'true')
  }
  if (t > 0) {
    params.set('_t', t.toString())
  }
  const queryString = params.toString()
  return queryString ? `${baseUrl}?${queryString}` : baseUrl
})

// Función para forzar recarga inmediata del iframe
const reloadIframe = () => {
  iframeReloadKey.value = Date.now()
  if (publicPreviewFrame.value) {
    publicPreviewFrame.value.src = publicDisplayUrl.value
  }
}

// Estado centralizado de shows
const shows = ref<any[]>([])
const isLoadingShows = ref(false)
const showsError = ref('')

// Computed para filtrar shows únicos (agrupar por show_id)
// Esto evita que aparezcan múltiples filas para el mismo show si hay varios pases
const uniqueShows = computed(() => {
  if (!shows.value || shows.value.length === 0) return []
  
  const uniqueMap = new Map()
  
  shows.value.forEach(show => {
    // Si ya existe este show_id, nos quedamos con el que tenga el pase más temprano
    // (Asumiendo que la API ya devuelve ordenado, el primero suele ser el correcto,
    // pero por seguridad comparamos start_time)
    if (!uniqueMap.has(show.show_id)) {
      uniqueMap.set(show.show_id, show)
    } else {
      const existing = uniqueMap.get(show.show_id)
      // Comparar horas (formato HH:MM)
      if (show.current_pass?.start_time < existing.current_pass?.start_time) {
        uniqueMap.set(show.show_id, show)
      }
    }
  })
  
  return Array.from(uniqueMap.values())
})

// Composables
const { showSuccessToast, showErrorToast } = useNotifications()
const authStore = useAuthStore()

// Función para obtener token de autenticación
const getAccessToken = () => {
  try {
    // Método 1: desde el store Pinia (más confiable)
    if (authStore.tokens?.accessToken) {
      console.log('[OperatorView] Token obtenido desde store Pinia')
      return authStore.tokens.accessToken
    }
    
    // Método 2: desde localStorage (Pinia persistido)
    const authData = localStorage.getItem('auth')
    if (authData) {
      const parsedAuth = JSON.parse(authData)
      if (parsedAuth.tokens?.accessToken) {
        console.log('[OperatorView] Token obtenido desde localStorage')
        return parsedAuth.tokens.accessToken
      }
    }
    
    // Método 3: desde sessionStorage
    const sessionAuth = sessionStorage.getItem('auth')
    if (sessionAuth) {
      const parsedAuth = JSON.parse(sessionAuth)
      if (parsedAuth.tokens?.accessToken) {
        console.log('[OperatorView] Token obtenido desde sessionStorage')
        return parsedAuth.tokens.accessToken
      }
    }
    
    console.warn('[OperatorView] No se encontró token de autenticación en ninguna fuente')
    return null
  } catch (error) {
    console.error('[OperatorView] Error al obtener token:', error)
    return null
  }
}

// Funciones de carga de datos centralizadas
const loadDemoData = async () => {
  try {
    const response = await fetch('/data/demo-data.json')
    if (!response.ok) throw new Error('Failed to load demo data')
    
    const data = await response.json()
    
    return data.shows.map((show: any) => ({
      id: show.show_id,
      show_id: show.show_id, // Mantener ambas propiedades por compatibilidad
      name: show.show_name,
      show_name: show.show_name, // Mantener ambas propiedades por compatibilidad
      selected_icon_filename: show.selected_icon_filename,
      current_pass: show.current_pass,
      next_pass: show.next_pass,
      custom_lead_time_access_minutes: 30,
      hasOverride: false
    }))
  } catch (error) {
    console.error('Error loading demo data:', error)
    throw error
  }
}

const getIconForShow = (showName: string): string | undefined => {
  const iconMap: Record<string, string> = {
    'El Último Cantar': 'show-01.png',
    'A Pluma y Espada': 'show-02.png',
    'Allende la Mar Océana': 'show-03.png',
    'Cetrería de Reyes': 'show-04.png',
    'El Misterio de Sorbaces': 'show-05.png',
    'El tambor de la Libertad': 'show-06.png',
    'El Tambor de la Libertad': 'show-06.png',
    'De Tal Palo': 'show-07.png',
    'El Espadero de Vivar': 'show-08.png',
    'El Sueño de Toledo': 'night-show.png',
    'La Alegría de la Navidad': 'show-04.png',
    'Mercadillo de Navidad': 'show-04.png'
  }
  
  if (!showName) return undefined
  
  // 1. Exact match
  if (iconMap[showName]) return iconMap[showName]
  
  // 2. Normalized match (NFC)
  const normalize = (str: string) => str.normalize('NFC')
  const normalizedName = normalize(showName)
  const exactKey = Object.keys(iconMap).find(k => normalize(k) === normalizedName)
  if (exactKey) return iconMap[exactKey]
  
  // 3. Case insensitive
  const lowerName = normalizedName.toLowerCase()
  const mapKey = Object.keys(iconMap).find(k => normalize(k).toLowerCase() === lowerName)
  if (mapKey) return iconMap[mapKey]
  
  // 4. Partial match for Navidad
  if (lowerName.includes('navidad')) return 'show-04.png'
  
  return undefined
}

// Función para formatear tiempo sin segundos
const formatTime = (timeString: string) => {
  if (!timeString || timeString === '--:--') return '--:--'
  
  // Si viene con segundos (HH:MM:SS), extraer solo HH:MM
  if (timeString.includes(':') && timeString.split(':').length === 3) {
    const [hours, minutes] = timeString.split(':')
    return `${hours}:${minutes}`
  }
  
  // Si ya está en formato HH:MM, devolverlo tal como está
  return timeString
}

const loadRealData = async () => {
  try {
    console.log('[OperatorView] Cargando espectáculos públicos desde /api/public/schedules...')
    const response = await fetch(`${getApiBaseUrl()}/api/public/schedules?include_tomorrow=false`, {
      cache: 'no-store'
    })
    
    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(`Error al cargar datos públicos: ${response.status} ${errorText}`)
    }
    
    const data = await response.json()
    console.log('[OperatorView] Espectáculos públicos cargados:', data.shows?.length || 0, 'shows')
    
    const rawShows = data.shows || []
    
    return rawShows.map((show: any) => ({
      id: show.show_id || show.id,
      show_id: show.show_id || show.id,
      event_id: show.current_pass?.event_id,
      name: show.show_name || show.name,
      show_name: show.show_name || show.name,
      selected_icon_filename: show.selected_icon_filename || getIconForShow(show.show_name || show.name),
      current_pass: show.current_pass ? {
        start_time: formatTime(show.current_pass.start_time),
        status: show.current_pass.status || 'PROGRAMADO',
        event_date: show.current_pass.event_date,
        event_id: show.current_pass.event_id
      } : null,
      next_pass: show.next_pass ? {
        start_time: formatTime(show.next_pass.start_time),
        status: show.next_pass.status || 'PROGRAMADO',
        event_date: show.next_pass.event_date,
        event_id: show.next_pass.event_id
      } : null,
      custom_lead_time_access_minutes: show.custom_lead_time_access_minutes || 30,
      hasOverride: show.hasOverride || show.current_pass?.has_override || false,
      overrideReason: show.overrideReason || show.current_pass?.override_reason || null
    }))
  } catch (error) {
    console.error('Error loading real data:', error)
    throw error
  }
}

const loadShows = async () => {
  console.log('[OperatorView] Cargando shows, demoMode:', demoMode.value)
  isLoadingShows.value = true
  showsError.value = ''
  
  try {
    if (demoMode.value) {
      shows.value = await loadDemoData()
    } else {
      shows.value = await loadRealData()
    }
  } catch (error) {
    console.error('Error loading shows:', error)
    showsError.value = 'Error al cargar los espectáculos'
  } finally {
    isLoadingShows.value = false
  }
}

// Métodos
const onDemoModeChange = async () => {
  // Recargar shows cuando cambie el modo demo
  await loadShows()
  reloadIframe()
}

const refreshPreview = async () => {
  await loadShows()
  reloadIframe()
  showSuccessToast('Preview actualizado')
}

const loadCurrentCustomMessage = async () => {
  try {
    const authStore = useAuthStore()
    if (!authStore.tokens?.accessToken) {
      console.warn('[OperatorView] No access token available for loading custom message')
      return
    }
    
    const response = await fetch(`${getApiBaseUrl()}/api/admin/config/custom-message`, {
      headers: {
        'Authorization': `Bearer ${authStore.tokens.accessToken}`
      }
    })
    
    if (response.ok) {
      const data = await response.json()
      if (data.has_message && data.custom_message) {
        customMessage.value = data.custom_message
        console.log('[OperatorView] Current custom message loaded:', data.custom_message)
      }
    }
  } catch (error) {
    console.warn('[OperatorView] Error loading current custom message:', error)
  }
}

const onOverrideApplied = async (data: { showId: number; status: string; reason: string }) => {
  console.log('[OperatorView] Override aplicado recibido:', data)
  
  if (data.status === 'REVERTIDO') {
    console.log('[OperatorView] Override revertido - recargando datos desde API')
  } else {
    console.log('[OperatorView] Override aplicado - recargando datos desde API')
  }
  
  // RECARGAR datos desde API para reflejar el override real
  await loadShows()
  // Actualizar también la pantalla pública para reflejar el override al instante
  reloadIframe()
}

const saveCustomMessage = async () => {
  try {
    console.log('[OperatorView] Guardando mensaje personalizado:', customMessage.value)
    
    // Get auth token
    const authStore = useAuthStore()
    if (!authStore.tokens?.accessToken) {
      throw new Error('No authentication token available')
    }
    
    // Prepare message data
    const messageData = {
      message: customMessage.value?.trim() || null
    }
    
    // API call to save custom message
    const response = await fetch(`${getApiBaseUrl()}/api/admin/config/custom-message`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${authStore.tokens.accessToken}`
      },
      body: JSON.stringify(messageData)
    })
    
    if (!response.ok) {
      const errorData = await response.json()
      throw new Error(errorData.detail || 'Error al guardar mensaje')
    }
    
    const result = await response.json()
    console.log('[OperatorView] Mensaje guardado exitosamente:', result)
    
    showSuccessToast('Mensaje personalizado guardado')
    
    // Refresh preview and controls to show the new message
    await loadShows()
    reloadIframe()
  } catch (error) {
    console.error('[OperatorView] Error guardando mensaje personalizado:', error)
    showErrorToast('Error al guardar mensaje personalizado')
  }
}

// Auto-refresh functionality
let autoRefreshInterval: NodeJS.Timeout | null = null

const startAutoRefresh = () => {
  // Limpiar intervalo existente si lo hay
  if (autoRefreshInterval) {
    clearInterval(autoRefreshInterval)
  }
  
  // Actualizar cada 30 segundos (mismo intervalo que pantallas públicas)
  autoRefreshInterval = setInterval(async () => {
    console.log('[OperatorView] Auto-refresh: recargando datos...')
    await loadShows()
  }, 30000) // 30 segundos
}

const stopAutoRefresh = () => {
  if (autoRefreshInterval) {
    clearInterval(autoRefreshInterval)
    autoRefreshInterval = null
  }
}

onMounted(() => {
  // Cargar shows al montar el componente
  loadShows()
  
  // Iniciar auto-refresh
  startAutoRefresh()
  
  // Cargar mensaje personalizado existente
  loadCurrentCustomMessage()
})

// Limpiar intervalo al desmontar el componente
onUnmounted(() => {
  stopAutoRefresh()
})
</script>

<style scoped>
.operator-view {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-height: 100vh;
  padding: 0.875rem 1.25rem;
  background-color: #f1f5f9;
  box-sizing: border-box;
  overflow: hidden;
  font-family: inherit;
}

/* Header estilizado */
.operator-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 1rem;
  margin-bottom: 0.875rem;
  padding: 0.75rem 1.25rem;
  background: white;
  border-radius: 0.75rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
  border: 1px solid #e2e8f0;
  flex-shrink: 0;
}

.header-branding {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}

.brand-row {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}

.operator-title {
  font-size: 1.375rem;
  font-weight: 800;
  color: #0f172a;
  margin: 0;
  letter-spacing: -0.015em;
}

.badge-brand {
  font-size: 0.6875rem;
  font-weight: 700;
  text-transform: uppercase;
  background: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
  padding: 0.2rem 0.5rem;
  border-radius: 9999px;
  letter-spacing: 0.025em;
}

.operator-tagline {
  margin: 0;
  font-size: 0.8125rem;
  color: #64748b;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 1.25rem;
  flex-wrap: wrap;
}

/* Selector de Distribución */
.layout-switcher {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background: #f8fafc;
  padding: 0.25rem 0.375rem;
  border-radius: 0.5rem;
  border: 1px solid #e2e8f0;
}

.switcher-label {
  font-size: 0.75rem;
  font-weight: 700;
  color: #64748b;
  padding-left: 0.25rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.mode-buttons-group {
  display: flex;
  gap: 0.25rem;
}

.btn-mode {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.35rem 0.625rem;
  border: 1px solid transparent;
  background: transparent;
  border-radius: 0.375rem;
  font-size: 0.75rem;
  font-weight: 700;
  color: #475569;
  cursor: pointer;
  transition: all 0.15s ease;
}

.btn-mode:hover {
  color: #0f172a;
  background: #e2e8f0;
}

.btn-mode.active {
  background: white;
  color: #2563eb;
  border-color: #cbd5e1;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
}

/* Layout Principal con distribución dinámica */
.operator-main {
  flex: 1;
  display: grid;
  gap: 1.25rem;
  min-height: 0;
  overflow: hidden;
  transition: all 0.25s ease;
}

/* Modo Dividido: 45% Preview - 55% Controles (Mucho más espacio para el operador!) */
.operator-main.layout-split {
  grid-template-columns: minmax(360px, 1fr) minmax(480px, 1.25fr);
}

/* Modo Solo Controles: 100% de ancho */
.operator-main.layout-controls_only {
  grid-template-columns: 1fr;
}

/* Modo Solo Preview: 100% de ancho */
.operator-main.layout-preview_only {
  grid-template-columns: 1fr;
}

/* Paneles */
.preview-section,
.controls-section {
  background: white;
  border-radius: 0.75rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
  border: 1px solid #e2e8f0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
}

.section-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.75rem 1.125rem;
  background: white;
  border-bottom: 1px solid #e2e8f0;
  flex-shrink: 0;
}

.title-with-pill {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.section-title {
  font-size: 0.9375rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0;
}

.badge-status-live {
  font-size: 0.625rem;
  font-weight: 800;
  background: #ecfdf5;
  color: #059669;
  border: 1px solid #a7f3d0;
  padding: 0.15rem 0.4rem;
  border-radius: 9999px;
  letter-spacing: 0.05em;
}

.btn-panel-toggle {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  color: #475569;
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.25rem 0.625rem;
  border-radius: 0.375rem;
  cursor: pointer;
  transition: all 0.15s ease;
}

.btn-panel-toggle:hover {
  background: #e2e8f0;
  color: #0f172a;
}

/* Pestañas */
.tabs-header {
  padding: 0.375rem 0.75rem 0 0.75rem;
  background: #f8fafc;
}

.section-tabs {
  display: flex;
  gap: 0.5rem;
  align-items: flex-end;
}

.tab-btn {
  padding: 0.625rem 1.125rem;
  font-size: 0.84375rem;
  font-weight: 700;
  color: #64748b;
  background: transparent;
  border: none;
  border-bottom: 3px solid transparent;
  cursor: pointer;
  transition: all 0.2s;
  border-top-left-radius: 0.5rem;
  border-top-right-radius: 0.5rem;
}

.tab-btn:hover {
  color: #1e293b;
  background: rgba(255, 255, 255, 0.75);
}

.tab-btn.active {
  color: #2563eb;
  border-bottom-color: #2563eb;
  background: white;
  box-shadow: 0 -1px 3px rgba(0, 0, 0, 0.04);
}

/* Contenedor de Preview */
.preview-wrapper {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0.75rem;
  overflow: hidden;
  background: #0f172a;
  min-height: 0;
}

.preview-container {
  width: 100%;
  aspect-ratio: 2 / 1;
  max-width: 100%;
  max-height: 100%;
  border-radius: 0.375rem;
  overflow: hidden;
  background-color: #000;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
}

.public-display-iframe {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
  background-color: #000;
}

.preview-controls {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.75rem 1.125rem;
  border-top: 1px solid #e2e8f0;
  background-color: #f8fafc;
  flex-shrink: 0;
}

.cecom-role-note {
  font-size: 0.75rem;
  font-weight: 700;
  color: #475569;
}

.cecom-help-text {
  margin: 0 0 0.75rem;
  font-size: 0.84375rem;
  color: #475569;
  line-height: 1.45;
}

.message-section-full {
  margin-top: 0.25rem;
}

.preset-messages-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-bottom: 0.55rem;
}

.preset-msg-chip {
  padding: 0.28rem 0.6rem;
  border-radius: 9999px;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
  font-size: 0.75rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.15s ease;
}

.preset-msg-chip:hover {
  background: #e2e8f0;
  color: #0f172a;
}

.preset-msg-chip.active {
  background: #eff6ff;
  color: #1d4ed8;
  border-color: #2563eb;
}

.preview-action-links {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.link-open-screen {
  font-size: 0.75rem;
  font-weight: 600;
  color: #2563eb;
  text-decoration: none;
}

.link-open-screen:hover {
  text-decoration: underline;
}

.demo-toggle {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #334155;
}

/* Contenido de pestañas */
.shows-tab-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.slides-tab-content {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.control-grid {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

/* Sección de mensaje personalizado */
.message-section {
  border-top: 1px solid #e2e8f0;
  background-color: #f8fafc;
  flex-shrink: 0;
  padding: 0.75rem 1rem;
}

.subsection-title {
  font-size: 0.8125rem;
  font-weight: 700;
  color: #334155;
  margin: 0 0 0.5rem 0;
  text-transform: uppercase;
  letter-spacing: 0.025em;
}

.message-editor {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.message-input {
  width: 100%;
  padding: 0.5rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 0.375rem;
  font-family: inherit;
  font-size: 0.84375rem;
  line-height: 1.4;
  resize: none;
  box-sizing: border-box;
}

.message-input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 1px #2563eb;
}

.message-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.char-count {
  font-size: 0.6875rem;
  color: #64748b;
  font-weight: 600;
}

/* Responsividad para pantallas medianas / estrechas */
@media (max-width: 1100px) {
  .operator-view {
    height: auto;
    min-height: 100vh;
    overflow-y: auto;
  }
  
  .operator-main.layout-split {
    grid-template-columns: 1fr;
    overflow: visible;
  }

  .preview-section {
    min-height: 380px;
    height: 420px;
  }

  .controls-section {
    min-height: 600px;
  }
}
</style>