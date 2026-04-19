<template>
  <div class="settings-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span class="title">⚙️ 系统设置</span>
        </div>
      </template>

      <el-empty description="系统设置页面开发中..." />
    </el-card>
  </div>
</template>

<script setup>
// TODO: 实现系统设置功能
</script>

<style scoped>
.settings-container {
  max-width: 1200px;
  margin: 0 auto;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.title {
  font-size: 18px;
  font-weight: bold;
}
</style>
