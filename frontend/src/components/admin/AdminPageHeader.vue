<script setup lang="ts">
/**
 * @brief 管理后台统一页面标题
 *
 * 只承载页面标题与层级信息; 筛选和页面操作统一由下方的 AdminPageToolbar 承载
 */
defineProps
<{
    /** 页面标题 */
    title: string
    /** 标题上方的小标签 */
    eyebrow?: string
}>()
</script>

<template>
    <header class="admin-page-header">
        <div class="admin-page-heading">
            <span v-if="eyebrow" class="admin-page-eyebrow">{{ eyebrow }}</span>
            <h2>{{ title }}</h2>
        </div>
    </header>
</template>
