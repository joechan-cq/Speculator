<script setup>
defineProps({
  class: { type: String, default: '' }
})
</script>

<template>
  <div
    :class="[
      'relative z-50 grid w-full max-w-lg gap-4 border border-border bg-background p-6 shadow-lg rounded-lg mx-4',
      $props.class
    ]"
  >
    <slot />
  </div>
</template>
