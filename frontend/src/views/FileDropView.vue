<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CircleCheckFilled, CircleCloseFilled, Refresh, UploadFilled, WarningFilled } from '@element-plus/icons-vue'
import { consumeFileDropPairing, FileDropApiError, getFileDropSession, uploadFileDropFile } from '@/api/fileDrop'
import { useModulesStore } from '@/stores/modules'
import type { FileDropSession } from '@/types'
import { clearFileDropToken, getFileDropToken, saveFileDropToken } from '@/utils/fileDropStorage'
import { formatFileSize } from '@/utils/format'

type PagePhase = 'loading' | 'pairing' | 'ready' | 'waiting' | 'invalid' | 'error'
const route = useRoute()
const router = useRouter()
const modules = useModulesStore()
const phase = ref<PagePhase>('loading')
const session = ref<FileDropSession | null>(null)
const token = ref(getFileDropToken())
const message = ref('')
const selectedFile = ref<File | null>(null)
const uploading = ref(false)
const uploadedName = ref('')

async function restore()
{
    if (!token.value)
    {
        phase.value = 'waiting'
        return
    }
    phase.value = 'loading'
    try
    {
        session.value = await getFileDropSession(token.value)
        phase.value = 'ready'
    } catch (error)
    {
        if (error instanceof FileDropApiError && error.status === 401)
        {
            clearFileDropToken()
            token.value = ''
            message.value = '配对已过期或已撤销, 请在电脑端重新生成二维码'
            phase.value = 'invalid'
            return
        }
        message.value = error instanceof Error ? error.message : '请求失败'
        phase.value = 'error'
    }
}

async function initialize()
{
    await modules.load()
    const code = typeof route.query.code === 'string' ? route.query.code.trim() : ''
    if (!code)
    {
        await restore()
        return
    }
    phase.value = 'pairing'
    try
    {
        const data = await consumeFileDropPairing(code)
        saveFileDropToken(data.token)
        token.value = data.token
        session.value = { pairing_id: data.pairing_id, status: 'paired', expires_at: data.expires_at }
        await router.replace({ path: '/drop' })
        phase.value = 'ready'
    } catch (error)
    {
        message.value = error instanceof Error ? error.message : '配对失败'
        phase.value = 'invalid'
    }
}

function chooseFile()
{
    document.querySelector<HTMLInputElement>('#filedrop-basic-file')?.click()
}

function onFileChange(event: Event)
{
    const input = event.target as HTMLInputElement
    selectedFile.value = input.files?.[0] ?? null
    uploadedName.value = ''
    input.value = ''
}

async function upload()
{
    if (!selectedFile.value || !token.value || uploading.value) return
    uploading.value = true
    try
    {
        const result = await uploadFileDropFile(token.value, selectedFile.value, () => {})
        uploadedName.value = result.name
        selectedFile.value = null
    } finally
    {
        uploading.value = false
    }
}

onMounted(() => { void initialize() })
</script>

<template>
    <div class="filedrop-page">
        <main class="filedrop-shell">
            <header class="filedrop-header">
                <div class="filedrop-brand">
                    <span class="filedrop-brand-mark" aria-hidden="true"><el-icon><UploadFilled /></el-icon></span>
                    <div><p class="filedrop-eyebrow">PHXXBlog</p><h1>File Drop</h1></div>
                </div>
                <span v-if="phase === 'ready'" class="filedrop-live"><i /> 已配对</span>
            </header>
            <section v-if="phase === 'loading' || phase === 'pairing'" class="filedrop-panel filedrop-centered">
                <el-icon class="filedrop-state-icon is-loading"><Refresh /></el-icon>
                <h2>{{ phase === 'pairing' ? '正在完成配对' : '正在连接电脑端' }}</h2>
            </section>
            <section v-else-if="phase === 'waiting'" class="filedrop-panel filedrop-centered">
                <el-icon class="filedrop-state-icon"><WarningFilled /></el-icon>
                <h2>等待扫码配对</h2><p>请在电脑文章编辑页打开 File Drop 收件箱后扫描二维码</p>
            </section>
            <section v-else-if="phase === 'invalid' || phase === 'error'" class="filedrop-panel filedrop-centered">
                <el-icon class="filedrop-state-icon is-error"><CircleCloseFilled /></el-icon>
                <h2>暂时无法投递</h2><p>{{ message }}</p>
            </section>
            <template v-else>
                <section class="filedrop-session"><div><span class="filedrop-session-label">当前会话</span><strong>已连接电脑端</strong></div><span class="filedrop-session-id">#{{ session?.pairing_id }}</span></section>
                <section class="filedrop-panel filedrop-upload-panel">
                    <input id="filedrop-basic-file" class="filedrop-native-input" type="file" @change="onFileChange" />
                    <button class="filedrop-picker" type="button" :disabled="uploading" @click="chooseFile">
                        <span class="filedrop-picker-icon"><el-icon><UploadFilled /></el-icon></span>
                        <span><strong>{{ selectedFile?.name || '选择一张图片或文件' }}</strong><small v-if="selectedFile">{{ formatFileSize(selectedFile.size) }}</small><small v-else>选择后即可投递到电脑端收件箱</small></span>
                    </button>
                    <div v-if="selectedFile || uploadedName" class="filedrop-actions">
                        <el-button v-if="selectedFile" type="primary" size="large" round :loading="uploading" @click="upload">投递到电脑</el-button>
                        <span v-else class="filedrop-task-status"><el-icon><CircleCheckFilled /></el-icon> {{ uploadedName }} 已送达电脑端</span>
                    </div>
                </section>
                <p class="filedrop-security-note">此设备只能向当前配对会话投递文件, 不能访问博客管理内容</p>
            </template>
        </main>
    </div>
</template>

<style scoped>
.filedrop-page
{
    min-height: 100vh;
    min-height: 100dvh;
    padding: max(22px, env(safe-area-inset-top)) 18px max(34px, env(safe-area-inset-bottom));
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

.filedrop-picker strong
{
    margin-bottom: 5px;
    font-size: 16px;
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
    gap: 10px;
    margin-top: 16px;
}

.filedrop-task
{
    display: flex;
    align-items: center;
    gap: 11px;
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
    flex: 1;
}

.filedrop-task-heading
{
    display: flex;
    align-items: baseline;
    gap: 8px;
}

.filedrop-task-heading strong
{
    min-width: 0;
    overflow: hidden;
    flex: 1;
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
