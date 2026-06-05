<template>
  <div class="p-5 space-y-4">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-lg font-semibold">数据查看</h1>
        <p class="text-sm text-muted-foreground mt-0.5">浏览采集的新闻数据与系统配置</p>
      </div>
      <Button variant="outline" size="sm" @click="refreshData" :loading="loading">
        <RefreshCw class="w-3.5 h-3.5" />
      </Button>
    </div>

    <Card>
      <div class="p-4 space-y-4">
        <!-- Tab switch -->
        <div class="flex gap-1 border-b border-border">
          <button
            v-for="table in tables.filter(t => t.name === 'news' || t.name === 'config')"
            :key="table.name"
            :class="['px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px', currentTable === table.name ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-foreground']"
            @click="switchTable(table.name)"
          >{{ table.label }}</button>
        </div>

        <!-- Filters -->
        <div v-if="currentTable === 'news' || currentTable === 'config'" class="flex flex-wrap gap-3 p-3 bg-muted/30 rounded-md">
          <template v-if="currentTable === 'news'">
            <div class="space-y-1">
              <Label class="text-xs">新闻类型</Label>
              <Select v-model="filters.news_type" class="w-28">
                <option value="">全部</option>
                <option value="stock">个股</option>
                <option value="sector">板块</option>
                <option value="market">市场</option>
              </Select>
            </div>
            <div class="space-y-1">
              <Label class="text-xs">目标代码</Label>
              <Input v-model="filters.target_code" placeholder="股票代码" class="w-36" />
            </div>
            <div class="space-y-1">
              <Label class="text-xs">关键词</Label>
              <Input v-model="filters.keyword" placeholder="标题/内容关键词" class="w-48" />
            </div>
          </template>
          <div class="flex items-end gap-2">
            <Button size="sm" @click="handleFilter">查询</Button>
            <Button size="sm" variant="outline" @click="resetFilters">重置</Button>
          </div>
        </div>

        <!-- News table -->
        <div v-if="currentTable === 'news'" class="overflow-auto rounded-md border border-border">
          <table class="w-full text-sm">
            <thead class="bg-muted/50 sticky top-0">
              <tr>
                <th class="w-8 px-2 py-2"></th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-14">ID</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground min-w-[300px]">标题</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-24">来源</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-20">类型</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-24">代码</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-28">名称</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-36">发布时间</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-36">入库时间</th>
              </tr>
            </thead>
            <tbody v-if="!loading">
              <template v-for="row in tableData" :key="row.id">
                <tr class="border-t border-border hover:bg-muted/30 cursor-pointer" @click="toggleExpand(row.id)">
                  <td class="px-2 py-2 text-center text-muted-foreground">
                    <ChevronDown :class="['w-3.5 h-3.5 transition-transform', expandedRows.has(row.id) ? 'rotate-180' : '']" />
                  </td>
                  <td class="px-3 py-2 text-xs text-muted-foreground">{{ row.id }}</td>
                  <td class="px-3 py-2 text-xs max-w-[300px] truncate" :title="row.title">{{ row.title }}</td>
                  <td class="px-3 py-2 text-xs">{{ row.source }}</td>
                  <td class="px-3 py-2">
                    <Badge :variant="getNewsTypeVariant(row.news_type)" class="text-xs">{{ getNewsTypeText(row.news_type) }}</Badge>
                  </td>
                  <td class="px-3 py-2 text-xs font-mono">{{ row.target_code }}</td>
                  <td class="px-3 py-2 text-xs truncate max-w-[120px]" :title="row.target_name">{{ row.target_name }}</td>
                  <td class="px-3 py-2 text-xs text-muted-foreground">{{ formatDateTime(row.publish_time) }}</td>
                  <td class="px-3 py-2 text-xs text-muted-foreground">{{ formatDateTime(row.created_at) }}</td>
                </tr>
                <!-- Expanded detail row -->
                <tr v-if="expandedRows.has(row.id)" class="border-t border-border bg-muted/10">
                  <td colspan="9" class="px-6 py-4">
                    <div class="grid grid-cols-2 gap-x-8 gap-y-2 text-xs">
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">ID</span><span>{{ row.id }}</span></div>
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">标题</span><span>{{ row.title }}</span></div>
                      <div class="col-span-2 flex gap-2">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">内容</span>
                        <div class="leading-relaxed whitespace-pre-wrap break-words max-h-[200px] overflow-y-auto flex-1">{{ row.content || '无' }}</div>
                      </div>
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">来源</span><span>{{ row.source || '无' }}</span></div>
                      <div class="col-span-2 flex gap-2">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">URL</span>
                        <a v-if="row.url" :href="row.url" target="_blank" class="text-primary hover:underline break-all flex-1">{{ row.url }}</a>
                        <span v-else>无</span>
                      </div>
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">发布时间</span><span>{{ formatDateTime(row.publish_time) }}</span></div>
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">入库时间</span><span>{{ formatDateTime(row.created_at) }}</span></div>
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">更新时间</span><span>{{ formatDateTime(row.updated_at) }}</span></div>
                      <div class="flex gap-2 items-center">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">新闻类型</span>
                        <Badge :variant="getNewsTypeVariant(row.news_type)" class="text-xs">{{ getNewsTypeText(row.news_type) }}</Badge>
                      </div>
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">目标代码</span><span class="font-mono">{{ row.target_code || '无' }}</span></div>
                      <div class="flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">目标名称</span><span>{{ row.target_name || '无' }}</span></div>
                      <div class="col-span-2 flex gap-2 flex-wrap items-center">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">关键词</span>
                        <span v-if="!row.keywords" class="text-muted-foreground">无</span>
                        <div v-else class="flex flex-wrap gap-1">
                          <Badge v-for="(kw, i) in parseKeywords(row.keywords)" :key="i" variant="secondary" class="text-xs">{{ kw }}</Badge>
                        </div>
                      </div>
                      <div class="flex gap-2 items-center">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">情感标签</span>
                        <Badge v-if="row.sentiment_label" :variant="row.sentiment_label === '正面' ? 'success' : row.sentiment_label === '负面' ? 'destructive' : 'secondary'" class="text-xs">{{ row.sentiment_label }}</Badge>
                        <span v-else class="text-muted-foreground">无</span>
                      </div>
                      <div class="flex gap-2 items-center">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">情感得分</span>
                        <span :style="{ color: getSentimentColor(row.sentiment_score) }" class="font-medium">
                          {{ row.sentiment_score !== null && row.sentiment_score !== undefined ? row.sentiment_score.toFixed(2) : '无' }}
                        </span>
                      </div>
                      <div class="flex gap-2 items-center">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">重要性评分</span>
                        <div v-if="row.importance_score" class="flex items-center gap-2 flex-1">
                          <div class="h-2 rounded-full bg-muted flex-1 max-w-[120px] overflow-hidden">
                            <div class="h-full bg-orange-400 rounded-full" :style="{ width: (row.importance_score * 100) + '%' }"></div>
                          </div>
                          <span class="font-bold text-orange-500">{{ row.importance_score.toFixed(2) }}</span>
                        </div>
                        <span v-else class="text-muted-foreground">无</span>
                      </div>
                      <div class="col-span-2 flex gap-2"><span class="font-medium text-muted-foreground w-20 shrink-0">摘要</span><span class="flex-1">{{ row.summary || '无' }}</span></div>
                      <div class="col-span-2 flex gap-2 flex-wrap items-center">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">标签</span>
                        <span v-if="!row.tags" class="text-muted-foreground">无</span>
                        <div v-else class="flex flex-wrap gap-1">
                          <Badge v-for="(tag, i) in parseTags(row.tags)" :key="i" variant="secondary" class="text-xs">{{ tag }}</Badge>
                        </div>
                      </div>
                      <div class="col-span-2 flex gap-2">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">原始数据</span>
                        <pre class="bg-[#282c34] text-[#abb2bf] p-3 rounded text-xs font-mono max-h-[300px] overflow-y-auto flex-1 whitespace-pre-wrap">{{ row.raw_data ? JSON.stringify(JSON.parse(row.raw_data), null, 2) : '无' }}</pre>
                      </div>
                      <div class="col-span-2 flex gap-2">
                        <span class="font-medium text-muted-foreground w-20 shrink-0">数据指纹</span>
                        <code class="bg-muted text-red-500 px-1.5 py-0.5 rounded text-xs font-mono break-all">{{ row.checksum || '无' }}</code>
                      </div>
                    </div>
                  </td>
                </tr>
              </template>
              <tr v-if="tableData.length === 0">
                <td colspan="9" class="py-12 text-center text-muted-foreground text-sm">暂无数据</td>
              </tr>
            </tbody>
            <tbody v-else>
              <tr><td colspan="9" class="py-12 text-center text-muted-foreground text-sm">加载中...</td></tr>
            </tbody>
          </table>
        </div>

        <!-- Config table -->
        <div v-if="currentTable === 'config'" class="overflow-auto rounded-md border border-border">
          <table class="w-full text-sm">
            <thead class="bg-muted/50">
              <tr>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-48">配置键</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground min-w-[200px]">配置值</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground min-w-[250px]">描述</th>
                <th class="px-3 py-2 text-left font-medium text-muted-foreground w-40">更新时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in tableData" :key="row.key" class="border-t border-border hover:bg-muted/30">
                <td class="px-3 py-2 text-xs font-mono font-medium">{{ row.key }}</td>
                <td class="px-3 py-2 text-xs">{{ row.value }}</td>
                <td class="px-3 py-2 text-xs text-muted-foreground truncate max-w-[250px]" :title="row.description">{{ row.description }}</td>
                <td class="px-3 py-2 text-xs text-muted-foreground">{{ formatDateTime(row.updated_at) }}</td>
              </tr>
              <tr v-if="tableData.length === 0">
                <td colspan="4" class="py-12 text-center text-muted-foreground text-sm">暂无数据</td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Pagination -->
        <div class="flex items-center justify-between text-xs text-muted-foreground">
          <span>共 {{ pagination.total }} 条</span>
          <div class="flex items-center gap-2">
            <Select v-model="pagination.page_size" class="w-24" @change="handlePageSizeChange">
              <option :value="10">10 条/页</option>
              <option :value="20">20 条/页</option>
              <option :value="50">50 条/页</option>
              <option :value="100">100 条/页</option>
            </Select>
            <Button size="sm" variant="outline" :disabled="pagination.page <= 1" @click="changePage(pagination.page - 1)">上一页</Button>
            <span class="px-2">第 {{ pagination.page }} 页 / 共 {{ totalPages }} 页</span>
            <Button size="sm" variant="outline" :disabled="pagination.page >= totalPages" @click="changePage(pagination.page + 1)">下一页</Button>
          </div>
        </div>
      </div>
    </Card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { RefreshCw, ChevronDown } from 'lucide-vue-next'
import { Button, Badge, Card, Input, Label, Select } from '@/components/ui'
import { useToast } from '@/components/ui/use-toast.js'
import axios from 'axios'

const { toast } = useToast()

const currentTable = ref('news')
const tables = ref([])
const loading = ref(false)
const tableData = ref([])
const expandedRows = reactive(new Set())

const pagination = reactive({ page: 1, page_size: 20, total: 0 })
const totalPages = computed(() => Math.ceil(pagination.total / pagination.page_size) || 1)

const filters = reactive({ news_type: '', target_code: '', keyword: '', status: '', source: '', enabled: null, task_type: '' })

const loadTables = async () => {
  try {
    const res = await axios.get('/api/data/tables')
    tables.value = res.data.tables
  } catch (error) {
    toast({ title: '加载表列表失败：' + error.message, variant: 'destructive' })
  }
}

const loadData = async () => {
  loading.value = true
  try {
    const params = { page: pagination.page, page_size: pagination.page_size }
    if (currentTable.value === 'news') {
      if (filters.news_type) params.news_type = filters.news_type
      if (filters.target_code) params.target_code = filters.target_code
      if (filters.keyword) params.keyword = filters.keyword
    }
    const res = await axios.get(`/api/data/${currentTable.value}`, { params })
    tableData.value = res.data.data
    pagination.total = res.data.total
  } catch (error) {
    toast({ title: '加载数据失败：' + error.message, variant: 'destructive' })
  } finally {
    loading.value = false
  }
}

const refreshData = () => loadData()

const switchTable = (name) => {
  currentTable.value = name
  pagination.page = 1
  expandedRows.clear()
  loadData()
}

const handleFilter = () => { pagination.page = 1; loadData() }
const resetFilters = () => {
  Object.keys(filters).forEach(key => { filters[key] = key === 'enabled' ? null : '' })
  pagination.page = 1
  loadData()
}

const changePage = (page) => { pagination.page = page; loadData() }
const handlePageSizeChange = () => { pagination.page = 1; loadData() }

const toggleExpand = (id) => { expandedRows.has(id) ? expandedRows.delete(id) : expandedRows.add(id) }

const formatDateTime = (datetimeStr) => {
  if (!datetimeStr) return '-'
  try {
    return new Date(datetimeStr).toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch { return datetimeStr }
}

const getNewsTypeVariant = (type) => ({ stock: 'default', sector: 'warning', market: 'success' }[type] || 'secondary')
const getNewsTypeText = (type) => ({ stock: '个股', sector: '板块', market: '市场' }[type] || type)

const parseKeywords = (kw) => {
  if (!kw) return []
  try { return typeof kw === 'string' ? JSON.parse(kw) : kw } catch { return kw.split(',') }
}
const parseTags = (tags) => {
  if (!tags) return []
  try { return typeof tags === 'string' ? JSON.parse(tags) : tags } catch { return tags.split(',') }
}

const getSentimentColor = (score) => {
  if (score === null || score === undefined) return '#999'
  if (score > 0.3) return '#67C23A'
  if (score < -0.3) return '#F56C6C'
  return '#909399'
}

onMounted(() => { loadTables(); loadData() })
</script>
