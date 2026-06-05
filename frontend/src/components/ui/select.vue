<script setup>
defineProps({
  modelValue: { type: [String, Number], default: '' },
  disabled: { type: Boolean, default: false },
  placeholder: { type: String, default: '请选择' }
})
defineEmits(['update:modelValue', 'change'])
</script>

<template>
  <select
    :value="modelValue"
    :disabled="disabled"
    class="flex h-9 w-full items-center justify-between rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm ring-offset-background placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
    @change="$emit('update:modelValue', $event.target.value); $emit('change', $event.target.value)"
  >
    <slot />
  </select>
</template>
