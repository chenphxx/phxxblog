import axios from 'axios'
import http from './http'
import type
{
    FileDropItem,
    FileDropPairing,
    FileDropPairingState,
    FileDropSession,
    FileDropToken,
    Page,
} from '@/types'

/**
 * 手机端 File Drop 请求失败
 *
 * 与博客 API 实例分开, 这样手机 401 不会被误判成管理员登录过期, 也不会尝试刷新博客 JWT
 */
export class FileDropApiError extends Error
{
    readonly status?: number

    constructor(message: string, status?: number)
    {
        super(message)
        this.name = 'FileDropApiError'
        this.status = status
    }
}

interface ApiEnvelope<T>
{
    code: number
    message: string
    data: T
}

const mobileClient = axios.create({
    baseURL: '/api/v1',
    timeout: 0,
})

function toApiError(error: unknown): FileDropApiError
{
    if (axios.isAxiosError(error))
    {
        const status = error.response?.status
        const message = error.response?.data?.message || error.message || '请求失败'
        return new FileDropApiError(message, status)
    }
    return new FileDropApiError(error instanceof Error ? error.message : '请求失败')
}

function authConfig(token: string)
{
    return { headers: { Authorization: `Bearer ${token}` } }
}

/**
 * @brief 用一次性凭证完成手机配对
 *
 * @param pairingCode 二维码中的一次性配对凭证
 * @returns 受限投递令牌与有效期
 */
export async function consumeFileDropPairing(pairingCode: string): Promise<FileDropToken>
{
    try
    {
        const response = await mobileClient.post<ApiEnvelope<FileDropToken>>('/filedrop/pair/consume', {
            pairing_code: pairingCode,
        })
        return response.data.data
    } catch (error)
    {
        throw toApiError(error)
    }
}

/**
 * @brief 用手机本地保存的令牌恢复会话
 *
 * @param token 配对后签发的受限投递令牌
 * @returns 当前有效会话
 */
export async function getFileDropSession(token: string): Promise<FileDropSession>
{
    try
    {
        const response = await mobileClient.get<ApiEnvelope<FileDropSession>>('/filedrop/session', authConfig(token))
        return response.data.data
    } catch (error)
    {
        throw toApiError(error)
    }
}

/**
 * @brief 上传一个手机文件并报告上传进度
 *
 * @param token 受限投递令牌
 * @param file 待上传文件
 * @param onProgress 进度回调, 取值 0-100
 * @param signal 用于取消上传的 AbortSignal
 * @returns 后端创建的收件箱文件
 */
export async function uploadFileDropFile(
    token: string,
    file: File,
    onProgress: (progress: number) => void,
    signal?: AbortSignal,
): Promise<FileDropItem>
{
    const form = new FormData()
    form.append('files', file, file.name)
    try
    {
        const response = await mobileClient.post<ApiEnvelope<FileDropItem[]>>('/filedrop/upload', form, {
            ...authConfig(token),
            signal,
            onUploadProgress: (event) =>
            {
                if (!event.total) return
                onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)))
            },
        })
        const item = response.data.data[0]
        if (!item)
        {
            throw new FileDropApiError('服务器未返回上传结果')
        }
        onProgress(100)
        return item
    } catch (error)
    {
        if (isFileDropUploadCancelled(error))
        {
            throw error
        }
        throw toApiError(error)
    }
}

/** 是否为用户主动取消的上传 */
export function isFileDropUploadCancelled(error: unknown): boolean
{
    return axios.isCancel(error) || (axios.isAxiosError(error) && error.code === 'ERR_CANCELED')
}

/** 电脑端收件箱请求, 沿用博客 JWT、权限与静默刷新 */
export const fileDropApi =
{
    createPairing: () => http.post<FileDropPairing>('/filedrop/pair'),
    status: (pairingId?: number, silent = false) =>
        http.get<FileDropPairingState>('/filedrop/status', {
            params: pairingId ? { pairing_id: pairingId } : undefined,
            silent,
        }),
    inbox: (pairingId?: number, silent = false) =>
        http.get<Page<FileDropItem>>('/filedrop/inbox', {
            params: { pairing_id: pairingId || undefined, page_size: 100 },
            silent,
        }),
    consume: (dropId: number) => http.post<FileDropItem>(`/filedrop/${dropId}/consume`),
    remove: (dropId: number) => http.delete<null>(`/filedrop/${dropId}`),
    revoke: (pairingId: number) => http.delete<FileDropPairingState>(`/filedrop/pair/${pairingId}`),
}
