<template>
  <div class="collection-tree">
    <div class="ct-head">
      <el-input v-model="keyword" placeholder="搜索接口集合" clearable :prefix-icon="Search" />
      <el-tooltip content="新建文件夹" placement="bottom">
        <el-button class="ct-new" :icon="FolderAdd" circle @click="$emit('create-folder', {})" />
      </el-tooltip>
    </div>
    <el-scrollbar class="ct-scroll" v-loading="loading">
      <el-tree
        ref="treeRef"
        :data="treeData"
        node-key="id"
        :props="{ label: 'label', children: 'children' }"
        :filter-node-method="filterNode"
        :expand-on-click-node="false"
        default-expand-all
        @node-click="onNodeClick"
      >
        <template #default="{ data }">
          <div class="ct-node" :class="`kind-${data.kind}`">
            <el-tag
              v-if="data.kind === 'request'"
              :type="methodTag(data.method)"
              size="small"
              effect="dark"
              class="ct-badge"
            >{{ data.method }}</el-tag>
            <el-icon v-else-if="data.kind === 'folder'" class="ct-folder" color="#e6a23c"><FolderOpened /></el-icon>
            <el-icon v-else class="ct-folder" color="#909399"><Files /></el-icon>

            <span class="ct-label" :title="data.label">{{ data.label }}</span>

            <!-- 系统：新增文件夹 -->
            <el-tooltip v-if="data.kind === 'system'" content="在此系统下新建文件夹" placement="top">
              <el-icon class="ct-act" @click.stop="$emit('create-folder', { systemName: data.systemName })">
                <FolderAdd />
              </el-icon>
            </el-tooltip>

            <!-- 文件夹：三点菜单 -->
            <el-dropdown v-else-if="data.kind === 'folder'" trigger="click" @command="(c) => onFolderCmd(c, data)">
              <el-icon class="ct-act" @click.stop><MoreFilled /></el-icon>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="add-request" :icon="Plus">新增请求</el-dropdown-item>
                  <el-dropdown-item command="rename" :icon="EditPen">重命名</el-dropdown-item>
                  <el-dropdown-item command="delete" :icon="Delete" divided>删除文件夹</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>

            <!-- 请求：三点菜单 -->
            <el-dropdown v-else trigger="click" @command="(c) => onRequestCmd(c, data)">
              <el-icon class="ct-act" @click.stop><MoreFilled /></el-icon>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="rename" :icon="EditPen">重命名</el-dropdown-item>
                  <el-dropdown-item command="delete" :icon="Delete" divided>删除请求</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </template>
      </el-tree>
      <el-empty v-if="!treeData.length" description="暂无接口集合，点击右上角新建文件夹" :image-size="56" />
    </el-scrollbar>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { Search, FolderAdd, FolderOpened, Files, MoreFilled, Plus, EditPen, Delete } from '@element-plus/icons-vue'

const props = defineProps({
  systems: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
const emit = defineEmits([
  'select', 'create-folder', 'add-request',
  'rename-folder', 'delete-folder', 'rename-request', 'delete-request',
])

const treeRef = ref(null)
const keyword = ref('')

const methodTag = (m) => ({
  POST: 'primary', GET: 'success', PUT: 'warning', DELETE: 'danger', PATCH: 'info',
}[m] || 'info')

const treeData = computed(() => props.systems.map((sys) => ({
  id: `sys:${sys.system_name}`,
  kind: 'system',
  label: sys.system_name,
  systemName: sys.system_name,
  children: (sys.folders || []).map((f) => ({
    id: `folder:${f.id}`,
    kind: 'folder',
    label: f.name,
    folderId: f.id,
    systemName: f.system_name,
    children: (f.requests || []).map((r) => ({
      id: `req:${r.id}`,
      kind: 'request',
      label: r.name,
      method: r.method,
      requestId: r.id,
      folderId: r.folder_id,
      systemName: r.system_name,
    })),
  })),
})))

const filterNode = (value, data) => {
  if (!value) return true
  return (data.label || '').toLowerCase().includes(value.toLowerCase())
}

watch(keyword, (v) => nextTick(() => treeRef.value?.filter(v)))

const onNodeClick = (data, node) => {
  if (data.kind === 'request') {
    emit('select', data.requestId)
    return
  }
  // 系统/文件夹：点击整行即可展开或收缩
  if (node.expanded) node.collapse()
  else node.expand()
}

const onFolderCmd = (cmd, data) => {
  if (cmd === 'add-request') emit('add-request', { folderId: data.folderId, systemName: data.systemName })
  else if (cmd === 'rename') emit('rename-folder', { id: data.folderId, name: data.label })
  else if (cmd === 'delete') emit('delete-folder', { id: data.folderId, name: data.label })
}

const onRequestCmd = (cmd, data) => {
  if (cmd === 'rename') emit('rename-request', { id: data.requestId, name: data.label })
  else if (cmd === 'delete') emit('delete-request', { id: data.requestId, name: data.label })
}
</script>

<style scoped>
.collection-tree {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.ct-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px;
  border-bottom: 1px solid var(--border-color);
}
.ct-head .el-input {
  flex: 1;
}
.ct-new {
  flex-shrink: 0;
}
.ct-scroll {
  flex: 1;
  min-height: 0;
}
.ct-scroll :deep(.el-scrollbar__view) {
  padding: 6px 8px 12px;
}
.collection-tree :deep(.el-tree) {
  background: transparent;
}
.collection-tree :deep(.el-tree-node__content) {
  height: 34px;
  border-radius: 6px;
  transition: background 0.2s ease;
}
.collection-tree :deep(.el-tree-node__content:hover) {
  background: rgba(64, 158, 255, 0.08);
}
.ct-node {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding-right: 4px;
  overflow: hidden;
}
.kind-system .ct-label {
  font-weight: 600;
  color: var(--text-primary);
}
.ct-badge {
  flex-shrink: 0;
  width: 46px;
  text-align: center;
  font-size: 10px;
  padding: 0 4px;
  height: 18px;
  line-height: 18px;
}
.ct-folder {
  flex-shrink: 0;
  font-size: 14px;
}
.ct-label {
  flex: 1;
  font-size: 13px;
  color: var(--text-regular);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ct-act {
  flex-shrink: 0;
  font-size: 14px;
  color: #c0c4cc;
  opacity: 0.5;
  transition: all 0.2s ease;
  cursor: pointer;
}
.ct-node:hover .ct-act {
  opacity: 1;
}
.ct-act:hover {
  color: var(--primary-color);
}
</style>
