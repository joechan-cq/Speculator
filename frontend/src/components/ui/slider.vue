<script setup>
defineProps({
  modelValue: { type: Number, default: 0 },
  min: { type: Number, default: 0 },
  max: { type: Number, default: 100 },
  step: { type: Number, default: 1 },
  disabled: { type: Boolean, default: false }
})
defineEmits(['update:modelValue', 'change'])
</script>

<template>
  <input
    type="range"
    :value="modelValue"
    :min="min"
    :max="max"
    :step="step"
    :disabled="disabled"
    class="w-full h-2 accent-primary cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
    @input="$emit('update:modelValue', parseFloat($event.target.value))"
    @change="$emit('change', parseFloat($event.target.value))"
  />
</template>
