<template>
  <div class="flex h-screen w-full overflow-hidden">
    <!-- Sidebar -->
    <aside
      :class="[
        'flex flex-col transition-all duration-300 flex-shrink-0',
        'bg-sidebar text-sidebar-foreground border-r border-sidebar-border',
        sidebarOpened ? 'w-[220px]' : 'w-14'
      ]"
    >
      <!-- Logo -->
      <div class="flex items-center h-14 px-3.5 gap-2.5 border-b border-sidebar-border flex-shrink-0">
        <div class="w-7 h-7 rounded-lg bg-primary flex items-center justify-center flex-shrink-0">
          <TrendingUp class="w-4 h-4 text-white" />
        </div>
        <span v-show="sidebarOpened" class="font-bold text-sm text-sidebar-foreground truncate tracking-wide">Speculator</span>
      </div>

      <!-- Nav links -->
      <nav class="flex-1 overflow-y-auto py-2 space-y-0.5 px-2">
        <router-link
          v-for="route in menuRoutes"
          :key="route.path"
          :to="route.path"
          :class="[
            'flex items-center gap-3 py-2 rounded-md text-sm transition-colors relative',
            sidebarOpened ? 'px-3' : 'px-2 justify-center',
            route.path === activeMenu
              ? 'bg-sidebar-accent text-sidebar-accent-foreground font-medium border-l-2 border-primary pl-3.5'
              : 'text-sidebar-foreground/60 hover:bg-sidebar-accent/40 hover:text-sidebar-foreground border-l-2 border-transparent pl-3.5'
          ]"
        >
          <component :is="getRouteIcon(route.meta.icon)" class="w-4 h-4 flex-shrink-0" />
          <span v-show="sidebarOpened" class="truncate">{{ route.meta.title }}</span>
        </router-link>
      </nav>
    </aside>

    <!-- Main area -->
    <div class="flex flex-col flex-1 min-w-0 overflow-hidden">
      <!-- Top header -->
      <header class="h-14 flex items-center justify-between px-4 bg-background border-b border-border flex-shrink-0">
        <div class="flex items-center gap-3">
          <button
            @click="toggleSidebar"
            class="p-1.5 rounded-md hover:bg-muted transition-colors text-muted-foreground hover:text-foreground"
          >
            <PanelLeft v-if="sidebarOpened" class="w-4 h-4" />
            <PanelRight v-else class="w-4 h-4" />
          </button>
          <div class="flex items-center gap-2">
            <span class="text-sm font-semibold">{{ currentTitle }}</span>
          </div>
        </div>

        <div class="flex items-center gap-2">
          <!-- System status indicator -->
          <div class="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-muted/50 text-xs text-muted-foreground">
            <span :class="['w-1.5 h-1.5 rounded-full flex-shrink-0', systemHealthy ? 'bg-success shadow-[0_0_5px] shadow-success/60' : 'bg-destructive']" />
            <span>{{ systemHealthy ? '运行中' : '异常' }}</span>
          </div>
          <!-- Theme toggle -->
          <button
            @click="toggleTheme"
            class="p-1.5 rounded-md hover:bg-muted transition-colors text-muted-foreground hover:text-foreground"
            title="Toggle theme"
          >
            <Sun v-if="isDark" class="w-4 h-4" />
            <Moon v-else class="w-4 h-4" />
          </button>
        </div>
      </header>

      <!-- Page content -->
      <main class="flex-1 overflow-y-auto bg-muted/20 dark:bg-background">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  TrendingUp,
  PanelLeft,
  PanelRight,
  Sun,
  Moon,
  Monitor,
  Settings,
  MessageSquare,
  Cpu,
  FileText,
  Bug,
  Database,
  ScrollText,
  Newspaper,
  BarChart3,
  Activity,
  PlayCircle
} from 'lucide-vue-next'
import axios from 'axios'

const route = useRoute()
const router = useRouter()

const sidebarOpened = ref(true)
const isDark = ref(document.documentElement.classList.contains('dark'))
const systemHealthy = ref(true)

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

const activeMenu = computed(() => route.path)

const currentTitle = computed(() => {
  const r = router.options.routes[0]?.children?.find(c => c.path === route.path)
  return r?.meta?.title || ''
})

const menuRoutes = computed(() => {
  return router.options.routes[0]?.children || []
})

const iconMap = {
  Monitor: Activity,
  Setting: Settings,
  TrendCharts: BarChart3,
  ChatDotRound: MessageSquare,
  MessageBox: Cpu,
  Document: FileText,
  Tools: Bug,
  DataLine: Database,
  DocumentCopy: ScrollText,
  Newspaper: Newspaper,
}

const getRouteIcon = (iconName) => {
  return iconMap[iconName] || Monitor
}

const toggleSidebar = () => {
  sidebarOpened.value = !sidebarOpened.value
}

const toggleTheme = () => {
  isDark.value = !isDark.value
  if (isDark.value) {
    document.documentElement.classList.add('dark')
    localStorage.setItem('theme', 'dark')
  } else {
    document.documentElement.classList.remove('dark')
    localStorage.setItem('theme', 'light')
  }
}

// Poll system health for the header indicator
let healthInterval = null
const checkHealth = async () => {
  try {
    const res = await axios.get(`${API_BASE}/api/system/status`, { timeout: 3000 })
    const s = res.data?.services
    systemHealthy.value = s?.redis?.status === 'running' && s?.api?.status === 'running'
  } catch {
    // keep previous value on error
  }
}

onMounted(() => {
  checkHealth()
  healthInterval = setInterval(checkHealth, 15000)
})

onUnmounted(() => {
  if (healthInterval) clearInterval(healthInterval)
})
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
