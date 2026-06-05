import { ref } from 'vue'

const toasts = ref([])
let idCounter = 0

export function useToast() {
  const toast = ({ title = '', description = '', variant = 'default', duration = 3000 }) => {
    const id = ++idCounter
    toasts.value.push({ id, title, description, variant, visible: true })
    setTimeout(() => {
      const idx = toasts.value.findIndex(t => t.id === id)
      if (idx !== -1) toasts.value.splice(idx, 1)
    }, duration)
  }

  return { toast, toasts }
}
