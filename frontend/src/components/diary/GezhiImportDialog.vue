<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { diaryApi } from '@/api'
import type { ImportCheckResult } from '@/types'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<
{
    'update:modelValue': [value: boolean]
    imported: []
}>()

const visible = computed({
    get: () => props.modelValue,
    set: (value: boolean) => emit('update:modelValue', value),
})
const files = ref<File[]>([])
const checking = ref(false)
const importing = ref(false)
const result = ref<ImportCheckResult | null>(null)
const strategy = ref<'skip' | 'overwrite' | 'all'>('skip')

const sourceLabels: Record<string, string> =
{
    gezhi_json: 'JSON 备份',
    gezhi_snapshot: '数据库快照',
    gezhi_markdown: 'Markdown',
    gezhi_text: '纯文本',
}

const selectedSize = computed(() =>
{
    const bytes = files.value.reduce((total, file) => total + file.size, 0)
    return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`
})

const recognizedSources = computed(() =>
    Object.entries(result.value?.sources ?? {}).map(([key, count]) => ({
        label: sourceLabels[key] ?? key,
        count,
    })),
)

/** 选择单个备份文件或同目录文件 */
function pickFiles(event: Event)
{
    const input = event.target as HTMLInputElement
    files.value = input.files ? Array.from(input.files) : []
    result.value = null
}

/** 选择 Markdown 或纯文本导出目录 */
function pickFolder(event: Event)
{
    const input = event.target as HTMLInputElement
    files.value = input.files ? Array.from(input.files) : []
    result.value = null
}

function clearFiles()
{
    files.value = []
    result.value = null
}

async function checkFiles()
{
    if (!files.value.length)
    {
        ElMessage.warning('请先选择格志备份文件或导出文件夹')
        return false
    }
    checking.value = true
    try
    {
        result.value = await diaryApi.checkGezhiImport(files.value)
        if (result.value.errors?.length)
        {
            ElMessage.warning(result.value.errors.slice(0, 2).join('；'))
        }
        return true
    } finally
    {
        checking.value = false
    }
}

async function runImport()
{
    if (!result.value?.total)
    {
        ElMessage.warning('请先读取并检查备份')
        return
    }
    importing.value = true
    try
    {
        const imported = await diaryApi.importGezhi(files.value, strategy.value)
        ElMessage.success(`格志导入完成：成功 ${imported.imported} 条，跳过 ${imported.skipped} 条`)
        if (imported.errors?.length)
        {
            ElMessage.warning(`部分记录未能导入：${imported.errors.slice(0, 2).join('；')}`)
        }
        emit('imported')
        visible.value = false
    } finally
    {
        importing.value = false
    }
}

function reset()
{
    files.value = []
    result.value = null
    strategy.value = 'skip'
}
</script>

<template>
    <el-dialog
        v-model="visible"
        class="gezhi-import-dialog"
        title="从格志日记导入"
        width="min(760px, calc(100vw - 32px))"
        append-to-body
        destroy-on-close
        @closed="reset"
    >
        <div class="gezhi-guide-grid">
            <section>
                <span class="gezhi-guide-icon">J</span>
                <div>
                    <strong>JSON / 快照</strong>
                    <p>选择导出的单个备份文件，可完整读取状态、天气与图片附件</p>
                </div>
            </section>
            <section>
                <span class="gezhi-guide-icon">M</span>
                <div>
                    <strong>Markdown / 纯文本</strong>
                    <p>选择整个导出文件夹，目录内的 attachments 图片会一并导入</p>
                </div>
            </section>
        </div>

        <el-alert type="info" :closable="false" show-icon>
            <template #title>记录会进入统一的日记时间线</template>
            周总结、月总结和年总结会按对应周期归档；格志中的问题会保留为正文三级标题，回答紧随其后
        </el-alert>

        <div class="gezhi-picker">
            <div class="gezhi-picker-actions">
                <label class="el-button el-button--primary">
                    <input type="file" multiple hidden @change="pickFiles" />
                    选择备份文件
                </label>
                <label class="el-button">
                    <input type="file" webkitdirectory directory multiple hidden @change="pickFolder" />
                    选择导出文件夹
                </label>
                <el-button v-if="files.length" text @click="clearFiles">清空</el-button>
            </div>
            <div v-if="files.length" class="gezhi-file-summary">
                <span>已选择 {{ files.length }} 个文件</span>
                <span>{{ selectedSize }}</span>
            </div>
            <p v-else class="muted">支持格志导出的 GD-JSON、GD-SNAPSHOT、Markdown 文件夹和纯文本文件夹</p>
        </div>

        <el-button class="gezhi-check-button" :loading="checking" :disabled="!files.length" @click="checkFiles">
            读取并检查
        </el-button>

        <section v-if="result" class="gezhi-result">
            <div class="gezhi-result-head">
                <div>
                    <span class="muted">可导入记录</span>
                    <strong>{{ result.total }}</strong>
                </div>
                <el-tag v-if="result.duplicates_count" type="warning"> 重复 {{ result.duplicates_count }} 条 </el-tag>
                <el-tag v-else type="success">未发现重复</el-tag>
            </div>

            <div v-if="recognizedSources.length" class="gezhi-source-list">
                <el-tag v-for="source in recognizedSources" :key="source.label" effect="plain">
                    {{ source.label }} {{ source.count }}
                </el-tag>
            </div>

            <el-alert v-if="result.errors?.length" type="warning" :closable="false">
                <p v-for="error in result.errors.slice(0, 4)" :key="error">{{ error }}</p>
            </el-alert>

            <div v-if="result.duplicates_count" class="gezhi-duplicates">
                <p>检测到已经导入过的内容，请选择处理方式：</p>
                <el-radio-group v-model="strategy">
                    <el-radio value="skip">跳过重复记录</el-radio>
                    <el-radio value="overwrite">覆盖已有记录</el-radio>
                    <el-radio value="all">创建为新记录</el-radio>
                </el-radio-group>
                <ul>
                    <li v-for="item in result.duplicates.slice(0, 8)" :key="item">{{ item }}</li>
                </ul>
            </div>
        </section>

        <template #footer>
            <el-button @click="visible = false">取消</el-button>
            <el-button
                type="primary"
                :loading="importing"
                :disabled="!result?.total"
                @click="runImport"
            >
                开始导入
            </el-button>
        </template>
    </el-dialog>
</template>

<style scoped>
.gezhi-guide-grid
{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 16px;
}
.gezhi-guide-grid section
{
    display: flex;
    gap: 12px;
    padding: 14px;
    border: 1px solid var(--border);
    border-radius: var(--radius-control);
    background: color-mix(in srgb, var(--card-bg) 88%, var(--primary));
}
.gezhi-guide-icon
{
    display: inline-flex;
    width: 32px;
    height: 32px;
    flex: 0 0 32px;
    align-items: center;
    justify-content: center;
    border-radius: 10px;
    background: color-mix(in srgb, var(--primary) 12%, transparent);
    color: var(--primary-strong);
    font-family: var(--font-mono);
    font-size: 13px;
    font-weight: 700;
}
.gezhi-guide-grid strong
{
    font-size: 13px;
}
.gezhi-guide-grid p
{
    margin: 4px 0 0;
    color: var(--muted);
    font-size: 12px;
    line-height: 1.55;
}
.gezhi-picker
{
    margin-top: 16px;
    padding: 16px;
    border: 1px dashed color-mix(in srgb, var(--primary) 30%, var(--border));
    border-radius: var(--radius-control);
    background: color-mix(in srgb, var(--primary-weak) 18%, transparent);
}
.gezhi-picker-actions
{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
}
.gezhi-picker input[type='file']
{
    display: none;
}
.gezhi-file-summary
{
    display: flex;
    justify-content: space-between;
    gap: 12px;
    margin-top: 12px;
    color: var(--text);
    font-size: 12px;
}
.gezhi-check-button
{
    margin-top: 12px;
}
.gezhi-result
{
    margin-top: 16px;
    padding: 16px;
    border: 1px solid var(--border);
    border-radius: var(--radius-control);
}
.gezhi-result-head
{
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 12px;
}
.gezhi-result-head span,
.gezhi-result-head strong
{
    display: block;
}
.gezhi-result-head strong
{
    margin-top: 2px;
    font-family: var(--font-mono);
    font-size: 28px;
    line-height: 1;
}
.gezhi-source-list
{
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
    margin-top: 12px;
}
.gezhi-duplicates
{
    margin-top: 16px;
    padding-top: 14px;
    border-top: 1px solid var(--border);
}
.gezhi-duplicates p
{
    margin: 0 0 10px;
    color: var(--muted);
    font-size: 12px;
}
.gezhi-duplicates ul
{
    max-height: 150px;
    margin: 10px 0 0;
    overflow-y: auto;
    padding-left: 20px;
    color: var(--muted);
    font-size: 12px;
}
@media (max-width: 620px)
{
    .gezhi-guide-grid
    {
        grid-template-columns: 1fr;
    }
    .gezhi-picker-actions :deep(.el-button)
    {
        flex: 1 1 auto;
    }
}
</style>
