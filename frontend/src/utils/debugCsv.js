// 接口调试 - CSV 参数文件与结果导出工具（纯前端解析，不上传后端）

export const CSV_MAX_ROWS = 50

/** 读取文件文本：默认 UTF-8，出现乱码时回退 GBK */
export async function readTextFile(file) {
  const buf = await file.arrayBuffer()
  let text = new TextDecoder('utf-8').decode(buf)
  if (text.includes('\uFFFD')) {
    try {
      text = new TextDecoder('gbk').decode(buf)
    } catch (e) {
      // 浏览器不支持 gbk 时保留 utf-8 结果
    }
  }
  return text.replace(/^\uFEFF/, '')
}

/** 解析 CSV 文本：首行表头，后续每行一组参数；超过 maxRows 自动裁剪 */
export function parseCsvText(text, maxRows = CSV_MAX_ROWS) {
  const matrix = splitCsv(text)
  if (!matrix.length) {
    throw new Error('CSV 内容为空')
  }
  const headers = matrix[0].map((h) => h.trim())
  if (!headers.length || headers.every((h) => !h)) {
    throw new Error('CSV 表头为空，请检查第一行')
  }
  if (headers.some((h) => !h)) {
    throw new Error('CSV 表头存在空列，请检查第一行')
  }
  const duplicated = headers.filter((h, i) => headers.indexOf(h) !== i)
  if (duplicated.length) {
    throw new Error(`CSV 表头存在重复列：${[...new Set(duplicated)].join('、')}`)
  }
  const dataRows = matrix.slice(1).filter((r) => r.some((c) => c.trim() !== ''))
  if (!dataRows.length) {
    throw new Error('CSV 没有数据行，请至少提供一组参数')
  }
  const rows = dataRows.slice(0, maxRows).map((cells) => {
    const row = {}
    headers.forEach((h, i) => {
      row[h] = (cells[i] ?? '').trim()
    })
    return row
  })
  return {
    headers,
    rows,
    totalRows: dataRows.length,
    truncated: dataRows.length > maxRows,
  }
}

/** 支持引号、逗号、CRLF 的 CSV 拆分 */
function splitCsv(text) {
  const rows = []
  let row = []
  let field = ''
  let inQuotes = false
  const src = String(text || '')
  for (let i = 0; i < src.length; i++) {
    const c = src[i]
    if (inQuotes) {
      if (c === '"') {
        if (src[i + 1] === '"') {
          field += '"'
          i++
        } else {
          inQuotes = false
        }
      } else {
        field += c
      }
      continue
    }
    if (c === '"') {
      inQuotes = true
    } else if (c === ',') {
      row.push(field)
      field = ''
    } else if (c === '\n') {
      row.push(field)
      rows.push(row)
      row = []
      field = ''
    } else if (c === '\r') {
      // 忽略，兼容 CRLF
    } else {
      field += c
    }
  }
  if (field !== '' || row.length) {
    row.push(field)
    rows.push(row)
  }
  return rows.filter((r) => r.some((c) => String(c).trim() !== ''))
}

/** 下载文本文件 */
export function downloadText(filename, content, mime = 'text/plain;charset=utf-8') {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.style.display = 'none'
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

/** 标准 CSV 模板 */
export function buildCsvTemplate() {
  return '\uFEFForderNo,skuId,qty\r\nO20261101,SK001,10\r\nO20261102,SK002,20\r\n'
}

/** 批量执行结果导出为 Excel（HTML 表格，Excel 可直接打开） */
export function buildBatchResultXls(results) {
  const esc = (v) => String(v ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  const body = (results || []).map((r) => (
    `<tr><td>${r.seq}</td><td>${esc(r.rowText)}</td><td>${esc(r.status ?? '')}</td>`
    + `<td>${esc(r.time_ms ?? '')}</td><td>${r.pass ? '通过' : '失败'}</td>`
    + `<td>${esc(r.respSummary || '')}</td></tr>`
  )).join('')
  return '\uFEFF<html xmlns:x="urn:schemas-microsoft-com:office:excel"><head><meta charset="utf-8"></head>'
    + '<body><table border="1"><thead><tr>'
    + '<th>序号</th><th>参数行</th><th>响应码</th><th>耗时(ms)</th><th>是否通过</th><th>响应摘要</th>'
    + `</tr></thead><tbody>${body}</tbody></table></body></html>`
}
