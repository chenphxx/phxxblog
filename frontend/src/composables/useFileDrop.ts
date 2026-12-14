import { onScopeDispose, reactive } from 'vue'
import { fileDropApi } from '@/api/fileDrop'
import { useModulesStore } from '@/stores/modules'
import type { FileDropItem, FileDropPairingState } from '@/types'

interface FileDropState
{
    session: FileDropPairingState | null
    files: FileDropItem[]
    pairingUrl: string
    dialogVisible: boolean
    initialized: boolean
    loading: boolean
    actionLoading: boolean
    error: string
    pollingError: string
}

const state = reactive<FileDropState>({
    session: null,
    files: [],
    pairingUrl: '',
    dialogVisible: false,
    initialized: false,
    loading: false,
    actionLoading: false,
    error: '',
    pollingError: '',
})

/** 多个组件共用同一个轮询器, 只有最后一个使用方离开后才真正停止请求 */
const pollingOwners = new Set<symbol>()
let pollTimer: number | undefined
let requestInFlight = false
let consecutiveFailures = 0
let visibilityListening = false

function errorText(error: unknown): string
{
    const responseMessage = (error as { response?: { data?: { message?: string } } })?.response?.data?.message
    return responseMessage || (error instanceof Error ? error.message : '收件箱请求失败')
}

export function useFileDrop()
{
    const modules = useModulesStore()
    const owner = Symbol('filedrop-inbox')

    function intervalMs(): number
    {
        const configured = modules.moduleConfig('filedrop').poll_interval_seconds
        return (typeof configured === 'number' ? configured : 3) * 1000
    }

    async function loadState(silent: boolean)
    {
        const currentPairingId = state.session?.pairing_id ?? undefined
        const session = await fileDropApi.status(currentPairingId, silent)
        state.session = session
        if (session.pairing_id)
        {
            const page = await fileDropApi.inbox(session.pairing_id, silent)
            state.files = page.items
        } else
        {
            state.files = []
        }
        state.initialized = true
        state.pollingError = ''
    }

    function clearTimer()
    {
        if (pollTimer !== undefined)
        {
            window.clearTimeout(pollTimer)
            pollTimer = undefined
        }
    }

    function shouldPoll(): boolean
    {
        return pollingOwners.size > 0 && document.visibilityState === 'visible'
    }

    function scheduleNext(delay = intervalMs())
    {
        clearTimer()
        if (!shouldPoll()) return
        pollTimer = window.setTimeout(() => { void pollOnce() }, delay)
    }

    async function pollOnce()
    {
        if (requestInFlight || !shouldPoll()) return
        requestInFlight = true
        try
        {
            await loadState(true)
            consecutiveFailures = 0
        } catch
        {
            consecutiveFailures += 1
            state.pollingError = '收件箱同步暂时中断, 正在自动重试'
        } finally
        {
            requestInFlight = false
            const retryDelay = Math.min(intervalMs() * 2 ** Math.min(consecutiveFailures, 4), 30000)
            scheduleNext(retryDelay)
        }
    }

    /**
     * @brief 立即刷新配对状态与当前收件箱
     *
     * @param silent 为 true 时由轮询自身记录错误, 不弹出全局提示
     */
    async function refresh(silent = false): Promise<void>
    {
        if (requestInFlight) return
        requestInFlight = true
        state.loading = !state.initialized
        try
        {
            await loadState(silent)
            state.error = ''
            consecutiveFailures = 0
        } catch (error)
        {
            const message = errorText(error)
            if (silent)
            {
                state.pollingError = '收件箱同步暂时中断, 正在自动重试'
            } else
            {
                state.error = message
                throw error
            }
        } finally
        {
            requestInFlight = false
            state.loading = false
            scheduleNext()
        }
    }

    /** 新建一次性配对会话并打开二维码对话框 */
    async function createPairing(): Promise<boolean>
    {
        if (state.actionLoading) return false
        state.actionLoading = true
        try
        {
            const pairing = await fileDropApi.createPairing()
            state.pairingUrl = pairing.pairing_url
            state.session = {
                pairing_id: pairing.pairing_id,
                status: 'pending',
                created_at: new Date().toISOString(),
                expires_at: pairing.expires_at,
                paired_at: null,
                can_upload: false,
                pending_count: 0,
                devices: state.session?.devices ?? [],
            }
            state.files = []
            state.error = ''
            state.dialogVisible = true
            scheduleNext()
            return true
        } catch
        {
            return false
        } finally
        {
            state.actionLoading = false
        }
    }

    async function consumeFile(item: Pick<FileDropItem, 'id'>): Promise<FileDropItem>
    {
        const updated = await fileDropApi.consume(item.id)
        const index = state.files.findIndex((row) => row.id === item.id)
        if (index >= 0) state.files[index] = updated
        return updated
    }

    async function removeFile(item: FileDropItem): Promise<void>
    {
        await fileDropApi.remove(item.id)
        state.files = state.files.filter((row) => row.id !== item.id)
    }

    async function revokePairing(pairingId?: number): Promise<void>
    {
        const targetId = pairingId ?? state.session?.pairing_id
        if (!targetId) return
        state.actionLoading = true
        try
        {
            const revokingPending = state.session?.status === 'pending' && state.session.pairing_id === targetId
            state.session = await fileDropApi.revoke(targetId)
            if (revokingPending) state.pairingUrl = ''
        } finally
        {
            state.actionLoading = false
        }
    }

    function handleVisibilityChange()
    {
        if (document.visibilityState === 'hidden')
        {
            clearTimer()
            return
        }
        consecutiveFailures = 0
        void refresh(true)
    }

    function startPolling()
    {
        pollingOwners.add(owner)
        if (!visibilityListening)
        {
            document.addEventListener('visibilitychange', handleVisibilityChange)
            visibilityListening = true
        }
        if (document.visibilityState === 'visible')
        {
            void refresh(true)
        }
    }

    function stopPolling()
    {
        pollingOwners.delete(owner)
        if (pollingOwners.size === 0)
        {
            clearTimer()
            if (visibilityListening)
            {
                document.removeEventListener('visibilitychange', handleVisibilityChange)
                visibilityListening = false
            }
        }
    }

    onScopeDispose(stopPolling)

    return {
        state,
        startPolling,
        stopPolling,
        refresh,
        createPairing,
        consumeFile,
        removeFile,
        revokePairing,
    }
}
