<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowDown, ArrowUp, Iphone, Refresh } from '@element-plus/icons-vue'
import FileDropItemCard from '@/components/FileDropItem.vue'
import FileDropPairDialog from '@/components/FileDropPairDialog.vue'
import { useFileDrop } from '@/composables/useFileDrop'
import type { FileDropItem } from '@/types'

const emit = defineEmits<{ (e: 'insert', item: FileDropItem): void }>()
const fileDrop = useFileDrop()
const { state } = fileDrop
const expanded = ref(false)
const pendingCount = computed(() => state.files.filter((item) => item.status === 'pending').length)
const statusText = computed(() => {
    if (!state.session?.pairing_id) return '用手机扫码投递文件'
    if (state.session.status === 'pending') return '等待手机扫码配对'
    if (state.session.can_upload) return pendingCount.value ? pendingCount.value + ' 个文件待插入' : '手机已连接, 等待投递'
    return '配对已失效, 已收文件仍保留'
})
const pairingButtonText = computed(() => state.session?.status === 'pending' && state.pairingUrl ? '查看二维码' : state.session?.status === 'paired' && state.session.can_upload ? '配对管理' : '手机配对')

async function openPairing()
{
    if (state.session?.status === 'pending' && state.pairingUrl) state.dialogVisible = true
    else if (state.session?.status === 'paired' && state.session.can_upload) state.dialogVisible = true
    else await fileDrop.createPairing()
}

async function regeneratePairing()
{
    if (state.session?.status === 'pending' && state.session.pairing_id)
    {
        try { await fileDrop.revokePairing() } catch { return }
    }
    await fileDrop.createPairing()
}

async function refreshInbox()
{
    try { await fileDrop.refresh() } catch {}
}

onMounted(fileDrop.startPolling)
</script>

<template>
    <section class="filedrop-inbox" aria-label="File Drop 手机收件箱">
        <div class="filedrop-inbox-bar">
            <span class="filedrop-inbox-icon" aria-hidden="true"><el-icon><Iphone /></el-icon></span>
            <div class="filedrop-inbox-summary"><strong>File Drop</strong><span>{{ statusText }}</span></div>
            <span v-if="pendingCount" class="filedrop-inbox-count">{{ pendingCount }}</span>
            <el-button :loading="state.actionLoading" size="small" type="primary" @click="openPairing">{{ pairingButtonText }}</el-button>
            <el-button v-if="state.files.length" text size="small" :aria-expanded="expanded" @click="expanded = !expanded"><el-icon><ArrowUp v-if="expanded" /><ArrowDown v-else /></el-icon>{{ expanded ? '收起' : '收件箱 ' + state.files.length }}</el-button>
            <el-button text circle size="small" :loading="state.loading" aria-label="刷新收件箱" @click="refreshInbox"><el-icon><Refresh /></el-icon></el-button>
        </div>
        <div v-if="expanded && state.files.length" class="filedrop-inbox-body"><div class="filedrop-inbox-grid"><FileDropItemCard v-for="item in state.files" :key="item.id" :item="item" @insert="emit('insert', $event)" /></div></div>
    </section>
    <FileDropPairDialog :model-value="state.dialogVisible" :pairing-url="state.pairingUrl" :session="state.session" :loading="state.actionLoading" @update:model-value="state.dialogVisible = $event" @regenerate="regeneratePairing" />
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
    border-top: 1px solid var(--border);
    background: color-mix(in srgb, var(--accent) 2%, var(--bg));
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
