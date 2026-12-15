<script setup lang="ts">
import {
  ExclamationTriangleIcon,
  InformationCircleIcon,
  CheckCircleIcon,
  XMarkIcon
} from '@heroicons/vue/24/outline'

interface Props {
  isOpen: boolean
  title: string
  message: string
  details?: string
  confirmText?: string
  cancelText?: string
  variant?: 'danger' | 'warning' | 'info' | 'success'
  loading?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  details: '',
  confirmText: 'Confirmar',
  cancelText: 'Cancelar',
  variant: 'warning',
  loading: false
})

const emit = defineEmits<{
  confirm: []
  cancel: []
}>()

const handleBackdropClick = () => {
  if (!props.loading) emit('cancel')
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="isOpen"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4"
      @click="handleBackdropClick"
    >
      <div
        class="bg-white rounded-2xl shadow-2xl border border-slate-200 max-w-md w-full overflow-hidden"
        @click.stop
      >
        <!-- Header -->
        <div class="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
          <div class="flex items-center gap-3 min-w-0">
            <div
              :class="[
                'w-9 h-9 rounded-xl flex items-center justify-center shrink-0',
                variant === 'danger' ? 'bg-red-100 text-red-600' :
                variant === 'warning' ? 'bg-amber-100 text-amber-600' :
                variant === 'success' ? 'bg-emerald-100 text-emerald-600' :
                'bg-indigo-100 text-indigo-600'
              ]"
            >
              <CheckCircleIcon v-if="variant === 'success'" class="w-5 h-5" />
              <InformationCircleIcon v-else-if="variant === 'info'" class="w-5 h-5" />
              <ExclamationTriangleIcon v-else class="w-5 h-5" />
            </div>
            <h3 class="text-base font-bold text-slate-900 truncate">{{ title }}</h3>
          </div>

          <button
            type="button"
            @click="emit('cancel')"
            :disabled="loading"
            class="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition disabled:opacity-50"
          >
            <XMarkIcon class="w-4 h-4" />
          </button>
        </div>

        <!-- Body -->
        <div class="px-5 py-4 space-y-3">
          <p class="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{{ message }}</p>
          <p
            v-if="details"
            class="text-xs text-slate-600 bg-slate-50 border border-slate-200/80 rounded-xl p-3 leading-relaxed"
          >
            {{ details }}
          </p>
        </div>

        <!-- Footer -->
        <div class="px-5 py-3.5 bg-slate-50 border-t border-slate-100 flex items-center justify-end gap-2.5">
          <button
            type="button"
            @click="emit('cancel')"
            :disabled="loading"
            class="px-4 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-100 transition disabled:opacity-50"
          >
            {{ cancelText }}
          </button>
          <button
            type="button"
            @click="emit('confirm')"
            :disabled="loading"
            :class="[
              'px-4 py-2 rounded-xl text-white text-sm font-semibold shadow-sm transition disabled:opacity-50',
              variant === 'danger' ? 'bg-red-600 hover:bg-red-700' :
              variant === 'warning' ? 'bg-amber-600 hover:bg-amber-700' :
              variant === 'success' ? 'bg-emerald-600 hover:bg-emerald-700' :
              'bg-indigo-600 hover:bg-indigo-700'
            ]"
          >
            {{ loading ? 'Procesando...' : confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
