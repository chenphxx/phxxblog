<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { CircleCheckFilled, Clock, CopyDocument, Refresh, WarningFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import FileDropQrCode from '@/components/FileDropQrCode.vue'
import type { FileDropPairingState } from '@/types'

const props = defineProps<{ modelValue: boolean; pairingUrl: string; session: FileDropPairingState | null; loading?: boolean }>()
const emit = defineEmits<{ (e: 'update:modelValue', value: boolean): void; (e: 'regenerate'): void }>()
const now = ref(Date.now())
let timer: number | undefined
const remainingSeconds = computed(() => !props.session?.expires_at ? 0 : Math.max(0, Math.ceil((Date.parse(props.session.expires_at) - now.value) / 1000)))
const remainingLabel = computed(() => String(Math.floor(remainingSeconds.value / 60)).padStart(2, '0') + ':' + String(remainingSeconds.value % 60).padStart(2, '0'))
const isPaired = computed(() => props.session?.status === 'paired' && Boolean(props.session.can_upload) && remainingSeconds.value > 0)
const isExpired = computed(() => props.session?.status === 'expired' || props.session?.status === 'revoked' || (props.session?.status === 'pending' && remainingSeconds.value <= 0))
async function copyUrl()
{
    if (!props.pairingUrl) return
    try { await navigator.clipboard.writeText(props.pairingUrl); ElMessage.success('配对链接已复制') } catch { ElMessage.warning('复制失败, 请手动复制配对链接') }
}
watch(() => props.modelValue, (visible) => { if (visible) now.value = Date.now() })
onMounted(() => { timer = window.setInterval(() => { now.value = Date.now() }, 1000) })
onBeforeUnmount(() => { if (timer !== undefined) window.clearInterval(timer) })
</script>

<template>
    <el-dialog :model-value="modelValue" width="430px" align-center append-to-body class="filedrop-pair-dialog" @update:model-value="emit('update:modelValue', $event)">
        <template #header><div class="filedrop-pair-title"><span>手机配对</span><small>File Drop</small></div></template>
        <div v-if="isPaired" class="filedrop-pair-state is-success"><el-icon><CircleCheckFilled /></el-icon><h3>手机已连接</h3><p>现在可以在手机上选择图片或文件投递到电脑端</p></div>
        <div v-else-if="isExpired" class="filedrop-pair-state"><el-icon><WarningFilled /></el-icon><h3>二维码已失效</h3><p>请刷新二维码重新配对</p></div>
        <div v-else class="filedrop-pair-pending">
            <FileDropQrCode v-if="pairingUrl" :value="pairingUrl" :size="228" />
            <p v-if="pairingUrl" class="filedrop-pair-instruction">使用手机扫描二维码, 打开投递页面</p>
            <div v-if="pairingUrl" class="filedrop-pair-url"><el-input :model-value="pairingUrl" readonly size="small" /><el-button size="small" @click="copyUrl"><el-icon><CopyDocument /></el-icon></el-button></div>
            <span v-if="pairingUrl" class="filedrop-pair-expiry"><el-icon><Clock /></el-icon>{{ remainingLabel }} 后失效</span>
        </div>
        <template #footer><div class="filedrop-pair-footer"><el-button v-if="isPaired" type="primary" @click="emit('update:modelValue', false)">完成</el-button><el-button v-else type="primary" :loading="loading" @click="emit('regenerate')"><el-icon><Refresh /></el-icon>{{ pairingUrl && !isExpired ? '刷新二维码' : '生成二维码' }}</el-button></div></template>
    </el-dialog>
</template>

<style scoped>
.filedrop-pair-title
{
    display: flex;
    align-items: baseline;
    gap: 8px;
    color: var(--text);
    font-weight: 700;
}

.filedrop-pair-title small
{
    color: var(--muted);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.08em;
}

.filedrop-pair-pending,
.filedrop-pair-state
{
    display: flex;
    align-items: center;
    flex-direction: column;
    text-align: center;
}

.filedrop-pair-pending
{
    gap: 12px;
    padding: 4px 0 10px;
}

.filedrop-pair-instruction
{
    margin: 0;
    color: var(--text);
    font-size: 14px;
    font-weight: 600;
}

.filedrop-pair-url
{
    display: flex;
    width: 100%;
    gap: 6px;
}

.filedrop-pair-expiry
{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    color: var(--muted);
    font-size: 12px;
}

.filedrop-pair-state
{
    min-height: 270px;
    justify-content: center;
    padding: 12px 20px;
}

.filedrop-pair-state > .el-icon
{
    color: var(--el-color-warning);
    font-size: 46px;
}

.filedrop-pair-state.is-success > .el-icon
{
    color: var(--el-color-success);
}

.filedrop-pair-state h3
{
    margin: 14px 0 6px;
    color: var(--text);
    font-size: 18px;
}

.filedrop-pair-state p
{
    max-width: 310px;
    margin: 0 0 14px;
    color: var(--muted);
    font-size: 13px;
    line-height: 1.65;
}

.filedrop-pair-footer
{
    display: flex;
    justify-content: flex-end;
    gap: 8px;
}
</style>

<style>
.filedrop-pair-dialog
{
    max-width: calc(100vw - 24px);
    border-radius: var(--radius);
}
</style>
