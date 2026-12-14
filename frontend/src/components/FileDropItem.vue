<script setup lang="ts">
import { computed } from 'vue'
import { Document, Picture } from '@element-plus/icons-vue'
import type { FileDropItem } from '@/types'
import { formatDateTime } from '@/utils/datetime'
import { formatFileSize } from '@/utils/format'

const props = defineProps<{ item: FileDropItem }>()
const isImage = computed(() => props.item.type === 'image' && props.item.mime_type !== 'image/svg+xml')
const statusLabel = computed(() => props.item.status === 'consumed' ? '已使用' : props.item.status === 'expired' ? '已过期' : '待插入')
</script>

<template>
    <article class="filedrop-item" :class="[`is-${item.status}`, { 'is-unavailable': !item.available }]">
        <span class="filedrop-item-thumb"><img v-if="isImage && item.available" :src="item.url" alt="" loading="lazy" /><el-icon v-else><Picture v-if="item.type === 'video'" /><Document v-else /></el-icon></span>
        <div class="filedrop-item-copy"><strong :title="item.name">{{ item.name }}</strong><span>{{ formatFileSize(item.size) }} · {{ formatDateTime(item.created_at) }}</span><span class="filedrop-item-status">{{ item.available ? statusLabel : '媒体已删除' }}</span></div>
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
