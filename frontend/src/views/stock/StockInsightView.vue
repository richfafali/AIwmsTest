<template>
  <div class="page-container insight-page" v-loading="loading">
    <div class="page-header insight-header">
      <div class="header-main">
        <h2>资讯及政策</h2>
        <p class="page-desc">权威政策 · 新闻联播 · 财经资讯 → 板块 / 个股影响量化 · AI 全产业链专项</p>
      </div>
      <div class="header-actions">
        <div v-if="loaded" class="period-switch">
          <span v-for="p in periodOptions" :key="p.key"
                :class="{ active: period === p.key }"
                @click="switchPeriod(p.key)">{{ p.label }}</span>
        </div>
        <el-tag v-if="!loaded" type="info" effect="plain">待抓取</el-tag>
        <el-tag v-else-if="insight.fallback" type="warning">外源不可用，当前为内置参考</el-tag>
        <el-tag v-else-if="insight.degraded" type="warning" effect="plain">部分资讯源异常</el-tag>
        <el-tag v-else type="success" effect="plain">已抓取</el-tag>
        <span class="update-time">{{ loaded ? `${insight.date} ${insight.at}` : '尚未抓取' }}</span>
        <el-button v-if="loaded" size="small" plain :icon="Promotion" @click="syncToStrategy">
          同步至投资策略
        </el-button>
        <el-button size="small" type="primary" :icon="Refresh" :loading="loading" @click="load(true)">
          抓取新闻
        </el-button>
      </div>
    </div>

    <!-- 首次进入：按需抓取 -->
    <div v-if="!loaded" class="initial-state">
      <div class="initial-icon">
        <el-icon :size="38"><Reading /></el-icon>
      </div>
      <h3>尚未抓取资讯</h3>
      <p>为减少实时请求，本模块改为按需抓取。点击下方按钮，获取最新的新闻联播、国家政策、央视新闻与财经资讯，按权威等级过滤后生成板块、个股及 AI 全产业链影响分析。</p>
      <el-button type="primary" :icon="Search" :loading="loading" @click="load(true)">抓取新闻</el-button>
    </div>

    <template v-else>
    <!-- 核心指标 -->
    <div class="kpi-row">
      <div class="kpi-card" v-for="k in kpis" :key="k.label">
        <div class="kpi-label">{{ k.label }}</div>
        <div class="kpi-value" :class="k.tone">{{ k.value }}</div>
        <div class="kpi-sub">{{ k.sub }}</div>
      </div>
    </div>

    <!-- 板块影响 + 情绪概览 -->
    <div class="insight-grid">
      <section class="panel sector-panel">
        <div class="panel-head">
          <div>
            <h3>板块影响榜</h3>
            <span class="panel-sub">按资讯热度与多空净额综合排序 · 核心 / 次要影响分级</span>
          </div>
          <span class="panel-tip">共 {{ insight.sectors.length }} 个板块命中</span>
        </div>
        <div v-if="insight.sectors.length" class="sector-list">
          <div class="sector-row" v-for="(s, idx) in insight.sectors" :key="s.name">
            <span class="rank" :class="{ top: idx < 3 }">{{ idx + 1 }}</span>
            <div class="sector-main">
              <div class="sector-title-line">
                <span class="sector-name">{{ s.name }}</span>
                <span class="prio-badge" :class="{ core: s.priority === '核心' }">{{ s.priority }}</span>
                <span class="impact-badge" :class="dirClass(s.direction)">{{ s.impact_level }}</span>
                <span class="sector-count">{{ s.count }} 条 · 热度 {{ s.heat }} · {{ shortCycle(s.cycle) }}</span>
              </div>
              <div class="bar-track">
                <div class="bar-fill" :class="dirClass(s.direction)"
                     :style="{ width: sectorWidth(s.score) }"></div>
              </div>
              <div class="sector-meta">
                <span class="kw" v-for="kw in s.keywords.slice(0, 4)" :key="kw">{{ kw }}</span>
                <span class="kw" v-if="s.policy">政策 {{ s.policy }}</span>
                <span class="kw" v-if="s.industry">产业 {{ s.industry }}</span>
                <el-tooltip :content="s.history_ref" placement="top">
                  <span class="history-tag">历史复盘</span>
                </el-tooltip>
                <span class="stock-chips">
                  <span class="stock-chip" v-for="st in s.stocks.slice(0, 4)" :key="st.code"
                        @click="goStrategy(st)">{{ st.name }}</span>
                </span>
              </div>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂未识别到板块影响" :image-size="70" />
      </section>

      <section class="panel tone-panel">
        <div class="panel-head">
          <div>
            <h3>资讯情绪与权威分级</h3>
            <span class="panel-sub">利好 / 利空判定 · 国家级政策优先收录</span>
          </div>
        </div>
        <div class="tone-wrap">
          <div class="donut" :style="donutStyle">
            <div class="donut-hole">
              <strong>{{ bullRatio }}%</strong>
              <span>利好占比</span>
            </div>
          </div>
          <div class="tone-legend">
            <div class="legend-item"><i class="dot bull"></i>利好 <b>{{ insight.summary.bull }}</b></div>
            <div class="legend-item"><i class="dot bear"></i>利空 <b>{{ insight.summary.bear }}</b></div>
            <div class="legend-item"><i class="dot neutral"></i>中性 <b>{{ insight.summary.neutral }}</b></div>
          </div>
        </div>
        <div class="tier-list">
          <div class="tier-row" v-for="t in insight.summary.tier_dist" :key="t.tier">
            <span class="tier-name"><i class="tier-dot" :class="`tier${t.tier}`"></i>{{ t.label }}</span>
            <b>{{ t.count }}</b>
          </div>
        </div>
        <div class="source-list">
          <div class="source-row">
            <span>新闻联播</span><b>{{ insight.summary.xwlb }}</b>
          </div>
          <div class="source-row">
            <span>政策要闻</span><b>{{ insight.summary.policy }}</b>
          </div>
          <div class="source-row">
            <span>官方渠道占比</span><b>{{ officialRatio }}%</b>
          </div>
          <div class="source-row">
            <span>AI 产业链热度</span><b :class="insight.summary.ai_direction">{{ insight.summary.ai_heat }}</b>
          </div>
        </div>
        <div class="verdict" :class="dirClass(insight.summary.tone)">
          <div class="verdict-title">{{ insight.period_label }}研判</div>
          <p>{{ verdict }}</p>
        </div>
      </section>
    </div>

    <!-- 资讯流 -->
    <section class="panel news-panel">
      <div class="panel-head news-head">
        <div>
          <h3>重点资讯流</h3>
          <span class="panel-sub">按影响权重排序 · 点击标题查看原文，点击个股直达投资策略</span>
        </div>
        <div class="news-tabs">
          <button v-for="t in tabs" :key="t.key"
                  class="tab-btn" :class="{ active: activeTab === t.key }"
                  @click="switchTab(t.key)">
            {{ t.label }}<i>{{ tabCount(t.key) }}</i>
          </button>
        </div>
      </div>
      <div v-if="filteredNews.length" class="news-list">
        <article class="news-item" v-for="item in visibleNews" :key="item.title">
          <div class="news-side">
            <span class="news-time">{{ shortTime(item.time) }}</span>
            <el-tag size="small" :type="sourceType(item.source)" effect="plain">{{ sourceLabel(item) }}</el-tag>
            <span class="tier-badge" :class="`tier${item.tier}`">{{ item.tier_label }}</span>
          </div>
          <div class="news-body">
            <a class="news-title" :href="item.url || 'javascript:void(0)'"
               :target="item.url ? '_blank' : '_self'" rel="noopener">
              {{ item.title }}
            </a>
            <div class="news-meta">
              <span>{{ item.publisher }}</span>
              <span>{{ item.info_type }}</span>
              <span>{{ item.landing }}</span>
              <span>{{ item.driver }}</span>
              <span class="impact-badge" :class="dirClass(item.impact_tone)">{{ item.impact_level }}</span>
              <span class="cycle-tag">{{ shortCycle(item.cycle) }}</span>
            </div>
            <p v-if="item.core_logic" class="news-logic">{{ item.core_logic }}</p>
            <p class="news-summary">{{ item.summary }}</p>
            <div class="news-tags">
              <span class="sent-tag" :class="dirClass(item.sentiment)">
                {{ item.sentiment === 'bull' ? '利好' : item.sentiment === 'bear' ? '利空' : '中性' }}
              </span>
              <span class="mini-kw" v-for="s in item.top_sectors.slice(0, 3)" :key="s.name">
                {{ s.name }}<i v-if="s.priority === '核心'">核心</i>
              </span>
              <span class="stock-chip" v-for="st in item.top_stocks.slice(0, 3)" :key="st.code"
                    @click="goStrategy(st)">{{ st.name }}</span>
            </div>
            <el-tooltip :content="item.history_ref" placement="top">
              <span class="history-tag">历史相似行情参考</span>
            </el-tooltip>
          </div>
        </article>
        <div class="load-more" v-if="visible < filteredNews.length">
          <el-button size="small" plain @click="visible += 20">加载更多</el-button>
        </div>
      </div>
      <el-empty v-else description="暂无该类资讯" :image-size="70" />
    </section>

    <!-- 个股影响榜 -->
    <section class="panel stock-panel">
      <div class="panel-head">
        <div>
          <h3>个股影响榜</h3>
          <span class="panel-sub">板块热度 + 资讯直接提及综合打分，利好 / 利空分别统计 TOP10</span>
        </div>
        <div class="stock-tabs">
          <span :class="{ active: stockTab === 'gainers' }" @click="stockTab = 'gainers'">
            利好榜 {{ insight.top_gainers.length }}
          </span>
          <span :class="{ active: stockTab === 'losers' }" @click="stockTab = 'losers'">
            利空榜 {{ insight.top_losers.length }}
          </span>
        </div>
      </div>
      <el-table :data="stockRows" size="small" max-height="460" class="impact-table">
        <el-table-column label="#" width="52">
          <template #default="{ $index }">
            <span class="table-rank" :class="{ top: $index < 3 }">{{ $index + 1 }}</span>
          </template>
        </el-table-column>
        <el-table-column label="股票" min-width="130">
          <template #default="{ row }">
            <div class="stock-cell">
              <strong>{{ row.name }}</strong>
              <span>{{ row.market.toUpperCase() }}{{ row.code }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="sector" label="所属板块" min-width="140" show-overflow-tooltip />
        <el-table-column label="影响等级" width="104">
          <template #default="{ row }">
            <span class="impact-badge" :class="dirClass(row.direction)">{{ row.impact_level }}</span>
          </template>
        </el-table-column>
        <el-table-column label="周期" width="118">
          <template #default="{ row }">
            <span class="cycle-tag">{{ shortCycle(row.cycle) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="影响分" min-width="140">
          <template #default="{ row }">
            <div class="score-cell">
              <div class="bar-track">
                <div class="bar-fill" :class="dirClass(row.direction)"
                     :style="{ width: stockWidth(row.score) }"></div>
              </div>
              <span>{{ row.score }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="关联资讯" min-width="230">
          <template #default="{ row }">
            <a v-if="row.news && row.news.length" class="news-link"
               :href="row.news[0].url || 'javascript:void(0)'"
               :target="row.news[0].url ? '_blank' : '_self'" rel="noopener">
              {{ row.news[0].title }}
            </a>
            <span v-else class="muted">板块联动</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="goStrategy(row)">行情分析</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!stockRows.length" description="暂无该类个股" :image-size="60" />
    </section>

    <!-- AI 产业链 -->
    <section class="panel chain-panel">
      <div class="panel-head">
        <div>
          <h3>AI 全产业链专项分析</h3>
          <span class="panel-sub">上游算力 → 中游模型平台 → 下游应用 → 配套生态，按资讯热度追踪催化</span>
        </div>
        <span class="panel-tip">
          链上总热度 {{ insight.summary.ai_heat }} · {{ insight.period_label }}
        </span>
      </div>
      <div class="chain-summary" :class="dirClass(insight.summary.ai_direction)">
        <el-icon :size="16"><Cpu /></el-icon>
        <p>{{ insight.chain.summary }}</p>
      </div>

      <!-- 专项简报 -->
      <div v-if="insight.brief" class="ai-brief">
        <div class="brief-block">
          <h4>核心催化事件</h4>
          <ul class="brief-list">
            <li v-for="c in insight.brief.catalysts" :key="c.title">
              <a :href="c.url || 'javascript:void(0)'"
                 :target="c.url ? '_blank' : '_self'" rel="noopener">{{ c.title }}</a>
              <span class="impact-badge" :class="dirClass(impactTone(c.impact_level))">{{ c.impact_level }}</span>
            </li>
            <li v-if="!insight.brief.catalysts.length" class="muted">暂无明确催化</li>
          </ul>
        </div>
        <div class="brief-block">
          <h4>强弱赛道</h4>
          <div class="brief-chips">
            <span class="track-chip strong" v-for="n in insight.brief.strong" :key="n">{{ n }}</span>
            <span class="track-chip weak" v-for="n in insight.brief.weak" :key="n">{{ n }}</span>
          </div>
          <h4 class="mt">核心标的</h4>
          <div class="brief-chips">
            <span class="stock-chip" v-for="n in insight.brief.core_stocks" :key="n">{{ n }}</span>
          </div>
        </div>
        <div class="brief-block">
          <h4>投资逻辑</h4>
          <p class="brief-text"><b>短期：</b>{{ insight.brief.short_logic }}</p>
          <p class="brief-text"><b>中长期：</b>{{ insight.brief.mid_logic }}</p>
        </div>
        <div class="brief-block">
          <h4>风险提示</h4>
          <ul class="brief-list risk">
            <li v-for="r in insight.brief.risks" :key="r">{{ r }}</li>
          </ul>
        </div>
      </div>

      <div class="chain-board">
        <div class="chain-layer" v-for="layer in chainLayers" :key="layer.name">
          <div class="layer-label" :class="layerKey(layer.name)">
            <span>{{ layer.name }}</span>
            <small>{{ layer.en }}</small>
          </div>
          <div class="chain-nodes">
            <div class="chain-node" v-for="node in layer.nodes" :key="node.name"
                 :class="dirClass(node.direction)">
              <div class="chain-node-head">
                <span class="chain-name">
                  <i v-if="node.rank && node.rank <= 3" class="rank-dot">{{ node.rank }}</i>
                  {{ node.name }}
                </span>
                <span class="dir-pill" :class="dirClass(node.direction)">{{ dirText(node.direction) }}</span>
              </div>
              <div class="chain-desc">{{ node.desc }}</div>
              <div class="chain-heat">
                <span>热度 {{ node.heat }}</span>
                <span>敏感度 {{ node.sensitivity }}</span>
                <span>政策 {{ node.policy }} / 产业 {{ node.industry }}</span>
              </div>
              <div class="bar-track slim">
                <div class="bar-fill" :class="dirClass(node.direction)"
                     :style="{ width: chainWidth(node.heat) }"></div>
              </div>
              <p class="chain-logic">{{ node.logic }}</p>
              <div class="chain-stocks">
                <span class="stock-chip" v-for="st in node.stocks.slice(0, 4)" :key="st.code"
                      @click="goStrategy(st)">{{ st.name }}</span>
              </div>
              <p v-if="node.risk" class="chain-risk">风险：{{ node.risk }}</p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <p class="risk-note">
      风险提示：以上内容由公开资讯关键词自动归类与打分，可能存在误判或滞后，不构成任何投资建议。
      本模块所有结论仅为投研参考，投资者应独立判断并自行承担投资风险。
    </p>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, Search, Promotion } from '@element-plus/icons-vue'
import { stockApi } from '../../api/stock'

const router = useRouter()
const CACHE_KEY = 'stock_insight_snapshot'
const HANDOFF_KEY = 'stock_insight_handoff'

const emptyInsight = () => ({
  at: '--:--:--',
  date: '--',
  period: 'day',
  period_label: '当日',
  degraded: false,
  fallback: false,
  summary: {
    total: 0, policy: 0, xwlb: 0, official: 0, noise: 0,
    bull: 0, bear: 0, neutral: 0, tone: 'neutral',
    tier_dist: [], cycle_dist: [], top_sector: null, top_stock: null,
    ai_heat: 0, ai_direction: 'neutral', ai_top: '', ai_strong: [],
  },
  items: [],
  sectors: [],
  stocks: [],
  top_gainers: [],
  top_losers: [],
  chain: { nodes: [], layers: [], summary: '' },
  brief: {
    catalysts: [], strong: [], weak: [], core_stocks: [],
    short_logic: '', mid_logic: '', risks: [],
  },
  handoff: null,
})

const insight = ref(emptyInsight())
const loading = ref(false)
const loaded = ref(false)
const activeTab = ref('all')
const stockTab = ref('gainers')
const period = ref('day')
const visible = ref(20)

const periodOptions = [
  { key: 'day', label: '当日' },
  { key: 'week', label: '本周' },
]

const restore = (p) => {
  try {
    const cached = sessionStorage.getItem(`${CACHE_KEY}_${p}`)
    if (!cached) return false
    insight.value = { ...emptyInsight(), ...JSON.parse(cached) }
    loaded.value = true
    return true
  } catch (e) {
    sessionStorage.removeItem(`${CACHE_KEY}_${p}`)
    return false
  }
}

restore(period.value)

const load = async (refresh = false) => {
  loading.value = true
  try {
    const res = await stockApi.insight(60, refresh, period.value)
    insight.value = { ...emptyInsight(), ...(res.data || {}) }
    loaded.value = true
    sessionStorage.setItem(`${CACHE_KEY}_${period.value}`, JSON.stringify(insight.value))
  } catch (e) {
    ElMessage.error('资讯加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

const switchPeriod = (p) => {
  if (period.value === p) return
  period.value = p
  visible.value = 20
  if (!restore(p)) load(false)
}

const tabs = [
  { key: 'all', label: '全部' },
  { key: '新闻联播', label: '新闻联播' },
  { key: '央视新闻', label: '央视新闻' },
  { key: 'policy', label: '政策解读' },
  { key: '财经快讯', label: '财经快讯' },
  { key: '财经要闻', label: '财经要闻' },
]

const matchTab = (item, key) => {
  if (key === 'all') return true
  if (key === 'policy') return !!item.policy
  return item.source === key
}

const tabCount = (key) => insight.value.items.filter((i) => matchTab(i, key)).length

const filteredNews = computed(() =>
  insight.value.items.filter((i) => matchTab(i, activeTab.value))
)
const visibleNews = computed(() => filteredNews.value.slice(0, visible.value))

watch(activeTab, () => { visible.value = 20 })

const switchTab = (key) => { activeTab.value = key }

const shortTime = (t) => (t && t.length > 10 ? t.slice(11, 16) : t || '--:--')

const sourceType = (source) => {
  if (source === '新闻联播') return 'danger'
  if (source === '央视新闻') return 'warning'
  if (source === '政策解读') return 'warning'
  if (source === '财经快讯') return 'primary'
  return 'info'
}
const sourceLabel = (item) => (item.source === '财经快讯' || item.source === '财经要闻'
  ? `${item.source} · ${item.media || ''}`.replace(/ · $/, '')
  : item.source)

const dirText = (d) => (d === 'bull' ? '偏多' : d === 'bear' ? '偏空' : '中性')
const dirClass = (d) => `is-${d || 'neutral'}`
const impactTone = (level) => (level && level.includes('利好') ? 'bull'
  : level && level.includes('利空') ? 'bear' : 'neutral')
const shortCycle = (c) => (c || '').replace(/（.*?）/g, '') || '--'

const sectorMax = computed(() =>
  Math.max(1, ...insight.value.sectors.map((s) => s.score || 0))
)
const sectorWidth = (score) => `${Math.max(6, Math.round((score / sectorMax.value) * 100))}%`

const stockRows = computed(() => (stockTab.value === 'gainers'
  ? insight.value.top_gainers
  : insight.value.top_losers))

const stockMax = computed(() =>
  Math.max(1, ...stockRows.value.map((s) => s.score || 0))
)
const stockWidth = (score) => `${Math.max(6, Math.round((score / stockMax.value) * 100))}%`

const chainMax = computed(() =>
  Math.max(1, ...insight.value.chain.nodes.map((n) => n.heat || 0))
)
const chainWidth = (heat) => `${Math.max(4, Math.round((heat / chainMax.value) * 100))}%`

const bullRatio = computed(() => {
  const s = insight.value.summary
  const total = s.bull + s.bear + s.neutral
  return total ? Math.round((s.bull / total) * 100) : 0
})

const officialRatio = computed(() => {
  const s = insight.value.summary
  return s.total ? Math.round((s.official / s.total) * 100) : 0
})

const donutStyle = computed(() => {
  const s = insight.value.summary
  const total = Math.max(1, s.bull + s.bear + s.neutral)
  const a = (s.bull / total) * 100
  const b = ((s.bull + s.bear) / total) * 100
  return {
    background: `conic-gradient(#f56c6c 0% ${a}%, #67c23a ${a}% ${b}%, #c0c4cc ${b}% 100%)`,
  }
})

const kpis = computed(() => {
  const s = insight.value.summary
  return [
    {
      label: '资讯总量',
      value: s.total,
      sub: `权威 ${s.official} 条 · 过滤噪声 ${s.noise} 条`,
      tone: '',
    },
    { label: '新闻联播', value: s.xwlb, sub: '央视要闻检索', tone: 'accent-red' },
    { label: '政策要闻', value: s.policy, sub: '部委 / 会议 / 规划', tone: 'accent-orange' },
    { label: '市场情绪', value: `${s.bull} / ${s.bear}`, sub: '利好 / 利空', tone: dirClass(s.tone) },
    {
      label: '最热板块',
      value: s.top_sector ? s.top_sector.name : '--',
      sub: s.top_sector
        ? `${s.top_sector.impact_level} · ${s.top_sector.priority}影响`
        : '暂无命中',
      tone: 'accent-blue',
    },
    {
      label: 'AI 产业链',
      value: s.ai_heat,
      sub: s.ai_top
        ? `${s.ai_top} 领跑 · ${s.ai_direction === 'bull' ? '偏多' : s.ai_direction === 'bear' ? '偏空' : '中性'}`
        : '暂无催化',
      tone: dirClass(s.ai_direction),
    },
  ]
})

const verdict = computed(() => {
  const s = insight.value.summary
  const tone = s.tone === 'bull' ? '整体资讯情绪偏多' : s.tone === 'bear' ? '整体资讯情绪偏空' : '多空情绪相对均衡'
  const sector = s.top_sector
    ? `板块层面，「${s.top_sector.name}」影响最集中（${s.top_sector.impact_level}，${shortCycle(s.top_sector.cycle)}）。`
    : ''
  const stock = s.top_stock
    ? `个股层面，${s.top_stock.name}（${s.top_stock.impact_level}）受资讯影响最直接。`
    : ''
  const ai = s.ai_strong && s.ai_strong.length
    ? `AI 产业链关注 ${s.ai_strong.join('、')}。`
    : ''
  return `${tone}。${sector}${stock}${ai}建议结合政策落地节奏与公司公告交叉验证。`
})

const layerKey = (name) => ({
  上游: 'up', 中游: 'mid', 下游: 'down', 配套生态: 'eco',
}[name] || 'up')

const chainLayers = computed(() => insight.value.chain.layers || [])

const syncToStrategy = () => {
  const handoff = insight.value.handoff
  if (!handoff) {
    ElMessage.warning('暂无可同步的分析结论')
    return
  }
  try {
    localStorage.setItem(HANDOFF_KEY, JSON.stringify({
      ...handoff,
      synced_at: `${insight.value.date} ${insight.value.at}`,
    }))
    ElMessage.success('已同步至投资策略模块')
    router.push('/stock-strategy')
  } catch (e) {
    ElMessage.error('同步失败，请稍后重试')
  }
}

const goStrategy = (stock) => {
  if (!stock || !stock.code) return
  router.push({
    path: '/stock-strategy',
    query: { symbol: `${stock.market}${stock.code}`, name: stock.name },
  })
}
</script>

<style scoped>
.insight-page {
  --bull: #f04438;
  --bear: #12b76a;
  --neutral: #98a2b3;
  min-height: calc(100vh - 56px);
}

.insight-header {
  align-items: flex-start;
  gap: 16px;
  flex-wrap: wrap;
}

.header-main .page-desc {
  margin-top: 6px;
  padding-left: 12px;
  color: var(--text-secondary);
  font-size: 12px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.period-switch {
  display: inline-flex;
  background: #f2f4f7;
  border-radius: 999px;
  padding: 2px;
}

.period-switch span {
  padding: 3px 12px;
  font-size: 12px;
  color: #667085;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.period-switch span.active {
  background: #fff;
  color: #1d4ed8;
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(16, 24, 40, 0.12);
}

.update-time {
  font-size: 12px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

/* 首次进入 */
.initial-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  min-height: 460px;
  padding: 40px 24px;
  background: var(--bg-card);
  border-radius: 10px;
  box-shadow: var(--shadow-base);
  border: 1px solid rgba(228, 231, 236, 0.8);
}

.initial-icon {
  width: 76px;
  height: 76px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #1d4ed8;
  background: linear-gradient(135deg, #eff6ff, #dbeafe);
  margin-bottom: 18px;
}

.initial-state h3 {
  font-size: 17px;
  font-weight: 600;
  color: var(--text-primary);
}

.initial-state p {
  max-width: 520px;
  margin: 10px 0 22px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-secondary);
}

/* KPI */
.kpi-row {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.kpi-card {
  background: var(--bg-card);
  border-radius: 10px;
  padding: 14px 16px;
  box-shadow: var(--shadow-base);
  border: 1px solid rgba(228, 231, 236, 0.8);
}

.kpi-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.kpi-value {
  margin-top: 8px;
  font-size: 20px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kpi-value.is-bull { color: var(--bull); }
.kpi-value.is-bear { color: var(--bear); }
.kpi-value.accent-red { color: #d92d20; }
.kpi-value.accent-orange { color: #dc6803; }
.kpi-value.accent-blue { color: #1570ef; }

.kpi-sub {
  margin-top: 6px;
  font-size: 11px;
  color: #a0a6b1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* panels */
.panel {
  background: var(--bg-card);
  border-radius: 10px;
  box-shadow: var(--shadow-base);
  border: 1px solid rgba(228, 231, 236, 0.8);
  padding: 18px 20px;
  margin-bottom: 16px;
}

.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.panel-head h3 {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
}

.panel-sub,
.panel-tip {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-secondary);
}

.panel-tip {
  margin-top: 0;
}

.insight-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.75fr) minmax(300px, 1fr);
  gap: 16px;
}

/* sector list */
.sector-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.sector-row {
  display: flex;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px dashed #eef0f4;
}

.sector-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.rank {
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  border-radius: 6px;
  background: #f2f4f7;
  color: #667085;
  font-size: 12px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}

.rank.top {
  background: linear-gradient(135deg, #1d4ed8, #3b82f6);
  color: #fff;
}

.sector-main {
  flex: 1;
  min-width: 0;
}

.sector-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.sector-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.sector-count {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-secondary);
}

.prio-badge {
  font-size: 10px;
  color: #667085;
  background: #f2f4f7;
  border-radius: 3px;
  padding: 0 5px;
  line-height: 18px;
}

.prio-badge.core {
  color: #b54708;
  background: #fffaeb;
}

.impact-badge {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 6px;
  border-radius: 3px;
  font-size: 10.5px;
  font-weight: 500;
  white-space: nowrap;
}

.impact-badge.is-bull { color: #b42318; background: #fef3f2; }
.impact-badge.is-bear { color: #027a48; background: #ecfdf3; }
.impact-badge.is-neutral { color: #667085; background: #f2f4f7; }

.cycle-tag {
  font-size: 10.5px;
  color: #475467;
  background: #f8f9fc;
  border: 1px solid #eef0f4;
  border-radius: 3px;
  padding: 0 5px;
  line-height: 17px;
}

.history-tag {
  font-size: 10.5px;
  color: #6941c6;
  background: #f4f3ff;
  border: 1px dashed #d9d6fe;
  border-radius: 3px;
  padding: 1px 6px;
  cursor: help;
}

.bar-track {
  height: 8px;
  border-radius: 999px;
  background: #f2f4f7;
  overflow: hidden;
  margin-top: 8px;
}

.bar-track.slim {
  height: 6px;
}

.bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.5s ease;
  background: #98a2b3;
}

.bar-fill.is-bull { background: linear-gradient(90deg, #f97066, #f04438); }
.bar-fill.is-bear { background: linear-gradient(90deg, #32d583, #12b76a); }
.bar-fill.is-neutral { background: linear-gradient(90deg, #b9c0cc, #98a2b3); }

.dir-pill {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 7px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
}

.dir-pill.is-bull { color: #b42318; background: #fef3f2; }
.dir-pill.is-bear { color: #027a48; background: #ecfdf3; }
.dir-pill.is-neutral { color: #667085; background: #f2f4f7; }

.sector-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.kw {
  font-size: 11px;
  color: #667085;
  background: #f8f9fc;
  border: 1px solid #eef0f4;
  border-radius: 4px;
  padding: 1px 6px;
}

.stock-chips {
  display: inline-flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-left: auto;
}

.stock-chip {
  font-size: 11px;
  color: #1d4ed8;
  background: #eff6ff;
  border: 1px solid #dbeafe;
  border-radius: 4px;
  padding: 1px 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.stock-chip:hover {
  background: #dbeafe;
}

/* tone */
.tone-wrap {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 4px 0 16px;
}

.donut {
  width: 118px;
  height: 118px;
  border-radius: 50%;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.donut-hole {
  width: 82px;
  height: 82px;
  border-radius: 50%;
  background: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  box-shadow: inset 0 0 0 1px #f2f4f7;
}

.donut-hole strong {
  font-size: 22px;
  color: var(--text-primary);
}

.donut-hole span {
  font-size: 11px;
  color: var(--text-secondary);
}

.tone-legend {
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 12px;
  color: var(--text-regular);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.legend-item b {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot.bull { background: var(--bull); }
.dot.bear { background: var(--bear); }
.dot.neutral { background: var(--neutral); }

.tier-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 0 4px;
  border-top: 1px solid #f2f4f7;
  font-size: 12px;
}

.tier-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.tier-name {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--text-regular);
}

.tier-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #d0d5dd;
}

.tier-dot.tier1 { background: #b42318; }
.tier-dot.tier2 { background: #dc6803; }
.tier-dot.tier3 { background: #1570ef; }
.tier-dot.tier4 { background: #0e9384; }

.source-list {
  border-top: 1px solid #f2f4f7;
  margin-top: 10px;
  padding-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 12px;
  color: var(--text-regular);
}

.source-row {
  display: flex;
  justify-content: space-between;
}

.source-row b.is-bull { color: var(--bull); }
.source-row b.is-bear { color: var(--bear); }

.verdict {
  margin-top: 14px;
  border-radius: 8px;
  padding: 12px 14px;
  background: #f8f9fc;
  border-left: 3px solid var(--neutral);
}

.verdict.is-bull { background: #fff7f6; border-left-color: var(--bull); }
.verdict.is-bear { background: #f3fdf8; border-left-color: var(--bear); }

.verdict-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.verdict p {
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-regular);
}

/* news */
.news-head {
  align-items: center;
}

.news-tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.tab-btn {
  border: 1px solid #e4e7ec;
  background: #fff;
  color: #667085;
  border-radius: 999px;
  padding: 4px 10px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.tab-btn i {
  font-style: normal;
  font-size: 10px;
  color: #98a2b3;
  background: #f2f4f7;
  border-radius: 999px;
  padding: 0 5px;
}

.tab-btn:hover {
  border-color: #b2ccff;
  color: #1d4ed8;
}

.tab-btn.active {
  background: #eff6ff;
  border-color: #b2ccff;
  color: #1d4ed8;
  font-weight: 500;
}

.tab-btn.active i {
  background: #dbeafe;
  color: #1d4ed8;
}

.news-list {
  max-height: 640px;
  overflow-y: auto;
  padding-right: 4px;
}

.news-item {
  display: flex;
  gap: 14px;
  padding: 14px 0;
  border-bottom: 1px solid #f2f4f7;
}

.news-item:first-child {
  padding-top: 0;
}

.news-side {
  width: 96px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
}

.news-time {
  font-size: 12px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.tier-badge {
  font-size: 10px;
  border-radius: 3px;
  padding: 1px 5px;
  background: #f2f4f7;
  color: #667085;
  white-space: nowrap;
}

.tier-badge.tier1 { color: #b42318; background: #fef3f2; }
.tier-badge.tier2 { color: #b54708; background: #fffaeb; }
.tier-badge.tier3 { color: #175cd3; background: #eff8ff; }
.tier-badge.tier4 { color: #027a48; background: #ecfdf3; }

.news-body {
  flex: 1;
  min-width: 0;
}

.news-title {
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text-primary);
  text-decoration: none;
  line-height: 1.5;
  display: block;
}

.news-title:hover {
  color: #1d4ed8;
}

.news-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 6px;
  font-size: 11px;
  color: #667085;
}

.news-meta span {
  position: relative;
}

.news-meta > span:not(:last-child)::after {
  content: '·';
  margin-left: 8px;
  color: #d0d5dd;
}

.news-meta .impact-badge::after,
.news-meta .cycle-tag::after {
  content: none;
}

.news-logic {
  margin-top: 6px;
  padding: 6px 10px;
  border-radius: 6px;
  background: #f8f9fc;
  border-left: 2px solid #b2ccff;
  font-size: 12px;
  line-height: 1.65;
  color: #344054;
}

.news-summary {
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--text-secondary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.news-tags {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 8px;
  margin-bottom: 6px;
}

.sent-tag {
  font-size: 10px;
  border-radius: 3px;
  padding: 1px 6px;
}

.sent-tag.is-bull { color: #b42318; background: #fef3f2; }
.sent-tag.is-bear { color: #027a48; background: #ecfdf3; }
.sent-tag.is-neutral { color: #667085; background: #f2f4f7; }

.mini-kw {
  font-size: 10px;
  color: #475467;
  background: #f8f9fc;
  border: 1px solid #eef0f4;
  border-radius: 3px;
  padding: 1px 6px;
}

.mini-kw i {
  font-style: normal;
  margin-left: 4px;
  color: #b54708;
}

.load-more {
  text-align: center;
  padding: 14px 0 2px;
}

/* stock table */
.stock-tabs {
  display: inline-flex;
  background: #f2f4f7;
  border-radius: 999px;
  padding: 2px;
}

.stock-tabs span {
  padding: 3px 12px;
  font-size: 12px;
  color: #667085;
  border-radius: 999px;
  cursor: pointer;
}

.stock-tabs span.active {
  background: #fff;
  color: #1d4ed8;
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(16, 24, 40, 0.12);
}

.table-rank {
  font-size: 12px;
  font-weight: 600;
  color: #667085;
}

.table-rank.top {
  color: #1d4ed8;
}

.stock-cell {
  display: flex;
  flex-direction: column;
  line-height: 1.4;
}

.stock-cell strong {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.stock-cell span {
  font-size: 11px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.score-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.score-cell .bar-track {
  flex: 1;
  margin-top: 0;
}

.score-cell span {
  width: 38px;
  text-align: right;
  font-size: 12px;
  color: var(--text-regular);
  font-variant-numeric: tabular-nums;
}

.news-link {
  font-size: 12px;
  color: var(--text-regular);
  text-decoration: none;
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.news-link:hover {
  color: #1d4ed8;
}

.muted {
  color: #b0b6c0;
  font-size: 12px;
}

/* chain */
.chain-summary {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 8px;
  background: #f8f9fc;
  border: 1px solid #eef0f4;
  color: var(--text-regular);
  margin-bottom: 16px;
}

.chain-summary.is-bull {
  background: #fff7f6;
  border-color: #fee4e2;
}

.chain-summary.is-bear {
  background: #f3fdf8;
  border-color: #d3f8df;
}

.chain-summary p {
  font-size: 12px;
  line-height: 1.7;
}

.ai-brief {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}

.brief-block {
  border: 1px solid #eef0f4;
  border-radius: 8px;
  padding: 12px 14px;
  background: #fcfcfd;
}

.brief-block h4 {
  font-size: 12px;
  font-weight: 600;
  color: #344054;
  margin-bottom: 8px;
}

.brief-block h4.mt {
  margin-top: 12px;
}

.brief-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.brief-list li {
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--text-regular);
  display: flex;
  align-items: flex-start;
  gap: 6px;
}

.brief-list li a {
  color: var(--text-regular);
  text-decoration: none;
}

.brief-list li a:hover {
  color: #1d4ed8;
}

.brief-list.risk li {
  color: #b54708;
  padding-left: 10px;
  position: relative;
}

.brief-list.risk li::before {
  content: '·';
  position: absolute;
  left: 0;
  font-weight: 700;
}

.brief-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.track-chip {
  font-size: 10.5px;
  border-radius: 3px;
  padding: 1px 6px;
}

.track-chip.strong { color: #b42318; background: #fef3f2; }
.track-chip.weak { color: #027a48; background: #ecfdf3; }

.brief-text {
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--text-regular);
  margin-bottom: 6px;
}

.brief-text b {
  color: #344054;
}

.chain-board {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.chain-layer {
  display: flex;
  gap: 14px;
}

.layer-label {
  width: 66px;
  flex-shrink: 0;
  border-radius: 8px;
  padding: 10px 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  color: #fff;
}

.layer-label span {
  font-size: 13px;
  font-weight: 600;
}

.layer-label small {
  font-size: 9px;
  opacity: 0.75;
  letter-spacing: 0.5px;
  text-align: center;
}

.layer-label.up { background: linear-gradient(160deg, #1d4ed8, #3b82f6); }
.layer-label.mid { background: linear-gradient(160deg, #0e9384, #2ed3b7); }
.layer-label.down { background: linear-gradient(160deg, #b54708, #f79009); }
.layer-label.eco { background: linear-gradient(160deg, #6941c6, #9e77ed); }

.chain-nodes {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 12px;
}

.chain-node {
  border: 1px solid #eef0f4;
  border-radius: 8px;
  padding: 12px 14px;
  background: #fff;
  transition: all 0.2s ease;
}

.chain-node:hover {
  border-color: #d1e0ff;
  box-shadow: 0 2px 10px rgba(29, 78, 216, 0.06);
}

.chain-node-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.chain-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.rank-dot {
  font-style: normal;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: linear-gradient(135deg, #1d4ed8, #3b82f6);
  color: #fff;
  font-size: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.chain-desc {
  margin-top: 3px;
  font-size: 11px;
  color: var(--text-secondary);
}

.chain-heat {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  margin-top: 10px;
  font-size: 11px;
  color: #667085;
  font-variant-numeric: tabular-nums;
  flex-wrap: wrap;
}

.chain-logic {
  margin-top: 10px;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--text-secondary);
}

.chain-stocks {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 10px;
}

.chain-risk {
  margin-top: 8px;
  font-size: 11px;
  color: #b54708;
  line-height: 1.6;
}

.risk-note {
  font-size: 11px;
  color: #98a2b3;
  line-height: 1.7;
  text-align: center;
  padding: 4px 0 12px;
}

/* responsive */
@media (max-width: 1400px) {
  .kpi-row {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .ai-brief {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1100px) {
  .insight-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .kpi-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .news-side {
    width: 72px;
  }

  .chain-layer {
    flex-direction: column;
  }

  .layer-label {
    width: auto;
    flex-direction: row;
    gap: 8px;
    padding: 6px 12px;
    align-self: flex-start;
  }

  .ai-brief {
    grid-template-columns: 1fr;
  }
}
</style>
