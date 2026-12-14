<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { CircleCheckFilled, Clock, CopyDocument, Iphone, Refresh, WarningFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import FileDropQrCode from '@/components/FileDropQrCode.vue'
import type { FileDropPairingState } from '@/types'
import { formatDateTime } from '@/utils/datetime'

const props = defineProps<
{
    modelValue: boolean
    pairingUrl: string
    session: FileDropPairingState | null
    loading?: boolean
}>()

const emit = defineEmits<
{
    (e: 'update:modelValue', value: boolean): void
    (e: 'regenerate'): void
    (e: 'revoke', pairingId?: number): void
}>()

const now = ref(Date.now())
let timer: number | undefined

const remainingSeconds = computed(() =>
{
    if (!props.session?.expires_at) return 0
    return Math.max(0, Math.ceil((Date.parse(props.session.expires_at) - now.value) / 1000))
})

const remainingLabel = computed(() =>
{
    const seconds = remainingSeconds.value
    const minutes = Math.floor(seconds / 60)
    return `${String(minutes).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
})

const isPaired = computed(() =>
    props.session?.status === 'paired' && Boolean(props.session.can_upload) && remainingSeconds.value > 0,
)
const isExpired = computed(() =>
    props.session?.status === 'expired'
    || props.session?.status === 'revoked'
    || (props.session?.status === 'pending' && remainingSeconds.value <= 0),
)
const isPending = computed(() =>
    props.session?.status === 'pending' && remainingSeconds.value > 0,
)
const devices = computed(() => props.session?.devices ?? [])
const hasDevices = computed(() => devices.value.length > 0)

function deviceRemainingLabel(expiresAt: string): string
{
    const seconds = Math.max(0, Math.ceil((Date.parse(expiresAt) - now.value) / 1000))
    if (seconds <= 0) return '已到期'
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    return hours > 0 ? `${hours} 小时 ${minutes} 分` : `${minutes} 分 ${seconds % 60} 秒`
}

async function copyUrl()
{
    if (!props.pairingUrl) return
    try
    {
        await navigator.clipboard.writeText(props.pairingUrl)
        ElMessage.success('配对链接已复制')
    } catch
    {
        ElMessage.warning('复制失败, 请手动选择上方链接复制')
    }
}

function updateVisible(value: boolean)
{
    emit('update:modelValue', value)
}

watch
(
    () => props.modelValue,
    (visible) => { if (visible) now.value = Date.now() },
)

onMounted(() =>
{
    timer = window.setInterval(() => { now.value = Date.now() }, 1000)
})

onBeforeUnmount(() =>
{
    if (timer !== undefined) window.clearInterval(timer)
})
</script>

<template>
    <el-dialog
        :model-value="modelValue"
        width="430px"
        align-center
        append-to-body
        class="filedrop-pair-dialog"
        @update:model-value="updateVisible"
    >
        <template #header>
            <div class="filedrop-pair-title">
                <span>手机配对</span>
                <small>File Drop</small>
            </div>
        </template>

        <div v-if="isPaired && !hasDevices" class="filedrop-pair-state is-success">
            <el-icon><CircleCheckFilled /></el-icon>
            <h3>手机已连接</h3>
            <p>现在可以在手机上选择图片或文件, 上传后会自动出现在电脑端收件箱</p>
            <span class="filedrop-pair-expiry">当前设备有效时间还剩 {{ remainingLabel }}</span>
        </div>

        <div v-else-if="isExpired && !hasDevices" class="filedrop-pair-state">
            <el-icon><WarningFilled /></el-icon>
            <h3>{{ session?.status === 'revoked' ? '配对已撤销' : '二维码已过期' }}</h3>
            <p>旧的手机端不会再上传文件, 请刷新二维码重新配对</p>
        </div>

        <div v-else-if="isPending" class="filedrop-pair-pending">
            <template v-if="pairingUrl">
                <FileDropQrCode :value="pairingUrl" :size="228" />
                <p class="filedrop-pair-instruction">使用手机扫描二维码, 打开投递页面</p>
                <div class="filedrop-pair-url">
                    <el-input :model-value="pairingUrl" readonly size="small" aria-label="手机配对链接" />
                    <el-button size="small" aria-label="复制配对链接" title="复制链接" @click="copyUrl">
                        <el-icon><CopyDocument /></el-icon>
                    </el-button>
                </div>
                <span class="filedrop-pair-expiry">
                    <el-icon><Clock /></el-icon>
                    {{ remainingLabel }} 后失效
                </span>
            </template>
            <div v-else class="filedrop-pair-state">
                <el-icon><WarningFilled /></el-icon>
                <h3>需要新的二维码</h3>
                <p>配对链接只在创建时返回, 刷新二维码即可继续</p>
            </div>
        </div>

        <section v-if="hasDevices" class="filedrop-device-section" aria-label="已配对设备">
            <div class="filedrop-device-heading">
                <div>
                    <h3>{{ isPending ? '已连接的设备' : '已配对设备' }}</h3>
                    <p>{{ devices.length }} 台设备当前可以投递文件</p>
                </div>
                <span class="filedrop-device-online"><i /> 在线</span>
            </div>
            <div class="filedrop-device-list">
                <article v-for="device in devices" :key="device.pairing_id" class="filedrop-device-item">
                    <span class="filedrop-device-icon" aria-hidden="true"><el-icon><Iphone /></el-icon></span>
                    <div class="filedrop-device-copy">
                        <strong>
                            手机设备 #{{ device.pairing_id }}
                            <em v-if="device.is_latest">最新配对</em>
                        </strong>
                        <span>配对时间 {{ formatDateTime(device.paired_at) }}</span>
                        <span>剩余有效期 {{ deviceRemainingLabel(device.expires_at) }}</span>
                    </div>
                    <el-button
                        type="danger"
                        text
                        size="small"
                        :loading="loading"
                        :aria-label="`撤销手机设备 ${device.pairing_id}`"
                        @click="emit('revoke', device.pairing_id)"
                    >
                        撤销
                    </el-button>
                </article>
            </div>
        </section>

        <template #footer>
            <div class="filedrop-pair-footer">
                <template v-if="isPending">
                    <el-button v-if="session" :disabled="loading" @click="emit('revoke', session.pairing_id ?? undefined)">
                        取消配对
                    </el-button>
                    <el-button type="primary" :loading="loading" @click="emit('regenerate')">
                        <el-icon><Refresh /></el-icon>
                        {{ pairingUrl ? '刷新二维码' : '生成二维码' }}
                    </el-button>
                    <el-button v-if="hasDevices" @click="updateVisible(false)">完成</el-button>
                </template>
                <template v-else-if="hasDevices">
                    <el-button :loading="loading" @click="emit('regenerate')">添加设备</el-button>
                    <el-button type="primary" @click="updateVisible(false)">完成</el-button>
                </template>
                <template v-else-if="isPaired">
                    <el-button type="danger" text @click="emit('revoke')">撤销此设备</el-button>
                    <el-button @click="emit('regenerate')">添加设备</el-button>
                    <el-button type="primary" @click="updateVisible(false)">完成</el-button>
                </template>
                <template v-else>
                    <el-button v-if="!isExpired && session" :disabled="loading" @click="emit('revoke')">
                        取消配对
                    </el-button>
                    <el-button type="primary" :loading="loading" @click="emit('regenerate')">
                        <el-icon><Refresh /></el-icon>
                        {{ pairingUrl && !isExpired ? '刷新二维码' : '生成二维码' }}
                    </el-button>
                </template>
            </div>
        </template>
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

.filedrop-device-section
{
    width: 100%;
    padding: 2px 0 6px;
}

.filedrop-pair-pending + .filedrop-device-section
{
    margin-top: 8px;
    padding-top: 16px;
    border-top: 1px solid var(--border);
}

.filedrop-device-heading
{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 10px;
}

.filedrop-device-heading h3
{
    margin: 0 0 3px;
    color: var(--text);
    font-size: 15px;
}

.filedrop-device-heading p
{
    margin: 0;
    color: var(--muted);
    font-size: 12px;
}

.filedrop-device-online
{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    flex: 0 0 auto;
    color: var(--el-color-success);
    font-size: 12px;
    font-weight: 600;
}

.filedrop-device-online i
{
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
}

.filedrop-device-list
{
    display: grid;
    max-height: 250px;
    gap: 8px;
    overflow: auto;
}

.filedrop-device-item
{
    display: flex;
    min-width: 0;
    padding: 10px;
    align-items: center;
    gap: 10px;
    border: 1px solid var(--border);
    border-radius: calc(var(--radius) - 2px);
    background: color-mix(in srgb, var(--accent) 3%, var(--card-bg));
}

.filedrop-device-icon
{
    display: grid;
    width: 36px;
    height: 36px;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 10px;
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 11%, transparent);
    font-size: 18px;
}

.filedrop-device-copy
{
    display: flex;
    min-width: 0;
    flex: 1;
    flex-direction: column;
    gap: 2px;
}

.filedrop-device-copy strong
{
    display: flex;
    min-width: 0;
    align-items: center;
    gap: 6px;
    color: var(--text);
    font-size: 13px;
}

.filedrop-device-copy em
{
    padding: 1px 6px;
    border-radius: 999px;
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 11%, transparent);
    font-size: 10px;
    font-style: normal;
    font-weight: 600;
}

.filedrop-device-copy span
{
    overflow: hidden;
    color: var(--muted);
    font-size: 11px;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.filedrop-pair-footer
{
    display: flex;
    flex-wrap: wrap;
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
