<template>
  <div class="page-container workbench-page">
    <!-- 顶部：WMS 环境切换 -->
    <div class="env-switcher">
      <div
        v-for="env in environments"
        :key="env.key"
        class="env-card"
        :class="{ active: activeEnv === env.key, disabled: env.disabled }"
        @click="!env.disabled && switchEnv(env.key)"
      >
        <div class="env-card-icon" :style="{ background: env.color }">
          <el-icon :size="20" color="#fff"><component :is="env.icon" /></el-icon>
        </div>
        <div class="env-card-info">
          <div class="env-card-name">{{ env.name }}</div>
          <div class="env-card-site">
            <el-icon size="11"><LocationInformation /></el-icon>
            {{ env.site }}
          </div>
        </div>
        <el-icon v-if="activeEnv === env.key" class="env-card-check" size="16" color="#fff"><Select /></el-icon>
      </div>
    </div>

    <!-- 当前工作台信息栏 -->
    <div class="wb-toolbar">
      <div class="wb-toolbar-left">
        <h2 class="wb-title">{{ currentEnv.name }} 工作台</h2>
        <el-tag v-if="category !== 'OMS'" size="small" :type="currentEnv.fawms ? 'primary' : 'success'" effect="light">
          {{ currentEnv.fawms ? 'FA 仓储' : '型材仓储' }}
        </el-tag>
      </div>
      <div class="wb-toolbar-right">
        <el-tooltip content="点击管理环境变量" placement="bottom">
          <button class="env-type-btn" @click="openEnvVarDialog">
            <i class="conn-dot"></i>
            <span>{{ envStore.envType }} 测试环境</span>
            <el-icon class="env-type-btn-arrow" size="12"><ArrowDown /></el-icon>
          </button>
        </el-tooltip>
        <el-button :icon="Refresh" size="small" plain @click="handleRefresh">刷新</el-button>
      </div>
    </div>

    <div class="wb-body">
      <!-- 顶部：作业查询 + 四组功能操作（同行等高，中间竖向分隔线） -->
      <div class="wb-top">
        <el-card class="wb-card query-card" shadow="never">
          <template #header>
            <div class="card-header">
              <el-icon size="15" color="#409eff"><Search /></el-icon>
              <span>作业查询</span>
            </div>
          </template>
          <el-input
            v-model="queryForm.keyword"
            placeholder="发货通知单号/拣货单号"
            clearable
            :prefix-icon="Search"
            @keyup.enter="handleQuery"
          />
          <el-button type="primary" style="width: 100%; margin-top: 12px;" :icon="Search" @click="handleQuery">查 询</el-button>

          <div class="query-result" v-loading="queryLoading">
            <el-empty v-if="queryResults.length === 0" description="暂无查询结果" :image-size="64" />
            <div v-else class="result-list">
              <div v-for="r in queryResults" :key="r.id" class="result-item">
                <span class="result-time">{{ r.time }}</span>
                <span class="result-no">发货通知单号：{{ r.pickTicketCode || '—' }}</span>
                <span class="result-type">拣货单号：{{ r.pickTaskCode || '—' }}</span>
              </div>
            </div>
          </div>
        </el-card>

        <div class="wb-main">
          <el-card v-for="group in currentGroups" :key="group.title" class="wb-card group-card" shadow="never">
            <template #header>
              <div class="card-header">
                <span class="group-bar" :style="{ background: group.color }"></span>
                <el-icon :size="15" :color="group.color"><component :is="group.icon" /></el-icon>
                <span>{{ group.title }}</span>
                <el-tag size="small" round effect="plain" class="group-count">{{ group.actions.length }}</el-tag>
              </div>
            </template>
            <div v-if="group.columns" class="action-grid action-grid--cols">
              <div v-for="(col, ci) in group.columns" :key="ci" class="action-col">
                <el-button
                  v-for="action in col"
                  :key="action.name"
                  :type="action.type || 'default'"
                  :plain="action.plain !== false"
                  :disabled="action.disabled"
                  class="action-btn"
                  @click="handleAction(action)"
                >
                  {{ action.name }}
                </el-button>
              </div>
            </div>
            <div v-else class="action-grid">
              <el-button
                v-for="action in group.actions"
                :key="action.name"
                :type="action.type || 'default'"
                :plain="action.plain !== false"
                :disabled="action.disabled"
                class="action-btn"
                @click="handleAction(action)"
              >
                {{ action.name }}
              </el-button>
            </div>
          </el-card>
        </div>
      </div>

      <!-- 底部：操作日志（通栏，与上方横向分隔线） -->
      <div class="wb-log-wrap">
        <el-card class="wb-card log-card" shadow="never">
          <template #header>
            <div class="card-header">
              <el-icon size="15" color="#e6a23c"><Tickets /></el-icon>
              <span>操作日志</span>
              <span class="header-tip">（最多保留 200 条）</span>
              <el-button class="header-action" link size="small" :icon="Delete" @click="clearLogs">清空</el-button>
            </div>
          </template>
          <div class="log-list" ref="logListRef">
            <el-empty v-if="logs.length === 0" description="暂无操作日志" :image-size="56" />
            <div v-for="(log, idx) in logs" :key="idx" v-memo="[log.time, log.message, log.level, log.task]" class="log-line" :class="log.level">
              <span class="log-time">[{{ log.time }}]</span>
              <span v-if="log.task" class="log-task">[{{ log.task }}]</span>
              {{ log.message }}
            </div>
          </div>
        </el-card>
      </div>
    </div>

    <!-- 新增入库通知单弹窗 -->
    <el-dialog
      v-model="inboundVisible"
      width="820px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Van /></el-icon>
          <span class="inbound-title">新增入库通知单</span>
        </div>
      </template>

      <div class="inbound-tip">
        每条明细填：物料编码 / 数量 / 库位编码（默认值可直接改）。点「添加明细」加行，一次提交多条。
      </div>

      <!-- 单据类型（表格上方） -->
      <el-form label-width="90px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="单据类型" required>
          <el-select
            v-model="inboundForm.billType"
            placeholder="请选择单据类型"
            style="width: 320px"
            filterable
          >
            <el-option
              v-for="t in billTypes"
              :key="t.code"
              :label="t.name"
              :value="t.code"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <!-- 明细表格 -->
      <el-table :data="inboundForm.details" border size="default" class="inbound-table">
        <el-table-column type="index" label="序号" width="70" align="center" />
        <el-table-column label="物料编码" min-width="180">
          <template #default="{ row }">
            <el-input v-model="row.materialCode" placeholder="物料编码" />
          </template>
        </el-table-column>
        <el-table-column label="数量" width="150">
          <template #default="{ row }">
            <el-input v-model.number="row.qty" placeholder="数量" />
          </template>
        </el-table-column>
        <el-table-column label="库位编码" width="150">
          <template #default="{ row }">
            <el-input v-model="row.locationCode" placeholder="库位编码" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90" align="center">
          <template #default="{ $index }">
            <el-button link type="primary" :disabled="inboundForm.details.length === 1" @click="removeDetail($index)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-button type="primary" plain class="add-detail-btn" @click="addDetail">+ 添加明细</el-button>

      <template #footer>
        <el-button @click="inboundVisible = false">取消</el-button>
        <el-button type="primary" @click="submitInbound">提交</el-button>
      </template>
    </el-dialog>

    <!-- 新增发货单弹窗 -->
    <el-dialog
      v-model="pickTicketVisible"
      width="820px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">新增发货单</span>
        </div>
      </template>

      <div class="inbound-tip">
        每条明细填：物料编码 / 数量 / 库位编码（默认值可直接改）。点「添加明细」加行，一次提交多条。
      </div>

      <!-- 单据类型（表格上方） -->
      <el-form label-width="90px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="单据类型" required>
          <el-select
            v-model="pickTicketForm.orderType"
            placeholder="请选择单据类型"
            style="width: 320px"
            filterable
          >
            <el-option
              v-for="t in pickTicketTypes"
              :key="t"
              :label="t"
              :value="t"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <!-- 明细表格 -->
      <el-table :data="pickTicketForm.details" border size="default" class="inbound-table">
        <el-table-column type="index" label="序号" width="70" align="center" />
        <el-table-column label="物料编码" min-width="180">
          <template #default="{ row }">
            <el-input v-model="row.materialCode" placeholder="物料编码" />
          </template>
        </el-table-column>
        <el-table-column label="数量" width="150">
          <template #default="{ row }">
            <el-input v-model.number="row.qty" placeholder="数量" />
          </template>
        </el-table-column>
        <el-table-column label="库位编码" width="150">
          <template #default="{ row }">
            <el-input v-model="row.locationCode" placeholder="库位编码" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90" align="center">
          <template #default="{ $index }">
            <el-button link type="primary" :disabled="pickTicketForm.details.length === 1" @click="removePickTicketDetail($index)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-button type="primary" plain class="add-detail-btn" @click="addPickTicketDetail">+ 添加明细</el-button>

      <template #footer>
        <el-button @click="pickTicketVisible = false">取消</el-button>
        <el-button type="primary" :loading="pickTicketLoading" @click="submitPickTicket">提交</el-button>
      </template>
    </el-dialog>

    <!-- 自动分配弹窗 -->
    <el-dialog
      v-model="autoAllocateVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">自动分配</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询对应发货单并执行自动分配与创建拣货单操作。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="autoAllocateForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="autoAllocateVisible = false">取消</el-button>
        <el-button type="primary" :loading="autoAllocateLoading" @click="submitAutoAllocate">确定</el-button>
      </template>
    </el-dialog>

    <!-- 创建拣货单弹窗 -->
    <el-dialog
      v-model="pickTaskVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">创建拣货单</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询对应发货单并创建拣货单（若拣货单已存在则跳过）。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="pickTaskForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="pickTaskVisible = false">取消</el-button>
        <el-button type="primary" :loading="pickTaskLoading" @click="submitPickTask">确定</el-button>
      </template>
    </el-dialog>

    <!-- 打印拣货单弹窗 -->
    <el-dialog
      v-model="printPickTaskVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">打印拣货单</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询对应拣货任务并执行打印拣货单操作。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="printPickTaskForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="printPickTaskVisible = false">取消</el-button>
        <el-button type="primary" :loading="printPickTaskLoading" @click="submitPrintPickTask">确定</el-button>
      </template>
    </el-dialog>

    <!-- 打印标签弹窗 -->
    <el-dialog
      v-model="printLabelVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">打印标签</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询拣货任务明细并逐行打印标签。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="printLabelForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="printLabelVisible = false">取消</el-button>
        <el-button type="primary" :loading="printLabelLoading" @click="submitPrintLabel">确定</el-button>
      </template>
    </el-dialog>

    <!-- RF拣货弹窗 -->
    <el-dialog
      v-model="rfPickVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">RF拣货</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询拣货任务并按明细执行RF拣货确认操作。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="rfPickForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="rfPickVisible = false">取消</el-button>
        <el-button type="primary" :loading="rfPickLoading" @click="submitRfPick">确定</el-button>
      </template>
    </el-dialog>

    <!-- 出货质检弹窗 -->
    <el-dialog
      v-model="qcCheckVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">出货质检</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询拣货任务并执行出货质检操作（需先完成RF拣货）。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="qcCheckForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="qcCheckVisible = false">取消</el-button>
        <el-button type="primary" :loading="qcCheckLoading" @click="submitQcCheck">确定</el-button>
      </template>
    </el-dialog>

    <!-- 分配承运商弹窗 -->
    <el-dialog
      v-model="carrierVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">分配承运商</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询发货单ID并分配承运商。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="carrierForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="carrierVisible = false">取消</el-button>
        <el-button type="primary" :loading="carrierLoading" @click="submitCarrier">确定</el-button>
      </template>
    </el-dialog>

    <!-- 复核包装弹窗 -->
    <el-dialog
      v-model="recheckVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Goods /></el-icon>
          <span class="inbound-title">复核包装</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入发货通知单号，系统将查询拣货任务明细并执行复核包装全流程（扫描箱号→物料扫描→提交→完成包装）。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="recheckForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="recheckVisible = false">取消</el-button>
        <el-button type="primary" :loading="recheckLoading" @click="submitRecheck">确定</el-button>
      </template>
    </el-dialog>

    <!-- 发运交接弹窗 -->
    <el-dialog
      v-model="handoverVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#67c23a"><Van /></el-icon>
          <span class="inbound-title">发运交接</span>
        </div>
      </template>

      <div class="inbound-tip">
        系统自动生成出库码盘号，点击确定后执行：码盘记录→码盘确认→码盘完成→交接完成。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="发货通知单号" required>
          <el-input
            v-model="handoverForm.orderCode"
            placeholder="请输入发货通知单号"
            style="width: 320px"
          />
        </el-form-item>
        <el-form-item label="出库码盘号" required>
          <el-input
            v-model="handoverForm.palletNo"
            placeholder="自动生成"
            style="width: 320px"
            readonly
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="handoverVisible = false">取消</el-button>
        <el-button type="primary" :loading="handoverLoading" @click="submitHandover">确定</el-button>
      </template>
    </el-dialog>

    <!-- 整单收货弹窗 -->
    <el-dialog
      v-model="receivingVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#67c23a"><Van /></el-icon>
          <span class="inbound-title">整单收货</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入收货通知单号，系统将查询对应单据并执行整单收货操作。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="收货通知单号" required>
          <el-input
            v-model="receivingForm.orderCode"
            placeholder="请输入收货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="receivingVisible = false">取消</el-button>
        <el-button type="primary" :loading="receivingLoading" @click="submitReceiving">确定</el-button>
      </template>
    </el-dialog>

    <!-- 入库质检弹窗 -->
    <el-dialog
      v-model="qcVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#e6a23c"><Van /></el-icon>
          <span class="inbound-title">入库质检</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入收货通知单号，系统将查询待质检库存（inventory_status=1），获取质检项并提交质检结果。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="收货通知单号" required>
          <el-input
            v-model="qcForm.orderCode"
            placeholder="请输入收货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="qcVisible = false">取消</el-button>
        <el-button type="primary" :loading="qcLoading" @click="submitQc">确定</el-button>
      </template>
    </el-dialog>

    <!-- 入库内包弹窗 -->
    <el-dialog
      v-model="packageVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#909399"><Van /></el-icon>
          <span class="inbound-title">入库内包</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入收货通知单号，系统将查询对应库存，获取包装信息并提交内包作业。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="收货通知单号" required>
          <el-input
            v-model="packageForm.orderCode"
            placeholder="请输入收货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="packageVisible = false">取消</el-button>
        <el-button type="primary" :loading="packageLoading" @click="submitPackage">确定</el-button>
      </template>
    </el-dialog>

    <!-- RF上架弹窗 -->
    <el-dialog
      v-model="putawayVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Box /></el-icon>
          <span class="inbound-title">RF上架</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入收货通知单号，系统将查询对应库存（wms_inventory）并执行 RF 上架确认操作。
      </div>

      <el-form label-width="130px" class="inbound-billtype-form" @submit.prevent>
        <el-form-item label="收货通知单号" required>
          <el-input
            v-model="putawayForm.orderCode"
            placeholder="请输入收货通知单号"
            style="width: 320px"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="putawayVisible = false">取消</el-button>
        <el-button type="primary" :loading="putawayLoading" @click="submitPutaway">确定</el-button>
      </template>
    </el-dialog>

    <!-- 一键入库弹窗 -->
    <CodeListDialog
      v-model="oneClickVisible"
      title="一键入库"
      icon-color="#67c23a"
      confirm-text="开始一键入库"
      :loading="oneClickLoading"
      tip="在下方表格录入收货通知单号（可下载模板批量导入），支持多个单据号。系统将对每个单据号依次执行：整单收货 → 入库质检（无需质检自动跳过）→ 入库内包 → RF上架。"
      @confirm="submitOneClickInbound"
    />

    <!-- 查询入库单弹窗 -->
    <CodeListDialog
      v-model="queryAsnVisible"
      title="查询入库单"
      icon-color="#409eff"
      confirm-text="查 询"
      :loading="queryAsnLoading"
      tip="在下方表格录入收货通知单号（可下载模板批量导入），支持多个单据号。确认后循环调用 /asn/pagelist 查询，展示单据状态、总数量与单据类型。"
      @confirm="submitQueryAsn"
    >
      <template #extra>
        <div v-if="queryAsnResults.length > 0" class="asn-result-wrap">
          <div class="asn-result-title">
            <el-icon size="15" color="#409eff"><Search /></el-icon>
            <span>查询结果（{{ queryAsnResults.length }} 单，命中 {{ queryAsnHitCount }} 单）</span>
          </div>
          <el-table :data="queryAsnResults" border size="small" class="asn-result-table">
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column label="收货通知单号" prop="code" min-width="220">
              <template #default="{ row }">
                <span :class="{ 'asn-code-miss': !row.found }">{{ row.code }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="110" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.found" size="small" :type="asnStatusTagType(row.status)">
                  {{ row.statusName }}
                </el-tag>
                <el-tag v-else size="small" type="danger">未查询到</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="总数量" width="100" align="right">
              <template #default="{ row }">{{ row.found ? row.sumQty : '—' }}</template>
            </el-table-column>
            <el-table-column label="单据类型" prop="typeName" min-width="130">
              <template #default="{ row }">{{ row.found ? (row.typeName || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="备注" min-width="160">
              <template #default="{ row }">
                <span v-if="!row.found" class="asn-msg">{{ row.message }}</span>
                <span v-else class="asn-msg-muted">收货 {{ row.receiptQty }} / 上架 {{ row.putawayQty }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </template>
    </CodeListDialog>

    <!-- 一键出库弹窗 -->
    <CodeListDialog
      v-model="oneClickOutVisible"
      title="一键出库"
      icon-color="#409eff"
      confirm-text="开始一键出库"
      :loading="oneClickOutLoading"
      tip="在下方表格录入发货通知单号（可下载模板批量导入），支持多个单据号。系统将对每个单据号依次执行：自动分配 → 创建拣货单 → RF拣货 → 出货质检 → 分配承运商 → 复核包装 → 发运交接。"
      @confirm="submitOneClickOutbound"
    />

    <!-- 查询出库单弹窗 -->
    <CodeListDialog
      v-model="queryPickTicketVisible"
      title="查询出库单"
      icon-color="#409eff"
      confirm-text="查 询"
      :loading="queryPickTicketLoading"
      tip="在下方表格录入发货通知单号（可下载模板批量导入），支持多个单据号。确认后循环调用 /pickTicket/pagelist 查询，展示单据状态、是否创建作业单及各阶段状态。"
      @confirm="submitQueryPickTicket"
    >
      <template #extra>
        <div v-if="queryPickTicketResults.length > 0" class="asn-result-wrap">
          <div class="asn-result-title">
            <el-icon size="15" color="#409eff"><Search /></el-icon>
            <span>查询结果（{{ queryPickTicketResults.length }} 单，命中 {{ queryPickTicketHitCount }} 单）</span>
          </div>
          <el-table :data="queryPickTicketResults" border size="small" class="asn-result-table">
            <el-table-column type="index" label="序号" width="55" align="center" />
            <el-table-column label="发货通知单号" prop="code" min-width="200">
              <template #default="{ row }">
                <span :class="{ 'asn-code-miss': !row.found }">{{ row.code }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.found" size="small" :type="pickTicketStatusTagType(row.status)">
                  {{ row.statusName }}
                </el-tag>
                <el-tag v-else size="small" type="danger">未查询到</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="是否创建作业单" width="120" align="center">
              <template #default="{ row }">
                <span v-if="!row.found">—</span>
                <el-tag v-else-if="row.beCreateMoveDoc === '是'"
                        size="small" type="success">是</el-tag>
                <el-tag v-else size="small" type="info">否</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="作业状态" width="100" align="center">
              <template #default="{ row }">{{ row.found ? (row.jobStatus || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="质检状态" width="100" align="center">
              <template #default="{ row }">{{ row.found ? (row.qualityStatus || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="装箱状态" width="100" align="center">
              <template #default="{ row }">{{ row.found ? (row.binningStatus || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="码盘状态" width="100" align="center">
              <template #default="{ row }">{{ row.found ? (row.codeDiskStatus || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="交接状态" width="100" align="center">
              <template #default="{ row }">{{ row.found ? (row.associateStatus || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="备注" min-width="140">
              <template #default="{ row }">
                <span v-if="!row.found" class="asn-msg">{{ row.message }}</span>
                <span v-else class="asn-msg-muted">ID: {{ row.id }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </template>
    </CodeListDialog>

    <!-- 导入库存弹窗 -->
    <InventoryImportDialog
      v-model="importInvVisible"
      title="导入库存"
      icon-color="#7c6ef0"
      confirm-text="确定导入"
      :loading="importInvLoading"
      tip="在下方表格录入物料编码、数量、库位、逻辑仓位（可下载 Excel 模板批量导入），支持多明细。确认后调用 /inventory/batchProcessingImportData 批量导入库存。"
      @confirm="submitImportInventory"
    />

    <!-- 导入SAP库存弹窗（OMS特服系统） -->
    <SapImportDialog
      v-model="importSapVisible"
      title="导入SAP库存"
      icon-color="#e6a23c"
      confirm-text="确认导入"
      :loading="importSapLoading"
      tip="在下方表格录入物料编码、数量、公司编码、逻辑仓位（可下载 Excel 模板批量导入），支持多明细。确认后调用 ESB /ESB_SAP_031 接口导入 SAP 库存。"
      @confirm="submitImportSapInventory"
    />

    <!-- 查询SAP可用量弹窗（OMS特服系统） -->
    <SapAvailableQueryDialog
      v-model="querySapVisible"
      title="查询SAP可用量"
      icon-color="#e6a23c"
      confirm-text="查 询"
      :loading="querySapLoading"
      :results="querySapResults"
      tip="在下方表格录入物料编码、订单类型、公司编码（可下载 Excel 模板批量导入），支持多明细。确认后调用 ESB /ESB_SAP_046 接口查询 SAP 可用量。"
      @confirm="submitQuerySapAvailable"
    />

    <!-- 转销售订单弹窗（OMS特服系统） -->
    <el-dialog
      v-model="transferOrderVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Van /></el-icon>
          <span class="inbound-title">转销售订单</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入报价单号与归属地，系统将自动调用查询报价单→预检→收货地址→客户信息→明细→转单接口链路，生成销售订单。
      </div>

      <el-form label-width="90px" @submit.prevent>
        <el-form-item label="报价单号" required>
          <el-input
            v-model="transferOrderForm.billNo"
            placeholder="请输入报价单号，如 YHDBJ-261010-00013"
            clearable
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="归属地" required>
          <el-select
            v-model="transferOrderForm.region"
            placeholder="请选择归属地"
            style="width: 100%"
          >
            <el-option label="东莞" value="东莞" />
            <el-option label="苏州" value="苏州" />
          </el-select>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="transferOrderVisible = false">取消</el-button>
        <el-button type="primary" :loading="transferOrderLoading" @click="submitTransferOrder">确认转单</el-button>
      </template>
    </el-dialog>

    <!-- 复制报价单弹窗（OMS特服系统） -->
    <el-dialog
      v-model="copyQuotationVisible"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#409eff"><Van /></el-icon>
          <span class="inbound-title">复制报价单</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入报价单号，系统将复制该报价单的数据信息生成新的报价单。
      </div>

      <el-form label-width="90px" @submit.prevent>
        <el-form-item label="报价单号" required>
          <el-input
            v-model="copyQuotationForm.billNo"
            placeholder="请输入报价单号，如 YHDBJ-261010-00013"
            clearable
            style="width: 100%"
            @keyup.enter="submitCopyQuotation"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="copyQuotationVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCopyQuotation">确认复制</el-button>
      </template>
    </el-dialog>

    <!-- 审核销售订单弹窗 -->
    <el-dialog
      v-model="auditSalesOrderVisible"
      width="620px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#67c23a"><CircleCheck /></el-icon>
          <span class="inbound-title">审核销售订单</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入销售订单号，系统将依次调用查询订单详情→更新订单→审核订单接口链路，完成销售订单审核。
      </div>

      <el-form label-width="100px" @submit.prevent>
        <el-form-item label="销售订单号" required>
          <el-input v-model="auditSalesOrderNo" placeholder="请输入销售订单号，如 YHDSO-202610130015" clearable @keyup.enter="submitAuditSalesOrder" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="auditSalesOrderVisible = false">取消</el-button>
        <el-button type="primary" :loading="auditSalesOrderLoading" @click="submitAuditSalesOrder">确定</el-button>
      </template>
    </el-dialog>

    <!-- 审核发货单弹窗 -->
    <el-dialog
      v-model="auditDeliveryNoticeVisible"
      width="620px"
      :close-on-click-modal="false"
      append-to-body
      class="inbound-dialog"
    >
      <template #header>
        <div class="inbound-header">
          <el-icon size="20" color="#67c23a"><CircleCheck /></el-icon>
          <span class="inbound-title">审核发货单</span>
        </div>
      </template>

      <div class="inbound-tip">
        输入销售订单号，系统将查询待审核发货单，并用审核人工号刷新销管Token后调用发货单审核接口完成审核。
      </div>

      <el-form label-width="100px" @submit.prevent>
        <el-form-item label="销售订单号" required>
          <el-input v-model="auditDeliveryNoticeNo" placeholder="请输入销售订单号，如 YHDSO-202610130070" clearable @keyup.enter="submitAuditDeliveryNotice" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="auditDeliveryNoticeVisible = false">取消</el-button>
        <el-button type="primary" :loading="auditDeliveryNoticeLoading" @click="submitAuditDeliveryNotice">确定</el-button>
      </template>
    </el-dialog>

    <!-- 库存查询弹窗 -->
    <CodeListDialog
      v-model="queryInvVisible"
      title="库存查询"
      icon-color="#7c6ef0"
      confirm-text="查 询"
      :loading="queryInvLoading"
      detail-label="物料编码"
      tip="在下方表格录入物料编码（可下载模板批量导入），支持多个物料编码。确认后循环调用 /inventory/pagelist 查询，展示库存数量、逻辑仓位、库位与物料标签。"
      @confirm="submitQueryInventory"
    >
      <template #extra>
        <div v-if="queryInvResults.length > 0" class="asn-result-wrap">
          <div class="asn-result-title">
            <el-icon size="15" color="#7c6ef0"><Search /></el-icon>
            <span>查询结果（{{ queryInvResults.length }} 条，命中 {{ queryInvHitCount }} 条）</span>
          </div>
          <el-table :data="queryInvResults" border size="small" class="asn-result-table">
            <el-table-column type="index" label="序号" width="60" align="center" />
            <el-table-column label="物料编码" prop="itemCode" min-width="140">
              <template #default="{ row }">
                <span :class="{ 'asn-code-miss': !row.found }">{{ row.itemCode }}</span>
              </template>
            </el-table-column>
            <el-table-column label="数量" width="100" align="right">
              <template #default="{ row }">{{ row.found ? row.qty : '—' }}</template>
            </el-table-column>
            <el-table-column label="逻辑仓位" prop="erpCode" min-width="100">
              <template #default="{ row }">{{ row.found ? (row.erpCode || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="库位" prop="locationCode" min-width="100">
              <template #default="{ row }">{{ row.found ? (row.locationCode || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="物料标签" prop="itemLabel" min-width="200">
              <template #default="{ row }">{{ row.found ? (row.itemLabel || '—') : '—' }}</template>
            </el-table-column>
            <el-table-column label="库存状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.found" size="small" :type="invStatusTagType(row.inventoryStatus)">
                  {{ invStatusName(row.inventoryStatus) }}
                </el-tag>
                <span v-else>—</span>
              </template>
            </el-table-column>
            <el-table-column label="备注" min-width="140">
              <template #default="{ row }">
                <span v-if="!row.found" class="asn-msg">{{ row.message }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </template>
    </CodeListDialog>

    <!-- 环境变量管理弹窗 -->
    <el-dialog
      v-model="envVarVisible"
      :title="`${currentEnv.name || '环境'} - 环境变量`"
      width="780px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="env-var-toolbar">
        <el-button type="primary" size="small" :icon="Plus" @click="openEnvVarForm(null)">新增变量</el-button>
        <el-button size="small" :icon="Refresh" plain @click="loadEnvVars">刷新</el-button>
        <span class="env-var-hint">共 {{ envVarTotal }} 条</span>
      </div>
      <el-table :data="envVarList" v-loading="envVarLoading" border size="small" style="margin-top: 10px;">
        <el-table-column type="index" label="序号" width="55" align="center" />
        <el-table-column label="变量名" prop="var_key" min-width="180" show-overflow-tooltip />
        <el-table-column label="变量值" prop="var_value" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.is_encrypted" class="env-var-secret">******</span>
            <span v-else>{{ row.var_value }}</span>
          </template>
        </el-table-column>
        <el-table-column label="类型" prop="var_type" width="80" align="center" />
        <el-table-column label="分类" prop="category" width="90" align="center" />
        <el-table-column label="描述" prop="description" min-width="120" show-overflow-tooltip />
        <el-table-column label="操作" width="140" align="center" fixed="right">
          <template #default="{ row }">
            <el-button text type="primary" size="small" @click="openEnvVarForm(row)">编辑</el-button>
            <el-button text type="danger" size="small" @click="deleteEnvVar(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="env-var-pager">
        <el-pagination
          v-model:current-page="envVarPage"
          v-model:page-size="envVarSize"
          :total="envVarTotal"
          :page-sizes="[10, 20, 50]"
          layout="total, prev, pager, next, sizes"
          small
          @current-change="loadEnvVars"
          @size-change="loadEnvVars"
        />
      </div>
    </el-dialog>

    <!-- 新增/编辑环境变量表单弹窗 -->
    <el-dialog
      v-model="envVarFormVisible"
      :title="envVarForm.id ? '编辑环境变量' : '新增环境变量'"
      width="500px"
      :close-on-click-modal="false"
      append-to-body
    >
      <el-form :model="envVarForm" label-width="80px" size="default">
        <el-form-item label="变量名" required>
          <el-input v-model="envVarForm.var_key" placeholder="如 wms_base_url" clearable />
        </el-form-item>
        <el-form-item label="变量值" required>
          <el-input v-model="envVarForm.var_value" placeholder="变量值" clearable type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="envVarForm.var_type" style="width: 100%;">
            <el-option label="字符串" value="string" />
            <el-option label="数字" value="number" />
            <el-option label="布尔" value="boolean" />
            <el-option label="密钥" value="secret" />
          </el-select>
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="envVarForm.category" style="width: 100%;">
            <el-option label="认证" value="auth" />
            <el-option label="API" value="api" />
            <el-option label="业务" value="business" />
            <el-option label="自定义" value="custom" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="envVarForm.description" placeholder="可选描述" clearable />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="envVarFormVisible = false">取消</el-button>
        <el-button type="primary" :loading="envVarFormLoading" @click="submitEnvVarForm">保 存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, nextTick, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

// 通过路由 props 区分 WMS / OMS 工作台（共用同一组件）
const props = defineProps({
  category: { type: String, default: 'WMS' },
})
import {
  LocationInformation, Select, Search, Refresh, Delete, Tickets,
  Van, Goods, Box, SetUp, Plus, ArrowDown, CircleCheck,
} from '@element-plus/icons-vue'
import { envConfigApi } from '../../api/envConfig'
import { wmsApi } from '../../api/wms'
import { omsApi } from '../../api/oms'
import { logsApi } from '../../api/logs'
import { useEnvStore } from '../../stores/env'
import CodeListDialog from '../../components/common/CodeListDialog.vue'
import InventoryImportDialog from '../../components/common/InventoryImportDialog.vue'
import SapImportDialog from '../../components/common/SapImportDialog.vue'
import SapAvailableQueryDialog from '../../components/common/SapAvailableQueryDialog.vue'

const envStore = useEnvStore()

// 视觉配置映射（按 site + system_type）
const visualConfig = {
  '东莞-FA':   { icon: Van,   color: 'linear-gradient(135deg, #409eff, #2f78d1)', fawms: true },
  '东莞-型材': { icon: Goods,  color: 'linear-gradient(135deg, #67c23a, #4a9e26)', fawms: false },
  '苏州-FA':   { icon: Van,   color: 'linear-gradient(135deg, #7c6ef0, #5a4fd1)', fawms: true },
  '苏州-型材': { icon: Goods,  color: 'linear-gradient(135deg, #e6a23c, #cf8a24)', fawms: false },
  // OMS 5 套
  '东莞-特服系统': { icon: Tickets, color: 'linear-gradient(135deg, #409eff, #2f78d1)', fawms: false },
  '东莞-非标派单': { icon: Tickets, color: 'linear-gradient(135deg, #67c23a, #4a9e26)', fawms: false },
  '东莞-储运单':   { icon: Tickets, color: 'linear-gradient(135deg, #7c6ef0, #5a4fd1)', fawms: false },
  '东莞-订单查询': { icon: Tickets, color: 'linear-gradient(135deg, #e6a23c, #cf8a24)', fawms: false },
  '东莞-基础信息': { icon: Tickets, color: 'linear-gradient(135deg, #f56c6c, #c45656)', fawms: false },
}

const envKeyMap = {
  '东莞-FA': 'dg-fa', '东莞-型材': 'dg-xc', '苏州-FA': 'sz-fa', '苏州-型材': 'sz-xc',
  '东莞-特服系统': 'oms-tf', '东莞-非标派单': 'oms-fbpd', '东莞-储运单': 'oms-cyd', '东莞-订单查询': 'oms-ddcx', '东莞-基础信息': 'oms-jcxx',
}

// ===== 环境配置（从 API 获取） =====
const environments = ref([])
const activeEnv = ref(localStorage.getItem(`${props.category.toLowerCase()}_active_env`) || '')
const currentEnv = computed(() => environments.value.find(e => e.key === activeEnv.value) || { name: '', fawms: false })

const loadEnvironments = async () => {
  try {
    const res = await envConfigApi.list({ category: props.category, env_type: envStore.envType, status: '启用' })
    const items = res.data?.items || []
    environments.value = items.map(item => {
      const vk = `${item.site}-${item.system_type}`
      const visual = visualConfig[vk] || visualConfig['东莞-FA']
      return {
        key: envKeyMap[vk] || vk,
        name: item.name,
        site: item.site,
        fawms: visual.fawms,
        icon: visual.icon,
        color: visual.color,
        dbInfo: `${item.db_user}@${item.db_host}:${item.db_port}/${item.db_name}`,
        configId: item.id,
      }
    })
    // OMS 环境按指定顺序排列：特服系统→非标派单→储运单→订单查询→基础信息
    if (props.category === 'OMS') {
      const order = ['oms-tf', 'oms-fbpd', 'oms-cyd', 'oms-ddcx', 'oms-jcxx']
      environments.value.sort((a, b) => {
        const ia = order.indexOf(a.key), ib = order.indexOf(b.key)
        return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib)
      })
    }
    // 优先恢复上次选择的环境，否则取第一个
    if (environments.value.length > 0) {
      const exists = environments.value.find(e => e.key === activeEnv.value)
      if (!exists) {
        activeEnv.value = environments.value[0].key
      }
    }
    if (environments.value.length === 0) {
      activeEnv.value = ''
    }
  } catch (e) {
    // 错误已由拦截器处理
  }
}

// 全局环境类型变化时自动重新加载
watch(() => envStore.envType, (val) => {
  localStorage.removeItem('wms_active_env')
  activeEnv.value = ''
  loadEnvironments().then(() => {
    addLog(`已切换至 ${val} 环境`, 'success')
  })
})

// 持久化选中的环境
watch(activeEnv, (val) => {
  if (val) localStorage.setItem(`${props.category.toLowerCase()}_active_env`, val)
})

// ===== 各环境操作分组（后续对接实际接口） =====
const groupConfig = {
  'dg-fa': [
    { title: '平库拣货', icon: Box, color: '#409eff', actions: [
      { name: '创建作业单', type: 'primary' }, { name: '平库拣货' }, { name: '平库短拣' },
      { name: '平库质检' }, { name: '复核包装' }, { name: '交接(出库)' },
      { name: '新增发货单', type: 'success' }, { name: '复制发货单' }, { name: '查作业单' }, { name: '查询标签' },
    ]},
    { title: '立库拣货', icon: SetUp, color: '#7c6ef0', actions: [
      { name: '清空工作台', type: 'danger', plain: true }, { name: '订单箱绑定' }, { name: '立库拣货' },
    ]},
    { title: '入库', icon: Van, color: '#67c23a', actions: [
      { name: '新增入库单', type: 'success' }, { name: '入库暂收' }, { name: '入库质检' },
      { name: '入库内包' }, { name: '上架作业' }, { name: '查询入库单' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: 'WMS登录', type: 'primary' }, { name: '新增立库', plain: false, disabled: true },
      { name: '查物料' }, { name: '转货品编号' }, { name: '导入库存' },
      { name: '加入库存' }, { name: '执行库存SQL', type: 'warning' },
    ]},
  ],
  'dg-xc': [
    { title: '型材入库', icon: Van, color: '#67c23a',
      // 两列垂直按钮栈布局：第一列5个，第二列2个
      // 每列第一个按钮 type=primary（蓝色高亮），其余 type=success（绿色）
      columns: [
        [
          { name: '新增入库单', type: 'primary' },
          { name: '整单收货', type: 'success' },
          { name: '入库质检', type: 'success' },
          { name: '入库内包', type: 'success' },
          { name: 'RF上架', type: 'success' },
        ],
        [
          { name: '一键入库', type: 'primary' },
          { name: '查询入库单', type: 'success' },
        ],
      ],
    },
    { title: '型材出库', icon: Goods, color: '#409eff',
      // 两列垂直按钮栈布局：columns[0]=第一列，columns[1]=第二列
      // 每列第一个按钮 type=primary（蓝色高亮），其余 type=success（绿色）
      columns: [
        [
          { name: '新增发货单', type: 'primary' },
          { name: '自动分配', type: 'success' },
          { name: '创建拣货单', type: 'success' },
          { name: 'RF拣货', type: 'success' },
          { name: '出货质检', type: 'success' },
          { name: '分配承运商', type: 'success' },
          { name: '复核包装', type: 'success' },
          { name: '发运交接', type: 'success' },
        ],
        [
          { name: '一键出库', type: 'primary' },
          { name: '打印拣货单', type: 'success' },
          { name: '打印标签', type: 'success' },
          { name: '查询出库单', type: 'success' },
        ],
      ],
    },
    { title: '库存管理', icon: Box, color: '#7c6ef0', actions: [
      { name: '库存查询', type: 'primary' }, { name: '库存调整', disabled: true }, { name: '库存盘点', disabled: true }, { name: '导入库存', type: 'success' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: '获取Token', type: 'primary' },
    ]},
  ],
  'sz-fa': [
    { title: '平库拣货', icon: Box, color: '#409eff', actions: [
      { name: '创建作业单', type: 'primary' }, { name: '平库拣货' }, { name: '平库短拣' },
      { name: '平库质检' }, { name: '复核包装' }, { name: '交接(出库)' }, { name: '查作业单' },
    ]},
    { title: '立库拣货', icon: SetUp, color: '#7c6ef0', actions: [
      { name: '清空工作台', type: 'danger', plain: true }, { name: '订单箱绑定' }, { name: '立库拣货' }, { name: '查询标签' },
    ]},
    { title: '入库', icon: Van, color: '#67c23a', actions: [
      { name: '新增入库单', type: 'success' }, { name: '入库暂收' }, { name: '入库质检' },
      { name: '上架作业' }, { name: '查询入库单' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: 'WMS登录', type: 'primary' }, { name: '查物料' }, { name: '转货品编号' },
      { name: '加入库存' }, { name: '执行库存SQL', type: 'warning' },
    ]},
  ],
  'sz-xc': [
    { title: '型材入库', icon: Van, color: '#67c23a', actions: [
      { name: '新增型材入库单', type: 'success' }, { name: '型材到货登记' }, { name: '型材上架' },
    ]},
    { title: '型材出库', icon: Goods, color: '#409eff', actions: [
      { name: '新增发货单', type: 'primary' }, { name: '型材拣货' }, { name: '型材打包' },
      { name: '发运交接' }, { name: '查出库单' },
    ]},
    { title: '库存管理', icon: Box, color: '#7c6ef0', actions: [
      { name: '库存查询' }, { name: '库存盘点' }, { name: '导入库存' }, { name: '执行库存SQL', type: 'warning' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: 'WMS登录', type: 'primary' }, { name: '查物料' },
    ]},
  ],
  // ===== OMS 5 套环境（布局与 dg-xc 一致，按钮待接入） =====
  'oms-tf': [
    { title: '订单来源', icon: Van, color: '#409eff',
      // 两列垂直按钮栈布局（与型材入库一致）
      columns: [
        [
          { name: '新增报价单', type: 'primary' },
          { name: '复制报价单', type: 'primary' },
          { name: '转销售订单', type: 'success' },
          { name: '审核销售订单', type: 'success' },
          { name: '审核发货单', type: 'success' },
        ],
        [],
      ],
    },
    { title: '订单管理', icon: Goods, color: '#67c23a',
      // 两列垂直按钮栈布局（与订单来源一致）
      columns: [
        [
          { name: '上传文件', type: 'primary' },
          { name: '订单审核', type: 'success' },
          { name: '自动审核', type: 'success' },
          { name: '整单放行', type: 'success' },
          { name: '添加异常', type: 'warning' },
          { name: '驳回订单', type: 'danger' },
          { name: '同步文档', type: 'primary' },
        ],
        [],
      ],
    },
    { title: '比亚迪订单管理', icon: Box, color: '#7c6ef0', actions: [
      { name: '新增储运单', type: 'primary' }, { name: '储运单审核' }, { name: '查询储运单' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: '获取Token', type: 'primary' },
      { name: '获取销管Token', type: 'primary' },
      { name: '导入SAP库存', type: 'success' },
      { name: '查询SAP可用量', type: 'success' },
    ]},
  ],
  'oms-fbpd': [
    { title: '订单管理', icon: Van, color: '#409eff', actions: [
      { name: '新增订单', type: 'primary' }, { name: '订单审核' }, { name: '查询订单' },
    ]},
    { title: '派单管理', icon: Goods, color: '#67c23a', actions: [
      { name: '自动派单', type: 'primary' }, { name: '手动派单' }, { name: '查询派单' },
    ]},
    { title: '储运管理', icon: Box, color: '#7c6ef0', actions: [
      { name: '新增储运单', type: 'primary' }, { name: '储运单审核' }, { name: '查询储运单' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: '获取Token', type: 'primary' },
    ]},
  ],
  'oms-cyd': [
    { title: '订单管理', icon: Van, color: '#409eff', actions: [
      { name: '新增订单', type: 'primary' }, { name: '订单审核' }, { name: '查询订单' },
    ]},
    { title: '派单管理', icon: Goods, color: '#67c23a', actions: [
      { name: '自动派单', type: 'primary' }, { name: '手动派单' }, { name: '查询派单' },
    ]},
    { title: '储运管理', icon: Box, color: '#7c6ef0', actions: [
      { name: '新增储运单', type: 'primary' }, { name: '储运单审核' }, { name: '查询储运单' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: '获取Token', type: 'primary' },
    ]},
  ],
  'oms-ddcx': [
    { title: '订单管理', icon: Van, color: '#409eff', actions: [
      { name: '新增订单', type: 'primary' }, { name: '订单审核' }, { name: '查询订单' },
    ]},
    { title: '派单管理', icon: Goods, color: '#67c23a', actions: [
      { name: '自动派单', type: 'primary' }, { name: '手动派单' }, { name: '查询派单' },
    ]},
    { title: '储运管理', icon: Box, color: '#7c6ef0', actions: [
      { name: '新增储运单', type: 'primary' }, { name: '储运单审核' }, { name: '查询储运单' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: '获取Token', type: 'primary' },
    ]},
  ],
  'oms-jcxx': [
    { title: '订单管理', icon: Van, color: '#409eff', actions: [
      { name: '新增订单', type: 'primary' }, { name: '订单审核' }, { name: '查询订单' },
    ]},
    { title: '派单管理', icon: Goods, color: '#67c23a', actions: [
      { name: '自动派单', type: 'primary' }, { name: '手动派单' }, { name: '查询派单' },
    ]},
    { title: '储运管理', icon: Box, color: '#7c6ef0', actions: [
      { name: '新增储运单', type: 'primary' }, { name: '储运单审核' }, { name: '查询储运单' },
    ]},
    { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
      { name: '获取Token', type: 'primary' },
    ]},
  ],
}
const currentGroups = computed(() => {
  const groups = groupConfig[activeEnv.value] || []
  // 给有 columns（按列分组）的卡片补全 actions 平铺数组，供计数和兜底使用
  return groups.map(g => (g.columns && !g.actions ? { ...g, actions: g.columns.flat() } : g))
})

// ===== 查询 =====
const queryForm = reactive({ keyword: '' })
const queryLoading = ref(false)
const queryResults = ref([])

const handleQuery = async () => {
  const code = (queryForm.keyword || '').trim()
  if (!code) {
    ElMessage.warning('请输入发货通知单号或拣货单号')
    return
  }
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法查询')
    return
  }
  queryLoading.value = true
  queryResults.value = []
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`作业查询开始：${code}`, 'info', taskId)
  try {
    const res = await wmsApi.queryPickTask(currentEnv.value.configId, { code })
    const d = res.data || {}
    const row = {
      id: Date.now(),
      time: nowTime(),
      pickTicketCode: d.pickTicketCode || '',
      pickTaskCode: d.pickTaskCode || '',
    }
    queryResults.value = [row]
    addLog(`查询成功，发货通知单号：${row.pickTicketCode || '—'}，拣货单号：${row.pickTaskCode || '—'}`, 'success', taskId)
    ElMessage.success(res.message || '查询成功')
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`作业查询失败: ${msg}`, 'error', taskId)
    ElMessage.error(`查询失败: ${msg}`)
  }
  queryLoading.value = false
}

// ===== 操作日志 =====
const logs = ref([])
const logListRef = ref(null)

const nowTime = () => {
  const d = new Date()
  const pad = n => String(n).padStart(2, '0')
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

// 操作日志持久化队列：短时间内多条日志合并为一次批量请求，避免点击操作时请求风暴与频繁写库
const pendingLogPayloads = []
let logFlushTimer = null
const flushPendingLogs = () => {
  if (logFlushTimer) {
    clearTimeout(logFlushTimer)
    logFlushTimer = null
  }
  if (pendingLogPayloads.length === 0) return
  const items = pendingLogPayloads.splice(0, pendingLogPayloads.length)
  logsApi.bulk(items).catch(() => {})
}

const addLog = (message, level = 'info', task = '') => {
  logs.value.unshift({ time: nowTime(), message, level, task })
  if (logs.value.length > 200) logs.value = logs.value.slice(0, 200)
  // 本地立即展示，落库合并为批量请求（攒够 20 条或 300ms 后统一提交）
  pendingLogPayloads.push({
    envKey: currentEnv.value?.key || '',
    envName: currentEnv.value?.name || '',
    message,
    level,
    taskId: task || '',
  })
  if (pendingLogPayloads.length >= 20) {
    flushPendingLogs()
  } else if (!logFlushTimer) {
    logFlushTimer = setTimeout(flushPendingLogs, 300)
  }
}

const clearLogs = async () => {
  // 丢弃尚未落库的日志，避免清空后又被写回
  pendingLogPayloads.length = 0
  if (logFlushTimer) {
    clearTimeout(logFlushTimer)
    logFlushTimer = null
  }
  logs.value = []
  try {
    await logsApi.clear({ env_key: currentEnv.value?.key || undefined })
    ElMessage.success('日志已清空')
    addLog('日志已清空', 'muted')
  } catch (e) {
    ElMessage.success('本地日志已清空')
  }
}

const loadLogs = async () => {
  try {
    const res = await logsApi.list({ limit: 200 })
    const items = res.data?.items || []
    // 后端返回正序（最早→最新），unshift 到头部需倒序处理
    logs.value = items.map(item => ({
      time: item.createdAt?.slice(11, 19) || nowTime(),
      message: item.message,
      level: item.level,
      task: item.taskId || '',
    })).reverse()
  } catch (e) {
    // 首次加载失败不阻塞，使用空列表
    logs.value = []
  }
}

// ===== 环境切换 / 操作 =====
const switchEnv = (key) => {
  if (activeEnv.value === key) return
  activeEnv.value = key
  const env = environments.value.find(e => e.key === key)
  queryResults.value = []
  if (env) addLog(`已切换至 ${env.name}（${envStore.envType}）`, 'success')
}

const handleRefresh = async () => {
  addLog(`正在刷新 ${currentEnv.value.name} 工作台…`, 'info')
  queryResults.value = []
  try {
    await loadEnvironments()
    addLog(`刷新成功，已重新加载环境配置`, 'success')
    ElMessage.success('刷新成功')
  } catch (e) {
    addLog(`刷新失败: ${e.message || '网络异常'}`, 'error')
    ElMessage.error('刷新失败')
  }
}

// ===== 新增入库通知单弹窗 =====
const inboundVisible = ref(false)
const billTypes = ref([])
const inboundForm = reactive({ billType: '', details: [] })

// 明细默认值
const defaultDetail = () => ({ materialCode: '100259754', qty: 1000, locationCode: '02.04' })

const openInboundDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  inboundForm.billType = 'RK'
  inboundForm.details = [defaultDetail()]
  billTypes.value = []
  inboundVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开新增入库通知单，加载单据类型…（${currentEnv.value.name}）`, 'info', taskId)
  try {
    const res = await wmsApi.billTypes(currentEnv.value.configId)
    billTypes.value = res.data?.items || []
    addLog(`单据类型加载成功，共 ${billTypes.value.length} 项`, 'muted', taskId)
  } catch (e) {
    ElMessage.error('单据类型加载失败')
    addLog(`单据类型加载失败: ${e.message || '网络异常'}`, 'error', taskId)
  }
}

const addDetail = () => {
  inboundForm.details.push(defaultDetail())
}

const removeDetail = (index) => {
  if (inboundForm.details.length === 1) return
  inboundForm.details.splice(index, 1)
}

const submitInbound = async () => {
  if (!inboundForm.billType) {
    ElMessage.warning('请选择单据类型')
    return
  }
  const details = inboundForm.details
  if (details.length === 0) {
    ElMessage.warning('请至少添加一条明细')
    return
  }
  for (let i = 0; i < details.length; i++) {
    const d = details[i]
    if (!d.materialCode || d.qty === '' || d.qty === null || !d.locationCode) {
      ElMessage.warning(`第 ${i + 1} 行明细信息不完整`)
      return
    }
    if (Number(d.qty) <= 0) {
      ElMessage.warning(`第 ${i + 1} 行数量需大于 0`)
      return
    }
  }

  const typeInfo = billTypes.value.find(t => t.code === inboundForm.billType)
  const typeName = typeInfo ? typeInfo.name : inboundForm.billType

  // 生成 orderCode: DGFASCRKTZ + YYYYMMDD + 流水(100起) + -ZD
  const now = new Date()
  const pad = n => String(n).padStart(2, '0')
  const dateStr = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`
  const seq = 100 + Math.floor(now.getTime() % 899)
  const orderCode = `DGFASCRKTZ${dateStr}${seq}-ZD`

  // 生成 sourceNo: YYMMDD + 6位流水
  const sourceNo = `${String(now.getFullYear()).slice(2)}${pad(now.getMonth() + 1)}${pad(now.getDate())}${String(seq).padStart(6, '0')}`

  const payload = {
    billTypeName: typeName,
    clearingForm: '',
    companyCode: 'DGYHD',
    orderCode,
    orderDate: now.getTime(),
    scmCode: '',
    supplierCode: 'XC0003',
    warehouseCode: 'DGXC',
    wmsAsnDetailFromErpDTOS: details.map((d, i) => ({
      itemCode: d.materialCode,
      lineNo: String(i + 1),
      packagFlag: 0,
      qty: Number(d.qty),
      qualityFlag: 0,
      qualityRatio: 0.0,
      sourceLine: String(i + 1),
      sourceNo,
      warehouseCode: d.locationCode,
    })),
  }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`新增入库通知单提交：单据类型=${typeName}(${inboundForm.billType})，orderCode=${orderCode}，明细 ${details.length} 条`, 'info', taskId)
  details.forEach((d, i) => {
    addLog(`明细${i + 1}: 物料编码=${d.materialCode}, 数量=${d.qty}, 库位编码=${d.locationCode}`, 'muted', taskId)
  })

  try {
    const res = await wmsApi.createAsn(currentEnv.value.configId, payload)
    addLog(`入库通知单创建成功: ${res.message || 'ok'}，orderCode=${orderCode}`, 'success', taskId)
    ElMessage.success('入库通知单创建成功')
    inboundVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`入库通知单创建失败: ${msg}`, 'error', taskId)
    ElMessage.error(`创建失败: ${msg}`)
  }
}

// ===== 新增发货单弹窗 =====
const pickTicketVisible = ref(false)
const pickTicketLoading = ref(false)
const pickTicketTypes = ['销售发货出库', '其他出库', '调拨出库', '退货出库']
const pickTicketForm = reactive({ orderType: '销售发货出库', details: [] })

const defaultPickTicketDetail = () => ({ materialCode: '100259754', qty: 25, locationCode: '02.04' })

const openPickTicketDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  pickTicketForm.orderType = '销售发货出库'
  pickTicketForm.details = [defaultPickTicketDetail()]
  pickTicketVisible.value = true
  addLog(`打开新增发货单弹窗（${currentEnv.value.name}）`, 'info')
}

const addPickTicketDetail = () => {
  pickTicketForm.details.push(defaultPickTicketDetail())
}

const removePickTicketDetail = (index) => {
  if (pickTicketForm.details.length === 1) return
  pickTicketForm.details.splice(index, 1)
}

const submitPickTicket = async () => {
  if (!pickTicketForm.orderType) {
    ElMessage.warning('请选择单据类型')
    return
  }
  const details = pickTicketForm.details
  if (details.length === 0) {
    ElMessage.warning('请至少添加一条明细')
    return
  }
  for (let i = 0; i < details.length; i++) {
    const d = details[i]
    if (!d.materialCode || d.qty === '' || d.qty === null || !d.locationCode) {
      ElMessage.warning(`第 ${i + 1} 行明细信息不完整`)
      return
    }
    if (Number(d.qty) <= 0) {
      ElMessage.warning(`第 ${i + 1} 行数量需大于 0`)
      return
    }
  }

  // 生成 orderCode: XSFH + YYYYMMDD + 4位流水 + ZD
  const now = new Date()
  const pad = n => String(n).padStart(2, '0')
  const dateStr = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`
  const seq = String(Math.floor(now.getTime() % 10000)).padStart(4, '0')
  const orderCode = `XSFH${dateStr}${seq}ZD`

  const payload = {
    address: '广州市增城区荔新十一路2号广汽本田汽车有限公司（增城工厂）',
    billFlg: 1,
    carrier: '',
    checkTime: `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`,
    city: '广州市',
    closeAccountRelease: false,
    collectionType: '月底结',
    comnbinCode: 'C-20130424-002#2#60',
    companyCode: 'DGYHD',
    contactName: '彭元金',
    country: '中国',
    customerCode: 'C-20130424-002',
    deliveryOrderUrl: [],
    details: details.map((d, i) => ({
      checkType: true,
      customerBatchNo: '',
      customerItemCode: '',
      customerLabelsUrl: [],
      customerOrderCode: 'DD00009',
      customerOrderLineNo: i + 1,
      customerProductName: '挤压角座',
      customerProjectNo: '',
      customerRemark: '',
      customerSpecification: 'ABC01-G306-80A-20-S',
      customerUnits: '',
      isRequire: false,
      itemCode: d.materialCode,
      orderLineNo: i + 1,
      orderQty: Number(d.qty),
      qualityPercent: 0,
      qualityReportUrl: [],
      quantity: Number(d.qty),
      relatedBill: `YHDSO-${dateStr}00043`,
      relatedLineNo: i + 1,
      remark: '',
      salePrice: 6.6218,
      shipMsg1: '', shipMsg2: '', shipMsg3: '', shipMsg4: '', shipMsg5: '', shipMsg6: '',
      totalPrice: Number((Number(d.qty) * 6.6218).toFixed(3)),
      warehouseCode: d.locationCode,
      warehouseName: '东莞铝型材配件仓',
    })),
    district: '增城区',
    expressPayment: '3',
    isNewSystem: 0,
    mkername: '李前锋',
    orderCode,
    orderCreator: '13452',
    orderRemark: '',
    orderType: pickTicketForm.orderType,
    orderUrl: [],
    ownerCompany: 'DGYHD',
    paymentType: 'JF02',
    postalCode: '',
    productType: '',
    province: '广东省',
    purchaseNo: 'DD00009',
    purchaser: '陈灿芳',
    purchaserPhone: '13588880736',
    saOrderRemark: '',
    salesMan: '汪文俊',
    salesManEmpNo: '13901',
    shipDate: `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate() + 1)}`,
    shippingMethod: 1,
    specialCustomerReq: '',
    telephone: '13488881067',
    urgent: false,
    warehouseCode: 'DGXC',
  }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`新增发货单提交：单据类型=${pickTicketForm.orderType}，orderCode=${orderCode}，明细 ${details.length} 条`, 'info', taskId)
  details.forEach((d, i) => {
    addLog(`明细${i + 1}: 物料编码=${d.materialCode}, 数量=${d.qty}, 库位编码=${d.locationCode}`, 'muted', taskId)
  })

  pickTicketLoading.value = true
  try {
    const res = await wmsApi.createPickTicket(currentEnv.value.configId, payload)
    addLog(`发货单创建成功: ${res.message || 'ok'}，orderCode=${orderCode}`, 'success', taskId)
    if (res.data?.saved) {
      addLog(`已写入环境变量 wms_pickticket_code`, 'muted', taskId)
    }
    ElMessage.success('发货单创建成功')
    pickTicketVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`发货单创建失败: ${msg}`, 'error', taskId)
    ElMessage.error(`创建失败: ${msg}`)
  }
  pickTicketLoading.value = false
}

// ===== 自动分配弹窗 =====
const autoAllocateVisible = ref(false)
const autoAllocateLoading = ref(false)
const autoAllocateForm = reactive({ orderCode: '' })

const openAutoAllocateDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  autoAllocateForm.orderCode = ''
  autoAllocateVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开自动分配弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      autoAllocateForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitAutoAllocate = async () => {
  const orderCode = autoAllocateForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  autoAllocateLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`自动分配开始，调用 /wms/auto-allocate，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.autoAllocate(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`自动分配成功: ${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '自动分配成功')
    autoAllocateVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`自动分配失败: ${msg}`, 'error', taskId)
    ElMessage.error(`自动分配失败: ${msg}`)
  }
  autoAllocateLoading.value = false
}

// ===== 创建拣货单弹窗 =====
const pickTaskVisible = ref(false)
const pickTaskLoading = ref(false)
const pickTaskForm = reactive({ orderCode: '' })

const openPickTaskDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  pickTaskForm.orderCode = ''
  pickTaskVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开创建拣货单弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      pickTaskForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitPickTask = async () => {
  const orderCode = pickTaskForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  pickTaskLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`创建拣货单开始，调用 /wms/create-pick-task，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.createPickTask(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`创建拣货单成功: ${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '创建拣货单成功')
    pickTaskVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`创建拣货单失败: ${msg}`, 'error', taskId)
    ElMessage.error(`创建拣货单失败: ${msg}`)
  }
  pickTaskLoading.value = false
}

// ===== 出货质检弹窗 =====
const qcCheckVisible = ref(false)
const qcCheckLoading = ref(false)
const qcCheckForm = reactive({ orderCode: '' })

const openQcCheckDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  qcCheckForm.orderCode = ''
  qcCheckVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开出货质检弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      qcCheckForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitQcCheck = async () => {
  const orderCode = qcCheckForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  qcCheckLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`出货质检开始，调用 /wms/qc-check，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.qcCheck(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    if (d.skipped) {
      addLog(`出货质检跳过: ${res.message}`, 'info', taskId)
      ElMessage.warning(res.message || '无需操作')
    } else {
      addLog(`出货质检成功: ${res.message}（共 ${d.qcDetailCount ?? '-'} 条明细）`, 'success', taskId)
      ElMessage.success(res.message || '出货质检成功')
    }
    qcCheckVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`出货质检失败: ${msg}`, 'error', taskId)
    ElMessage.error(`出货质检失败: ${msg}`)
  }
  qcCheckLoading.value = false
}

// ===== 分配承运商弹窗 =====
const carrierVisible = ref(false)
const carrierLoading = ref(false)
const carrierForm = reactive({ orderCode: '' })

const openCarrierDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  carrierForm.orderCode = ''
  carrierVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开分配承运商弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      carrierForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitCarrier = async () => {
  const orderCode = carrierForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  carrierLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`分配承运商开始，调用 /wms/allocate-carrier，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.allocateCarrier(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`分配承运商成功: ${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '分配承运商成功')
    carrierVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`分配承运商失败: ${msg}`, 'error', taskId)
    ElMessage.error(`分配承运商失败: ${msg}`)
  }
  carrierLoading.value = false
}

// ===== 复核包装弹窗 =====
const recheckVisible = ref(false)
const recheckLoading = ref(false)
const recheckForm = reactive({ orderCode: '' })

const openRecheckDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  recheckForm.orderCode = ''
  recheckVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开复核包装弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      recheckForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitRecheck = async () => {
  const orderCode = recheckForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  recheckLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`复核包装开始，调用 /wms/recheck-packaging，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.recheckPackaging(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    if (d.skipped) {
      addLog(`复核包装跳过: ${res.message}`, 'info', taskId)
      ElMessage.warning(res.message || '无需操作')
    } else {
      addLog(`复核包装成功: ${res.message}`, 'success', taskId)
      ElMessage.success(res.message || '复核包装成功')
    }
    recheckVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`复核包装失败: ${msg}`, 'error', taskId)
    ElMessage.error(`复核包装失败: ${msg}`)
  }
  recheckLoading.value = false
}

// ===== 发运交接弹窗 =====
const handoverVisible = ref(false)
const handoverLoading = ref(false)
const handoverForm = reactive({ orderCode: '', palletNo: '' })
let handoverSeq = 0

const generatePalletNo = () => {
  const d = new Date()
  const ymd = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`
  handoverSeq += 1
  return `MP${ymd}${String(handoverSeq).padStart(3, '0')}`
}

const openHandoverDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  handoverForm.orderCode = ''
  handoverForm.palletNo = generatePalletNo()
  handoverVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开发运交接弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      handoverForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitHandover = async () => {
  const orderCode = handoverForm.orderCode.trim()
  const palletNo = handoverForm.palletNo.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }
  if (!palletNo) {
    ElMessage.warning('码盘号不能为空')
    return
  }

  handoverLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`发运交接开始，orderCode=${orderCode}，码盘号=${palletNo}`, 'info', taskId)

  try {
    const res = await wmsApi.deliveryHandover(currentEnv.value.configId, { orderCode, palletNo })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    if (d.skipped) {
      addLog(`发运交接跳过: ${res.message}`, 'info', taskId)
      ElMessage.warning(res.message || '无需操作')
    } else {
      addLog(`发运交接成功: ${res.message}`, 'success', taskId)
      ElMessage.success(res.message || '发运交接成功')
    }
    handoverVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`发运交接失败: ${msg}`, 'error', taskId)
    ElMessage.error(`发运交接失败: ${msg}`)
  }
  handoverLoading.value = false
}

// ===== 整单收货弹窗 =====
const printPickTaskVisible = ref(false)
const printPickTaskLoading = ref(false)
const printPickTaskForm = reactive({ orderCode: '' })

const openPrintPickTaskDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  printPickTaskForm.orderCode = ''
  printPickTaskVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开打印拣货单弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      printPickTaskForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitPrintPickTask = async () => {
  const orderCode = printPickTaskForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  printPickTaskLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打印拣货单开始，调用 /wms/print-pick-task，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.printPickTask(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`打印拣货单成功: ${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '打印拣货单成功')
    printPickTaskVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`打印拣货单失败: ${msg}`, 'error', taskId)
    ElMessage.error(`打印拣货单失败: ${msg}`)
  }
  printPickTaskLoading.value = false
}

// ===== 打印标签弹窗 =====
const printLabelVisible = ref(false)
const printLabelLoading = ref(false)
const printLabelForm = reactive({ orderCode: '' })

const openPrintLabelDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  printLabelForm.orderCode = ''
  printLabelVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开打印标签弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      printLabelForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitPrintLabel = async () => {
  const orderCode = printLabelForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  printLabelLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打印标签开始，调用 /wms/print-label，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.printLabel(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`打印标签成功: ${res.message}（共打印 ${d.printedCount ?? '-'} 条明细标签）`, 'success', taskId)
    ElMessage.success(res.message || '打印标签成功')
    printLabelVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`打印标签失败: ${msg}`, 'error', taskId)
    ElMessage.error(`打印标签失败: ${msg}`)
  }
  printLabelLoading.value = false
}

// ===== RF拣货弹窗 =====
const rfPickVisible = ref(false)
const rfPickLoading = ref(false)
const rfPickForm = reactive({ orderCode: '' })

const openRfPickDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  rfPickForm.orderCode = ''
  rfPickVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开RF拣货弹窗，读取环境变量 wms_pickticket_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_pickticket_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      rfPickForm.orderCode = code
      addLog(`已读取 wms_pickticket_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_pickticket_code 为空，请先创建发货单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_pickticket_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitRfPick = async () => {
  const orderCode = rfPickForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入发货通知单号')
    return
  }

  rfPickLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`RF拣货开始，调用 /wms/rf-pick，orderCode=${orderCode}`, 'info', taskId)

  try {
    const res = await wmsApi.rfPick(currentEnv.value.configId, { orderCode })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    if (d.skipped) {
      addLog(`RF拣货跳过: ${res.message}`, 'info', taskId)
      ElMessage.warning(res.message || '无需操作')
    } else {
      addLog(`RF拣货成功: ${res.message}（共确认 ${d.confirmedCount ?? '-'} 条明细）`, 'success', taskId)
      ElMessage.success(res.message || 'RF拣货成功')
    }
    rfPickVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`RF拣货失败: ${msg}`, 'error', taskId)
    ElMessage.error(`RF拣货失败: ${msg}`)
  }
  rfPickLoading.value = false
}

// ===== 整单收货弹窗 =====
const receivingVisible = ref(false)
const receivingLoading = ref(false)
const receivingForm = reactive({ orderCode: '' })

const openReceivingDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  // 从环境变量读取 wms_asn_code 作为默认值
  receivingForm.orderCode = ''
  receivingVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开整单收货弹窗，读取环境变量 wms_asn_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_asn_code')
    const code = res.data?.varValue || res.data?.var_value || ''
    if (code) {
      receivingForm.orderCode = code
      addLog(`已读取 wms_asn_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_asn_code 为空，请先创建入库单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_asn_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitReceiving = async () => {
  const orderCode = receivingForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入收货通知单号')
    return
  }

  receivingLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`整单收货开始，单号=${orderCode}`, 'info', taskId)

  // Step 1: 分页查询获取 id
  const pagelistPayload = {
    current: 1,
    size: 30,
    conditions: [{
      condition: 0,
      conditions: [{
        label: '收货通知单号',
        comparisonOperator: 'EQ',
        condition: 1,
        selectValue: 'code',
        entityObject: { code: orderCode },
        id: Date.now(),
        options: [
          { symboCode: 'EQ', symboDesc: '等于' },
          { symboCode: 'NE', symboDesc: '不等于' },
          { symboCode: 'IS_NULL', symboDesc: '为空' },
          { symboCode: 'NOT_NULL', symboDesc: '不为空' },
          { symboCode: 'LIKE', symboDesc: '全模糊' },
          { symboCode: 'LIKE_LEFT', symboDesc: '左模糊' },
          { symboCode: 'LIKE_RIGHT', symboDesc: '右模糊' },
        ],
        fieldType: 'String',
      }],
    }],
  }
  addLog(`[Step1] 调用 /asn/pagelist 查询入库通知单ID，入参: ${JSON.stringify(pagelistPayload)}`, 'muted', taskId)

  let asnId = null
  try {
    const res = await wmsApi.asnPagelist(currentEnv.value.configId, pagelistPayload)
    const result = res.data?.result || {}
    const records = result.records || result.data?.records || result.data || []
    if (Array.isArray(records) && records.length > 0) {
      asnId = records[0].id
      addLog(`[Step1] 查询成功: id=${asnId}, code=${records[0].code || orderCode}`, 'success', taskId)
    } else {
      addLog(`[Step1] 未找到单号=${orderCode} 对应的入库通知单`, 'error', taskId)
      ElMessage.error('未找到对应的入库通知单')
      receivingLoading.value = false
      return
    }
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`[Step1] 查询失败: ${msg}`, 'error', taskId)
    ElMessage.error(`查询失败: ${msg}`)
    receivingLoading.value = false
    return
  }

  // Step 2: 整单收货
  const receivingPayload = [asnId]
  addLog(`[Step2] 调用 /asn/receivingAll 整单收货，入参: ${JSON.stringify(receivingPayload)}`, 'muted', taskId)
  try {
    const res = await wmsApi.receivingAll(currentEnv.value.configId, receivingPayload)
    const result = res.data?.result || {}
    const rtCode = result.rt_code
    if (rtCode === 0 || rtCode === '0') {
      addLog(`[Step2] 整单收货成功: rt_code=${rtCode}, rt_msg=${result.rt_msg || 'success'}`, 'success', taskId)
      ElMessage.success('整单收货成功')
      receivingVisible.value = false
    } else {
      addLog(`[Step2] 整单收货失败: rt_code=${rtCode}, rt_msg=${result.rt_msg || ''}`, 'error', taskId)
      ElMessage.error(`收货失败: ${result.rt_msg || '未知错误'}`)
    }
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`[Step2] 整单收货异常: ${msg}`, 'error', taskId)
    ElMessage.error(`收货失败: ${msg}`)
  }
  receivingLoading.value = false
}

// ===== 入库质检弹窗 =====
const qcVisible = ref(false)
const qcLoading = ref(false)
const qcForm = reactive({ orderCode: '' })

const openQcDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  qcForm.orderCode = ''
  qcVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开入库质检弹窗，读取环境变量 wms_asn_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_asn_code')
    const code = res.data?.varValue || ''
    if (code) {
      qcForm.orderCode = code
      addLog(`已读取 wms_asn_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_asn_code 为空，请先创建入库单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_asn_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitQc = async () => {
  const orderCode = qcForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入收货通知单号')
    return
  }

  qcLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`入库质检开始，调用 /wms/inbound-qc，入参: ${JSON.stringify({ orderCode })}`, 'info', taskId)

  try {
    const res = await wmsApi.inboundQc(currentEnv.value.configId, { orderCode })
    // 逐条输出后端完整日志（无省略）
    const backendLogs = res.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`入库质检成功: ${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '入库质检成功')
    qcVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    // 失败时也把后端已产生的日志展示出来
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`入库质检失败: ${msg}`, 'error', taskId)
    ElMessage.error(`质检失败: ${msg}`)
  }
  qcLoading.value = false
}

// ===== 入库内包弹窗 =====
const packageVisible = ref(false)
const packageLoading = ref(false)
const packageForm = reactive({ orderCode: '' })

const openPackageDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  packageForm.orderCode = ''
  packageVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开入库内包弹窗，读取环境变量 wms_asn_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_asn_code')
    const code = res.data?.varValue || ''
    if (code) {
      packageForm.orderCode = code
      addLog(`已读取 wms_asn_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_asn_code 为空，请先创建入库单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_asn_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitPackage = async () => {
  const orderCode = packageForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入收货通知单号')
    return
  }

  packageLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`入库内包开始，调用 /wms/inbound-package，入参: ${JSON.stringify({ orderCode })}`, 'info', taskId)

  try {
    const res = await wmsApi.inboundPackage(currentEnv.value.configId, { orderCode })
    const backendLogs = res.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`入库内包成功: ${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '入库内包成功')
    packageVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`入库内包失败: ${msg}`, 'error', taskId)
    ElMessage.error(`内包失败: ${msg}`)
  }
  packageLoading.value = false
}

// ===== 入库上架弹窗 =====
const putawayVisible = ref(false)
const putawayLoading = ref(false)
const putawayForm = reactive({ orderCode: '' })

const openPutawayDialog = async () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  putawayForm.orderCode = ''
  putawayVisible.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`打开RF上架弹窗，读取环境变量 wms_asn_code…`, 'info', taskId)
  try {
    const res = await wmsApi.getVariable(currentEnv.value.configId, 'wms_asn_code')
    const code = res.data?.varValue || ''
    if (code) {
      putawayForm.orderCode = code
      addLog(`已读取 wms_asn_code = ${code}`, 'muted', taskId)
    } else {
      addLog(`环境变量 wms_asn_code 为空，请先创建入库单`, 'muted', taskId)
    }
  } catch {
    addLog(`读取 wms_asn_code 失败，请手动输入`, 'muted', taskId)
  }
}

const submitPutaway = async () => {
  const orderCode = putawayForm.orderCode.trim()
  if (!orderCode) {
    ElMessage.warning('请输入收货通知单号')
    return
  }

  putawayLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`RF上架开始，调用 /wms/inbound-putaway，入参: ${JSON.stringify({ orderCode })}`, 'info', taskId)

  try {
    const res = await wmsApi.inboundPutaway(currentEnv.value.configId, { orderCode })
    const backendLogs = res.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`RF上架成功: ${res.message}`, 'success', taskId)
    ElMessage.success(res.message || 'RF上架成功')
    putawayVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`RF上架失败: ${msg}`, 'error', taskId)
    ElMessage.error(`RF上架失败: ${msg}`)
  }
  putawayLoading.value = false
}

// ===== 一键入库弹窗 =====
const oneClickVisible = ref(false)
const oneClickLoading = ref(false)

const openOneClickDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  oneClickVisible.value = true
  addLog(`打开一键入库弹窗（${currentEnv.value.name}）`, 'info')
}

const submitOneClickInbound = async (orderCodes) => {
  if (!orderCodes || orderCodes.length === 0) {
    ElMessage.warning('请输入至少一个收货通知单号')
    return
  }

  oneClickLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`一键入库开始，共 ${orderCodes.length} 个单据号: ${orderCodes.join(', ')}`, 'info', taskId)

  try {
    const res = await wmsApi.oneClickInbound(currentEnv.value.configId, { orderCodes })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))

    // 逐单结果
    ;(d.results || []).forEach(r => {
      if (r.success) {
        addLog(`✔ ${r.orderCode} 一键入库成功`, 'success', taskId)
      } else {
        addLog(`✘ ${r.orderCode} 一键入库失败: ${r.message}`, 'danger', taskId)
      }
    })

    if (d.failCount > 0) {
      addLog(`${res.message}`, d.successCount > 0 ? 'info' : 'error', taskId)
      ElMessage.warning(res.message || '部分单据一键入库失败')
    } else {
      addLog(`${res.message}`, 'success', taskId)
      ElMessage.success(res.message || '一键入库成功')
      oneClickVisible.value = false
    }
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`一键入库失败: ${msg}`, 'error', taskId)
    ElMessage.error(`一键入库失败: ${msg}`)
  }
  oneClickLoading.value = false
}

// ===== 查询入库单弹窗 =====
const queryAsnVisible = ref(false)
const queryAsnLoading = ref(false)
const queryAsnResults = ref([])
const queryAsnHitCount = computed(() => queryAsnResults.value.filter(r => r.found).length)

// 单据状态标签颜色：0待收货 1已收货 2已完成 3已取消
const asnStatusTagType = (status) => ({
  0: 'warning',
  1: 'success',
  2: 'primary',
  3: 'info',
}[status] || 'info')

const openQueryAsnDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  queryAsnResults.value = []
  queryAsnVisible.value = true
  addLog(`打开查询入库单弹窗（${currentEnv.value.name}）`, 'info')
}

const submitQueryAsn = async (orderCodes) => {
  if (!orderCodes || orderCodes.length === 0) {
    ElMessage.warning('请输入至少一个收货通知单号')
    return
  }

  queryAsnLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`查询入库单开始，共 ${orderCodes.length} 个单据号，循环调用 /asn/pagelist`, 'info', taskId)

  try {
    const res = await wmsApi.queryAsnBatch(currentEnv.value.configId, { orderCodes })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    queryAsnResults.value = d.items || []
    addLog(`${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '查询完成')
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`查询入库单失败: ${msg}`, 'error', taskId)
    ElMessage.error(`查询失败: ${msg}`)
  }
  queryAsnLoading.value = false
}

// ===== 一键出库弹窗 =====
const oneClickOutVisible = ref(false)
const oneClickOutLoading = ref(false)

const openOneClickOutboundDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  oneClickOutVisible.value = true
  addLog(`打开一键出库弹窗（${currentEnv.value.name}）`, 'info')
}

const submitOneClickOutbound = async (orderCodes) => {
  if (!orderCodes || orderCodes.length === 0) {
    ElMessage.warning('请输入至少一个发货通知单号')
    return
  }

  oneClickOutLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`一键出库开始，共 ${orderCodes.length} 个单据号: ${orderCodes.join(', ')}`, 'info', taskId)

  try {
    const res = await wmsApi.oneClickOutbound(currentEnv.value.configId, { orderCodes })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))

    ;(d.results || []).forEach(r => {
      if (r.success) {
        addLog(`✔ ${r.orderCode} 一键出库成功`, 'success', taskId)
      } else {
        addLog(`✘ ${r.orderCode} 一键出库失败: ${r.message}`, 'danger', taskId)
      }
    })

    if (d.failCount > 0) {
      addLog(`${res.message}`, d.successCount > 0 ? 'info' : 'error', taskId)
      ElMessage.warning(res.message || '部分单据一键出库失败')
    } else {
      addLog(`${res.message}`, 'success', taskId)
      ElMessage.success(res.message || '一键出库成功')
      oneClickOutVisible.value = false
    }
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    const backendLogs = e.response?.data?.data?.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    addLog(`一键出库失败: ${msg}`, 'error', taskId)
    ElMessage.error(`一键出库失败: ${msg}`)
  }
  oneClickOutLoading.value = false
}

// ===== 查询出库单弹窗 =====
const queryPickTicketVisible = ref(false)
const queryPickTicketLoading = ref(false)
const queryPickTicketResults = ref([])
const queryPickTicketHitCount = computed(() => queryPickTicketResults.value.filter(r => r.found).length)

// 发货通知单状态标签颜色
const pickTicketStatusTagType = (status) => ({
  0: 'info', 1: 'warning', 2: 'warning', 3: 'danger', 4: 'primary',
  5: 'success', 6: 'success', 7: 'success', 8: 'success', 9: 'success',
  10: 'success', 11: 'info',
}[status] || 'info')

// 通用状态文本渲染：bool→是/否，null/空→—，其他→原值
const renderStatusText = (v) => {
  if (v === null || v === undefined || v === '') return '—'
  if (v === true || v === 1 || v === 'true') return '是'
  if (v === false || v === 0 || v === 'false') return '否'
  return String(v)
}

const openQueryPickTicketDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  queryPickTicketResults.value = []
  queryPickTicketVisible.value = true
  addLog(`打开查询出库单弹窗（${currentEnv.value.name}）`, 'info')
}

const submitQueryPickTicket = async (orderCodes) => {
  if (!orderCodes || orderCodes.length === 0) {
    ElMessage.warning('请输入至少一个发货通知单号')
    return
  }

  queryPickTicketLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`查询出库单开始，共 ${orderCodes.length} 个单据号，循环调用 /pickTicket/pagelist`, 'info', taskId)

  try {
    const res = await wmsApi.queryPickTicketBatch(currentEnv.value.configId, { orderCodes })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    queryPickTicketResults.value = d.items || []
    addLog(`${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '查询完成')
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`查询出库单失败: ${msg}`, 'error', taskId)
    ElMessage.error(`查询失败: ${msg}`)
  }
  queryPickTicketLoading.value = false
}

// ===== 导入库存弹窗 =====
const importInvVisible = ref(false)
const importInvLoading = ref(false)

const openImportInvDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  importInvVisible.value = true
  addLog(`打开导入库存弹窗（${currentEnv.value.name}）`, 'info')
}

const submitImportInventory = async (items) => {
  if (!items || items.length === 0) {
    ElMessage.warning('请至少填写一条明细')
    return
  }

  const payload = {
    data: items.map(d => ({
      itemCode: d.itemCode,
      locationCode: d.locationCode,
      qty: d.qty,
      inventoryStatus: 0,
      erpCode: d.erpCode,
      deliveryBill: '',
      totalWeight: 1,
      remark: '',
    })),
    createdCode: '',
    creator: '',
  }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`导入库存提交：明细 ${items.length} 条，调用 /inventory/batchProcessingImportData`, 'info', taskId)
  items.forEach((d, i) => {
    addLog(`明细${i + 1}: 物料编码=${d.itemCode}, 数量=${d.qty}, 库位=${d.locationCode}, 逻辑仓位=${d.erpCode}`, 'muted', taskId)
  })

  importInvLoading.value = true
  try {
    const res = await wmsApi.importInventory(currentEnv.value.configId, payload)
    addLog(`导入库存成功: ${res.message || 'ok'}`, 'success', taskId)
    ElMessage.success('导入成功')
    importInvVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`导入库存失败: ${msg}`, 'error', taskId)
    ElMessage.error(`导入失败: ${msg}`)
  }
  importInvLoading.value = false
}

// ===== 导入SAP库存弹窗（OMS特服系统） =====
const importSapVisible = ref(false)
const importSapLoading = ref(false)

const openImportSapDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  importSapVisible.value = true
  addLog(`打开导入SAP库存弹窗（${currentEnv.value.name}）`, 'info')
}

const submitImportSapInventory = async (items) => {
  if (!items || items.length === 0) {
    ElMessage.warning('请至少填写一条明细')
    return
  }

  const payload = { data: items }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`导入SAP库存提交：明细 ${items.length} 条，调用 ESB /ESB_SAP_031`, 'info', taskId)
  items.forEach((d, i) => {
    addLog(`明细${i + 1}: 物料编码=${d.material}, 数量=${d.entryQnt}, 公司编码=${d.plant}, 逻辑仓位=${d.zlgort}`, 'muted', taskId)
  })

  importSapLoading.value = true
  try {
    const res = await omsApi.importSapInventory(currentEnv.value.configId, payload)
    addLog(`导入SAP库存成功: ${res.message || 'ok'}`, 'success', taskId)
    ElMessage.success('导入SAP库存成功')
    importSapVisible.value = false
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`导入SAP库存失败: ${msg}`, 'error', taskId)
    ElMessage.error(`导入SAP库存失败: ${msg}`)
  }
  importSapLoading.value = false
}

// ===== 查询SAP可用量弹窗（OMS特服系统） =====
const querySapVisible = ref(false)
const querySapLoading = ref(false)
const querySapResults = ref([])

const openQuerySapDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  querySapResults.value = []
  querySapVisible.value = true
  addLog(`打开查询SAP可用量弹窗（${currentEnv.value.name}）`, 'info')
}

const submitQuerySapAvailable = async (items) => {
  if (!items || items.length === 0) {
    ElMessage.warning('请至少填写一条明细')
    return
  }

  const payload = { data: items }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`查询SAP可用量提交：明细 ${items.length} 条，调用 ESB /ESB_SAP_046`, 'info', taskId)
  items.forEach((d, i) => {
    addLog(`明细${i + 1}: 物料编码=${d.material}, 订单类型=${d.docTyp}, 公司编码=${d.plant}`, 'muted', taskId)
  })

  querySapLoading.value = true
  try {
    const res = await omsApi.querySapAvailable(currentEnv.value.configId, payload)
    const rows = res.data?.rows || []
    querySapResults.value = rows
    addLog(`查询SAP可用量成功: ${res.message}`, 'success', taskId)
    ElMessage.success(`查询成功，返回 ${rows.length} 条`)
    rows.forEach((d, i) => {
      addLog(`结果${i + 1}: 公司编码=${d.plant}, 订单类型=${d.docTyp}, 物料编码=${d.material}, 可用量=${d.avaQty}, 良品库存量=${d.zlpsl}, 逻辑仓编码=${d.lgort}`, 'muted', taskId)
    })
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`查询SAP可用量失败: ${msg}`, 'error', taskId)
    ElMessage.error(`查询SAP可用量失败: ${msg}`)
  }
  querySapLoading.value = false
}

// ===== 转销售订单弹窗（OMS特服系统） =====
const transferOrderVisible = ref(false)
const transferOrderLoading = ref(false)
const transferOrderForm = reactive({ billNo: '', region: '东莞' })
const auditSalesOrderVisible = ref(false)
const auditSalesOrderLoading = ref(false)
const auditSalesOrderNo = ref('')
const auditDeliveryNoticeVisible = ref(false)
const auditDeliveryNoticeLoading = ref(false)
const auditDeliveryNoticeNo = ref('')

const openTransferOrderDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  transferOrderForm.billNo = ''
  transferOrderForm.region = '东莞'
  transferOrderVisible.value = true
  addLog(`打开转销售订单弹窗（${currentEnv.value.name}）`, 'info')
}

const submitTransferOrder = async () => {
  const billNo = (transferOrderForm.billNo || '').trim()
  if (!billNo) {
    ElMessage.warning('请输入报价单号')
    return
  }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`转销售订单 入参：${JSON.stringify({ billNo, region: transferOrderForm.region })}`, 'info', taskId)

  transferOrderLoading.value = true
  try {
    const res = await omsApi.transferOrder(currentEnv.value.configId, {
      billNo,
      region: transferOrderForm.region,
    })
    const orderNo = normalizeOrderNo(res.data?.orderNo || '')
    if (orderNo) {
      localStorage.setItem('oms_last_sales_order_no', orderNo)
      addLog(`转销售订单 响应：${JSON.stringify({ orderNo })}`, 'success', taskId)
      ElMessage.success(`转销售订单成功: ${orderNo}`)
      transferOrderVisible.value = false
    } else {
      addLog(`转销售订单 响应：${res.message || '未获取到订单号'}`, 'error', taskId)
      ElMessage.error(res.message || '转销售订单失败')
    }
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`转销售订单 响应：${msg}`, 'error', taskId)
    ElMessage.error(`转销售订单失败：${msg}`)
  }
  transferOrderLoading.value = false
}

// 提取纯单据号，去除“订单号：YHDSO-xxx”之类的中文前缀
const normalizeOrderNo = (v) => {
  const text = String(v || '').trim()
  if (!text) return ''
  const m = text.match(/[A-Za-z]{2,}-[0-9]{6,}[0-9A-Za-z-]*/)
  return m ? m[0] : text.replace(/^.*?订单号[:：]\s*/, '').trim()
}

// ===== 复制报价单弹窗（OMS特服系统，功能待接入） =====
const copyQuotationVisible = ref(false)
const copyQuotationForm = reactive({ billNo: '' })

const openCopyQuotationDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  copyQuotationForm.billNo = ''
  copyQuotationVisible.value = true
  addLog(`打开复制报价单弹窗（${currentEnv.value.name}）`, 'info')
}

const submitCopyQuotation = () => {
  const billNo = (copyQuotationForm.billNo || '').trim()
  if (!billNo) {
    ElMessage.warning('请输入报价单号')
    return
  }
  addLog(`复制报价单 入参：${JSON.stringify({ billNo })}（功能待接入）`, 'info', `TASK-${Date.now().toString().slice(-4)}`)
  ElMessage.info('复制报价单功能待接入，敬请期待')
  copyQuotationVisible.value = false
}

const openAuditSalesOrderDialog = () => {
  // 读取本地暂存单号时同步清洗，避免历史脏数据（如“订单号：YHDSO-xxx”）带入输入框
  const lastNo = normalizeOrderNo(localStorage.getItem('oms_last_sales_order_no'))
  if (lastNo) localStorage.setItem('oms_last_sales_order_no', lastNo)
  auditSalesOrderNo.value = lastNo
  auditSalesOrderVisible.value = true
  addLog('打开审核销售订单弹窗', 'info')
}

const submitAuditSalesOrder = async () => {
  const orderNo = normalizeOrderNo(auditSalesOrderNo.value)
  auditSalesOrderNo.value = orderNo
  localStorage.setItem('oms_last_sales_order_no', orderNo)
  if (!orderNo) {
    ElMessage.warning('请输入销售订单号')
    return
  }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  auditSalesOrderLoading.value = true
  addLog(`审核销售订单 入参：${JSON.stringify({ orderNo })}`, 'info', taskId)
  try {
    const res = await omsApi.auditSalesOrder(currentEnv.value.configId, orderNo)
    addLog(`审核销售订单 响应：${res.message || `销售订单：${orderNo}，审核成功`}`, 'success', taskId)
    ElMessage.success(`销售订单：${orderNo}，审核成功`)
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`审核销售订单 响应：${msg}`, 'error', taskId)
    ElMessage.error(`审核销售订单失败：${msg}`)
  } finally {
    auditSalesOrderLoading.value = false
  }
}

const openAuditDeliveryNoticeDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  const lastNo = normalizeOrderNo(localStorage.getItem('oms_last_sales_order_no'))
  if (lastNo) localStorage.setItem('oms_last_sales_order_no', lastNo)
  auditDeliveryNoticeNo.value = lastNo
  auditDeliveryNoticeVisible.value = true
  addLog('打开审核发货单弹窗', 'info')
}

const submitAuditDeliveryNotice = async () => {
  const orderNo = normalizeOrderNo(auditDeliveryNoticeNo.value)
  auditDeliveryNoticeNo.value = orderNo
  localStorage.setItem('oms_last_sales_order_no', orderNo)
  if (!orderNo) {
    ElMessage.warning('请输入销售订单号')
    return
  }

  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  auditDeliveryNoticeLoading.value = true
  addLog(`审核发货单 入参：${JSON.stringify({ orderNo })}`, 'info', taskId)
  try {
    const res = await omsApi.auditDeliveryNotice(currentEnv.value.configId, orderNo)
    addLog(`审核发货单 响应：${res.message || `销售订单：${orderNo}，发货单审核成功`}`, 'success', taskId)
    ElMessage.success(res.message || `销售订单：${orderNo}，发货单审核成功`)
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`审核发货单 响应：${msg}`, 'error', taskId)
    ElMessage.error(`审核发货单失败：${msg}`)
  } finally {
    auditDeliveryNoticeLoading.value = false
  }
}

// ===== 库存查询弹窗 =====
const queryInvVisible = ref(false)
const queryInvLoading = ref(false)
const queryInvResults = ref([])
const queryInvHitCount = computed(() => queryInvResults.value.filter(r => r.found).length)

// 库存状态映射：0-合格 1-待质检 2-待内包 3-待判定 4-返修品 5-不良品 6-待调整
const INV_STATUS_MAP = {
  0: { name: '合格', tag: 'success' },
  1: { name: '待质检', tag: 'warning' },
  2: { name: '待内包', tag: 'warning' },
  3: { name: '待判定', tag: 'danger' },
  4: { name: '返修品', tag: 'danger' },
  5: { name: '不良品', tag: 'danger' },
  6: { name: '待调整', tag: 'info' },
}
const invStatusName = (s) => INV_STATUS_MAP[s]?.name || `未知(${s})`
const invStatusTagType = (s) => INV_STATUS_MAP[s]?.tag || 'info'

const openQueryInvDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法操作')
    return
  }
  queryInvResults.value = []
  queryInvVisible.value = true
  addLog(`打开库存查询弹窗（${currentEnv.value.name}）`, 'info')
}

const submitQueryInventory = async (itemCodes) => {
  if (!itemCodes || itemCodes.length === 0) {
    ElMessage.warning('请输入至少一个物料编码')
    return
  }

  queryInvLoading.value = true
  const taskId = `TASK-${Date.now().toString().slice(-4)}`
  addLog(`库存查询开始，共 ${itemCodes.length} 个物料编码，循环调用 /inventory/pagelist`, 'info', taskId)

  try {
    const res = await wmsApi.queryInventoryBatch(currentEnv.value.configId, { itemCodes })
    const d = res.data || {}
    const backendLogs = d.logs || []
    backendLogs.forEach(line => addLog(line, 'muted', taskId))
    queryInvResults.value = d.items || []
    addLog(`${res.message}`, 'success', taskId)
    ElMessage.success(res.message || '查询完成')
  } catch (e) {
    const msg = e.response?.data?.message || e.message || '网络异常'
    addLog(`库存查询失败: ${msg}`, 'error', taskId)
    ElMessage.error(`查询失败: ${msg}`)
  }
  queryInvLoading.value = false
}

const handleAction = async (action) => {
  if (action.disabled) return

  // 新增入库单（仅东莞型材环境接入）
  if (action.name === '新增入库单' && activeEnv.value === 'dg-xc') {
    openInboundDialog()
    return
  }

  // 新增发货单（仅东莞型材环境接入）
  if (action.name === '新增发货单' && activeEnv.value === 'dg-xc') {
    openPickTicketDialog()
    return
  }

  // 自动分配（仅东莞型材环境接入）
  if (action.name === '自动分配' && activeEnv.value === 'dg-xc') {
    openAutoAllocateDialog()
    return
  }

  // 创建拣货单（仅东莞型材环境接入）
  if (action.name === '创建拣货单' && activeEnv.value === 'dg-xc') {
    openPickTaskDialog()
    return
  }

  // 打印拣货单（仅东莞型材环境接入）
  if (action.name === '打印拣货单' && activeEnv.value === 'dg-xc') {
    openPrintPickTaskDialog()
    return
  }

  // 打印标签（仅东莞型材环境接入）
  if (action.name === '打印标签' && activeEnv.value === 'dg-xc') {
    openPrintLabelDialog()
    return
  }

  // RF拣货（仅东莞型材环境接入）
  if (action.name === 'RF拣货' && activeEnv.value === 'dg-xc') {
    openRfPickDialog()
    return
  }

  // 出货质检（仅东莞型材环境接入）
  if (action.name === '出货质检' && activeEnv.value === 'dg-xc') {
    openQcCheckDialog()
    return
  }

  // 分配承运商（仅东莞型材环境接入）
  if (action.name === '分配承运商' && activeEnv.value === 'dg-xc') {
    openCarrierDialog()
    return
  }

  // 复核包装（仅东莞型材环境接入）
  if (action.name === '复核包装' && activeEnv.value === 'dg-xc') {
    openRecheckDialog()
    return
  }

  // 发运交接（仅东莞型材环境接入）
  if (action.name === '发运交接' && activeEnv.value === 'dg-xc') {
    openHandoverDialog()
    return
  }

  // 一键出库（仅东莞型材环境接入）
  if (action.name === '一键出库' && activeEnv.value === 'dg-xc') {
    openOneClickOutboundDialog()
    return
  }

  // 查询出库单（仅东莞型材环境接入）
  if (action.name === '查询出库单' && activeEnv.value === 'dg-xc') {
    openQueryPickTicketDialog()
    return
  }

  // 整单收货（仅东莞型材环境接入）
  if (action.name === '整单收货' && activeEnv.value === 'dg-xc') {
    openReceivingDialog()
    return
  }

  // 入库质检（仅东莞型材环境接入）
  if (action.name === '入库质检' && activeEnv.value === 'dg-xc') {
    openQcDialog()
    return
  }

  // 入库内包（仅东莞型材环境接入）
  if (action.name === '入库内包' && activeEnv.value === 'dg-xc') {
    openPackageDialog()
    return
  }

  // 一键入库（仅东莞型材环境接入）
  if (action.name === '一键入库' && activeEnv.value === 'dg-xc') {
    openOneClickDialog()
    return
  }

  // RF上架（仅东莞型材环境接入）
  if (action.name === 'RF上架' && activeEnv.value === 'dg-xc') {
    openPutawayDialog()
    return
  }

  // 查询入库单（仅东莞型材环境接入）
  if (action.name === '查询入库单' && activeEnv.value === 'dg-xc') {
    openQueryAsnDialog()
    return
  }

  // 导入库存（仅东莞型材环境接入）
  if (action.name === '导入库存' && activeEnv.value === 'dg-xc') {
    openImportInvDialog()
    return
  }

  // 导入SAP库存（仅OMS特服系统接入）
  if (action.name === '导入SAP库存' && props.category === 'OMS') {
    openImportSapDialog()
    return
  }

  // 查询SAP可用量（仅OMS特服系统接入）
  if (action.name === '查询SAP可用量' && props.category === 'OMS') {
    openQuerySapDialog()
    return
  }

  // 转销售订单（仅OMS特服系统接入）
  if (action.name === '转销售订单' && props.category === 'OMS') {
    openTransferOrderDialog()
    return
  }

  // 复制报价单（仅OMS特服系统接入，功能待接入）
  if (action.name === '复制报价单' && props.category === 'OMS') {
    openCopyQuotationDialog()
    return
  }

  if (action.name === '审核销售订单' && props.category === 'OMS') {
    openAuditSalesOrderDialog()
    return
  }

  if (action.name === '审核发货单' && props.category === 'OMS') {
    openAuditDeliveryNoticeDialog()
    return
  }

  // 库存查询（仅东莞型材环境接入）
  if (action.name === '库存查询' && activeEnv.value === 'dg-xc') {
    openQueryInvDialog()
    return
  }

  // 获取Token（WMS / OMS 分流）
  if (action.name === '获取Token') {
    if (!currentEnv.value.configId) {
      ElMessage.warning('当前环境无配置ID，无法获取Token')
      return
    }
    const isOms = props.category === 'OMS'
    const taskId = `TASK-${Date.now().toString().slice(-4)}`
    addLog(`获取Token中…（${currentEnv.value.name}）`, 'info', taskId)
    try {
      const res = isOms
        ? await omsApi.getToken(currentEnv.value.configId)
        : await wmsApi.getToken(currentEnv.value.configId)
      const d = res.data || {}
      if (d.success !== false && d.token) {
        ElMessage.success('获取Token成功')
        if (isOms) {
          addLog(`获取Token成功: token=${d.token.slice(0,12)}…, type=${d.tokenType}, expiresIn=${d.expiresIn}s`, 'success', taskId)
          addLog(`已写入环境变量 oms_token，后续接口可直接使用`, 'muted', taskId)
        } else {
          addLog(`获取Token成功: token=${d.token.slice(0,12)}…, expire=${d.expire}s, type=${d.tokenType}, group=${d.groupCode}, warehouse=${d.warehouseCode}`, 'success', taskId)
          if (d.saved) {
            addLog(`已写入环境变量 wms_token，后续接口可直接使用`, 'muted', taskId)
          }
        }
      } else {
        ElMessage.error(res.message || '获取Token失败')
        addLog(`获取Token失败: ${res.message}`, 'error', taskId)
      }
    } catch (e) {
      const msg = e.response?.data?.message || e.message || '网络异常'
      ElMessage.error(`获取Token失败: ${msg}`)
      addLog(`获取Token失败: ${msg}`, 'error', taskId)
    }
    return
  }

  // 获取销管Token（仅OMS）
  if (action.name === '获取销管Token' && props.category === 'OMS') {
    if (!currentEnv.value.configId) {
      ElMessage.warning('当前环境无配置ID，无法获取Token')
      return
    }
    const taskId = `TASK-${Date.now().toString().slice(-4)}`
    addLog(`获取销管Token中…（${currentEnv.value.name}）`, 'info', taskId)
    try {
      const res = await omsApi.getSalesToken(currentEnv.value.configId)
      const token = res.data?.token || ''
      if (token) {
        ElMessage.success('获取销管Token成功')
        addLog(`获取销管Token成功: token=${token.slice(0, 12)}…`, 'success', taskId)
        addLog(`已写入环境变量 sales_token，转销售订单将自动刷新`, 'muted', taskId)
      } else {
        ElMessage.error(res.message || '获取销管Token失败')
        addLog(`获取销管Token失败: ${res.message}`, 'error', taskId)
      }
    } catch (e) {
      const msg = e.response?.data?.message || e.message || '网络异常'
      ElMessage.error(`获取销管Token失败: ${msg}`)
      addLog(`获取销管Token失败: ${msg}`, 'error', taskId)
    }
    return
  }

  // WMS登录
  if (action.name === 'WMS登录') {
    if (!currentEnv.value.configId) {
      ElMessage.warning('当前环境无配置ID，无法登录')
      return
    }
    const taskId = `TASK-${Date.now().toString().slice(-4)}`
    addLog(`WMS登录中…（${currentEnv.value.name}）`, 'info', taskId)
    try {
      const res = await wmsApi.login(currentEnv.value.configId)
      if (res.data?.success) {
        const user = res.data.user || {}
        ElMessage.success(`WMS登录成功: ${user.name || user.loginName || 'admin'}`)
        addLog(`WMS登录成功: 用户=${user.loginName}, 状态=${user.status}`, 'success', taskId)
      } else {
        ElMessage.error(res.message || 'WMS登录失败')
        addLog(`WMS登录失败: ${res.message}`, 'error', taskId)
      }
    } catch (e) {
      const msg = e.response?.data?.message || e.message || '网络异常'
      ElMessage.error(`WMS登录失败: ${msg}`)
      addLog(`WMS登录失败: ${msg}`, 'error', taskId)
    }
    return
  }

  // 其他操作（待接入）
  ElMessage.info(`「${action.name}」功能开发中，敬请期待`)
  addLog(`${action.name} 执行中…（功能待接入）`, 'info', `TASK-${Date.now().toString().slice(-4)}`)
}

// ===== 环境变量管理 =====
const envVarVisible = ref(false)
const envVarList = ref([])
const envVarLoading = ref(false)
const envVarPage = ref(1)
const envVarSize = ref(20)
const envVarTotal = ref(0)
const envVarFormVisible = ref(false)
const envVarFormLoading = ref(false)
const envVarForm = reactive({
  id: null,
  var_key: '',
  var_value: '',
  var_type: 'string',
  category: 'custom',
  description: '',
})

const openEnvVarDialog = () => {
  if (!currentEnv.value.configId) {
    ElMessage.warning('当前环境无配置ID，无法管理变量')
    return
  }
  envVarVisible.value = true
  envVarPage.value = 1
  loadEnvVars()
}

const loadEnvVars = async () => {
  if (!currentEnv.value.configId) return
  envVarLoading.value = true
  try {
    const res = await envConfigApi.listVariables(currentEnv.value.configId, {
      page: envVarPage.value,
      size: envVarSize.value,
    })
    const d = res.data || {}
    envVarList.value = d.items || []
    envVarTotal.value = d.total || 0
  } catch (e) {
    ElMessage.error('加载环境变量失败')
  }
  envVarLoading.value = false
}

const openEnvVarForm = (row) => {
  if (row) {
    envVarForm.id = row.id
    envVarForm.var_key = row.var_key
    envVarForm.var_value = row.is_encrypted ? '' : row.var_value
    envVarForm.var_type = row.var_type || 'string'
    envVarForm.category = row.category || 'custom'
    envVarForm.description = row.description || ''
  } else {
    envVarForm.id = null
    envVarForm.var_key = ''
    envVarForm.var_value = ''
    envVarForm.var_type = 'string'
    envVarForm.category = 'custom'
    envVarForm.description = ''
  }
  envVarFormVisible.value = true
}

const submitEnvVarForm = async () => {
  if (!envVarForm.var_key.trim() || !envVarForm.var_value.trim()) {
    ElMessage.warning('变量名和变量值不能为空')
    return
  }
  envVarFormLoading.value = true
  try {
    const payload = {
      var_key: envVarForm.var_key.trim(),
      var_value: envVarForm.var_value,
      var_type: envVarForm.var_type,
      category: envVarForm.category,
      description: envVarForm.description || null,
    }
    if (envVarForm.id) {
      await envConfigApi.updateVariable(envVarForm.id, payload)
      addLog(`环境变量已更新: ${payload.var_key}`, 'success')
    } else {
      await envConfigApi.createVariable(currentEnv.value.configId, payload)
      addLog(`环境变量已新增: ${payload.var_key}`, 'success')
    }
    ElMessage.success(envVarForm.id ? '更新成功' : '创建成功')
    envVarFormVisible.value = false
    loadEnvVars()
  } catch (e) {
    const msg = e.response?.data?.detail || e.message || '网络异常'
    ElMessage.error(`保存失败: ${msg}`)
  }
  envVarFormLoading.value = false
}

const deleteEnvVar = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除变量「${row.var_key}」？`, '提示', { type: 'warning' })
  } catch { return }
  try {
    await envConfigApi.deleteVariable(row.id)
    addLog(`环境变量已删除: ${row.var_key}`, 'success')
    ElMessage.success('删除成功')
    loadEnvVars()
  } catch (e) {
    ElMessage.error('删除失败')
  }
}

onMounted(() => {
  loadEnvironments()
  loadLogs()
})
</script>

<style scoped>
/* ===== 环境切换卡片 ===== */
.env-switcher {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 14px;
  margin-bottom: 18px;
  align-items: stretch;
}

.env-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 18px;
  background: var(--bg-card);
  border: 1.5px solid var(--border-color);
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.25s ease;
  overflow: hidden;
}

.env-card:hover {
  border-color: #a0cfff;
  box-shadow: var(--shadow-hover);
  transform: translateY(-2px);
}

.env-card.active {
  border-color: var(--primary-color);
  box-shadow: 0 4px 16px rgba(64, 158, 255, 0.25);
}

.env-card.active::after {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  width: 100%;
  height: 3px;
  background: var(--primary-color);
}

.env-card.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.env-card.disabled:hover {
  border-color: var(--border-color);
  box-shadow: none;
  transform: none;
}

.env-card-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.env-card-info {
  flex: 1;
  min-width: 0;
}

.env-card-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
}

.env-card-site {
  display: flex;
  align-items: center;
  gap: 3px;
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 3px;
}

.env-card-check {
  position: absolute;
  top: 0;
  right: 0;
  background: var(--primary-color);
  border-bottom-left-radius: 10px;
  padding: 2px 2px 4px 4px;
}

/* ===== 工具栏 ===== */
.wb-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.wb-toolbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.wb-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
  position: relative;
  padding-left: 12px;
}

.wb-title::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 4px;
  height: 16px;
  background: var(--primary-color);
  border-radius: 2px;
}

.wb-toolbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.conn-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-regular);
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 14px;
  padding: 4px 12px;
}

.env-type-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 30px;
  padding: 0 12px;
  font-size: 13px;
  color: var(--text-regular);
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 15px;
  cursor: pointer;
  transition: all 0.25s ease;
}
.env-type-btn:hover {
  border-color: #409eff;
  color: #409eff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.15);
}
.env-type-btn-arrow {
  color: #c0c4cc;
  transition: color 0.25s ease;
}
.env-type-btn:hover .env-type-btn-arrow {
  color: #409eff;
}

.conn-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--success-color);
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.15);
}

/* ===== 主体布局：上方查询+操作同行，下方日志通栏 ===== */
.wb-body {
  display: flex;
  flex-direction: column;
}

.wb-top {
  display: grid;
  grid-template-columns: 360px 1fr;
  align-items: stretch;
}

.wb-card {
  border-radius: var(--radius-base);
}

.wb-card :deep(.el-card__header) {
  padding: 12px 16px;
}

.wb-card :deep(.el-card__body) {
  padding: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.header-tip {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-secondary);
}

.header-action {
  margin-left: auto;
}

/* ===== 作业查询卡片：与右侧分组等高，结果区自动填满 ===== */
.query-card {
  display: flex;
  flex-direction: column;
  margin-right: 20px;
}

.query-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
}

/* ===== 查询结果 ===== */
.query-result {
  flex: 1;
  margin-top: 14px;
  min-height: 140px;
  overflow-y: auto;
  border: 1px dashed var(--border-color);
  border-radius: var(--radius-small);
  padding: 8px;
  background: #fafbfc;
}

.result-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 8px;
  border-radius: 4px;
  font-size: 13px;
}

.result-item:hover {
  background: #f0f5ff;
}

.result-time {
  color: var(--text-secondary);
  font-size: 12px;
  white-space: nowrap;
}

.result-no {
  color: var(--text-primary);
  font-weight: 500;
}

.result-type {
  margin-left: auto;
  color: var(--text-secondary);
  font-size: 12px;
}

/* ===== 环境变量管理弹窗 ===== */
.env-var-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.env-var-hint {
  color: var(--text-secondary, #909399);
  font-size: 13px;
}
.env-var-secret {
  color: #c0c4cc;
  font-style: italic;
}
.env-var-pager {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}

/* ===== 底部日志区：与上方卡片横向分隔线 ===== */
.wb-log-wrap {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid var(--border-color);
}

.log-list {
  height: 200px;
  overflow-y: auto;
  background: #fafbfc;
  border-radius: var(--radius-small);
  padding: 10px 12px;
}

.log-line {
  font-size: 12.5px;
  line-height: 1.9;
  color: var(--text-regular);
  word-break: break-all;
}

.log-line.success { color: var(--success-color); }
.log-line.danger { color: var(--danger-color); }
.log-line.muted { color: var(--text-secondary); }

.log-time {
  color: var(--text-secondary);
  margin-right: 4px;
}

.log-task {
  color: var(--primary-color);
  margin-right: 4px;
}

/* ===== 操作分组：4列并排，组内按钮竖向排列，左侧竖向分隔线 ===== */
.wb-main {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  align-items: stretch;
  padding-left: 20px;
  border-left: 1px solid var(--border-color);
}

.group-card {
  display: flex;
  flex-direction: column;
}

.group-card :deep(.el-card__body) {
  flex: 1;
  padding: 12px;
}

.group-card :deep(.el-card__header) {
  padding: 10px 12px;
}

.group-bar {
  width: 3px;
  height: 14px;
  border-radius: 2px;
}

.group-count {
  margin-left: auto;
  color: var(--text-secondary);
}

.action-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}

/* 两列垂直按钮栈布局（型材出库等） */
.action-grid--cols {
  grid-template-columns: 1fr 1fr;
  gap: 8px 12px;
}
.action-grid--cols .action-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.action-btn {
  margin: 0 !important;
  width: 100%;
  height: 36px;
  border-radius: 6px;
  font-size: 13px;
  padding: 0 10px;
  transition: all 0.2s ease;
}

.action-btn:not(:disabled):hover {
  transform: translateX(2px);
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.18);
}

/* ===== 响应式 ===== */
@media (max-width: 1500px) {
  .wb-top {
    grid-template-columns: 320px 1fr;
  }
}

/* 1100px 以上稳定保持 4 列竖排 */
@media (max-width: 1100px) {
  .wb-main {
    grid-template-columns: repeat(2, 1fr);
  }
}

/* 窄屏：查询区与操作区上下堆叠，竖向分隔线转为横向 */
@media (max-width: 1000px) {
  .env-switcher {
    grid-template-columns: repeat(2, 1fr);
  }
  .wb-top {
    grid-template-columns: 1fr;
  }
  .query-card {
    margin-right: 0;
    margin-bottom: 20px;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--border-color);
  }
  .wb-main {
    padding-left: 0;
    border-left: none;
  }
}

@media (max-width: 768px) {
  .wb-main {
    grid-template-columns: 1fr;
  }
  .env-switcher {
    grid-template-columns: 1fr;
  }
}

/* ===== 新增入库通知单弹窗 ===== */
.inbound-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.inbound-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

.inbound-tip {
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-secondary);
  background: #f4f8ff;
  border-left: 3px solid #409eff;
  border-radius: 4px;
  padding: 10px 14px;
  margin-bottom: 16px;
}

.inbound-billtype-form {
  margin-bottom: 4px;
}

.inbound-billtype-form :deep(.el-form-item) {
  margin-bottom: 14px;
}

.add-detail-btn {
  margin-top: 14px;
  border-radius: 6px;
}

.inbound-table :deep(.el-input__wrapper) {
  padding: 2px 10px;
}

/* ===== 查询入库单结果 ===== */
.asn-result-wrap {
  margin-top: 16px;
  border-top: 1px dashed var(--border-color);
  padding-top: 14px;
}

.asn-result-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 10px;
}

.asn-code-miss {
  color: var(--danger-color);
  text-decoration: line-through;
}

.asn-msg {
  font-size: 12px;
  color: var(--danger-color);
}

.asn-msg-muted {
  font-size: 12px;
  color: var(--text-secondary);
}
</style>
