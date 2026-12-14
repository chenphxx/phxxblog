<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import
{
    CircleCheckFilled,
    CircleCloseFilled,
    Close,
    Delete,
    Document,
    Picture,
    Refresh,
    UploadFilled,
    WarningFilled,
} from '@element-plus/icons-vue'
import
{
    consumeFileDropPairing,
    FileDropApiError,
    getFileDropSession,
    isFileDropUploadCancelled,
    uploadFileDropFile,
} from '@/api/fileDrop'
import { useModulesStore } from '@/stores/modules'
import type { FileDropSession } from '@/types'
import { clearFileDropToken, getFileDropToken, saveFileDropToken } from '@/utils/fileDropStorage'
import { formatFileSize } from '@/utils/format'

type PagePhase = 'loading' | 'waiting' | 'pairing' | 'ready' | 'invalid' | 'error'
type UploadStatus = 'queued' | 'uploading' | 'success' | 'error' | 'cancelled'

interface UploadTask
{
    id: number
    file: File
    status: UploadStatus
    progress: number
    error: string
}

const route = useRoute()
const router = useRouter()
const modules = useModulesStore()

const phase = ref<PagePhase>('loading')
const session = ref<FileDropSession | null>(null)
const token = ref(getFileDropToken())
const unavailableMessage = ref('')
const selectionMessage = ref('')
const clock = ref(Date.now())
const tasks = ref<UploadTask[]>([])
const fileInput = ref<HTMLInputElement>()
const batchRunning = ref(false)

const controllers = new Map<number, AbortController>()
let nextTaskId = 1
let batchCancelled = false
let clockTimer: number | undefined

const remainingSeconds = computed(() =>
{
    if (!session.value) return 0
    return Math.max(0, Math.ceil((Date.parse(session.value.expires_at) - clock.value) / 1000))
})

const remainingLabel = computed(() =>
{
    const seconds = remainingSeconds.value
    if (seconds <= 0) return '已到期'
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    if (hours > 0) return `${hours} 小时 ${minutes} 分钟`
    const remainingMinutes = Math.floor(seconds / 60)
    return `${remainingMinutes} 分 ${seconds % 60} 秒`
})

const maxFiles = computed(() =>
{
    const configured = modules.moduleConfig('filedrop').max_upload_count
    return typeof configured === 'number' ? configured : 0
})

const hasQueued = computed(() => tasks.value.some((task) => task.status === 'queued'))
const hasFinished = computed(() =>
    tasks.value.some((task) => task.status !== 'queued' && task.status !== 'uploading'),
)

function errorMessage(error: unknown): string
{
    return error instanceof Error ? error.message : '请求失败, 请稍后重试'
}

async function restoreStoredSession()
{
    if (!token.value)
    {
        phase.value = 'waiting'
        return
    }
    phase.value = 'loading'
    unavailableMessage.value = ''
    try
    {
        const data = await getFileDropSession(token.value)
        session.value = data
        clock.value = Date.now()
        phase.value = 'ready'
    } catch (error)
    {
        if (error instanceof FileDropApiError && error.status === 401)
        {
            invalidateSession('配对已过期或已撤销, 请在电脑端重新生成二维码')
            return
        }
        phase.value = 'error'
        unavailableMessage.value = errorMessage(error)
    }
}

async function initialize()
{
    await modules.load()
    const rawCode = route.query.code
    const pairingCode = typeof rawCode === 'string' ? rawCode.trim() : ''
    if (!pairingCode)
    {
        await restoreStoredSession()
        return
    }

    phase.value = 'pairing'
    unavailableMessage.value = ''
    try
    {
        const data = await consumeFileDropPairing(pairingCode)
        saveFileDropToken(data.token)
        token.value = data.token
        session.value = { pairing_id: data.pairing_id, status: 'paired', expires_at: data.expires_at }
        clock.value = Date.now()
        phase.value = 'ready'
        await router.replace({ path: '/drop' })
    } catch (error)
    {
        phase.value = 'invalid'
        unavailableMessage.value = errorMessage(error)
    }
}

function invalidateSession(message: string)
{
    clearFileDropToken()
    token.value = ''
    session.value = null
    phase.value = 'invalid'
    unavailableMessage.value = message
    for (const controller of controllers.values())
    {
        controller.abort()
    }
}

function chooseFiles()
{
    if (phase.value === 'ready' && !batchRunning.value)
    {
        fileInput.value?.click()
    }
}

function addFiles(event: Event)
{
    const input = event.target as HTMLInputElement
    const selected = Array.from(input.files ?? [])
    input.value = ''
    if (!selected.length) return

    selectionMessage.value = ''
    const remaining = maxFiles.value > 0 ? Math.max(0, maxFiles.value - tasks.value.length) : selected.length
    const accepted = selected.slice(0, remaining)
    if (accepted.length < selected.length)
    {
        selectionMessage.value = `一次最多选择 ${maxFiles.value} 个文件, 已保留前 ${accepted.length} 个`
    }
    for (const file of accepted)
    {
        tasks.value.push({
            id: nextTaskId++,
            file,
            status: 'queued',
            progress: 0,
            error: '',
        })
    }
}

function removeTask(id: number)
{
    tasks.value = tasks.value.filter((task) => task.id !== id)
    controllers.delete(id)
}

function retryTask(task: UploadTask)
{
    task.status = 'queued'
    task.progress = 0
    task.error = ''
}

function clearFinished()
{
    tasks.value = tasks.value.filter((task) => task.status === 'queued' || task.status === 'uploading')
}

async function startUploads()
{
    if (batchRunning.value || !token.value) return
    batchRunning.value = true
    batchCancelled = false
    selectionMessage.value = ''
    try
    {
        for (const task of tasks.value)
        {
            if (batchCancelled)
            {
                if (task.status === 'queued') task.status = 'cancelled'
                continue
            }
            if (task.status !== 'queued') continue

            task.status = 'uploading'
            task.progress = 0
            task.error = ''
            const controller = new AbortController()
            controllers.set(task.id, controller)
            try
            {
                await uploadFileDropFile(
                    token.value,
                    task.file,
                    (progress) => { task.progress = progress },
                    controller.signal,
                )
                task.status = 'success'
                task.progress = 100
            } catch (error)
            {
                if (isFileDropUploadCancelled(error))
                {
                    task.status = 'cancelled'
                    task.error = '上传已取消'
                } else
                {
                    task.status = 'error'
                    task.error = errorMessage(error)
                }
                if (error instanceof FileDropApiError && error.status === 401)
                {
                    invalidateSession('配对已过期或已撤销, 请重新扫码配对')
                    break
                }
            } finally
            {
                controllers.delete(task.id)
            }
        }
    } finally
    {
        batchRunning.value = false
    }
}

function cancelCurrent()
{
    for (const controller of controllers.values())
    {
        controller.abort()
    }
}

function cancelAll()
{
    batchCancelled = true
    for (const task of tasks.value)
    {
        if (task.status === 'queued') task.status = 'cancelled'
    }
    cancelCurrent()
}

function statusText(task: UploadTask): string
{
    if (task.status === 'queued') return '等待上传'
    if (task.status === 'uploading') return `上传中 ${task.progress}%`
    if (task.status === 'success') return '已送达电脑端'
    if (task.status === 'cancelled') return '已取消'
    return task.error || '上传失败'
}

onMounted(() =>
{
    clockTimer = window.setInterval(() =>
    {
        clock.value = Date.now()
        if (phase.value === 'ready' && remainingSeconds.value <= 0)
        {
            invalidateSession('配对已到期, 请在电脑端重新生成二维码')
        }
    }, 1000)
    void initialize()
})

onBeforeUnmount(() =>
{
    if (clockTimer !== undefined) window.clearInterval(clockTimer)
    cancelAll()
})
</script>

<template>
    <div class="filedrop-page">
        <main class="filedrop-shell">
            <header class="filedrop-header">
                <div class="filedrop-brand">
                    <span class="filedrop-brand-mark" aria-hidden="true">
                        <el-icon><UploadFilled /></el-icon>
                    </span>
                    <div>
                        <p class="filedrop-eyebrow">PHXXBlog</p>
                        <h1>File Drop</h1>
                    </div>
                </div>
                <span v-if="phase === 'ready'" class="filedrop-live"><i /> 已配对</span>
            </header>

            <section v-if="phase === 'loading'" class="filedrop-panel filedrop-centered" aria-live="polite">
                <el-icon class="filedrop-state-icon is-loading"><Refresh /></el-icon>
                <h2>正在连接电脑端</h2>
                <p>正在确认配对状态和剩余有效期</p>
            </section>

            <section v-else-if="phase === 'pairing'" class="filedrop-panel filedrop-centered" aria-live="polite">
                <el-icon class="filedrop-state-icon is-loading"><Refresh /></el-icon>
                <h2>正在完成配对</h2>
                <p>二维码凭证只能使用一次, 请稍候</p>
            </section>

            <section v-else-if="phase === 'waiting'" class="filedrop-panel filedrop-centered">
                <el-icon class="filedrop-state-icon"><WarningFilled /></el-icon>
                <h2>等待扫码配对</h2>
                <p>请在电脑的文章编辑页打开 File Drop 收件箱, 然后用手机扫描二维码</p>
            </section>

            <section v-else-if="phase === 'invalid'" class="filedrop-panel filedrop-centered">
                <el-icon class="filedrop-state-icon is-error"><CircleCloseFilled /></el-icon>
                <h2>无法开始投递</h2>
                <p>{{ unavailableMessage }}</p>
                <el-button v-if="token" type="primary" @click="restoreStoredSession">使用已保存的配对</el-button>
            </section>

            <section v-else-if="phase === 'error'" class="filedrop-panel filedrop-centered">
                <el-icon class="filedrop-state-icon is-error"><CircleCloseFilled /></el-icon>
                <h2>暂时无法连接</h2>
                <p>{{ unavailableMessage }}</p>
                <el-button type="primary" @click="restoreStoredSession">重新连接</el-button>
            </section>

            <template v-else>
                <section class="filedrop-session">
                    <div>
                        <span class="filedrop-session-label">配对有效期</span>
                        <strong>{{ remainingLabel }}</strong>
                    </div>
                    <span class="filedrop-session-id">会话 #{{ session?.pairing_id }}</span>
                </section>

                <section class="filedrop-panel filedrop-upload-panel">
                    <input
                        ref="fileInput"
                        class="filedrop-native-input"
                        type="file"
                        multiple
                        :disabled="batchRunning"
                        @change="addFiles"
                    />
                    <button class="filedrop-picker" type="button" :disabled="batchRunning" @click="chooseFiles">
                        <span class="filedrop-picker-icon"><el-icon><UploadFilled /></el-icon></span>
                        <span>
                            <strong>选择要投递的文件</strong>
                            <small>图片、PDF、Office 文档、压缩包等均可上传</small>
                        </span>
                    </button>
                    <p v-if="maxFiles > 0" class="filedrop-hint">
                        本次最多选择 {{ maxFiles }} 个文件, 单个文件沿用博客上传大小限制
                    </p>
                    <p v-if="selectionMessage" class="filedrop-selection-message">
                        <el-icon><WarningFilled /></el-icon>{{ selectionMessage }}
                    </p>

                    <div v-if="tasks.length" class="filedrop-tasks">
                        <article v-for="task in tasks" :key="task.id" class="filedrop-task" :class="`is-${task.status}`">
                            <span class="filedrop-file-icon">
                                <el-icon><Picture v-if="task.file.type.startsWith('image/')" /><Document v-else /></el-icon>
                            </span>
                            <div class="filedrop-task-body">
                                <div class="filedrop-task-heading">
                                    <strong :title="task.file.name">{{ task.file.name }}</strong>
                                    <span>{{ formatFileSize(task.file.size) }}</span>
                                </div>
                                <div class="filedrop-task-status">
                                    <el-icon v-if="task.status === 'success'"><CircleCheckFilled /></el-icon>
                                    <el-icon v-else-if="task.status === 'error' || task.status === 'cancelled'">
                                        <CircleCloseFilled />
                                    </el-icon>
                                    <span>{{ statusText(task) }}</span>
                                </div>
                                <el-progress
                                    v-if="task.status === 'uploading'"
                                    :percentage="task.progress"
                                    :stroke-width="6"
                                    :show-text="false"
                                    :aria-label="`${task.file.name} 上传进度`"
                                />
                            </div>
                            <div class="filedrop-task-actions">
                                <el-button
                                    v-if="task.status === 'error' || task.status === 'cancelled'"
                                    circle
                                    text
                                    aria-label="重试上传"
                                    title="重试"
                                    @click="retryTask(task)"
                                >
                                    <el-icon><Refresh /></el-icon>
                                </el-button>
                                <el-button
                                    v-if="task.status !== 'uploading'"
                                    circle
                                    text
                                    aria-label="移除文件"
                                    title="移除"
                                    @click="removeTask(task.id)"
                                >
                                    <el-icon><Delete /></el-icon>
                                </el-button>
                            </div>
                        </article>
                    </div>

                    <div v-if="tasks.length" class="filedrop-actions">
                        <el-button
                            v-if="hasQueued && !batchRunning"
                            type="primary"
                            size="large"
                            round
                            @click="startUploads"
                        >
                            上传 {{ tasks.filter((task) => task.status === 'queued').length }} 个文件
                        </el-button>
                        <el-button v-if="batchRunning" type="danger" plain size="large" round @click="cancelAll">
                            <el-icon><Close /></el-icon>
                            取消全部
                        </el-button>
                        <el-button v-if="hasFinished && !batchRunning" text @click="clearFinished">清空已结束项</el-button>
                    </div>
                </section>

                <p class="filedrop-security-note">
                    此设备只有本次配对的文件上传权限, 不能访问博客管理内容 上传完成后, 文件会出现在电脑端收件箱
                </p>
            </template>
        </main>
    </div>
</template>

<style scoped>
.filedrop-page
{
    width: 100%;
    min-height: 100vh;
    min-height: 100dvh;
    padding: max(22px, env(safe-area-inset-top)) 18px max(34px, env(safe-area-inset-bottom));
    overflow-x: clip;
    color: var(--el-text-color-primary);
    background:
        radial-gradient(circle at 8% 0%, color-mix(in srgb, var(--el-color-primary) 20%, transparent), transparent 34rem),
        var(--el-bg-color-page);
}

.filedrop-shell
{
    width: min(100%, 680px);
    margin: 0 auto;
}

.filedrop-header
{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 24px;
}

.filedrop-brand
{
    display: flex;
    align-items: center;
    gap: 12px;
}

.filedrop-brand-mark
{
    display: grid;
    width: 44px;
    height: 44px;
    place-items: center;
    border-radius: 14px;
    color: #fff;
    background: var(--el-color-primary);
    box-shadow: 0 10px 30px color-mix(in srgb, var(--el-color-primary) 28%, transparent);
    font-size: 22px;
}

.filedrop-brand h1
{
    margin: 0;
    font-size: 24px;
    line-height: 1.15;
}

.filedrop-eyebrow
{
    margin: 0 0 2px;
    color: var(--el-text-color-secondary);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
}

.filedrop-live
{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 6px 10px;
    border: 1px solid color-mix(in srgb, var(--el-color-success) 28%, transparent);
    border-radius: 999px;
    color: var(--el-color-success);
    background: color-mix(in srgb, var(--el-color-success) 10%, transparent);
    font-size: 12px;
    font-weight: 700;
}

.filedrop-live i
{
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 0 4px color-mix(in srgb, currentColor 15%, transparent);
}

.filedrop-panel
{
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 22px;
    background: var(--el-bg-color);
    box-shadow: 0 18px 50px color-mix(in srgb, var(--el-text-color-primary) 7%, transparent);
}

.filedrop-centered
{
    display: flex;
    min-height: 300px;
    padding: 34px 28px;
    align-items: center;
    flex-direction: column;
    justify-content: center;
    text-align: center;
}

.filedrop-centered h2
{
    margin: 18px 0 8px;
    font-size: 20px;
}

.filedrop-centered p
{
    max-width: 400px;
    margin: 0 0 22px;
    color: var(--el-text-color-secondary);
    line-height: 1.7;
}

.filedrop-state-icon
{
    color: var(--el-color-warning);
    font-size: 42px;
}

.filedrop-state-icon.is-error
{
    color: var(--el-color-danger);
}

.filedrop-state-icon.is-loading
{
    color: var(--el-color-primary);
    animation: filedrop-spin 1.2s linear infinite;
}

.filedrop-session
{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 14px;
    padding: 15px 18px;
    border-radius: 16px;
    color: var(--el-text-color-primary);
    background: color-mix(in srgb, var(--el-color-primary) 9%, var(--el-bg-color));
}

.filedrop-session-label
{
    display: block;
    margin-bottom: 3px;
    color: var(--el-text-color-secondary);
    font-size: 12px;
}

.filedrop-session strong
{
    font-size: 15px;
}

.filedrop-session-id
{
    color: var(--el-text-color-secondary);
    font: 12px ui-monospace, SFMono-Regular, Consolas, monospace;
}

.filedrop-upload-panel
{
    width: 100%;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    padding: 18px;
}

.filedrop-native-input
{
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
}

.filedrop-picker
{
    display: flex;
    width: 100%;
    min-width: 0;
    min-height: 126px;
    padding: 22px;
    align-items: center;
    gap: 16px;
    border: 1px dashed color-mix(in srgb, var(--el-color-primary) 55%, var(--el-border-color));
    border-radius: 17px;
    color: inherit;
    background: color-mix(in srgb, var(--el-color-primary) 5%, var(--el-bg-color));
    text-align: left;
    cursor: pointer;
    transition: 160ms ease;
}

.filedrop-picker:active
{
    transform: scale(0.99);
}

.filedrop-picker:disabled
{
    opacity: 0.55;
    cursor: not-allowed;
}

.filedrop-picker-icon
{
    display: grid;
    width: 48px;
    height: 48px;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 15px;
    color: var(--el-color-primary);
    background: color-mix(in srgb, var(--el-color-primary) 14%, transparent);
    font-size: 25px;
}

.filedrop-picker strong,
.filedrop-picker small
{
    display: block;
}

.filedrop-picker > span:last-child
{
    min-width: 0;
    flex: 1;
}

.filedrop-picker strong
{
    max-width: 100%;
    margin-bottom: 5px;
    overflow: hidden;
    font-size: 16px;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.filedrop-picker small
{
    color: var(--el-text-color-secondary);
    font-size: 12px;
    line-height: 1.55;
}

.filedrop-hint
{
    margin: 10px 3px 0;
    color: var(--el-text-color-secondary);
    font-size: 12px;
}

.filedrop-selection-message
{
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 10px 3px 0;
    color: var(--el-color-warning);
    font-size: 12px;
}

.filedrop-tasks
{
    display: grid;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    gap: 10px;
    margin-top: 16px;
    overflow: hidden;
}

.filedrop-task
{
    display: flex;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    align-items: center;
    gap: 11px;
    overflow: hidden;
    padding: 12px;
    border: 1px solid var(--el-border-color-extra-light);
    border-radius: 14px;
    background: var(--el-fill-color-lighter);
}

.filedrop-file-icon
{
    display: grid;
    width: 38px;
    height: 38px;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 11px;
    color: var(--el-color-primary);
    background: color-mix(in srgb, var(--el-color-primary) 11%, transparent);
    font-size: 19px;
}

.filedrop-task-body
{
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    flex: 1;
}

.filedrop-task-heading
{
    display: flex;
    min-width: 0;
    max-width: 100%;
    align-items: baseline;
    gap: 8px;
    overflow: hidden;
}

.filedrop-task-heading strong
{
    display: block;
    width: 0;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    flex: 1 1 0;
    font-size: 13px;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.filedrop-task-heading span
{
    flex: 0 0 auto;
    color: var(--el-text-color-secondary);
    font-size: 11px;
}

.filedrop-task-status
{
    display: flex;
    align-items: center;
    gap: 4px;
    margin: 5px 0 7px;
    color: var(--el-text-color-secondary);
    font-size: 11px;
}

.filedrop-task.is-success .filedrop-task-status
{
    color: var(--el-color-success);
}

.filedrop-task.is-error .filedrop-task-status,
.filedrop-task.is-cancelled .filedrop-task-status
{
    color: var(--el-color-danger);
}

.filedrop-task-actions
{
    display: flex;
    flex: 0 0 auto;
}

.filedrop-actions
{
    display: flex;
    align-items: center;
    flex-direction: column;
    gap: 8px;
    margin-top: 18px;
}

.filedrop-actions .el-button
{
    width: 100%;
    margin-left: 0;
}

.filedrop-security-note
{
    margin: 16px 10px 0;
    color: var(--el-text-color-secondary);
    font-size: 11px;
    line-height: 1.65;
    text-align: center;
}

@keyframes filedrop-spin
{
    to
    {
        transform: rotate(360deg);
    }
}

@media (min-width: 720px)
{
    .filedrop-page
    {
        padding-top: 60px;
    }

    .filedrop-upload-panel
    {
        padding: 24px;
    }
}

@media (prefers-reduced-motion: reduce)
{
    .filedrop-state-icon.is-loading
    {
        animation: none;
    }
}
</style>
