<template>
  <router-view />
  <Toast />
</template>

<script setup>
import { onMounted } from 'vue'
import { Toast } from '@/components/ui'

// Initialize theme from localStorage — default to dark
onMounted(() => {
  const saved = localStorage.getItem('theme')
  if (saved === 'light') {
    document.documentElement.classList.remove('dark')
  } else {
    // Default to dark if no preference saved
    document.documentElement.classList.add('dark')
    if (!saved) localStorage.setItem('theme', 'dark')
  }
})
</script>

<style>
@import './assets/css/globals.css';

#app {
  font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB',
    'Microsoft YaHei', Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  height: 100vh;
}
</style>
