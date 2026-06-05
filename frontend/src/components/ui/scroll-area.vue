<script setup>
defineProps({
  class: { type: String, default: '' }
})
</script>

<template>
  <div :class="['overflow-auto', $props.class]">
    <slot />
  </div>
</template>
