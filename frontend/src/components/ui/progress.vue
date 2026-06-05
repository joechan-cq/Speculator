<script setup>
import { computed } from 'vue'

const props = defineProps({
  value: { type: Number, default: 0 },
  max: { type: Number, default: 100 },
  color: { type: String, default: 'default' },
  class: { type: String, default: '' }
})

const pct = computed(() => Math.min(100, Math.max(0, (props.value / props.max) * 100)))

const colorClass = computed(() => {
  const map = {
    default: 'bg-primary',
    success: 'bg-success',
    warning: 'bg-warning',
    destructive: 'bg-destructive',
  }
  return map[props.color] || map.default
})
</script>

<template>
  <div :class="['relative h-1.5 w-full overflow-hidden rounded-full bg-muted', $props.class]">
    <div
      class="h-full rounded-full transition-all duration-500"
      :class="colorClass"
      :style="{ width: pct + '%' }"
    />
  </div>
</template>
