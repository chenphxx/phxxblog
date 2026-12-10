<script setup lang="ts">
/**
 * @brief 管理后台统一吸顶工具栏
 *
 * 左侧承载筛选或状态信息, 右侧承载当前页面的主要操作
 * 吸顶位置、层级、边框与背景由后台样式库统一控制
 */
defineProps
<{
    /** 筛选区的无障碍分组名称 */
    filtersLabel?: string
    /** 操作区的无障碍分组名称 */
    actionsLabel?: string
}>()
</script>

<template>
    <div class="admin-toolbar">
        <div
            class="admin-toolbar-filters"
            :role="filtersLabel ? 'group' : undefined"
            :aria-label="filtersLabel"
        >
            <slot name="filters" />
        </div>
        <div
            class="admin-toolbar-actions"
            :role="actionsLabel ? 'group' : undefined"
            :aria-label="actionsLabel"
        >
            <slot name="actions" />
        </div>
    </div>
</template>
