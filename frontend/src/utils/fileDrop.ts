import type { FileDropItem } from '@/types'

/** File Drop 拖拽专用 MIME, 避免把普通文件、链接或编辑器内部拖拽误判为收件箱投递 */
export const FILE_DROP_DRAG_MIME = 'application/x-phxxblog-filedrop'

export interface FileDropDragPayload
{
    id: number
    media_id: number | null
    name: string
    mime_type: string | null
    size: number
    type: string
    url: string
}

const MARKDOWN_IMAGE_EXTENSIONS = new Set(['png', 'jpg', 'jpeg', 'gif', 'webp'])

function fileExtension(name: string): string
{
    const dot = name.lastIndexOf('.')
    return dot >= 0 ? name.slice(dot + 1).toLowerCase() : ''
}

function escapeMarkdownLabel(value: string): string
{
    return value.replace(/[\r\n]+/g, ' ').replace(/([\\`*_[\]<>])/g, '\\$1')
}

function escapeMarkdownDestination(value: string): string
{
    return value.replace(/\\/g, '%5C').replace(/\(/g, '%28').replace(/\)/g, '%29').replace(/\s/g, '%20')
}

/** 图片按安全扩展名插入 Markdown 图片, 其他文件一律生成下载链接 */
export function buildFileDropMarkdown(item: Pick<FileDropItem, 'name' | 'url' | 'type' | 'available'>): string
{
    if (!item.available || !item.url) return ''
    const label = escapeMarkdownLabel(item.name)
    const destination = escapeMarkdownDestination(item.url)
    if (item.type === 'image' && MARKDOWN_IMAGE_EXTENSIONS.has(fileExtension(item.name)))
    {
        return `![${label}](${destination})`
    }
    return `[${label}](${destination})`
}

function toDragPayload(item: FileDropItem): FileDropDragPayload
{
    return {
        id: item.id,
        media_id: item.media_id ?? null,
        name: item.name,
        mime_type: item.mime_type ?? null,
        size: item.size,
        type: item.type,
        url: item.url,
    }
}

/** 写入收件箱拖拽数据 */
export function writeFileDropDrag(event: DragEvent, item: FileDropItem)
{
    if (!item.available || !event.dataTransfer) return
    event.dataTransfer.effectAllowed = 'copy'
    event.dataTransfer.setData(FILE_DROP_DRAG_MIME, JSON.stringify(toDragPayload(item)))
}

/** 读取收件箱拖拽数据; 非 File Drop 来源或损坏数据返回 null */
export function readFileDropDrag(event: DragEvent): FileDropDragPayload | null
{
    const raw = event.dataTransfer?.getData(FILE_DROP_DRAG_MIME)
    if (!raw) return null
    try
    {
        const value = JSON.parse(raw) as Partial<FileDropDragPayload>
        if (
            typeof value.id !== 'number'
            || typeof value.name !== 'string'
            || typeof value.url !== 'string'
            || typeof value.size !== 'number'
            || typeof value.type !== 'string'
        )
        {
            return null
        }
        return {
            id: value.id,
            media_id: typeof value.media_id === 'number' ? value.media_id : null,
            name: value.name,
            mime_type: typeof value.mime_type === 'string' ? value.mime_type : null,
            size: value.size,
            type: value.type,
            url: value.url,
        }
    } catch
    {
        return null
    }
}
