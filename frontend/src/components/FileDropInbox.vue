<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ArrowDown, ArrowUp, Iphone, Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import FileDropItemCard from '@/components/FileDropItem.vue'
import FileDropPairDialog from '@/components/FileDropPairDialog.vue'
import MediaPreview from '@/components/MediaPreview.vue'
import { useFileDrop } from '@/composables/useFileDrop'
import type { FileDropItem, MediaItem } from '@/types'

const props = withDefaults(defineProps<{ allowInsert?: boolean }>(), {
    allowInsert: true,
})
const emit = defineEmits<
{
    (e: 'insert', item: FileDropItem): void
    (e: 'received', item: FileDropItem): void
}>()

const fileDrop = useFileDrop()
const { state } = fileDrop
const expanded = ref(false)
const previewIndex = ref<number | null>(null)
let initialFilesHandled = false

const pendingFiles = computed(() => state.files.filter((item) => item.status === 'pending'))
const pendingCount = computed(() => pendingFiles.value.length)
const pendingKey = computed(() => pendingFiles.value.map((item) => item.id).join(','))

const statusText = computed(() =>
{
    if (state.loading && !state.initialized) return '正在连接收件箱'
    const status = state.session?.status
    if (!status || !state.session?.pairing_id) return '用手机扫码投递文件'
    if (status === 'pending') return '等待手机扫码配对'
    const deviceCount = state.session.devices.length
    if (deviceCount > 0)
    {
        const connected = `${deviceCount} 台设备已连接`
        const waiting = props.allowInsert ? '个文件待插入' : '个新文件'
        return pendingCount.value > 0 ? `${pendingCount.value} ${waiting} · ${connected}` : `${connected}, 等待投递`
    }
    if (status === 'revoked') return '配对已撤销, 已收文件仍保留'
    if (status === 'expired') return '配对已过期, 已收文件仍保留'
    return '手机已连接'
})

const pairingButtonText = computed(() =>
{
    if (state.session?.status === 'pending' && state.pairingUrl) return '查看二维码'
    if (state.session?.devices.length) return '设备管理'
    return '手机配对'
})

const previewItems = computed<MediaItem[]>(() =>
    state.files
        .filter((item) => item.available)
        .map((item) => ({
            id: item.media_id ?? item.id,
            original_name: item.name,
            url: item.url,
            mime_type: item.mime_type,
            size: item.size,
            type: item.type,
            created_at: item.created_at,
        })),
)

async function openPairing()
{
    if (state.session?.status === 'pending' && state.pairingUrl)
    {
        state.dialogVisible = true
        return
    }
    if (state.session?.devices.length)
    {
        state.dialogVisible = true
        return
    }
    await fileDrop.createPairing()
}

async function refreshInbox()
{
    try
    {
        await fileDrop.refresh()
    } catch
    {
        // API 层已显示错误, 收件箱保留上一次成功同步的内容
    }
}

async function regeneratePairing()
{
    if (state.session?.status === 'pending' && state.session.pairing_id)
    {
        try
        {
            await fileDrop.revokePairing()
        } catch
        {
            return
        }
    }
    await fileDrop.createPairing()
}

async function revokePairing(pairingId?: number)
{
    try
    {
        await fileDrop.revokePairing(pairingId)
        ElMessage.success('配对已撤销')
    } catch
    {
        // 统一的 HTTP 错误提示已经由 API 层显示
    }
}

async function removeFile(item: FileDropItem)
{
    try
    {
        await ElMessageBox.confirm(
            '只会移除这条收件箱记录, 不会删除媒体文件, 也不会影响文章里已经插入的链接。',
            '移除收件箱记录',
            { type: 'info', confirmButtonText: '移除' },
        )
    } catch
    {
        return
    }
    try
    {
        await fileDrop.removeFile(item)
        if (previewIndex.value !== null) previewIndex.value = null
    } catch
    {
        // API 层已显示错误
    }
}

function openPreview(item: FileDropItem)
{
    const index = previewItems.value.findIndex((row) => row.id === (item.media_id ?? item.id))
    previewIndex.value = index >= 0 ? index : null
}

function download(item: MediaItem)
{
    const anchor = document.createElement('a')
    anchor.href = item.url
    anchor.download = item.original_name
    anchor.click()
}

watch
(
    () => state.initialized,
    (initialized) =>
    {
        if (!initialized || initialFilesHandled) return
        initialFilesHandled = true
        expanded.value = pendingCount.value > 0
    },
)

watch
(
    pendingKey,
    (next, previous) =>
    {
        if (!initialFilesHandled || !next) return
        const previousIds = new Set((previous ?? '').split(',').filter(Boolean).map(Number))
        const arrived = pendingFiles.value.find((item) => !previousIds.has(item.id))
        if (!arrived) return
        expanded.value = true
        emit('received', arrived)
        ElMessage.success({ message: `手机投递了新文件: ${arrived.name}`, grouping: true })
    },
)

onMounted(fileDrop.startPolling)
</script>

<template>
    <section class="filedrop-inbox" aria-label="File Drop 手机收件箱">
        <div class="filedrop-inbox-bar">
            <span class="filedrop-inbox-icon" aria-hidden="true"><el-icon><Iphone /></el-icon></span>
            <div class="filedrop-inbox-summary">
                <strong>File Drop</strong>
                <span>{{ statusText }}</span>
                <i v-if="state.pollingError" class="is-error" :title="state.pollingError" />
            </div>
            <span v-if="pendingCount" class="filedrop-inbox-count">{{ pendingCount }}</span>
            <el-button :loading="state.actionLoading" size="small" type="primary" @click="openPairing">
                {{ pairingButtonText }}
            </el-button>
            <el-button
                v-if="state.files.length"
                text
                size="small"
                :aria-expanded="expanded"
                :aria-label="expanded ? '收起收件箱' : '展开收件箱'"
                @click="expanded = !expanded"
            >
                <el-icon><ArrowUp v-if="expanded" /><ArrowDown v-else /></el-icon>
                {{ expanded ? '收起' : `收件箱 ${state.files.length}` }}
            </el-button>
            <el-button
                text
                circle
                size="small"
                :loading="state.loading"
                aria-label="刷新收件箱"
                title="立即刷新"
                @click="refreshInbox"
            >
                <el-icon><Refresh /></el-icon>
            </el-button>
        </div>

        <div v-if="expanded && state.files.length" class="filedrop-inbox-body">
            <div class="filedrop-inbox-grid">
                <FileDropItemCard
                    v-for="item in state.files"
                    :key="item.id"
                    :item="item"
                    :allow-insert="allowInsert"
                    @preview="openPreview"
                    @insert="allowInsert && emit('insert', $event)"
                    @remove="removeFile"
                />
            </div>
        </div>
    </section>

    <FileDropPairDialog
        :model-value="state.dialogVisible"
        :pairing-url="state.pairingUrl"
        :session="state.session"
        :loading="state.actionLoading"
        @update:model-value="state.dialogVisible = $event"
        @regenerate="regeneratePairing"
        @revoke="revokePairing"
    />

    <MediaPreview
        v-model:index="previewIndex"
        :items="previewItems"
        @download="download"
    />
</template>

<style scoped>
.filedrop-inbox
{
    margin-bottom: 12px;
    overflow: hidden;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--card-bg);
    box-shadow: var(--shadow);
}

.filedrop-inbox-bar
{
    display: flex;
    min-height: 44px;
    padding: 6px 10px;
    align-items: center;
    gap: 9px;
}

.filedrop-inbox-icon
{
    display: grid;
    width: 30px;
    height: 30px;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 9px;
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 11%, transparent);
    font-size: 17px;
}

.filedrop-inbox-summary
{
    display: flex;
    min-width: 0;
    flex: 1;
    align-items: baseline;
    gap: 8px;
}

.filedrop-inbox-summary strong
{
    color: var(--text);
    font-size: 13px;
    white-space: nowrap;
}

.filedrop-inbox-summary span
{
    overflow: hidden;
    color: var(--muted);
    font-size: 12px;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.filedrop-inbox-summary i
{
    width: 6px;
    height: 6px;
    flex: 0 0 auto;
    border-radius: 50%;
    background: var(--el-color-warning);
}

.filedrop-inbox-count
{
    display: grid;
    min-width: 22px;
    height: 22px;
    padding: 0 6px;
    place-items: center;
    border-radius: 999px;
    color: #fff;
    background: var(--accent);
    font-size: 11px;
    font-weight: 700;
}

.filedrop-inbox-body
{
    max-height: 230px;
    padding: 10px;
    overflow: auto;
    scrollbar-width: none;
    -ms-overflow-style: none;
    border-top: 1px solid var(--border);
    background: color-mix(in srgb, var(--accent) 2%, var(--bg));
}

.filedrop-inbox-body::-webkit-scrollbar
{
    display: none;
    width: 0;
    height: 0;
}

.filedrop-inbox-grid
{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
    gap: 8px;
}

@media (max-width: 680px)
{
    .filedrop-inbox-bar
    {
        align-items: flex-start;
        flex-wrap: wrap;
    }

    .filedrop-inbox-summary
    {
        min-height: 30px;
        flex-direction: column;
        justify-content: center;
        gap: 0;
    }

    .filedrop-inbox-grid
    {
        grid-template-columns: 1fr;
    }
}
</style>
