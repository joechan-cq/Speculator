<template>
  <div class="monitor-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span class="title">📊 系统监控</span>
        </div>
      </template>

      <el-empty description="系统监控页面开发中..." />

      <el-row :gutter="20">
        <el-col :span="8">
          <el-statistic title="CPU 使用率" :value="45.2" suffix="%" />
        </el-col>
        <el-col :span="8">
          <el-statistic title="内存使用" :value="512" suffix="MB" />
        </el-col>
        <el-col :span="8">
          <el-statistic title="活跃任务" :value="3" />
        </el-col>
      </el-row>
    </el-card>
  </div>
</template>

<script setup>
// TODO: 实现系统监控功能
</script>

<style scoped>
.monitor-container {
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
