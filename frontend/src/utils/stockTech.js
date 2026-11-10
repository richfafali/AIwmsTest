/**
 * 股票技术指标与策略评分计算
 * 图表、右侧信号面板、批量选股扫描共用同一套算法，保证评分口径一致。
 */

export const lastOf = (arr) => (arr && arr.length ? arr[arr.length - 1] : null)

const maOf = (arr, n) => arr.map((_, i) => {
  if (i < n - 1) return null
  let sum = 0
  for (let j = i - n + 1; j <= i; j++) sum += arr[j]
  return sum / n
})

const emaOf = (arr, n) => {
  const k = 2 / (n + 1)
  const out = []
  let prev = null
  arr.forEach((v) => {
    prev = prev == null ? v : v * k + prev * (1 - k)
    out.push(prev)
  })
  return out
}

const EMPTY = {
  ma5: [], ma10: [], ma20: [], ma60: [],
  dif: [], dea: [], hist: [],
  k: [], d: [], j: [],
  rsi6: [],
  bollUp: [], bollMid: [], bollLow: [],
  atr: [],
}

/** 由前复权K线数组计算 MA/MACD/KDJ/RSI/BOLL/ATR */
export function buildIndicators(items) {
  if (!items || items.length < 2) return { ...EMPTY }
  const c = items.map((i) => i.close)
  const h = items.map((i) => i.high)
  const l = items.map((i) => i.low)

  const ma5 = maOf(c, 5)
  const ma10 = maOf(c, 10)
  const ma20 = maOf(c, 20)
  const ma60 = maOf(c, 60)

  // MACD(12,26,9)
  const ema12 = emaOf(c, 12)
  const ema26 = emaOf(c, 26)
  const dif = ema12.map((v, i) => v - ema26[i])
  const dea = emaOf(dif, 9)
  const hist = dif.map((v, i) => (v - dea[i]) * 2)

  // KDJ(9,3,3)
  const K = []
  const D = []
  const J = []
  let kPrev = 50
  let dPrev = 50
  for (let i = 0; i < c.length; i++) {
    const start = Math.max(0, i - 8)
    let hh = -Infinity
    let ll = Infinity
    for (let j = start; j <= i; j++) {
      hh = Math.max(hh, h[j])
      ll = Math.min(ll, l[j])
    }
    const rsv = hh === ll ? 50 : ((c[i] - ll) / (hh - ll)) * 100
    kPrev = (2 * kPrev + rsv) / 3
    dPrev = (2 * dPrev + kPrev) / 3
    K.push(kPrev)
    D.push(dPrev)
    J.push(3 * kPrev - 2 * dPrev)
  }

  // RSI(6) Wilder 平滑
  const rsi6 = []
  let avgGain = 0
  let avgLoss = 0
  for (let i = 0; i < c.length; i++) {
    if (i === 0) {
      rsi6.push(50)
      continue
    }
    const diff = c[i] - c[i - 1]
    const gain = Math.max(diff, 0)
    const loss = Math.max(-diff, 0)
    if (i <= 5) {
      avgGain = (avgGain * (i - 1) + gain) / i
      avgLoss = (avgLoss * (i - 1) + loss) / i
    } else {
      avgGain = (avgGain * 5 + gain) / 6
      avgLoss = (avgLoss * 5 + loss) / 6
    }
    rsi6.push(avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss))
  }

  // BOLL(20,2)
  const bollMid = ma20
  const bollUp = []
  const bollLow = []
  c.forEach((_, i) => {
    if (i < 19) {
      bollUp.push(null)
      bollLow.push(null)
      return
    }
    let sq = 0
    for (let j = i - 19; j <= i; j++) sq += (c[j] - bollMid[i]) ** 2
    const std = Math.sqrt(sq / 20)
    bollUp.push(bollMid[i] + 2 * std)
    bollLow.push(bollMid[i] - 2 * std)
  })

  // ATR(14) Wilder
  const tr = c.map((_, i) => {
    if (i === 0) return h[0] - l[0]
    return Math.max(h[i] - l[i], Math.abs(h[i] - c[i - 1]), Math.abs(l[i] - c[i - 1]))
  })
  const atr = []
  let atrPrev = null
  tr.forEach((v, i) => {
    if (i < 14) {
      atr.push(null)
      if (i === 13) atrPrev = tr.slice(0, 14).reduce((a, b) => a + b, 0) / 14
      return
    }
    atrPrev = (atrPrev * 13 + v) / 14
    atr.push(atrPrev)
  })

  return { ma5, ma10, ma20, ma60, dif, dea, hist, k: K, d: D, j: J, rsi6, bollUp, bollMid, bollLow, atr }
}

/** 量比：当日成交量 / 前5日均量 */
export function volumeRatioOf(items) {
  if (!items || items.length < 6) return null
  const last = items[items.length - 1]
  const prevs = items.slice(-6, -1)
  const avg = prevs.reduce((s, i) => s + i.volume, 0) / prevs.length
  return avg > 0 ? last.volume / avg : null
}

// 近 lookback 根内是否发生上穿（'+'）/ 下穿（'-'）
const detectCross = (a, b, lookback = 5) => {
  const n = Math.min(a.length, b.length)
  for (let i = n - 1; i > Math.max(0, n - 1 - lookback); i--) {
    const a0 = a[i - 1]
    const b0 = b[i - 1]
    const a1 = a[i]
    const b1 = b[i]
    if (a0 == null || b0 == null || a1 == null || b1 == null) continue
    if (a0 <= b0 && a1 > b1) return '+'
    if (a0 >= b0 && a1 < b1) return '-'
  }
  return ''
}

/** 生成 8 项技术信号（均线/趋势/MACD/KDJ/RSI/BOLL/量能/位置） */
export function buildSignals(items, ind) {
  if (!items || items.length < 20 || !ind) return []
  const c = lastOf(items.map((i) => i.close))
  const m5 = lastOf(ind.ma5)
  const m10 = lastOf(ind.ma10)
  const m20 = lastOf(ind.ma20)
  const m60 = lastOf(ind.ma60)
  const dif = lastOf(ind.dif)
  const dea = lastOf(ind.dea)
  const kVal = lastOf(ind.k)
  const dVal = lastOf(ind.d)
  const jVal = lastOf(ind.j)
  const rsi = lastOf(ind.rsi6)
  const bUp = lastOf(ind.bollUp)
  const bLow = lastOf(ind.bollLow)
  const bMid = lastOf(ind.bollMid)
  const last = items[items.length - 1]
  const list = []

  // 1. 均线排列
  if (m5 != null && m10 != null && m20 != null) {
    const bull = m5 > m10 && m10 > m20
    const bear = m5 < m10 && m10 < m20
    list.push({
      key: 'ma', name: '均线排列',
      status: bull ? 'bull' : bear ? 'bear' : 'neutral',
      text: bull ? 'MA5>MA10>MA20 多头排列' : bear ? 'MA5<MA10<MA20 空头排列' : '均线缠绕，方向不明',
      score: bull ? 18 : bear ? -18 : 0,
    })
  }

  // 2. 中期趋势
  if (m60 != null) {
    const above = c >= m60
    list.push({
      key: 'trend', name: '中期趋势',
      status: above ? 'bull' : 'bear',
      text: above ? '股价站上60日均线' : '股价位于60日均线下方',
      score: above ? 8 : -8,
    })
  }

  // 3. MACD
  if (dif != null && dea != null) {
    const cross = detectCross(ind.dif, ind.dea)
    let score = dif > dea ? 4 : -4
    let text = dif > dea ? 'DIF 在 DEA 上方，红柱延续' : 'DIF 在 DEA 下方，绿柱延续'
    let status = dif > dea ? 'bull' : 'bear'
    if (cross === '+') { score = 15; text = '近5日 MACD 金叉'; status = 'bull' }
    if (cross === '-') { score = -15; text = '近5日 MACD 死叉'; status = 'bear' }
    if (dif < 0 && cross === '+') text = '零轴下方金叉，反弹信号'
    if (dif > 0 && cross === '-') text = '零轴上方死叉，注意回调'
    list.push({ key: 'macd', name: 'MACD', status, text, score })
  }

  // 4. KDJ
  if (kVal != null && jVal != null) {
    let score = kVal > dVal ? 5 : -5
    let text = kVal > dVal ? 'K 在 D 上方运行' : 'K 在 D 下方运行'
    let status = kVal > dVal ? 'bull' : 'bear'
    if (jVal > 100) { score = -10; text = `J 值 ${jVal.toFixed(1)}，超买`; status = 'bear' }
    else if (jVal < 20) { score = 10; text = `J 值 ${jVal.toFixed(1)}，超卖`; status = 'bull' }
    list.push({ key: 'kdj', name: 'KDJ', status, text, score })
  }

  // 5. RSI
  if (rsi != null) {
    let score = 0
    let status = 'neutral'
    let text = `RSI6 = ${rsi.toFixed(1)}，中性区间`
    if (rsi > 80) { score = -8; status = 'bear'; text = `RSI6 = ${rsi.toFixed(1)}，严重超买` }
    else if (rsi > 70) { score = -4; status = 'bear'; text = `RSI6 = ${rsi.toFixed(1)}，短线偏热` }
    else if (rsi < 20) { score = 8; status = 'bull'; text = `RSI6 = ${rsi.toFixed(1)}，超卖反弹` }
    else if (rsi < 30) { score = 4; status = 'bull'; text = `RSI6 = ${rsi.toFixed(1)}，偏弱待修复` }
    list.push({ key: 'rsi', name: 'RSI', status, text, score })
  }

  // 6. BOLL
  if (bUp != null && bLow != null && bMid != null) {
    let score = c > bMid ? 2 : -2
    let status = c > bMid ? 'bull' : 'bear'
    let text = c > bMid ? '运行于布林中轨上方' : '运行于布林中轨下方'
    if (c > bUp) { score = -6; status = 'bear'; text = '触及布林上轨，短线过热' }
    else if (c < bLow) { score = 6; status = 'bull'; text = '跌破布林下轨，超跌区域' }
    list.push({ key: 'boll', name: 'BOLL', status, text, score })
  }

  // 7. 量能
  const vr = volumeRatioOf(items)
  if (vr != null) {
    const up = last.close >= last.open
    let score = 0
    let status = 'neutral'
    let text = `量比 ${vr.toFixed(2)}，量能平稳`
    if (vr > 1.5) {
      score = up ? 8 : -8
      status = up ? 'bull' : 'bear'
      text = up ? `量比 ${vr.toFixed(2)}，放量上涨` : `量比 ${vr.toFixed(2)}，放量下跌`
    } else if (vr < 0.6) {
      score = -2
      text = `量比 ${vr.toFixed(2)}，缩量观望`
    }
    list.push({ key: 'vol', name: '量能', status, text, score })
  }

  // 8. 位置突破
  const win20 = items.slice(-20)
  const hi20 = Math.max(...win20.map((i) => i.high))
  const lo20 = Math.min(...win20.map((i) => i.low))
  if (c >= hi20 * 0.995) {
    list.push({ key: 'pos', name: '位置', status: 'bull', text: '逼近/突破20日高点', score: 6 })
  } else if (c <= lo20 * 1.005) {
    list.push({ key: 'pos', name: '位置', status: 'bear', text: '逼近/跌破20日低点', score: -6 })
  } else {
    const pos = ((c - lo20) / (hi20 - lo20 || 1)) * 100
    list.push({
      key: 'pos', name: '位置', status: 'neutral',
      text: `处于20日区间 ${pos.toFixed(0)}% 分位`, score: 0,
    })
  }

  return list
}

/** 综合评分：基准 50，叠加各信号分值后归一化到 0-100 */
export function scoreOf(signals) {
  if (!signals || !signals.length) return 0
  const raw = 50 + signals.reduce((s, i) => s + i.score, 0)
  return Math.max(0, Math.min(100, Math.round(raw)))
}

/** 近 days 根K线涨跌幅（%） */
export function changePctOf(items, days) {
  if (!items || items.length < 2) return null
  const idx = Math.max(0, items.length - 1 - days)
  const base = items[idx].close
  const last = items[items.length - 1].close
  return base > 0 ? (last / base - 1) * 100 : null
}

/** 近 days 根K线最大回撤（%，负值） */
export function maxDrawdownOf(items, days = 60) {
  if (!items || !items.length) return null
  let peak = -Infinity
  let mdd = 0
  items.slice(-days).forEach((i) => {
    peak = Math.max(peak, i.close)
    if (peak > 0) mdd = Math.min(mdd, (i.close / peak - 1) * 100)
  })
  return mdd
}
