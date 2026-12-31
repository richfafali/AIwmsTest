<template>
  <div class="page-container stock-page">
    <!-- 顶部：标题 + 当前标的 + 操作 -->
    <div class="page-header stock-header">
      <div>
        <h2>投资策略工作台</h2>
        <div class="sub-title">行情与K线来自腾讯财经 · 技术指标本地计算，仅供研究参考</div>
      </div>
      <div class="page-header-right">
        <div v-if="currentTarget" class="target-chip">
          <span class="tc-name">{{ currentTarget.name }}</span>
          <span class="tc-code">{{ (currentTarget.market + currentTarget.code).toUpperCase() }}</span>
          <span class="tc-price" :class="dirCls(targetQuote.change)">{{ fmt(targetQuote.price, 2) }}</span>
          <span class="tc-chg" :class="dirCls(targetQuote.change)">
            {{ signed(targetQuote.change) }} ({{ signed(targetQuote.change_pct) }}%)
          </span>
        </div>
        <div class="period-switch">
          <div
            v-for="p in periods"
            :key="p.key"
            class="period-pill"
            :class="{ active: period === p.key }"
            @click="switchPeriod(p.key)"
          >{{ p.label }}</div>
        </div>
        <el-tooltip content="每 10 秒自动刷新行情" placement="bottom">
          <el-switch v-model="autoRefresh" size="small" />
        </el-tooltip>
        <el-button size="small" :icon="Refresh" plain @click="refreshAll">刷新</el-button>
        <span class="update-time">{{ updatedAt || '--:--:--' }}</span>
      </div>
    </div>

    <!-- 消息面依据（来自资讯及政策模块一键同步） -->
    <div v-if="insightHandoff" class="insight-handoff">
      <div class="ih-head">
        <el-icon size="14"><InfoFilled /></el-icon>
        <strong>消息面依据 · 资讯及政策（{{ insightHandoff.period_label }}）</strong>
        <span class="ih-time">{{ insightHandoff.synced_at }}</span>
        <el-icon class="ih-close" size="12" title="关闭" @click="closeHandoff"><Close /></el-icon>
      </div>
      <p class="ih-notes">{{ insightHandoff.notes }}</p>
      <div class="ih-row" v-if="insightHandoff.sectors && insightHandoff.sectors.length">
        <span class="ih-label">核心板块</span>
        <span class="ih-chip" v-for="s in insightHandoff.sectors" :key="s.name">
          {{ s.name }} · {{ s.impact_level }} · {{ s.priority }}
        </span>
      </div>
      <div class="ih-row" v-if="insightHandoff.stocks && insightHandoff.stocks.length">
        <span class="ih-label">重点个股</span>
        <span class="ih-chip stock" v-for="s in insightHandoff.stocks" :key="s.code"
              @click="select({ market: s.market, code: s.code, name: s.name })">
          {{ s.name }} · {{ s.impact_level }}
        </span>
      </div>
    </div>

    <!-- 大盘指数 -->
    <div class="index-row">
      <div
        v-for="idx in indices"
        :key="idx.market + idx.code"
        class="index-card"
        :class="{ active: isCurrent(idx) }"
        @click="select(idx)"
      >
        <div class="idx-head">
          <span class="idx-name">{{ idx.name }}</span>
          <el-icon v-if="isCurrent(idx)" size="12" color="#409eff"><Aim /></el-icon>
        </div>
        <div class="idx-price" :class="dirCls(idx.change)">{{ fmt(idx.price, 2) }}</div>
        <div class="idx-chg" :class="dirCls(idx.change)">
          <span>{{ signed(idx.change) }}</span>
          <span>{{ signed(idx.change_pct) }}%</span>
        </div>
      </div>
    </div>

    <div class="stock-grid">
      <!-- 左：自选股 -->
      <el-card class="stock-card watch-card" shadow="never">
        <template #header>
          <div class="card-header">
            <el-icon size="15" color="#409eff"><Star /></el-icon>
            <span>自选股</span>
            <el-tag size="small" round effect="plain" class="header-count">{{ watchlist.length }}</el-tag>
          </div>
        </template>
        <div class="watch-add">
          <el-button type="primary" plain size="small" :icon="Plus" class="watch-add-btn" @click="openAddDialog">
            添加自选股
          </el-button>
        </div>
        <div v-loading="listLoading" class="watch-list">
          <el-empty v-if="!watchlist.length" description="暂无自选股，请先添加" :image-size="60" />
          <div
            v-for="s in watchlist"
            :key="s.id"
            class="watch-item"
            :class="{ active: isCurrent(s) }"
            @click="select(s)"
          >
            <div class="wi-main">
              <div class="wi-name">{{ s.name }}</div>
              <div class="wi-code">{{ (s.market + s.code).toUpperCase() }}</div>
            </div>
            <div class="wi-quote">
              <div class="wi-price" :class="dirCls(s.change)">{{ fmt(s.price, 2) }}</div>
              <div class="wi-chg" :class="dirCls(s.change)">{{ signed(s.change_pct) }}%</div>
            </div>
            <el-icon class="wi-del" size="12" title="移除" @click.stop="remove(s)"><Close /></el-icon>
          </div>
        </div>
      </el-card>

      <!-- 中：K线 -->
      <el-card class="stock-card chart-card" shadow="never">
        <template #header>
          <div class="card-header">
            <el-icon size="15" color="#409eff"><DataLine /></el-icon>
            <span>技术图表</span>
            <span class="header-tip">前复权 · MA5/10/20/60 · 成交量 · MACD(12,26,9)</span>
            <el-tag v-if="klineLoading" size="small" type="info" class="header-right-tag">加载中…</el-tag>
          </div>
        </template>
        <div v-show="kline.length" ref="chartRef" class="kline-chart"></div>
        <el-empty v-if="!kline.length && !klineLoading" description="暂无K线数据" :image-size="80" />
      </el-card>

      <!-- 右：策略面板 -->
      <el-card class="stock-card strategy-card" shadow="never">
        <template #header>
          <div class="card-header">
            <el-icon size="15" color="#e6a23c"><TrendCharts /></el-icon>
            <span>策略信号</span>
          </div>
        </template>

        <div class="score-box">
          <div class="score-ring" :style="ringStyle">
            <div class="score-num">{{ score }}</div>
            <div class="score-label">综合评分</div>
          </div>
          <div class="score-side">
            <div class="verdict" :class="verdict.cls">{{ verdict.text }}</div>
            <div class="verdict-tip">{{ verdict.tip }}</div>
          </div>
        </div>

        <div class="panel-title">指标信号</div>
        <div class="signal-list">
          <div v-for="sig in signals" :key="sig.key" class="signal-item">
            <span class="sig-dot" :class="sig.status"></span>
            <span class="sig-name">{{ sig.name }}</span>
            <span class="sig-text" :class="sig.status">{{ sig.text }}</span>
          </div>
        </div>

        <div class="panel-title">关键价位（近20/60日）</div>
        <div class="level-list">
          <div class="level-row"><span>压力位②</span><b>{{ fmt(levels.resistance2) }}</b></div>
          <div class="level-row"><span>压力位①</span><b>{{ fmt(levels.resistance1) }}</b></div>
          <div class="level-row"><span>现价</span><b class="cur">{{ fmt(price) }}</b></div>
          <div class="level-row"><span>支撑位①</span><b>{{ fmt(levels.support1) }}</b></div>
          <div class="level-row"><span>支撑位②</span><b>{{ fmt(levels.support2) }}</b></div>
          <div class="level-row atr"><span>ATR(14)</span><b>{{ fmt(levels.atr) }}</b></div>
          <div class="level-row stop"><span>建议止损</span><b>{{ fmt(levels.stopLoss) }}</b></div>
          <div class="level-row take"><span>建议止盈</span><b>{{ fmt(levels.takeProfit) }}</b></div>
          <div class="level-row"><span>近20日涨跌</span><b :class="dirCls(recentChg.d20)">{{ pctText(recentChg.d20) }}</b></div>
          <div class="level-row"><span>近60日涨跌</span><b :class="dirCls(recentChg.d60)">{{ pctText(recentChg.d60) }}</b></div>
        </div>
      </el-card>
    </div>

    <!-- 策略选股扫描 -->
    <el-card class="stock-card scan-card" shadow="never">
      <template #header>
        <div class="card-header">
          <el-icon size="15" color="#f56c6c"><Search /></el-icon>
          <span>策略选股扫描</span>
          <span class="header-tip">全市场扫描（沪深A股，已剔除创业板 300/301）</span>
          <el-button class="scan-refresh" size="small" :icon="Refresh" :loading="scanning" @click="runScan(true)">重新扫描</el-button>
        </div>
      </template>
      <div class="scan-bar">
        <div class="scan-field">
          <span class="sf-label">评分 ≥</span>
          <el-input-number v-model="minScore" :min="0" :max="100" :step="5" size="small" controls-position="right" style="width: 96px" />
        </div>
        <div class="scan-field">
          <span class="sf-label">跌幅周期</span>
          <el-select v-model="dropDays" size="small" style="width: 96px">
            <el-option v-for="d in [10, 20, 30, 60]" :key="d" :label="`近${d}日`" :value="d" />
          </el-select>
        </div>
        <div class="scan-field">
          <span class="sf-label">跌幅 ≥</span>
          <el-input-number v-model="minDrop" :min="0" :max="90" :step="1" size="small" controls-position="right" style="width: 96px" />
          <span class="sf-unit">%</span>
        </div>
        <el-switch v-model="onlyQualified" size="small" active-text="仅看评分达标" />
        <div class="scan-summary">
          <template v-if="scanning">
            扫描中 <b class="qualified">{{ scanInfo.scanned }}</b> / {{ scanInfo.total }} 只
          </template>
          <template v-else>
            达标 <b class="qualified">{{ qualifiedRows.length }}</b> / 已扫描 {{ scanRows.length }} 只
          </template>
          <span v-if="scanAt && !scanning" class="scan-time">· {{ scanAt }}</span>
          <span v-if="truncated" class="scan-time">· 按评分排序，仅显示前 {{ ROW_LIMIT }} 条</span>
        </div>
      </div>
      <el-progress
        v-if="scanning"
        :percentage="scanProgress"
        :stroke-width="4"
        :show-text="false"
        class="scan-progress"
      />
      <el-table
        :data="filteredRows"
        size="small"
        height="292"
        class="scan-table"
        :default-sort="{ prop: 'score', order: 'descending' }"
        empty-text="暂无符合条件的股票：可降低「评分 ≥」或关闭「仅看评分达标」查看全部扫描结果"
      >
        <el-table-column label="股票" min-width="150">
          <template #default="{ row }">
            <span class="st-name">{{ row.name }}</span>
            <span class="st-code">{{ row.market.toUpperCase() }}{{ row.code }}</span>
          </template>
        </el-table-column>
        <el-table-column label="现价" width="90" align="right">
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.change_pct)">{{ fmt(row.price) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="当日" width="90" align="right">
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.change_pct)">{{ signed(row.change_pct) }}%</span>
          </template>
        </el-table-column>
        <el-table-column prop="score" label="策略评分" width="110" align="center" sortable>
          <template #default="{ row }">
            <el-tag :type="scoreTagType(row.score)" size="small" effect="dark" round>{{ row.score }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="`近${dropDays}日涨跌`" width="120" align="right" :sort-by="chgOf" sortable>
          <template #default="{ row }">
            <span class="mono" :class="dirCls(chgOf(row))">{{ pctText(chgOf(row)) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="mdd" label="60日最大回撤" width="120" align="right" sortable>
          <template #default="{ row }">
            <span class="mono" :class="row.mdd < 0 ? 'down' : 'flat'">{{ pctText(row.mdd) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="多头信号" width="100" align="center">
          <template #default="{ row }">
            <span class="sig-count">{{ row.bullCount }} / {{ row.sigTotal }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="select(row)">分析</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 盯盘提醒：主力大幅进场且未涨停 -->
    <el-card class="stock-card scan-card" shadow="never">
      <template #header>
        <div class="card-header">
          <el-icon size="15" color="#e6a23c"><Bell /></el-icon>
          <span>盯盘提醒 · 主力大幅进场且未涨停</span>
          <span class="header-tip">盯盘开启时每 60 秒刷新资金流，命中即弹窗通知（同日同一只仅提醒一次）</span>
          <el-switch v-model="watchOn" size="small" active-text="盯盘" class="watch-switch" />
        </div>
      </template>
      <div class="scan-bar">
        <div class="scan-field">
          <span class="sf-label">主力提醒 ≥</span>
          <el-input-number v-model="watchThreshold" :min="0" :max="1000000" :step="1000" size="small" controls-position="right" style="width: 118px" />
          <span class="sf-unit">万</span>
        </div>
        <div class="watch-meta">
          <span>已提醒 <b class="qualified">{{ alerts.length }}</b> 只</span>
          <span class="watch-tip">涨停判定：主板 10% · 创业板/科创板 20% · ST 5%</span>
        </div>
        <el-switch
          v-model="systemNotify"
          size="small"
          active-text="系统通知"
          class="watch-notify"
          @change="onSystemNotifyChange"
        />
        <el-button size="small" plain :disabled="!alerts.length" @click="clearAlerts">清空提醒</el-button>
      </div>
      <el-table
        :data="alerts"
        size="small"
        height="180"
        class="scan-table"
        empty-text="盯盘中：暂未发现「主力大幅进场且未涨停」的股票"
      >
        <el-table-column prop="time" label="时间" width="88" />
        <el-table-column label="股票" min-width="150">
          <template #default="{ row }">
            <span class="st-name">{{ row.name }}</span>
            <span class="st-code">{{ row.market.toUpperCase() }}{{ row.code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="price" label="现价" width="90" align="right">
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.change_pct)">{{ fmt(row.price) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="change_pct" label="当日" width="90" align="right">
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.change_pct)">{{ signed(row.change_pct) }}%</span>
          </template>
        </el-table-column>
        <el-table-column prop="main_net" label="主力净流入" width="120" align="right">
          <template #default="{ row }">
            <span class="mono up">{{ fundText(row.main_net) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="super_net" label="特大单净流入" width="126" align="right">
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.super_net)">{{ fundText(row.super_net) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="to_limit" label="距涨停" width="96" align="right">
          <template #default="{ row }">
            <span class="mono">{{ row.to_limit.toFixed(2) }}%</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click.stop="select(row)">分析</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 主力资金进场（特大单 / 大单） -->
    <el-card class="stock-card scan-card flow-card" shadow="never">
      <template #header>
        <div class="card-header">
          <el-icon size="15" color="#e6a23c"><Money /></el-icon>
          <span>主力资金进场（特大单 / 大单）</span>
          <span class="header-tip">主力 = 特大单 + 大单 · 按主力净流入排序 · 点击行载入图表</span>
          <el-button class="scan-refresh" size="small" :icon="Refresh" :loading="flowLoading" @click="loadFlow(true)">刷新</el-button>
        </div>
      </template>
      <div class="scan-bar">
        <div class="scan-field">
          <span class="sf-label">主力 ≥</span>
          <el-input-number v-model="flowMinMain" :min="-100000" :step="1000" size="small" controls-position="right" style="width: 112px" />
          <span class="sf-unit">万</span>
        </div>
        <div class="scan-field">
          <span class="sf-label">特大单 ≥</span>
          <el-input-number v-model="flowMinSuper" :min="-100000" :step="1000" size="small" controls-position="right" style="width: 112px" />
          <span class="sf-unit">万</span>
        </div>
        <div class="scan-field">
          <span class="sf-label">大单 ≥</span>
          <el-input-number v-model="flowMinLarge" :min="-100000" :step="1000" size="small" controls-position="right" style="width: 112px" />
          <span class="sf-unit">万</span>
        </div>
        <div class="scan-summary">
          进场 <b class="qualified">{{ flowRowsView.length }}</b> 只 / 榜单 {{ flowRows.length }} 只
          <span v-if="flowAt" class="scan-time">· {{ flowAt }}</span>
        </div>
      </div>
      <el-table
        v-loading="flowLoading"
        :data="flowRowsView"
        size="small"
        height="292"
        class="scan-table flow-table"
        :default-sort="{ prop: 'main_net', order: 'descending' }"
        empty-text="暂无符合条件的股票：可下调「主力 / 特大单 / 大单」净流入阈值"
        @row-click="select"
      >
        <el-table-column label="股票" min-width="150">
          <template #default="{ row }">
            <span class="st-name">{{ row.name }}</span>
            <span class="st-code">{{ row.market.toUpperCase() }}{{ row.code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="price" label="现价" width="90" align="right" sortable>
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.change_pct)">{{ fmt(row.price) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="change_pct" label="当日" width="90" align="right" sortable>
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.change_pct)">{{ signed(row.change_pct) }}%</span>
          </template>
        </el-table-column>
        <el-table-column prop="main_net" label="主力净流入" width="120" align="right" sortable>
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.main_net)">{{ fundText(row.main_net) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="super_net" label="特大单净流入" width="126" align="right" sortable>
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.super_net)">{{ fundText(row.super_net) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="large_net" label="大单净流入" width="120" align="right" sortable>
          <template #default="{ row }">
            <span class="mono" :class="dirCls(row.large_net)">{{ fundText(row.large_net) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="main_ratio" label="主力净占比" width="110" align="right" sortable>
          <template #default="{ row }">
            <span class="mono">{{ pctText(row.main_ratio) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click.stop="select(row)">分析</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 个股新闻 · 利好/利空 -->
    <el-card class="stock-card scan-card news-card" shadow="never">
      <template #header>
        <div class="card-header">
          <el-icon size="15" color="#409eff"><Document /></el-icon>
          <span>个股新闻 · 利好 / 利空</span>
          <span class="header-tip">新浪财经个股资讯 · 关键词情绪判定 · 60 秒刷新 · 仅供研究参考</span>
          <el-button class="scan-refresh" size="small" :icon="Refresh" :loading="newsLoading" @click="loadNews(true)">刷新</el-button>
        </div>
      </template>
      <div class="scan-bar news-bar">
        <span class="ns-target">
          {{ currentTarget.name || '--' }}
          <i>{{ (currentTarget.market + currentTarget.code).toUpperCase() }}</i>
        </span>
        <el-tag :type="newsToneTag" size="small" effect="dark" round>{{ newsToneText }}</el-tag>
        <span class="ns-item">当日 <b>{{ newsSummary.today_count }}</b> 条</span>
        <span class="ns-item up">利好 <b>{{ newsSummary.bull }}</b></span>
        <span class="ns-item down">利空 <b>{{ newsSummary.bear }}</b></span>
        <span class="ns-item">中性 <b>{{ newsSummary.neutral }}</b></span>
        <span class="ns-basis">{{ newsSummary.basis === 'today' ? '按当日新闻统计' : '当日暂无新闻，按近期统计' }}</span>
        <span v-if="newsAt" class="scan-time">· {{ newsAt }}</span>
        <div class="news-filters">
          <el-switch v-model="newsOnlyToday" size="small" active-text="仅看今日" />
          <el-switch v-model="newsOnlyTone" size="small" active-text="仅看利好/利空" />
        </div>
      </div>
      <el-table
        v-loading="newsLoading"
        :data="newsView"
        size="small"
        height="286"
        class="scan-table news-table"
        empty-text="暂无个股新闻：可关闭「仅看今日」或「仅看利好/利空」查看近期资讯"
      >
        <el-table-column label="时间" width="124">
          <template #default="{ row }">
            <span class="news-date" :class="{ today: row.today }">{{ row.today ? '今日' : row.date }}</span>
            <span class="news-time">{{ row.time }}</span>
          </template>
        </el-table-column>
        <el-table-column label="标题" min-width="460">
          <template #default="{ row }">
            <a class="news-title" :href="row.url" target="_blank" rel="noopener noreferrer" :title="row.title">{{ row.title }}</a>
          </template>
        </el-table-column>
        <el-table-column label="情绪" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="sentimentTag(row.sentiment)" size="small" effect="plain">{{ sentimentText(row.sentiment) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="命中关键词" width="210">
          <template #default="{ row }">
            <span v-for="kw in row.keywords" :key="kw" class="news-kw">{{ kw }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 底部：仓位计算 / 个股画像 / 交易纪律 -->
    <div class="bottom-grid">
      <el-card class="stock-card" shadow="never">
        <template #header>
          <div class="card-header">
            <el-icon size="15" color="#13c2c2"><Coin /></el-icon>
            <span>仓位计算器</span>
            <span class="header-tip">按单笔风险倒推仓位</span>
          </div>
        </template>
        <div class="calc-form">
          <div class="calc-field">
            <label>总资金（元）</label>
            <el-input-number v-model="capital" :min="1000" :step="10000" size="small" controls-position="right" />
          </div>
          <div class="calc-field">
            <label>单笔风险（%）</label>
            <el-input-number v-model="riskPct" :min="0.5" :max="10" :step="0.5" size="small" controls-position="right" />
          </div>
          <div class="calc-field">
            <label>止损价</label>
            <el-input-number v-model="stopPrice" :min="0" :precision="2" :step="0.1" size="small" controls-position="right" @change="stopTouched = true" />
          </div>
          <div class="calc-field">
            <label>目标价</label>
            <el-input-number v-model="targetPrice" :min="0" :precision="2" :step="0.1" size="small" controls-position="right" />
          </div>
        </div>
        <div class="calc-result">
          <div class="cr-item">
            <div class="cr-label">建议买入</div>
            <div class="cr-value">{{ position.shares.toLocaleString() }} <small>股</small></div>
          </div>
          <div class="cr-item">
            <div class="cr-label">占用资金</div>
            <div class="cr-value">{{ position.cost.toLocaleString() }} <small>元</small></div>
          </div>
          <div class="cr-item">
            <div class="cr-label">仓位占比</div>
            <div class="cr-value">{{ position.pct.toFixed(1) }}<small>%</small></div>
          </div>
          <div class="cr-item">
            <div class="cr-label">盈亏比</div>
            <div class="cr-value" :class="position.rr >= 2 ? 'good' : 'warn'">1 : {{ position.rr.toFixed(2) }}</div>
          </div>
        </div>
        <div class="calc-hint">
          <el-icon size="12"><InfoFilled /></el-icon>
          每股风险 {{ fmt(price - stopPrice) }} 元；止损价高于现价时无法计算，请先调整。
        </div>
      </el-card>

      <el-card class="stock-card" shadow="never">
        <template #header>
          <div class="card-header">
            <el-icon size="15" color="#a55eea"><Histogram /></el-icon>
            <span>个股画像</span>
            <span class="header-tip">基于K线统计</span>
          </div>
        </template>
        <div class="stat-grid">
          <div v-for="st in stats" :key="st.label" class="stat-item">
            <div class="stat-label">{{ st.label }}</div>
            <div class="stat-value" :class="st.cls">{{ st.value }}</div>
            <div class="stat-note">{{ st.note }}</div>
          </div>
        </div>
      </el-card>

      <el-card class="stock-card" shadow="never">
        <template #header>
          <div class="card-header">
            <el-icon size="15" color="#67c23a"><Finished /></el-icon>
            <span>盘前纪律清单</span>
            <span class="header-tip">勾选状态自动保存</span>
          </div>
        </template>
        <div class="check-list">
          <label v-for="(c, i) in checklist" :key="i" class="check-item" :class="{ done: c.done }">
            <el-checkbox v-model="c.done">{{ c.text }}</el-checkbox>
          </label>
        </div>
      </el-card>
    </div>

    <!-- 添加自选股：模糊查询名称/代码 -->
    <el-dialog v-model="addDialog" title="添加自选股" width="560px" append-to-body>
      <div class="add-search">
        <el-input
          v-model="addKeyword"
          placeholder="输入股票名称或代码，支持模糊查询，如：平安 / 600519"
          clearable
          :prefix-icon="Search"
          @keyup.enter="doSearch"
        />
        <el-button type="primary" :loading="addSearching" @click="doSearch">搜索</el-button>
      </div>
      <div v-loading="addSearching" class="add-results">
        <el-empty
          v-if="!addResults.length"
          :description="addSearched ? '未找到匹配的股票，请更换关键词' : '输入名称或代码后自动搜索'"
          :image-size="60"
        />
        <div v-for="it in addResults" :key="it.market + it.code" class="add-row">
          <div class="ar-main">
            <span class="ar-name">{{ it.name }}</span>
            <span class="ar-code">{{ it.market.toUpperCase() }}{{ it.code }}</span>
          </div>
          <el-button
            size="small"
            :type="isAdded(it) ? 'info' : 'primary'"
            :plain="!isAdded(it)"
            :disabled="isAdded(it)"
            @click="addFromDialog(it)"
          >{{ isAdded(it) ? '已添加' : '添加' }}</el-button>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElNotification } from 'element-plus'
import {
  Aim, Bell, Close, Coin, DataLine, Document, Finished, Histogram, InfoFilled,
  Money, Plus, Refresh, Search, Star, TrendCharts,
} from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { stockApi } from '../../api/stock'
import {
  buildIndicators, buildSignals, changePctOf, lastOf,
  scoreOf, volumeRatioOf,
} from '../../utils/stockTech'

// ===== 基础状态 =====
const route = useRoute()
const insightHandoff = ref(null)

const closeHandoff = () => {
  insightHandoff.value = null
  localStorage.removeItem('stock_insight_handoff')
}
const periods = [
  { key: 'day', label: '日K' },
  { key: 'week', label: '周K' },
  { key: 'month', label: '月K' },
]
const PERIOD_LIMIT = { day: 240, week: 160, month: 120 }

const watchlist = ref([])
const indices = ref([])
const period = ref('day')
const autoRefresh = ref(true)
const listLoading = ref(false)
const klineLoading = ref(false)
const kline = ref([])
const updatedAt = ref('')
const chartRef = ref(null)

// 添加自选股弹窗
const addDialog = ref(false)
const addKeyword = ref('')
const addResults = ref([])
const addSearching = ref(false)
const addSearched = ref(false)

// 策略选股扫描（全市场，后端并发计算）
const ROW_LIMIT = 300
const scanRows = ref([])
const scanning = ref(false)
const scanAt = ref('')
const scanInfo = ref({ total: 0, scanned: 0, failed: 0 })
const minScore = ref(90)
const dropDays = ref(20)
const minDrop = ref(0)
const onlyQualified = ref(true)

// 当前分析标的（默认上证指数）
const currentTarget = ref({ market: 'sh', code: '000001', name: '上证指数' })

let chart = null
let quoteTimer = null
let scanTimer = null
let tick = 0
let resizeObserver = null

// ===== 通用格式化 =====
const fmt = (v, digits = 2) => (v == null || Number.isNaN(Number(v)) ? '--' : Number(v).toFixed(digits))
const signed = (v) => (v == null ? '--' : (v > 0 ? '+' : '') + Number(v).toFixed(2))
const dirCls = (v) => (v > 0 ? 'up' : v < 0 ? 'down' : 'flat')

// ===== 行情数据 =====
const loadWatchlist = async () => {
  try {
    const res = await stockApi.list()
    watchlist.value = res.data.items || []
  } catch (e) {
    // 静默失败，保留上次数据
  }
}

const loadIndices = async () => {
  try {
    const res = await stockApi.indices()
    indices.value = res.data.items || []
  } catch (e) {
    // 静默失败，保留上次数据
  }
}

const loadKline = async (silent = false) => {
  const t = currentTarget.value
  if (!t) return
  if (!silent) klineLoading.value = true
  try {
    const res = await stockApi.kline(`${t.market}${t.code}`, period.value, PERIOD_LIMIT[period.value])
    kline.value = res.data.items || []
    if (!kline.value.length && !silent) ElMessage.warning('暂无K线数据，请稍后重试')
  } catch (e) {
    if (!silent) kline.value = []
  } finally {
    if (!silent) klineLoading.value = false
  }
}

const refreshAll = async () => {
  await Promise.all([loadWatchlist(), loadIndices(), loadKline()])
  updatedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
}

const isCurrent = (item) => !!item && item.market === currentTarget.value.market && item.code === currentTarget.value.code

const select = (item) => {
  if (!item || isCurrent(item)) return
  currentTarget.value = { market: item.market, code: item.code, name: item.name }
  stopTouched.value = false
  loadKline()
  loadNews()
}

const switchPeriod = (p) => {
  if (period.value === p) return
  period.value = p
  loadKline()
}

// 当前标的的实时报价（自选股或指数中取）
const targetQuote = computed(() => {
  const t = currentTarget.value
  const all = [...watchlist.value, ...indices.value]
  return all.find((s) => s.market === t.market && s.code === t.code) || {}
})

const currentPrice = computed(() => {
  const q = targetQuote.value.price
  if (q != null) return Number(q)
  const last = kline.value[kline.value.length - 1]
  return last ? Number(last.close) : null
})
const price = currentPrice

// ===== 技术指标与信号（与批量选股扫描共用 utils/stockTech） =====
const closes = computed(() => kline.value.map((k) => k.close))
const indicators = computed(() => buildIndicators(kline.value))

// ===== 信号与评分 =====
const volumeRatio = computed(() => volumeRatioOf(kline.value))
const signals = computed(() => buildSignals(kline.value, indicators.value))

const score = computed(() => scoreOf(signals.value))

const verdict = computed(() => {
  const s = score.value
  if (s >= 75) return { text: '强势多头', tip: '趋势与指标共振，可顺势持股', cls: 'v-strong-bull' }
  if (s >= 60) return { text: '偏多', tip: '信号偏积极，回踩支撑可低吸', cls: 'v-bull' }
  if (s >= 45) return { text: '中性观望', tip: '多空信号交织，等待方向选择', cls: 'v-neutral' }
  if (s >= 30) return { text: '偏空', tip: '指标转弱，控制仓位、严守止损', cls: 'v-bear' }
  return { text: '弱势空头', tip: '趋势向下，规避或等待企稳信号', cls: 'v-strong-bear' }
})

// 评分环：0-100 映射到 0-360 度
const ringStyle = computed(() => {
  const deg = (score.value / 100) * 360
  const color = score.value >= 60 ? '#f56c6c' : score.value >= 45 ? '#e6a23c' : '#67c23a'
  return { background: `conic-gradient(${color} ${deg}deg, #eef1f5 ${deg}deg 360deg)` }
})

// ===== 关键价位 =====
const levels = computed(() => {
  const items = kline.value
  const empty = { support1: null, support2: null, resistance1: null, resistance2: null, atr: null, stopLoss: null, takeProfit: null }
  if (items.length < 20) return empty
  const win20 = items.slice(-20)
  const win60 = items.slice(-60)
  const support1 = Math.min(...win20.map((i) => i.low))
  const resistance1 = Math.max(...win20.map((i) => i.high))
  const support2 = Math.min(...win60.map((i) => i.low))
  const resistance2 = Math.max(...win60.map((i) => i.high))
  const atr = lastOf(indicators.value.atr)
  const c = currentPrice.value
  if (c == null) return { ...empty, support1, support2, resistance1, resistance2, atr }
  const atrVal = atr || c * 0.03
  return {
    support1: Number(support1.toFixed(2)),
    support2: Number(support2.toFixed(2)),
    resistance1: Number(resistance1.toFixed(2)),
    resistance2: Number(resistance2.toFixed(2)),
    atr: Number(atrVal.toFixed(2)),
    // 止损：不低于20日支撑，同时用 2 倍 ATR 控制风险
    stopLoss: Number(Math.max(support1, c - 2 * atrVal).toFixed(2)),
    takeProfit: Number((c + 3 * atrVal).toFixed(2)),
  }
})

// ===== 仓位计算器 =====
const capital = ref(Number(localStorage.getItem('stock_capital')) || 200000)
const riskPct = ref(Number(localStorage.getItem('stock_risk_pct')) || 2)
const stopPrice = ref(null)
const targetPrice = ref(null)
const stopTouched = ref(false)

watch(capital, (v) => localStorage.setItem('stock_capital', String(v || 0)))
watch(riskPct, (v) => localStorage.setItem('stock_risk_pct', String(v || 0)))

// K线变化后自动带入 ATR 止损/止盈（用户手动改过止损价则不再覆盖）
watch(levels, (lv) => {
  if (lv.stopLoss == null) return
  if (!stopTouched.value) {
    stopPrice.value = lv.stopLoss
    targetPrice.value = lv.takeProfit
  }
}, { deep: true })

const position = computed(() => {
  const p = currentPrice.value
  const sp = stopPrice.value
  const tp = targetPrice.value
  if (p == null || sp == null || sp >= p) return { shares: 0, cost: 0, pct: 0, rr: 0 }
  const riskPerShare = p - sp
  const budget = (capital.value * riskPct.value) / 100
  const shares = Math.max(0, Math.floor(budget / riskPerShare / 100) * 100)
  const cost = shares * p
  const pct = capital.value > 0 ? (cost / capital.value) * 100 : 0
  const rr = tp != null && tp > p ? (tp - p) / riskPerShare : 0
  return { shares, cost, pct, rr }
})

// ===== 个股画像统计 =====
const stats = computed(() => {
  const items = kline.value
  if (items.length < 20) return []
  const c = closes.value
  const n = c.length
  const last = c[n - 1]

  // 20日振幅
  const win20 = items.slice(-20)
  const hi = Math.max(...win20.map((i) => i.high))
  const lo = Math.min(...win20.map((i) => i.low))
  const amp = lo > 0 ? ((hi - lo) / lo) * 100 : 0

  // 60日涨幅
  const base = c[Math.max(0, n - 60)]
  const gain60 = base > 0 ? ((last / base) - 1) * 100 : 0

  // 年化波动率
  const rets = []
  for (let i = Math.max(1, n - 60); i < n; i++) rets.push(c[i] / c[i - 1] - 1)
  const mean = rets.reduce((a, b) => a + b, 0) / (rets.length || 1)
  const variance = rets.reduce((a, b) => a + (b - mean) ** 2, 0) / (rets.length || 1)
  const vol = Math.sqrt(variance) * Math.sqrt(252) * 100

  // 60日最大回撤
  let peak = -Infinity
  let mdd = 0
  c.slice(-60).forEach((v) => {
    peak = Math.max(peak, v)
    if (peak > 0) mdd = Math.min(mdd, (v / peak - 1) * 100)
  })

  // 连续涨跌
  let streak = 0
  for (let i = n - 1; i > 0; i--) {
    const dir = c[i] > c[i - 1] ? 1 : c[i] < c[i - 1] ? -1 : 0
    if (dir === 0) break
    if (streak === 0) streak = dir
    else if (Math.sign(streak) === dir) streak += dir
    else break
  }

  const vr = volumeRatio.value
  return [
    { label: '20日振幅', value: `${amp.toFixed(1)}%`, note: '区间高低幅度', cls: amp > 15 ? 'hot' : '' },
    { label: '60日涨幅', value: `${signed(gain60)}%`, note: '区间累计表现', cls: dirCls(gain60) },
    { label: '年化波动率', value: `${vol.toFixed(1)}%`, note: '日收益标准差', cls: vol > 45 ? 'hot' : '' },
    { label: '60日最大回撤', value: `${mdd.toFixed(1)}%`, note: '峰值回落幅度', cls: mdd < -20 ? 'down' : '' },
    { label: '连续涨跌', value: streak === 0 ? '平盘' : `${Math.abs(streak)} 连${streak > 0 ? '涨' : '跌'}`, note: '短线动量', cls: streak > 0 ? 'up' : streak < 0 ? 'down' : '' },
    { label: '量比', value: vr == null ? '--' : vr.toFixed(2), note: '对5日均量', cls: vr != null && vr > 1.5 ? 'hot' : '' },
  ]
})

// ===== 盘前纪律清单 =====
const DEFAULT_CHECKLIST = [
  '大盘指数位于20日均线上方，环境不逆风',
  '个股处于5日、10日均线上方，趋势向上',
  'MACD / KDJ 未出现顶背离或超买钝化',
  '本次仓位不超过总资金的 30%',
  '已设定止损价，盈亏比不低于 2 : 1',
  '避开财报披露、重大事件前的重仓博弈',
]
const loadChecklist = () => {
  try {
    const saved = JSON.parse(localStorage.getItem('stock_checklist') || '[]')
    if (Array.isArray(saved) && saved.length === DEFAULT_CHECKLIST.length) return saved
  } catch (e) {
    // 忽略损坏数据
  }
  return DEFAULT_CHECKLIST.map((text) => ({ text, done: false }))
}
const checklist = ref(loadChecklist())
watch(checklist, (v) => localStorage.setItem('stock_checklist', JSON.stringify(v)), { deep: true })

// ===== 添加自选股（模糊查询名称 / 代码） =====
let addTimer = null
watch(addKeyword, (v) => {
  if (addTimer) clearTimeout(addTimer)
  const kw = (v || '').trim()
  if (!kw) {
    addResults.value = []
    addSearched.value = false
    return
  }
  // 输入防抖 350ms 自动模糊搜索
  addTimer = setTimeout(() => doSearch(), 350)
})

const doSearch = async () => {
  const kw = (addKeyword.value || '').trim()
  if (!kw) {
    addResults.value = []
    return
  }
  addSearching.value = true
  try {
    const res = await stockApi.search(kw)
    addResults.value = res.data.items || []
  } catch (e) {
    addResults.value = []
  } finally {
    addSearching.value = false
    addSearched.value = true
  }
}

const openAddDialog = () => {
  addDialog.value = true
  addKeyword.value = ''
  addResults.value = []
  addSearched.value = false
}

const isAdded = (it) => watchlist.value.some((w) => w.market === it.market && w.code === it.code)

const addFromDialog = async (it) => {
  if (isAdded(it)) return
  try {
    const res = await stockApi.add({ market: it.market, code: it.code, name: it.name })
    ElMessage.success(res.message || `已添加 ${it.name}`)
    await loadWatchlist()
  } catch (e) {
    // 拦截器已提示
  }
}

const remove = async (s) => {
  try {
    await stockApi.remove(s.id)
    ElMessage.success('已移除')
    await loadWatchlist()
  } catch (e) {
    // 拦截器已提示
  }
}

// ===== 策略选股扫描（全市场，后端并发计算，前端轮询进度） =====
const applyScan = (d) => {
  scanInfo.value = { total: d.total || 0, scanned: d.scanned || 0, failed: d.failed || 0 }
  if (d.state === 'done') {
    scanRows.value = d.rows || []
    scanAt.value = d.finished_at || ''
  }
}

const pollScan = async () => {
  try {
    const res = await stockApi.marketScanStatus()
    const d = res.data || {}
    applyScan(d)
    if (d.state === 'running') {
      scanTimer = setTimeout(pollScan, 1500)
      return
    }
    scanning.value = false
    if (d.state === 'error') ElMessage.error(d.error || '全市场扫描失败')
    else if (!scanInfo.value.total) ElMessage.warning('未获取到股票池，请稍后重试')
  } catch (e) {
    scanning.value = false
  }
}

const runScan = async (force = false) => {
  if (scanning.value) return
  if (scanTimer) {
    clearTimeout(scanTimer)
    scanTimer = null
  }
  scanning.value = true
  try {
    const res = await stockApi.startMarketScan(force)
    const d = res.data || {}
    applyScan(d)
    if (d.state === 'done') scanning.value = false
    else pollScan()
  } catch (e) {
    scanning.value = false
  }
}

const scanProgress = computed(() => {
  const t = scanInfo.value.total
  return t ? Math.min(99, Math.round((scanInfo.value.scanned / t) * 100)) : 0
})

// 扫描结果已包含 10/20/30/60 日涨跌，切换周期无需重扫
const chgOf = (r) => (r ? r[`chg${dropDays.value}`] : null)

const qualifiedRows = computed(() => scanRows.value.filter((r) => r.score >= minScore.value))

const matchedRows = computed(() => scanRows.value
  .filter((r) => {
    if (onlyQualified.value && r.score < minScore.value) return false
    const chg = chgOf(r)
    if (minDrop.value > 0 && (chg == null || -chg < minDrop.value)) return false
    return true
  })
  .sort((a, b) => b.score - a.score))

// 全市场结果可达数千行，表格只渲染评分最高的前 N 条
const truncated = computed(() => matchedRows.value.length > ROW_LIMIT)
const filteredRows = computed(() => matchedRows.value.slice(0, ROW_LIMIT))

const scoreTagType = (s) => (s >= 90 ? 'danger' : s >= 60 ? 'warning' : s >= 45 ? 'info' : 'success')

// ===== 主力资金进场（特大单 / 大单，后端聚合新浪资金流） =====
const flowRows = ref([])
const flowLoading = ref(false)
const flowAt = ref('')
const flowMinMain = ref(0)    // 万元
const flowMinSuper = ref(0)   // 万元
const flowMinLarge = ref(0)   // 万元

const loadFlow = async (refresh = false) => {
  flowLoading.value = true
  try {
    const res = await stockApi.moneyFlow(200, refresh)
    const d = res.data || {}
    flowRows.value = d.rows || []
    flowAt.value = d.at || ''
    checkAlerts()
  } catch (e) {
    // 静默失败，保留上次榜单
  } finally {
    flowLoading.value = false
  }
}

const fundText = (v) => {
  if (v == null) return '--'
  const abs = Math.abs(v)
  if (abs >= 1e8) return `${(v / 1e8).toFixed(2)}亿`
  if (abs >= 1e4) return `${(v / 1e4).toFixed(0)}万`
  return v.toFixed(0)
}

const flowRowsView = computed(() => flowRows.value.filter((r) => {
  if ((r.main_net || 0) < flowMinMain.value * 1e4) return false
  if ((r.super_net || 0) < flowMinSuper.value * 1e4) return false
  if ((r.large_net || 0) < flowMinLarge.value * 1e4) return false
  return true
}))

// ===== 个股新闻 · 利好/利空（后端关键词情绪判定） =====
const newsItems = ref([])
const newsSummary = ref({ today_count: 0, total: 0, bull: 0, bear: 0, neutral: 0, tone: 'neutral', basis: 'recent' })
const newsAt = ref('')
const newsLoading = ref(false)
const newsOnlyToday = ref(false)
const newsOnlyTone = ref(true)

const loadNews = async (refresh = false) => {
  const t = currentTarget.value
  if (!t) return
  const symbol = `${t.market}${t.code}`
  newsLoading.value = true
  try {
    const res = await stockApi.news(symbol, 30, refresh)
    // 请求返回时标的已切换，丢弃旧结果
    if (`${currentTarget.value.market}${currentTarget.value.code}` !== symbol) return
    const d = res.data || {}
    newsItems.value = (d.items || []).map((i) => ({ ...i, today: i.date === d.date }))
    newsSummary.value = d.summary || newsSummary.value
    newsAt.value = d.at || ''
  } catch (e) {
    // 静默失败，保留上次新闻
  } finally {
    newsLoading.value = false
  }
}

const newsView = computed(() => newsItems.value.filter((i) => {
  if (newsOnlyToday.value && !i.today) return false
  if (newsOnlyTone.value && i.sentiment === 'neutral') return false
  return true
}))

const sentimentText = (s) => (s === 'bull' ? '利好' : s === 'bear' ? '利空' : '中性')
const sentimentTag = (s) => (s === 'bull' ? 'danger' : s === 'bear' ? 'success' : 'info')
const newsToneText = computed(() => (
  { bull: '消息偏多', bear: '消息偏空', neutral: '消息中性' }[newsSummary.value.tone] || '消息中性'
))
const newsToneTag = computed(() => (
  { bull: 'danger', bear: 'success', neutral: 'info' }[newsSummary.value.tone] || 'info'
))

// ===== 盯盘提醒：主力大幅进场且尚未涨停 =====
const WATCH_STORE = 'stock_watch_alerts'
const watchOn = ref(true)
const watchThreshold = ref(50000)   // 主力净流入阈值（万元）
const alerts = ref([])
const alertedKeys = new Set()

// 浏览器系统通知（切换到其他标签页时也能收到）
const NOTIFY_STORE = 'stock_watch_notify'
const notifySupported = typeof window !== 'undefined' && 'Notification' in window
const systemNotify = ref(false)

const restoreNotify = () => {
  if (!notifySupported) return
  const saved = localStorage.getItem(NOTIFY_STORE) === '1'
  systemNotify.value = saved && Notification.permission === 'granted'
}

const onSystemNotifyChange = async (on) => {
  if (!notifySupported) {
    systemNotify.value = false
    ElMessage.warning('当前浏览器不支持系统通知')
    return
  }
  if (!on) {
    localStorage.setItem(NOTIFY_STORE, '0')
    return
  }
  let perm = Notification.permission
  if (perm === 'default') {
    try {
      perm = await Notification.requestPermission()
    } catch (e) {
      perm = 'denied'
    }
  }
  if (perm !== 'granted') {
    systemNotify.value = false
    ElMessage.warning('通知权限未开启：请在浏览器地址栏的站点设置中允许通知')
    return
  }
  localStorage.setItem(NOTIFY_STORE, '1')
  try {
    new Notification('系统通知已开启', { body: '盯盘命中时会通过浏览器通知提醒你' })
  } catch (e) {
    // 非安全上下文等场景下浏览器可能拒绝创建通知
  }
}

const pushSystemNotice = (fresh) => {
  if (!systemNotify.value || !notifySupported || Notification.permission !== 'granted') return
  const first = fresh[0]
  const title = fresh.length === 1
    ? `盯盘提醒 · ${first.name} 主力大幅进场`
    : `盯盘提醒 · ${fresh.length} 只主力大幅进场未涨停`
  const body = fresh.length === 1
    ? `${first.name}(${first.market.toUpperCase()}${first.code}) 主力净流入 ${fundText(first.main_net)}，`
      + `现价 ${first.price}（${pctText(first.change_pct)}），距涨停还有 ${first.to_limit.toFixed(2)}%`
    : `${fresh.slice(0, 3).map((a) => a.name).join('、')}${fresh.length > 3 ? ' 等' : ''}，`
      + `主力净流入均 ≥ ${watchThreshold.value} 万`
  try {
    const n = new Notification(title, { body, tag: 'stock-watch-alerts', renotify: true })
    n.onclick = () => {
      window.focus()
      select(first)
      n.close()
    }
  } catch (e) {
    // 部分浏览器限制非安全上下文的通知，忽略即可
  }
}

const todayKey = () => new Date().toLocaleDateString('zh-CN')

const restoreAlerts = () => {
  try {
    const raw = JSON.parse(localStorage.getItem(WATCH_STORE) || '{}')
    if (raw.date !== todayKey()) return
    alerts.value = raw.items || []
    ;(raw.keys || []).forEach((k) => alertedKeys.add(k))
  } catch (e) {
    // 历史提醒数据损坏时忽略
  }
}

const saveAlerts = () => {
  localStorage.setItem(WATCH_STORE, JSON.stringify({
    date: todayKey(),
    items: alerts.value.slice(0, 50),
    keys: [...alertedKeys].slice(0, 300),
  }))
}

// 涨停幅度：创业板/科创板 20%，ST 5%，其余 10%
const limitPctOf = (row) => {
  const code = row.code || ''
  if (/^(300|301|688|689)/.test(code)) return 20
  if ((row.name || '').includes('ST')) return 5
  return 10
}

const isLimitUp = (row) => {
  const pct = limitPctOf(row)
  const chg = Number(row.change_pct) || 0
  if (chg >= pct - 0.25) return true
  const price = Number(row.price)
  if (!price || !chg) return false
  const prev = price / (1 + chg / 100)
  const limitPrice = Math.round(prev * (1 + pct / 100) * 100) / 100
  return price >= limitPrice - 0.005
}

const toLimitPct = (row) => Math.max(0, limitPctOf(row) - (Number(row.change_pct) || 0))

// 只盯个股：排除 ETF / 基金 / 债券（1xxxxx、5xxxxx）
const isStockCode = (code) => /^(60|68|00|30)/.test(code || '')

const checkAlerts = () => {
  if (!watchOn.value || !flowRows.value.length) return
  const threshold = watchThreshold.value * 1e4
  const fresh = []
  flowRows.value.forEach((r) => {
    if ((r.main_net || 0) < threshold) return
    if (!isStockCode(r.code)) return
    if (isLimitUp(r)) return
    const key = `${r.market}${r.code}`
    if (alertedKeys.has(key)) return
    alertedKeys.add(key)
    const item = {
      key, time: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
      market: r.market, code: r.code, name: r.name, price: r.price,
      change_pct: r.change_pct, main_net: r.main_net, super_net: r.super_net,
      to_limit: toLimitPct(r),
    }
    alerts.value.unshift(item)
    fresh.push(item)
  })
  if (!fresh.length) return
  alerts.value = alerts.value.slice(0, 50)
  saveAlerts()

  if (fresh.length === 1) {
    const a = fresh[0]
    ElNotification({
      title: '盯盘提醒 · 主力大幅进场且未涨停',
      type: 'warning',
      duration: 10000,
      message: `${a.name}(${a.market.toUpperCase()}${a.code}) 主力净流入 ${fundText(a.main_net)}，`
        + `现价 ${a.price}（${pctText(a.change_pct)}），距涨停还有 ${a.to_limit.toFixed(2)}%`,
    })
  } else {
    const names = fresh.slice(0, 3).map((a) => a.name).join('、')
    ElNotification({
      title: `盯盘提醒 · ${fresh.length} 只主力大幅进场且未涨停`,
      type: 'warning',
      duration: 10000,
      message: `${names}${fresh.length > 3 ? ' 等' : ''}，主力净流入均 ≥ ${watchThreshold.value} 万`,
    })
  }
  pushSystemNotice(fresh)
}

const clearAlerts = () => {
  alerts.value = []
  alertedKeys.clear()
  localStorage.removeItem(WATCH_STORE)
}

watch(watchOn, (on) => { if (on) checkAlerts() })
watch(watchThreshold, () => checkAlerts())

// 当前标的近期涨跌幅
const recentChg = computed(() => ({
  d20: changePctOf(kline.value, 20),
  d60: changePctOf(kline.value, 60),
}))

const pctText = (v) => (v == null ? '--' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`)

// ===== 图表渲染 =====
const buildOption = () => {
  const items = kline.value
  const ind = indicators.value
  if (!items.length) return null
  const dates = items.map((i) => i.date)
  const candle = items.map((i) => [i.open, i.close, i.low, i.high])
  const maSeries = [
    { name: 'MA5', data: ind.ma5, color: '#f7b731' },
    { name: 'MA10', data: ind.ma10, color: '#409eff' },
    { name: 'MA20', data: ind.ma20, color: '#a55eea' },
    { name: 'MA60', data: ind.ma60, color: '#26c6a8' },
  ].map((m) => ({
    name: m.name,
    type: 'line',
    data: m.data,
    smooth: true,
    showSymbol: false,
    connectNulls: false,
    lineStyle: { width: 1, color: m.color },
    itemStyle: { color: m.color },
    emphasis: { focus: 'series' },
  }))

  const volBars = items.map((i) => ({
    value: i.volume,
    itemStyle: { color: i.close >= i.open ? 'rgba(245,108,108,0.55)' : 'rgba(103,194,58,0.55)' },
  }))
  const macdBars = ind.hist.map((v) => ({
    value: v,
    itemStyle: { color: v == null ? 'transparent' : v >= 0 ? '#f56c6c' : '#67c23a' },
  }))

  return {
    animation: false,
    backgroundColor: 'transparent',
    legend: {
      top: 2, left: 10, itemWidth: 14, itemHeight: 6, itemGap: 12,
      textStyle: { fontSize: 11, color: '#606266' },
      data: ['MA5', 'MA10', 'MA20', 'MA60'],
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross', lineStyle: { color: '#c0c4cc', type: 'dashed' } },
      backgroundColor: 'rgba(255,255,255,0.97)',
      borderColor: '#ebeef5',
      textStyle: { color: '#303133', fontSize: 12 },
      formatter: (params) => {
        if (!params || !params.length) return ''
        const i = params[0].dataIndex
        const it = items[i]
        if (!it) return ''
        const pct = it.open ? ((it.close / it.open - 1) * 100) : 0
        const cls = pct >= 0 ? '#f56c6c' : '#67c23a'
        const maText = maSeries
          .map((m) => {
            const v = m.data[i]
            return `${m.name} ${v == null ? '--' : Number(v).toFixed(2)}`
          })
          .join('　')
        return `
          <div style="font-weight:600;margin-bottom:4px">${it.date}</div>
          <div>开盘 ${fmt(it.open)}　收盘 <b style="color:${cls}">${fmt(it.close)}</b></div>
          <div>最高 ${fmt(it.high)}　最低 ${fmt(it.low)}</div>
          <div>涨跌 <b style="color:${cls}">${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%</b>　成交量 ${(it.volume / 10000).toFixed(2)} 万手</div>
          <div style="color:#909399;font-size:11px;margin-top:2px">${maText}</div>
        `
      },
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 58, right: 18, top: 30, height: '48%' },
      { left: 58, right: 18, top: '64%', height: '13%' },
      { left: 58, right: 18, top: '82%', height: '13%' },
    ],
    xAxis: [0, 1, 2].map((gi) => ({
      type: 'category',
      gridIndex: gi,
      data: dates,
      boundaryGap: true,
      axisLine: { lineStyle: { color: '#e4e7ed' } },
      axisTick: { show: false },
      splitLine: { show: false },
      axisLabel: { show: gi === 2, fontSize: 10, color: '#909399', hideOverlap: true },
    })),
    yAxis: [
      {
        gridIndex: 0, scale: true, position: 'left',
        axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { fontSize: 10, color: '#909399' },
        splitLine: { lineStyle: { color: '#f2f4f7' } },
      },
      {
        gridIndex: 1, scale: true,
        axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { show: false }, splitLine: { show: false },
      },
      {
        gridIndex: 2, scale: true,
        axisLine: { show: false }, axisTick: { show: false },
        axisLabel: { show: false }, splitLine: { show: false },
      },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: [0, 1, 2], start: 55, end: 100 },
      {
        type: 'slider', xAxisIndex: [0, 1, 2], bottom: 2, height: 14,
        borderColor: 'transparent', backgroundColor: '#f5f7fa',
        fillerColor: 'rgba(64,158,255,0.12)', handleSize: '80%',
        textStyle: { fontSize: 9, color: '#909399' },
      },
    ],
    series: [
      {
        name: 'K线', type: 'candlestick', data: candle,
        itemStyle: {
          color: '#f56c6c', color0: '#67c23a',
          borderColor: '#f56c6c', borderColor0: '#67c23a',
        },
      },
      ...maSeries,
      {
        name: '成交量', type: 'bar', xAxisIndex: 1, yAxisIndex: 1,
        data: volBars, barWidth: '60%',
      },
      {
        name: 'MACD', type: 'bar', xAxisIndex: 2, yAxisIndex: 2,
        data: macdBars, barWidth: '45%',
      },
      {
        name: 'DIF', type: 'line', xAxisIndex: 2, yAxisIndex: 2,
        data: ind.dif, showSymbol: false, lineStyle: { width: 1, color: '#e6a23c' },
      },
      {
        name: 'DEA', type: 'line', xAxisIndex: 2, yAxisIndex: 2,
        data: ind.dea, showSymbol: false, lineStyle: { width: 1, color: '#409eff' },
      },
    ],
  }
}

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value) return
  if (!chart) chart = echarts.init(chartRef.value)
  const opt = buildOption()
  if (opt) chart.setOption(opt, true)
  else chart.clear()
}

watch(kline, renderChart)

// ===== 生命周期 =====
onMounted(async () => {
  await Promise.all([loadWatchlist(), loadIndices()])
  // 支持从「资讯及政策」页带 symbol/name 跳转，其次读取上次选择
  const querySymbol = String(route.query.symbol || '').toLowerCase()
  const queryName = String(route.query.name || '')
  const saved = querySymbol || localStorage.getItem('stock_strategy_symbol')
  if (saved) {
    const market = saved.slice(0, 2)
    const code = saved.slice(2)
    const hit = [...watchlist.value, ...indices.value].find((s) => s.market === market && s.code === code)
    currentTarget.value = { market, code, name: hit?.name || queryName || '' }
  }
  await loadKline()
  if (!currentTarget.value.name) {
    const hit = [...watchlist.value, ...indices.value].find((s) => isCurrent(s))
    if (hit) currentTarget.value.name = hit.name
  }
  updatedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  // 首次进入自动扫描全市场（后端结果缓存 5 分钟）
  runScan()
  restoreAlerts()
  restoreNotify()
  loadFlow()
  loadNews()

  // 读取「资讯及政策」模块一键同步的消息面依据
  try {
    const handoffRaw = localStorage.getItem('stock_insight_handoff')
    if (handoffRaw) insightHandoff.value = JSON.parse(handoffRaw)
  } catch (e) {
    localStorage.removeItem('stock_insight_handoff')
  }

  // 行情 10 秒轮询，K线/新闻每 60 秒静默刷新，全市场扫描每 10 分钟重算
  // 盯盘开启时资金流每 60 秒刷新，否则每 2 分钟
  quoteTimer = setInterval(async () => {
    if (!autoRefresh.value) return
    tick += 1
    await Promise.all([loadWatchlist(), loadIndices()])
    updatedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
    if (tick % 6 === 0) {
      loadKline(true)
      loadNews()
    }
    if (tick % (watchOn.value ? 6 : 12) === 0) loadFlow()
    if (tick % 60 === 0) runScan()
  }, 10000)

  if (chartRef.value) {
    resizeObserver = new ResizeObserver(() => chart?.resize())
    resizeObserver.observe(chartRef.value)
  }
})

watch(currentTarget, (t) => {
  if (t?.market && t?.code) localStorage.setItem('stock_strategy_symbol', `${t.market}${t.code}`)
}, { deep: true })

onBeforeUnmount(() => {
  if (quoteTimer) clearInterval(quoteTimer)
  if (scanTimer) clearTimeout(scanTimer)
  resizeObserver?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.stock-page {
  max-width: 1680px;
  margin: 0 auto;
}

/* 消息面依据（资讯及政策同步） */
.insight-handoff {
  background: linear-gradient(135deg, #f8f9ff, #f3f7ff);
  border: 1px solid #dbe6ff;
  border-radius: 10px;
  padding: 12px 16px;
  margin-bottom: 14px;
}

.ih-head {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #1d4ed8;
  font-size: 13px;
}

.ih-time {
  margin-left: auto;
  font-size: 11px;
  color: #98a2b3;
  font-variant-numeric: tabular-nums;
}

.ih-close {
  margin-left: 8px;
  color: #98a2b3;
  cursor: pointer;
}

.ih-close:hover {
  color: #667085;
}

.ih-notes {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.7;
  color: #344054;
}

.ih-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.ih-label {
  font-size: 11px;
  color: #667085;
  flex-shrink: 0;
}

.ih-chip {
  font-size: 11px;
  color: #1d4ed8;
  background: #fff;
  border: 1px solid #dbe6ff;
  border-radius: 4px;
  padding: 1px 7px;
}

.ih-chip.stock {
  cursor: pointer;
}

.ih-chip.stock:hover {
  background: #eff6ff;
}

.stock-header {
  align-items: flex-start;
}

.stock-header h2 {
  font-size: 20px;
}

.sub-title {
  margin: 6px 0 0 12px;
  font-size: 12px;
  color: var(--text-secondary);
}

.target-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px;
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: 20px;
  box-shadow: var(--shadow-base);
}

.tc-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.tc-code {
  font-size: 11px;
  color: var(--text-secondary);
  font-family: Consolas, Monaco, monospace;
}

.tc-price {
  font-size: 16px;
  font-weight: 700;
  font-family: Consolas, Monaco, monospace;
}

.tc-chg {
  font-size: 12px;
  font-family: Consolas, Monaco, monospace;
}

.period-switch {
  display: flex;
  align-items: center;
  background: #f0f2f5;
  border-radius: 18px;
  padding: 2px;
}

.period-pill {
  padding: 4px 12px;
  font-size: 12px;
  color: var(--text-secondary);
  border-radius: 16px;
  cursor: pointer;
  transition: all 0.2s ease;
  user-select: none;
}

.period-pill.active {
  background: #fff;
  color: var(--primary-color);
  font-weight: 600;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.1);
}

.update-time {
  font-size: 12px;
  color: var(--text-secondary);
  font-family: Consolas, Monaco, monospace;
}

/* ===== 指数卡片 ===== */
.index-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.index-card {
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  padding: 12px 16px;
  cursor: pointer;
  border: 1px solid transparent;
  transition: all 0.22s ease;
}

.index-card:hover {
  box-shadow: var(--shadow-hover);
  transform: translateY(-2px);
}

.index-card.active {
  border-color: rgba(64, 158, 255, 0.5);
  box-shadow: 0 2px 10px rgba(64, 158, 255, 0.18);
}

.idx-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: var(--text-regular);
}

.idx-price {
  margin-top: 6px;
  font-size: 21px;
  font-weight: 700;
  font-family: Consolas, Monaco, monospace;
  line-height: 1.1;
}

.idx-chg {
  margin-top: 3px;
  display: flex;
  gap: 10px;
  font-size: 12px;
  font-family: Consolas, Monaco, monospace;
}

/* ===== 主区域 ===== */
.stock-grid {
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr) 320px;
  gap: 16px;
  align-items: stretch;
}

.stock-card {
  border-radius: var(--radius-base);
  border: none;
  box-shadow: var(--shadow-base);
}

.stock-card :deep(.el-card__header) {
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color);
}

.stock-card :deep(.el-card__body) {
  padding: 14px 16px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.header-tip {
  font-size: 11px;
  font-weight: 400;
  color: var(--text-secondary);
}

.header-count {
  margin-left: auto;
}

.header-right-tag {
  margin-left: auto;
}

/* ===== 自选股 ===== */
.watch-card :deep(.el-card__body) {
  display: flex;
  flex-direction: column;
  height: calc(100% - 45px);
  padding: 12px;
}

.watch-add {
  margin-bottom: 10px;
}

.watch-add-btn {
  width: 100%;
}

.watch-list {
  flex: 1;
  overflow-y: auto;
  min-height: 120px;
}

.watch-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
  border-left: 3px solid transparent;
  transition: all 0.18s ease;
}

.watch-item:hover {
  background: #f5f7fa;
}

.watch-item.active {
  background: linear-gradient(90deg, rgba(64, 158, 255, 0.1), rgba(64, 158, 255, 0.02));
  border-left-color: var(--primary-color);
}

.wi-main {
  flex: 1;
  min-width: 0;
}

.wi-name {
  font-size: 13px;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.wi-code {
  font-size: 11px;
  color: var(--text-secondary);
  font-family: Consolas, Monaco, monospace;
}

.wi-quote {
  text-align: right;
  flex-shrink: 0;
}

.wi-price {
  font-size: 14px;
  font-weight: 600;
  font-family: Consolas, Monaco, monospace;
}

.wi-chg {
  font-size: 11px;
  font-family: Consolas, Monaco, monospace;
}

.wi-del {
  flex-shrink: 0;
  color: #c0c4cc;
  opacity: 0;
  transition: all 0.18s ease;
}

.watch-item:hover .wi-del {
  opacity: 1;
}

.wi-del:hover {
  color: var(--danger-color);
}

/* ===== 添加自选股弹窗 ===== */
.add-search {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

.add-results {
  max-height: 340px;
  overflow-y: auto;
  min-height: 120px;
}

.add-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 10px;
  border-radius: 6px;
  transition: background 0.18s ease;
}

.add-row:hover {
  background: #f7f9fc;
}

.ar-main {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.ar-name {
  font-size: 13px;
  color: var(--text-primary);
}

.ar-code {
  font-size: 11px;
  color: var(--text-secondary);
  font-family: Consolas, Monaco, monospace;
}

/* ===== 策略选股扫描 ===== */
.scan-card {
  margin-top: 16px;
}

.scan-refresh {
  margin-left: auto;
}

.scan-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  padding: 2px 2px 12px;
}

.scan-field {
  display: flex;
  align-items: center;
  gap: 6px;
}

.sf-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.sf-unit {
  font-size: 12px;
  color: var(--text-secondary);
}

.scan-summary {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-secondary);
}

.scan-summary .qualified {
  color: #f56c6c;
  font-size: 15px;
}

.scan-time {
  margin-left: 4px;
  font-family: Consolas, Monaco, monospace;
}

.scan-progress {
  margin: -6px 0 8px;
}

/* 主力资金榜：整行可点击载入图表 */
.flow-table :deep(.el-table__body tr) {
  cursor: pointer;
}

/* 盯盘提醒 */
.watch-switch {
  margin-left: auto;
}

.watch-meta {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-left: auto;
  font-size: 12px;
  color: #606266;
}

.watch-tip {
  color: #909399;
}

.watch-notify {
  margin-left: 16px;
}

/* 个股新闻 · 利好/利空 */
.news-bar {
  gap: 12px;
}

.ns-target {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.ns-target i {
  margin-left: 6px;
  font-style: normal;
  font-size: 11px;
  font-weight: 400;
  color: var(--text-secondary);
  font-family: Consolas, Monaco, monospace;
}

.ns-item {
  font-size: 12px;
  color: var(--text-secondary);
}

.ns-item b {
  font-size: 13px;
  color: var(--text-primary);
}

.ns-basis {
  font-size: 11px;
  color: #909399;
}

.news-filters {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-left: auto;
}

.news-date {
  font-size: 12px;
  color: var(--text-secondary);
  font-family: Consolas, Monaco, monospace;
}

.news-date.today {
  color: var(--primary-color);
  font-weight: 600;
}

.news-time {
  margin-left: 8px;
  font-size: 11px;
  color: #909399;
  font-family: Consolas, Monaco, monospace;
}

.news-title {
  color: var(--text-primary);
  text-decoration: none;
  transition: color 0.18s ease;
}

.news-title:hover {
  color: var(--primary-color);
}

.news-kw {
  display: inline-block;
  margin-right: 4px;
  padding: 0 6px;
  font-size: 11px;
  line-height: 18px;
  color: #606266;
  background: #f2f4f7;
  border-radius: 3px;
}

.scan-table :deep(.el-table__header th) {
  background: #f8fafc;
  color: var(--text-secondary);
  font-weight: 600;
}

.st-name {
  margin-right: 8px;
  font-size: 13px;
  color: var(--text-primary);
}

.st-code {
  font-size: 11px;
  color: var(--text-secondary);
  font-family: Consolas, Monaco, monospace;
}

.mono {
  font-family: Consolas, Monaco, monospace;
}

.sig-count {
  font-size: 12px;
  color: var(--text-regular);
  font-family: Consolas, Monaco, monospace;
}

/* ===== 图表 ===== */
.chart-card :deep(.el-card__body) {
  padding: 6px 10px 8px;
}

.kline-chart {
  width: 100%;
  height: 520px;
}

/* ===== 策略面板 ===== */
.score-box {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 6px 0 14px;
  border-bottom: 1px dashed var(--border-color);
}

.score-ring {
  width: 92px;
  height: 92px;
  border-radius: 50%;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: relative;
}

.score-ring::after {
  content: '';
  position: absolute;
  inset: 9px;
  background: #fff;
  border-radius: 50%;
}

.score-num,
.score-label {
  position: relative;
  z-index: 1;
}

.score-num {
  font-size: 26px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1;
}

.score-label {
  margin-top: 4px;
  font-size: 10px;
  color: var(--text-secondary);
}

.score-side {
  flex: 1;
  min-width: 0;
}

.verdict {
  font-size: 16px;
  font-weight: 700;
}

.verdict-tip {
  margin-top: 5px;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.v-strong-bull { color: #f56c6c; }
.v-bull { color: #e8743b; }
.v-neutral { color: #e6a23c; }
.v-bear { color: #4f9d5d; }
.v-strong-bear { color: #67c23a; }

.panel-title {
  margin: 14px 0 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-regular);
  padding-left: 8px;
  border-left: 3px solid var(--primary-color);
}

.signal-list {
  display: flex;
  flex-direction: column;
  gap: 1px;
  max-height: 236px;
  overflow-y: auto;
}

.signal-item {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 5px 4px;
  font-size: 12px;
  border-radius: 4px;
}

.signal-item:hover {
  background: #f7f9fc;
}

.sig-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}

.sig-dot.bull { background: #f56c6c; }
.sig-dot.bear { background: #67c23a; }
.sig-dot.neutral { background: #c0c4cc; }

.sig-name {
  width: 62px;
  flex-shrink: 0;
  color: var(--text-secondary);
}

.sig-text {
  flex: 1;
  min-width: 0;
  color: var(--text-regular);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sig-text.bull { color: #e04b4b; }
.sig-text.bear { color: #3f9c53; }

.level-list {
  display: flex;
  flex-direction: column;
  font-size: 12px;
}

.level-row {
  display: flex;
  justify-content: space-between;
  padding: 5px 2px;
  color: var(--text-secondary);
  border-bottom: 1px dashed #f2f4f7;
}

.level-row b {
  font-family: Consolas, Monaco, monospace;
  color: var(--text-regular);
  font-weight: 600;
}

.level-row .cur { color: var(--primary-color); }
.level-row.stop b { color: var(--danger-color); }
.level-row.take b { color: var(--success-color); }
.level-row.atr { border-bottom: none; }

/* ===== 底部三卡 ===== */
.bottom-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr) minmax(0, 1fr);
  gap: 16px;
  margin-top: 16px;
}

.calc-form {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 14px;
}

.calc-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.calc-field label {
  font-size: 12px;
  color: var(--text-secondary);
}

.calc-field :deep(.el-input-number) {
  width: 100%;
}

.calc-result {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin-top: 14px;
  padding: 12px 8px;
  background: #f8fafc;
  border-radius: 6px;
}

.cr-item {
  text-align: center;
}

.cr-label {
  font-size: 11px;
  color: var(--text-secondary);
}

.cr-value {
  margin-top: 4px;
  font-size: 16px;
  font-weight: 700;
  font-family: Consolas, Monaco, monospace;
  color: var(--text-primary);
}

.cr-value small {
  font-size: 10px;
  font-weight: 400;
  color: var(--text-secondary);
}

.cr-value.good { color: var(--success-color); }
.cr-value.warn { color: var(--warning-color); }

.calc-hint {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--text-secondary);
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.stat-item {
  padding: 10px;
  border-radius: 6px;
  background: #f8fafc;
  text-align: center;
}

.stat-label {
  font-size: 11px;
  color: var(--text-secondary);
}

.stat-value {
  margin-top: 5px;
  font-size: 17px;
  font-weight: 700;
  font-family: Consolas, Monaco, monospace;
  color: var(--text-primary);
}

.stat-note {
  margin-top: 2px;
  font-size: 10px;
  color: #c0c4cc;
}

.up { color: #f56c6c; }
.down { color: #67c23a; }
.flat { color: var(--text-secondary); }
.stat-value.hot { color: #e6a23c; }

.check-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.check-item {
  padding: 5px 6px;
  border-radius: 4px;
  cursor: pointer;
  transition: background 0.18s ease;
}

.check-item:hover {
  background: #f7f9fc;
}

.check-item :deep(.el-checkbox__label) {
  font-size: 12px;
  color: var(--text-regular);
}

.check-item.done :deep(.el-checkbox__label) {
  color: var(--text-secondary);
  text-decoration: line-through;
}

@media (max-width: 1440px) {
  .stock-grid {
    grid-template-columns: 220px minmax(0, 1fr) 290px;
  }
  .kline-chart {
    height: 470px;
  }
}

@media (max-width: 1180px) {
  .index-row {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .stock-grid {
    grid-template-columns: 1fr;
  }
  .kline-chart {
    height: 420px;
  }
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}
</style>
