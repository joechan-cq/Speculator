<script setup>
import { computed } from 'vue'

const props = defineProps({
  variant: { type: String, default: 'default' }
})

const variantClasses = computed(() => {
  const variants = {
    default: 'bg-primary/15 text-primary border border-primary/30',
    secondary: 'bg-secondary text-secondary-foreground border border-border',
    destructive: 'bg-destructive/15 text-destructive border border-destructive/30',
    outline: 'border border-border text-foreground bg-transparent',
    success: 'bg-success/15 text-success border border-success/30',
    warning: 'bg-warning/15 text-warning border border-warning/30',
    info: 'bg-primary/15 text-primary border border-primary/30',
  }
  return variants[props.variant] || variants.default
})
</script>

<template>
  <span :class="['inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium transition-colors', variantClasses]">
    <slot />
  </span>
</template>
