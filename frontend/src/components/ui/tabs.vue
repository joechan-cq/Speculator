<script setup>
import { provide, ref } from 'vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  defaultValue: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue'])

const activeTab = ref(props.modelValue || props.defaultValue)

provide('tabs', {
  activeTab,
  setTab: (val) => {
    activeTab.value = val
    emit('update:modelValue', val)
  }
})
</script>

<template>
  <div>
    <slot />
  </div>
</template>
