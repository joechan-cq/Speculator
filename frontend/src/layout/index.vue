<template>
  <div class="app-wrapper">
    <!-- 侧边栏 -->
    <el-aside :width="sidebarWidth" class="sidebar">
      <div class="logo">
        <el-icon><TrendCharts /></el-icon>
        <span v-show="sidebarOpened">Speculator</span>
      </div>
      
      <el-menu
        :default-active="activeMenu"
        :collapse="!sidebarOpened"
        router
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409EFF"
      >
        <el-menu-item
          v-for="route in menuRoutes"
          :key="route.path"
          :index="route.path"
        >
          <el-icon><component :is="route.meta.icon" /></el-icon>
          <template #title>{{ route.meta.title }}</template>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <!-- 主内容区 -->
    <el-container>
      <!-- 顶部导航 -->
      <el-header class="header">
        <div class="header-left">
          <el-icon class="breadcrumb-icon" @click="toggleSidebar">
            <Fold v-if="sidebarOpened" />
            <Expand v-else />
          </el-icon>
        </div>
        
        <div class="header-right">
          <el-tag type="success" effect="plain">
            <el-icon><Connection /></el-icon>
            系统运行中
          </el-tag>
        </div>
      </el-header>

      <!-- 主内容 -->
      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const sidebarOpened = ref(true)
const sidebarWidth = computed(() => sidebarOpened.value ? '200px' : '64px')

const activeMenu = computed(() => route.path)

const menuRoutes = computed(() => {
  return router.options.routes[0].children
})

const toggleSidebar = () => {
  sidebarOpened.value = !sidebarOpened.value
}
</script>

<style scoped>
.app-wrapper {
  display: flex;
  height: 100vh;
  width: 100%;
}

.sidebar {
  background-color: #304156;
  transition: width 0.28s;
  overflow: hidden;
}

.logo {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 60px;
  font-size: 20px;
  font-weight: bold;
  color: #fff;
  gap: 10px;
  overflow: hidden;
  white-space: nowrap;
}

.logo .el-icon {
  font-size: 28px;
  color: #409EFF;
}

.el-menu {
  border-right: none;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: #fff;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
  padding: 0 20px;
}

.header-left {
  display: flex;
  align-items: center;
}

.breadcrumb-icon {
  font-size: 20px;
  cursor: pointer;
  transition: all 0.3s;
}

.breadcrumb-icon:hover {
  color: #409EFF;
}

.main-content {
  background-color: #f0f2f5;
  padding: 20px;
  overflow-y: auto;
}

/* 过渡动画 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
