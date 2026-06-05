<script setup>
import { inject, computed } from 'vue'

const props = defineProps({
  value: { type: String, required: true },
  disabled: { type: Boolean, default: false }
})

const { activeTab, setTab } = inject('tabs')
const isActive = computed(() => activeTab.value === props.value)
</script>

<template>
  <button
    type="button"
    :disabled="disabled"
    :class="[
      'inline-flex items-center justify-center whitespace-nowrap rounded-md px-3 py-1 text-sm font-medium ring-offset-background transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50',
      isActive ? 'bg-background text-foreground shadow' : 'hover:bg-background/50 hover:text-foreground'
    ]"
    @click="setTab(value)"
  >
    <slot />
  </button>
</template>
