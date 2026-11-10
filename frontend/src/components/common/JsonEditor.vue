<template>
  <div class="json-editor">
    <div ref="gutterRef" class="gutter">
      <div v-for="n in lineCount" :key="n">{{ n }}</div>
    </div>
    <div class="stack">
      <pre ref="preRef" class="hl" aria-hidden="true"><code v-html="rendered"></code></pre>
      <textarea
        ref="taRef"
        class="input"
        :value="modelValue"
        :placeholder="placeholder"
        spellcheck="false"
        wrap="off"
        @input="onInput"
        @scroll="syncScroll"
        @keydown="onKeydown"
        @keyup="emitCursor"
        @click="emitCursor"
      ></textarea>
      <transition name="el-fade-in-linear">
        <div v-show="searchVisible" class="search-bar">
          <el-input
            ref="searchRef"
            v-model="keyword"
            size="small"
            class="search-input"
            placeholder="查找内容"
            clearable
            @input="onKeyword"
            @keydown.enter.exact.prevent="nextMatch"
            @keydown.shift.enter.prevent="prevMatch"
            @keydown.esc.prevent="closeSearch"
          />
          <span class="match-info">{{ matchInfo }}</span>
          <el-tooltip content="上一个 (Shift+Enter)" placement="bottom">
            <el-button text size="small" :icon="ArrowUp" :disabled="!matches.length" @click="prevMatch" />
          </el-tooltip>
          <el-tooltip content="下一个 (Enter)" placement="bottom">
            <el-button text size="small" :icon="ArrowDown" :disabled="!matches.length" @click="nextMatch" />
          </el-tooltip>
          <el-button text size="small" :icon="Close" @click="closeSearch" />
        </div>
      </transition>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick } from 'vue'
import { ArrowUp, ArrowDown, Close } from '@element-plus/icons-vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  placeholder: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'cursor'])

const taRef = ref(null)
const preRef = ref(null)
const gutterRef = ref(null)
const searchRef = ref(null)

const searchVisible = ref(false)
const keyword = ref('')
const current = ref(0)

const MAX_MATCHES = 5000

/* ---------- 文本派生 ---------- */
const lineCount = computed(() => (props.modelValue ? props.modelValue.split('\n').length : 1))

const matches = computed(() => {
  const kw = keyword.value
  const text = props.modelValue || ''
  if (!kw || !text) return []
  const res = []
  const lower = text.toLowerCase()
  const lkw = kw.toLowerCase()
  let i = 0
  while (res.length < MAX_MATCHES) {
    i = lower.indexOf(lkw, i)
    if (i === -1) break
    res.push({ start: i, end: i + kw.length })
    i += kw.length
  }
  return res
})

const matchInfo = computed(() => {
  if (!keyword.value) return ''
  if (!matches.value.length) return '无结果'
  const cur = Math.min(current.value, matches.value.length - 1) + 1
  const suffix = matches.value.length >= MAX_MATCHES ? '+' : ''
  return `${cur}/${matches.value.length}${suffix}`
})

/* ---------- 语法高亮 + 搜索标记 ---------- */
const escapeHtml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

function tokenize(text) {
  const tokens = []
  const re = /("(?:\\.|[^"\\])*"\s*:)|("(?:\\.|[^"\\])*")|\b(true|false)\b|\b(null)\b|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)/g
  let last = 0
  let m
  while ((m = re.exec(text))) {
    if (m.index > last) tokens.push({ type: 'plain', text: text.slice(last, m.index) })
    if (m[1]) tokens.push({ type: 'key', text: m[1] })
    else if (m[2]) tokens.push({ type: 'string', text: m[2] })
    else if (m[3]) tokens.push({ type: 'bool', text: m[3] })
    else if (m[4]) tokens.push({ type: 'null', text: m[4] })
    else if (m[5]) tokens.push({ type: 'number', text: m[5] })
    last = m.index + m[0].length
  }
  if (last < text.length) tokens.push({ type: 'plain', text: text.slice(last) })
  return tokens
}

function buildHtml(text, ms, curIdx) {
  const tokens = tokenize(text)
  let html = ''
  let offset = 0
  let mi = 0
  for (const tok of tokens) {
    const tStart = offset
    const tEnd = offset + tok.text.length
    while (mi < ms.length && ms[mi].end <= tStart) mi++
    let pos = tStart
    while (pos < tEnd) {
      let active = -1
      for (let k = mi; k < ms.length; k++) {
        if (ms[k].start >= tEnd) break
        if (ms[k].start <= pos && pos < ms[k].end) { active = k; break }
        if (ms[k].start > pos) break
      }
      let segEnd = tEnd
      if (active >= 0) {
        segEnd = Math.min(ms[active].end, tEnd)
      } else {
        for (let k = mi; k < ms.length; k++) {
          if (ms[k].start >= tEnd) break
          if (ms[k].start > pos) { segEnd = Math.min(ms[k].start, tEnd); break }
        }
      }
      const seg = escapeHtml(text.slice(pos, segEnd))
      if (active >= 0) {
        html += `<mark class="${active === curIdx ? 'mark cur' : 'mark'}">${seg}</mark>`
      } else if (tok.type === 'plain') {
        html += seg
      } else {
        html += `<span class="tk-${tok.type}">${seg}</span>`
      }
      pos = segEnd
    }
    offset = tEnd
  }
  return html
}

const rendered = computed(() => buildHtml(props.modelValue || '', matches.value, current.value) + '\n')

/* ---------- 事件 ---------- */
const onInput = (e) => {
  emit('update:modelValue', e.target.value)
  emitCursor()
  nextTick(syncScroll)
}

const syncScroll = () => {
  const ta = taRef.value
  if (!ta) return
  if (preRef.value) {
    preRef.value.scrollTop = ta.scrollTop
    preRef.value.scrollLeft = ta.scrollLeft
  }
  if (gutterRef.value) gutterRef.value.scrollTop = ta.scrollTop
}

const onKeydown = (e) => {
  if (e.key === 'Tab') {
    e.preventDefault()
    const ta = e.target
    if (document.execCommand) {
      document.execCommand('insertText', false, '  ')
    } else {
      ta.setRangeText('  ', ta.selectionStart, ta.selectionEnd, 'end')
      emit('update:modelValue', ta.value)
    }
  }
}

const emitCursor = () => {
  const ta = taRef.value
  if (!ta) return
  const idx = ta.selectionStart || 0
  const before = (props.modelValue || '').slice(0, idx)
  const line = before.split('\n').length
  const col = idx - before.lastIndexOf('\n')
  emit('cursor', { line, col })
}

/* ---------- 查找 ---------- */
const scrollToCurrent = () => {
  nextTick(() => {
    const pre = preRef.value
    const ta = taRef.value
    if (!pre || !ta) return
    const el = pre.querySelector('mark.cur')
    if (!el) return
    ta.scrollTop = Math.max(0, el.offsetTop - ta.clientHeight / 3)
    ta.scrollLeft = Math.max(0, el.offsetLeft - ta.clientWidth / 3)
    syncScroll()
  })
}

const nextMatch = () => {
  if (!matches.value.length) return
  current.value = (current.value + 1) % matches.value.length
  scrollToCurrent()
}

const prevMatch = () => {
  if (!matches.value.length) return
  current.value = (current.value - 1 + matches.value.length) % matches.value.length
  scrollToCurrent()
}

const onKeyword = () => {
  current.value = 0
  if (matches.value.length) scrollToCurrent()
}

const openSearch = () => {
  searchVisible.value = true
  nextTick(() => {
    searchRef.value?.focus()
    searchRef.value?.select()
  })
}

const closeSearch = () => {
  searchVisible.value = false
  keyword.value = ''
  current.value = 0
  taRef.value?.focus()
}

defineExpose({ openSearch })
</script>

<style scoped>
.json-editor {
  position: relative;
  display: flex;
  height: 100%;
  background: #fdfdfd;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-base);
  overflow: hidden;
}

.gutter {
  width: 46px;
  flex-shrink: 0;
  padding: 12px 0;
  background: #f5f7fa;
  border-right: 1px solid var(--border-color);
  color: #c0c4cc;
  font: 12px/20px Consolas, 'Courier New', monospace;
  text-align: right;
  overflow: hidden;
  user-select: none;
}

.gutter div {
  height: 20px;
  padding-right: 8px;
}

.stack {
  position: relative;
  flex: 1;
  min-width: 0;
}

.hl,
.input {
  position: absolute;
  inset: 0;
  margin: 0;
  padding: 12px 14px;
  border: none;
  font: 13px/20px Consolas, 'Courier New', monospace;
  tab-size: 2;
  white-space: pre;
}

.hl {
  overflow: hidden;
  pointer-events: none;
  color: var(--text-primary);
  background: transparent;
}

.input {
  overflow: auto;
  background: transparent;
  color: transparent;
  caret-color: var(--text-primary);
  resize: none;
  outline: none;
}

.input::selection {
  background: rgba(64, 158, 255, 0.35);
}

.input::placeholder {
  color: #c0c4cc;
}

/* JSON 语法配色 */
:deep(.tk-key) { color: #0451a5; }
:deep(.tk-string) { color: #a31515; }
:deep(.tk-number) { color: #098658; }
:deep(.tk-bool) { color: #0000ff; }
:deep(.tk-null) { color: #795e26; }

/* 查找标记 */
:deep(mark.mark) {
  background: #ffe58f;
  color: inherit;
  border-radius: 2px;
  padding: 0;
}

:deep(mark.cur) {
  background: #ffb020;
  color: #fff;
}

/* 查找栏 */
.search-bar {
  position: absolute;
  top: 8px;
  right: 14px;
  z-index: 5;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 6px 8px;
  background: #fff;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-hover);
}

.search-input {
  width: 200px;
}

.match-info {
  min-width: 52px;
  text-align: center;
  font-size: 12px;
  color: var(--text-secondary);
  white-space: nowrap;
}
</style>
