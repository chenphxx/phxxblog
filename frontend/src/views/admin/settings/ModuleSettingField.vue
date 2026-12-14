<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Delete } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { diaryApi } from '@/api'
import MarkdownView from '@/components/MarkdownView.vue'
import type
{
    ConfigRow,
    DiaryEditorOptions,
    DiaryOptionImpact,
    ModuleSettingSpec,
    ModuleSettingValue,
} from '@/types'
import { EMOJI_OPTIONS } from '@/utils/emojiOptions'
import { rowsOf, textOf } from '@/utils/moduleConfig'
import { countWords } from '@/utils/textStats'

/**
 * @brief 后台 - 模块的一项配置
 *
 * 按配置声明的类型渲染控件: 开关 / 数字 / 单行文本 / 多行文本(带 Markdown 预览) /
 * 行列表 值由页面持有, 这里只做展示与回写
 *
 * 功能的开关在"模块管理"里, 参数在"系统设置"里, 所以本组件属于系统设置页
 */
const props = defineProps<
{
    moduleId?: string
    setting: ModuleSettingSpec
    value: ModuleSettingValue | undefined
    mutationDisabled?: boolean
}>()

const emit = defineEmits<
{
    (e: 'update:value', value: ModuleSettingValue): void
    (e: 'options-updated', options: DiaryEditorOptions): void
}>()

/**
 * 行列表的列名是技术键名(name/url/icon), 后台要给人看
 *
 * 未登记的列名直接显示键名, 因此模块新增一列时不必同时改这里
 */
const COLUMN_LABELS: Record<string, string> =
{
    name: '名称',
    url: '链接(https://...)',
    icon: '图标(选填)',
    text: '状态文案',
    emoji: 'Emoji',
    image_url: '图标 URL(选填)',
    address: '地址',
    note: '备注',
    question: '问题',
}

/** 多行文本是否切到渲染预览(与原先系统设置页的 README 编辑一致) */
const preview = ref(false)
const selectedRows = ref<number[]>([])
const mergeVisible = ref(false)
const merging = ref(false)
const mergeForm = ref({ label: '', emoji: '', note: '' })
const deleteVisible = ref(false)
const deleting = ref(false)
const impactLoadingIndex = ref<number | null>(null)
const deleteTarget = ref<{ kind: 'status' | 'location'; value: string } | null>(null)
const deleteImpact = ref<DiaryOptionImpact | null>(null)

const text = computed(() => textOf(props.value))
const rows = computed(() => rowsOf(props.value))
const words = computed(() => countWords(text.value))
const mergeKind = computed<'status' | 'location' | null>(() =>
{
    if (props.moduleId !== 'diary') return null
    if (props.setting.key === 'status_options') return 'status'
    if (props.setting.key === 'locations') return 'location'
    return null
})
const canMerge = computed(() => mergeKind.value !== null)
const mergeTitle = computed(() => (mergeKind.value === 'location' ? '合并常用地点' : '合并状态选项'))
const mergeLabelField = computed(() => (mergeKind.value === 'location' ? '地点文案' : '状态文案'))
const mergeOptionLabel = computed(() => (mergeKind.value === 'location' ? '地址' : '状态文案'))
const mergeLabelLimit = computed(() => (mergeKind.value === 'location' ? 200 : 20))
const selectedCount = computed(() => selectedRows.value.length)
const mergeButtonDisabled = computed(() => props.mutationDisabled || selectedCount.value < 2)
const optionKeyColumn = computed(() => (mergeKind.value === 'location' ? 'address' : 'text'))
const deleteTitle = computed(() => (deleteTarget.value?.kind === 'location' ? '删除常用地点' : '删除状态选项'))
const deleteAlertTitle = computed(() =>
{
    const count = deleteImpact.value?.affected_entries ?? 0
    return count > 0 ? `将影响 ${count} 条日记` : '没有日记使用该选项'
})
const deleteImpactDescription = computed(() =>
{
    const count = deleteImpact.value?.affected_entries ?? 0
    if (!deleteTarget.value || count === 0)
    {
        return '当前没有日记使用该选项，删除后只会更新选项配置。'
    }
    if (deleteTarget.value.kind === 'location')
    {
        return `删除后将同步清空这 ${count} 条日记中的地点地址与备注，此操作不可恢复。`
    }
    return `删除后将同步从这 ${count} 条日记中移除该状态，此操作不可恢复。`
})
const deleteRemainingCount = computed(() =>
{
    const impact = deleteImpact.value
    if (!impact) return 0
    return Math.max(0, impact.affected_entries - impact.samples.length)
})

watch
(
    () => rows.value.length,
    () =>
    {
        selectedRows.value = selectedRows.value.filter((index) => index < rows.value.length)
    },
)

/** 行列表里某个单元格的值(缺列按空串处理) */
function cellOf(row: ConfigRow, column: string): string
{
    return row[column] ?? ''
}

/** 行列表列名的展示文案 */
function columnLabel(column: string): string
{
    return COLUMN_LABELS[column] ?? column
}

/** 改写某一行的一列; 返回新数组, 让父组件的"未保存"判定能按内容比较 */
function updateCell(index: number, column: string, value: string)
{
    emit
    (
        'update:value',
        rows.value.map((row, i) => (i === index ? { ...row, [column]: value } : row)),
    )
}

/** 在末尾追加一行空数据 */
function addRow()
{
    const columns = props.setting.columns ?? []
    if (!columns.length)
    {
        // 后端没下发列名时说明前后端版本不一致: 直接说出来, 而不是抛一个看不懂的 TypeError
        // (列名由后端模块元数据声明, 见 app/modules/state.py 的 admin_state)
        ElMessage.error('这个配置项没有声明列名, 无法添加行')
        return
    }
    const empty = Object.fromEntries(columns.map((column) => [column, '']))
    emit('update:value', [...rows.value, empty])
}

function isPersistedOptionRow(index: number): boolean
{
    if (!mergeKind.value) return false
    const persisted = rowsOf(props.setting.value)
    return Boolean(persisted[index] && cellOf(persisted[index], optionKeyColumn.value).trim())
}

function isDeleteLocked(index: number): boolean
{
    return Boolean(props.mutationDisabled && isPersistedOptionRow(index))
}

function removeDraftRow(index: number)
{
    emit
    (
        'update:value',
        rows.value.filter((_, i) => i !== index),
    )
    selectedRows.value = []
}

/** 删除一行; 已保存的状态/地点需要先查询影响范围并由用户确认 */
async function removeRow(index: number)
{
    const row = rows.value[index]
    if (!row) return
    if (!canMerge.value || !isPersistedOptionRow(index))
    {
        removeDraftRow(index)
        return
    }
    if (props.mutationDisabled)
    {
        ElMessage.warning('请先保存当前修改, 再删除选项')
        return
    }
    if (impactLoadingIndex.value !== null) return
    const kind = mergeKind.value
    const value = cellOf(row, optionKeyColumn.value).trim()
    if (!kind || !value)
    {
        removeDraftRow(index)
        return
    }
    impactLoadingIndex.value = index
    try
    {
        const impact = kind === 'location'
            ? await diaryApi.locationOptionImpact(value)
            : await diaryApi.statusOptionImpact(value)
        deleteTarget.value = { kind, value }
        deleteImpact.value = impact
        deleteVisible.value = true
    } finally
    {
        impactLoadingIndex.value = null
    }
}

function resetDeleteDialog()
{
    deleteTarget.value = null
    deleteImpact.value = null
}

/** 用户确认后删除选项, 后端同步更新已有日记 */
async function confirmDelete()
{
    const target = deleteTarget.value
    if (!target || deleting.value) return
    deleting.value = true
    try
    {
        const result = target.kind === 'location'
            ? await diaryApi.deleteLocationOption(target.value)
            : await diaryApi.deleteStatusOption(target.value)
        const label = target.kind === 'location' ? '地点' : '状态选项'
        deleteVisible.value = false
        selectedRows.value = []
        ElMessage.success
        (
            result.updated_entries > 0
                ? `${label}已删除, 同步更新了 ${result.updated_entries} 条日记`
                : `${label}已删除`,
        )
        emit('options-updated', result.options)
    } finally
    {
        deleting.value = false
    }
}

function toggleRow(index: number, checked: boolean)
{
    if (checked)
    {
        selectedRows.value = [...new Set([...selectedRows.value, index])].sort((a, b) => a - b)
        return
    }
    selectedRows.value = selectedRows.value.filter((item) => item !== index)
}

/** 打开合并对话框, 默认继承第一条已选选项的文案与 Emoji */
function openMergeDialog()
{
    if (props.mutationDisabled)
    {
        ElMessage.warning('请先保存当前修改, 再合并选项')
        return
    }
    const selected = selectedRows.value
        .map((index) => rows.value[index])
        .filter((row): row is ConfigRow => Boolean(row))
    if (selected.length < 2 || mergeKind.value === null)
    {
        ElMessage.warning('请至少勾选两个选项')
        return
    }
    const first = selected[0]
    const labelColumn = mergeKind.value === 'location' ? 'address' : 'text'
    mergeForm.value =
    {
        label: cellOf(first, labelColumn),
        emoji: cellOf(first, 'emoji'),
        note: cellOf(first, 'note'),
    }
    mergeVisible.value = true
}

/** 提交合并; 后端会同时更新选项配置和已有日记快照 */
async function runMerge()
{
    const kind = mergeKind.value
    const label = mergeForm.value.label.trim()
    if (!kind || !label || selectedCount.value < 2) return
    const selected = selectedRows.value
        .map((index) => rows.value[index])
        .filter((row): row is ConfigRow => Boolean(row))
    const sources = selected.map((row) => cellOf(row, kind === 'location' ? 'address' : 'text'))
    merging.value = true
    try
    {
        const result = kind === 'location'
            ? await diaryApi.mergeLocationOptions({
                sources,
                address: label,
                emoji: mergeForm.value.emoji || null,
                note: mergeForm.value.note.trim() || null,
            })
            : await diaryApi.mergeStatusOptions({
                sources,
                text: label,
                emoji: mergeForm.value.emoji || null,
                image_url: null,
            })
        mergeVisible.value = false
        selectedRows.value = []
        ElMessage.success(`选项已合并, 同步更新了 ${result.updated_entries} 条日记`)
        emit('options-updated', result.options)
    } finally
    {
        merging.value = false
    }
}
</script>

<template>
    <div class="setting-item" :class="{ 'is-wide': setting.kind === 'long_text' || setting.kind === 'rows' }">
        <label class="setting-label" :title="setting.description || undefined">
            {{ setting.name }}
            <span v-if="setting.kind === 'long_text'" class="muted setting-meta">{{ words }} 字</span>
            <span v-if="setting.kind === 'long_text'" class="setting-preview-switch">
                <el-switch v-model="preview" size="small" />
                <span class="muted">预览</span>
            </span>
        </label>

        <el-switch
            v-if="setting.kind === 'bool'"
            :model-value="Boolean(value)"
            @update:model-value="(next: string | number | boolean) => emit('update:value', Boolean(next))"
        />

        <el-input-number
            v-else-if="setting.kind === 'int'"
            :model-value="Number(value)"
            :min="setting.minimum ?? undefined"
            :max="setting.maximum ?? undefined"
            controls-position="right"
            style="width: 160px"
            @update:model-value="(next: number | undefined) => emit('update:value', next ?? 0)"
        />

        <template v-else-if="setting.kind === 'long_text'">
            <div v-if="preview" class="long-text-preview">
                <MarkdownView :content="text" />
            </div>
            <el-input
                v-else
                type="textarea"
                :rows="12"
                :model-value="text"
                @update:model-value="(next: string) => emit('update:value', next)"
            />
        </template>

        <div v-else-if="setting.kind === 'rows'" class="rows-editor">
            <div v-if="canMerge" class="rows-merge-toolbar">
                <span class="muted">
                    {{ selectedCount ? `已选择 ${selectedCount} 项` : '勾选至少两个选项后可合并为一个' }}
                </span>
                <el-tooltip
                    content="请先保存当前修改, 再合并选项"
                    :disabled="!mutationDisabled"
                    placement="top"
                >
                    <span>
                        <el-button
                            size="small"
                            :disabled="mergeButtonDisabled"
                            @click="openMergeDialog"
                        >
                            合并所选
                        </el-button>
                    </span>
                </el-tooltip>
            </div>
            <div
                v-for="(row, index) in rows"
                :key="index"
                class="rows-row"
                :class="{ 'is-selected': selectedRows.includes(index) }"
            >
                <el-checkbox
                    v-if="canMerge"
                    :model-value="selectedRows.includes(index)"
                    :aria-label="`选择要合并的${mergeOptionLabel}`"
                    @change="(checked: string | number | boolean) => toggleRow(index, Boolean(checked))"
                />
                <span class="rows-index">{{ index + 1 }}</span>
                <template v-for="column in setting.columns" :key="column">
                    <el-select
                        v-if="column === 'emoji'"
                        class="rows-select"
                        :model-value="cellOf(row, column)"
                        :placeholder="columnLabel(column)"
                        :aria-label="columnLabel(column)"
                        popper-class="emoji-select-popper"
                        :fit-input-width="false"
                        filterable
                        allow-create
                        default-first-option
                        clearable
                        @update:model-value="(next: string | undefined) => updateCell(index, column, next ?? '')"
                    >
                        <el-option v-for="emoji in EMOJI_OPTIONS" :key="emoji" :label="emoji" :value="emoji">
                            <span class="emoji-option">{{ emoji }}</span>
                        </el-option>
                    </el-select>
                    <el-input
                        v-else
                        class="rows-input"
                        :model-value="cellOf(row, column)"
                        :placeholder="columnLabel(column)"
                        @update:model-value="(next: string) => updateCell(index, column, next)"
                    />
                </template>
                <el-tooltip
                    v-if="canMerge"
                    content="请先保存当前修改, 再删除选项"
                    :disabled="!isDeleteLocked(index)"
                    placement="top"
                >
                    <span>
                        <el-button
                            class="rows-remove"
                            text
                            :icon="Delete"
                            :loading="impactLoadingIndex === index"
                            :disabled="isDeleteLocked(index)"
                            :title="isDeleteLocked(index) ? '请先保存当前修改, 再删除选项' : '删除这一行'"
                            @click="removeRow(index)"
                        />
                    </span>
                </el-tooltip>
                <el-button
                    v-else
                    class="rows-remove"
                    text
                    :icon="Delete"
                    title="删除这一行"
                    @click="removeRow(index)"
                />
            </div>
            <el-button size="small" @click="addRow">添加一行</el-button>
        </div>

        <el-input
            v-else
            :model-value="text"
            style="max-width: 520px"
            clearable
            @update:model-value="(next: string) => emit('update:value', next)"
        />

        <el-dialog
            v-model="mergeVisible"
            :title="mergeTitle"
            width="min(520px, calc(100vw - 24px))"
            append-to-body
            destroy-on-close
        >
            <el-alert type="warning" :closable="false" show-icon>
                <template #title>合并会同步更新已有日记</template>
                已选选项会替换为新的文案与 Emoji, 所有引用这些选项的日记记录会同时更新
            </el-alert>
            <el-form label-position="top" class="merge-form">
                <el-form-item :label="mergeLabelField">
                    <el-input
                        v-model="mergeForm.label"
                        :maxlength="mergeLabelLimit"
                        show-word-limit
                        placeholder="填写合并后的文案"
                    />
                </el-form-item>
                <el-form-item label="Emoji">
                    <el-select
                        v-model="mergeForm.emoji"
                        popper-class="emoji-select-popper"
                        :fit-input-width="false"
                        filterable
                        allow-create
                        default-first-option
                        clearable
                        placeholder="选择合并后的 Emoji"
                    >
                        <el-option v-for="emoji in EMOJI_OPTIONS" :key="emoji" :label="emoji" :value="emoji">
                            <span class="emoji-option">{{ emoji }}</span>
                        </el-option>
                    </el-select>
                </el-form-item>
                <el-form-item v-if="mergeKind === 'location'" label="备注">
                    <el-input
                        v-model="mergeForm.note"
                        maxlength="255"
                        clearable
                        placeholder="可选, 例如地点别名"
                    />
                </el-form-item>
            </el-form>
            <template #footer>
                <el-button @click="mergeVisible = false">取消</el-button>
                <el-button
                    type="primary"
                    :loading="merging"
                    :disabled="!mergeForm.label.trim()"
                    @click="runMerge"
                >
                    确认合并
                </el-button>
            </template>
        </el-dialog>

        <el-dialog
            v-model="deleteVisible"
            :title="deleteTitle"
            width="min(560px, calc(100vw - 24px))"
            append-to-body
            destroy-on-close
            :close-on-click-modal="false"
            :close-on-press-escape="!deleting"
            :show-close="!deleting"
            @closed="resetDeleteDialog"
        >
            <div v-if="deleteTarget && deleteImpact" class="option-delete-confirm">
                <el-alert type="warning" :closable="false" show-icon>
                    <template #title>{{ deleteAlertTitle }}</template>
                    {{ deleteImpactDescription }}
                </el-alert>

                <div v-if="deleteImpact.samples.length" class="option-impact">
                    <p class="option-impact-title">受影响日记</p>
                    <ul class="option-impact-list">
                        <li v-for="sample in deleteImpact.samples" :key="sample.id">
                            <time :datetime="sample.entry_date">{{ sample.entry_date }}</time>
                            <span class="option-impact-kind">{{ sample.kind_label }}</span>
                            <span class="option-impact-excerpt" :title="sample.excerpt">{{ sample.excerpt }}</span>
                        </li>
                    </ul>
                    <p v-if="deleteRemainingCount" class="muted option-impact-more">
                        另有 {{ deleteRemainingCount }} 条受影响日记未列出
                    </p>
                </div>

                <p class="option-delete-question">
                    确认删除{{ deleteTarget.kind === 'location' ? '地点' : '状态' }}「{{ deleteTarget.value }}」吗？
                </p>
            </div>
            <template #footer>
                <el-button :disabled="deleting" @click="deleteVisible = false">取消</el-button>
                <el-button type="danger" :loading="deleting" @click="confirmDelete">确认删除</el-button>
            </template>
        </el-dialog>
    </div>
</template>

<style scoped>
/* 配置项: 一行一个, 名称在上、控件在下 */
.setting-item
{
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-width: 0;
}

/* 多行文本与行列表占满整行: 窄列里编辑 Markdown 与多列行列表都没法用 */
.setting-item.is-wide
{
    grid-column: 1 / -1;
}

.setting-label
{
    font-size: 13px;
    color: var(--text);
}

.setting-meta
{
    margin-left: 8px;
    font-size: 12px;
}

.setting-preview-switch
{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin-left: 16px;
    font-size: 12px;
}

.long-text-preview
{
    width: 100%;
    padding: 4px 16px;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--card-bg);
}

/* 行列表: 序号 + 各列输入 + 删除, "添加"按钮按序号列宽度缩进以对齐名称框 */
.rows-editor
{
    width: 100%;
    max-width: 720px;
    --rows-index-width: 16px;
    --rows-gap: 10px;
}

.rows-merge-toolbar
{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 10px;
    font-size: 12px;
}

.rows-row
{
    display: flex;
    align-items: center;
    gap: var(--rows-gap);
    margin-bottom: 10px;
}

.rows-row.is-selected
{
    border-radius: var(--radius-control);
    background: color-mix(in srgb, var(--primary) 6%, transparent);
    box-shadow: 0 0 0 6px color-mix(in srgb, var(--primary) 6%, transparent);
}

.rows-row > .el-checkbox
{
    flex: 0 0 auto;
}

.rows-index
{
    flex: 0 0 var(--rows-index-width);
    text-align: right;
    font-size: 12px;
    color: var(--muted);
}

.rows-row .el-input
{
    flex: 1 1 auto;
}

.rows-row .el-select
{
    flex: 1 1 auto;
    min-width: 92px;
}

.emoji-option
{
    font-size: 20px;
    line-height: 1;
}

/* Emoji 选项使用固定宽度网格, 长列表无需一列一列地滚动查找 */
:global(.emoji-select-popper)
{
    max-width: calc(100vw - 24px);
}

:global(.emoji-select-popper .el-select-dropdown__list)
{
    display: grid;
    grid-template-columns: repeat(8, 34px);
    gap: 5px;
    padding: 10px;
}

:global(.emoji-select-popper .el-select-dropdown__item)
{
    display: flex;
    width: 34px;
    height: 34px;
    min-height: 34px;
    align-items: center;
    justify-content: center;
    padding: 0;
    border-radius: var(--radius-chip);
    font-size: 20px;
    line-height: 1;
}

:global(.emoji-select-popper .el-select-dropdown__item.is-hovering)
{
    background: color-mix(in srgb, var(--primary) 10%, transparent);
}

@media (max-width: 360px)
{
    :global(.emoji-select-popper .el-select-dropdown__list)
    {
        grid-template-columns: repeat(7, 34px);
    }
}

/* 每行常驻一个红色"删除"整屏都是噪音, 默认灰, 鼠标移到该行才变红 */
.rows-row .rows-remove
{
    flex: 0 0 auto;
    color: var(--muted);
}

.rows-row:hover .rows-remove
{
    color: var(--danger);
}

.rows-editor > .el-button
{
    margin-left: calc(var(--rows-index-width) + var(--rows-gap));
}

.merge-form
{
    margin-top: 16px;
}

.merge-form .el-select
{
    width: 100%;
}

.option-delete-confirm
{
    display: grid;
    gap: 14px;
}

.option-impact
{
    display: grid;
    gap: 8px;
}

.option-impact-title
{
    margin: 0;
    color: var(--muted);
    font-size: 12px;
}

.option-impact-list
{
    display: grid;
    gap: 6px;
    margin: 0;
    padding: 0;
    list-style: none;
}

.option-impact-list li
{
    display: grid;
    grid-template-columns: auto auto minmax(0, 1fr);
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    border: 1px solid var(--border);
    border-radius: var(--radius-control);
    background: var(--card-bg);
    font-size: 12px;
}

.option-impact-list time
{
    color: var(--muted);
    font-family: var(--font-mono);
}

.option-impact-kind
{
    padding: 2px 6px;
    border-radius: var(--radius-chip);
    background: color-mix(in srgb, var(--primary) 9%, var(--card-bg));
    color: var(--primary-strong);
    font-size: 11px;
    white-space: nowrap;
}

.option-impact-excerpt
{
    overflow: hidden;
    color: var(--text);
    text-overflow: ellipsis;
    white-space: nowrap;
}

.option-impact-more
{
    margin: 0;
    font-size: 11px;
}

.option-delete-question
{
    margin: 0;
    color: var(--text);
    font-size: 13px;
}

@media (max-width: 720px)
{
    .rows-row
    {
        flex-wrap: wrap;
    }

    .option-impact-list li
    {
        grid-template-columns: auto 1fr;
    }

    .option-impact-excerpt
    {
        grid-column: 1 / -1;
        white-space: normal;
    }
}
</style>
