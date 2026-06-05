<script setup>
import { useToast } from './use-toast.js'
const { toasts } = useToast()
</script>

<template>
  <teleport to="body">
    <div class="fixed bottom-4 right-4 z-[100] flex flex-col gap-2 w-80">
      <transition-group name="toast">
        <div
          v-for="t in toasts"
          :key="t.id"
          :class="[
            'pointer-events-auto flex w-full items-start gap-3 rounded-md border p-4 shadow-lg',
            t.variant === 'destructive'
              ? 'bg-destructive text-destructive-foreground border-destructive'
              : 'bg-background text-foreground border-border'
          ]"
        >
          <div class="flex-1 grid gap-1">
            <p v-if="t.title" class="text-sm font-semibold">{{ t.title }}</p>
            <p v-if="t.description" class="text-sm opacity-90">{{ t.description }}</p>
          </div>
        </div>
      </transition-group>
    </div>
  </teleport>
</template>

<style scoped>
.toast-enter-active, .toast-leave-active { transition: all 0.3s ease; }
.toast-enter-from { opacity: 0; transform: translateX(100%); }
.toast-leave-to { opacity: 0; transform: translateY(20px); }
</style>
