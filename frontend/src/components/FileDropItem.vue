<script setup lang="ts">
import { computed } from 'vue'
import { Delete, Document, Picture, Upload } from '@element-plus/icons-vue'
import type { FileDropItem } from '@/types'
import { formatDateTime } from '@/utils/datetime'
import { writeFileDropDrag } from '@/utils/fileDrop'
import { formatFileSize } from '@/utils/format'

const props = withDefaults(defineProps<{ item: FileDropItem; allowInsert?: boolean }>(), {
    allowInsert: true,
})
const emit = defineEmits<
{
    (e: 'preview', item: FileDropItem): void
    (e: 'insert', item: FileDropItem): void
    (e: 'remove', item: FileDropItem): void
}>()

const isImage = computed(() => props.item.type === 'image' && props.item.mime_type !== 'image/svg+xml')
const statusLabel = computed(() =>
{
    if (!props.allowInsert && props.item.status === 'pending') return '已收到'
    if (props.item.status === 'consumed') return '已使用'
    if (props.item.status === 'expired') return '已过期'
    return '待插入'
})
const canInsert = computed(() => props.item.available && props.item.status !== 'expired')
const canDrag = computed(() => props.allowInsert && canInsert.value)

function onDragStart(event: DragEvent)
{
    writeFileDropDrag(event, props.item)
}
</script>

<template>
    <article
        class="filedrop-item"
        :class="[`is-${item.status}`, { 'is-unavailable': !item.available }]"
        :draggable="canDrag"
        @dragstart="onDragStart"
    >
        <button
            v-if="item.available"
            class="filedrop-item-thumb"
            type="button"
            :aria-label="`预览 ${item.name}`"
            :title="`预览 ${item.name}`"
            @click="emit('preview', item)"
        >
            <img v-if="isImage" :src="item.url" alt="" draggable="false" loading="lazy" />
            <el-icon v-else><Picture v-if="item.type === 'video'" /><Document v-else /></el-icon>
        </button>
        <span v-else class="filedrop-item-thumb is-disabled">
            <el-icon><Document /></el-icon>
        </span>

        <div class="filedrop-item-copy">
            <strong :title="item.name">{{ item.name }}</strong>
            <span>{{ formatFileSize(item.size) }} · {{ formatDateTime(item.created_at) }}</span>
            <span class="filedrop-item-status">{{ item.available ? statusLabel : '媒体已删除' }}</span>
        </div>

        <div class="filedrop-item-actions">
            <el-button
                v-if="allowInsert"
                type="primary"
                size="small"
                :disabled="!canInsert"
                :aria-label="`插入 ${item.name}`"
                @click="emit('insert', item)"
            >
                <el-icon><Upload /></el-icon>
                {{ item.status === 'consumed' ? '再次插入' : '插入' }}
            </el-button>
            <el-button
                text
                circle
                size="small"
                :aria-label="`删除收件箱记录 ${item.name}`"
                title="删除收件箱记录"
                @click="emit('remove', item)"
            >
                <el-icon><Delete /></el-icon>
            </el-button>
        </div>
    </article>
</template>

<style scoped>
.filedrop-item
{
    display: flex;
    min-width: 0;
    padding: 9px;
    align-items: center;
    gap: 9px;
    border: 1px solid var(--border);
    border-radius: calc(var(--radius) - 2px);
    background: var(--card-bg);
    cursor: grab;
    transition: border-color 160ms ease, box-shadow 160ms ease, opacity 160ms ease;
}

.filedrop-item:hover
{
    border-color: color-mix(in srgb, var(--accent) 40%, var(--border));
    box-shadow: var(--shadow);
}

.filedrop-item:active
{
    cursor: grabbing;
}

.filedrop-item.is-consumed
{
    background: color-mix(in srgb, var(--accent) 4%, var(--card-bg));
}

.filedrop-item.is-expired,
.filedrop-item.is-unavailable
{
    opacity: 0.68;
    cursor: default;
}

.filedrop-item-thumb
{
    display: grid;
    width: 44px;
    height: 44px;
    padding: 0;
    flex: 0 0 auto;
    place-items: center;
    overflow: hidden;
    border: 0;
    border-radius: 9px;
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 10%, transparent);
    font-size: 20px;
    cursor: zoom-in;
}

.filedrop-item-thumb img
{
    width: 100%;
    height: 100%;
    object-fit: cover;
}

.filedrop-item-thumb.is-disabled
{
    cursor: default;
}

.filedrop-item-copy
{
    display: flex;
    min-width: 0;
    flex: 1;
    flex-direction: column;
    gap: 2px;
}

.filedrop-item-copy strong
{
    overflow: hidden;
    color: var(--text);
    font-size: 12px;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.filedrop-item-copy > span
{
    overflow: hidden;
    color: var(--muted);
    font-size: 10px;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.filedrop-item-copy .filedrop-item-status
{
    color: var(--accent);
    font-weight: 600;
}

.filedrop-item.is-consumed .filedrop-item-status
{
    color: var(--muted);
}

.filedrop-item.is-expired .filedrop-item-status
{
    color: var(--el-color-danger);
}

.filedrop-item-actions
{
    display: flex;
    flex: 0 0 auto;
    align-items: center;
}
</style>
