<script setup>
defineProps({
  orientation: { type: String, default: 'horizontal' }
})
</script>

<template>
  <div
    :class="[
      'shrink-0 bg-border',
      orientation === 'horizontal' ? 'h-[1px] w-full my-4' : 'h-full w-[1px]'
    ]"
  />
</template>
