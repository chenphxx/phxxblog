<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Lock, Refresh } from '@element-plus/icons-vue'
import { modulesApi } from '@/api'
import { useModulesStore } from '@/stores/modules'
import type { ModuleInfo } from '@/types'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import AdminPageToolbar from '@/components/admin/AdminPageToolbar.vue'
import ModuleIllustration from '@/components/admin/ModuleIllustration.vue'

/**
 * @brief 后台 - 模块管理
 *
 * 展示系统里注册的全部能力(后端模块注册表), 只负责"开启 / 禁用":
 *   - 核心模块锁定, 不允许禁用; 禁用后它的接口 404, 前台与后台入口一起消失
 *   - 模块自己的参数不在这里配: 声明了参数的功能启用后, 到"系统设置"里配置
 *   - 每个非核心模块还能设"可见范围": 公开(所有访客可用) / 仅管理员(只有站点管理
 *     权限的账号可用); 配成仅管理员后, 前台连它的入口与接口都不再对访客开放
 *
 * 这样开关与参数各归一处: 这里回答"这个能力在不在", 系统设置回答"它怎么工作"
 *
 * 修改先落在本地草稿里, 点"保存"才提交; 提交后清空草稿并刷新前台的模块状态,
 * 因此侧栏与后台菜单会立刻跟着变
 */

const moduleStore = useModulesStore()

const modules = ref<ModuleInfo[]>([])
const categories = ref<Record<string, string>>({})
const visibilities = ref<Record<string, string>>({})
const loading = ref(true)
const saving = ref(false)

/** 开关与可见范围的本地草稿 */
const draftEnabled = ref<Record<string, boolean>>({})
const draftVisibility = ref<Record<string, string>>({})

/** 把后端返回的模块清单写进草稿 */
function resetDraft(list: ModuleInfo[])
{
    draftEnabled.value = Object.fromEntries(list.map((item) => [item.id, item.enabled]))
    draftVisibility.value = Object.fromEntries(list.map((item) => [item.id, item.visibility]))
}

/** 当前模块是否有未保存的改动 */
function isDirty(item: ModuleInfo): boolean
{
    return (
        draftEnabled.value[item.id] !== item.enabled ||
        (visibilityEditable(item) && draftVisibility.value[item.id] !== item.visibility)
    )
}

/** 有改动的模块 id(只有这些会提交) */
const dirtyIds = computed(() => modules.value.filter((item) => isDirty(item)).map((item) => item.id))

/** 可见范围是不是可调的: 核心模块与"管理后台自身的能力"都由模块声明固定 */
function visibilityEditable(item: ModuleInfo): boolean
{
    return !item.locked && !item.visibility_fixed
}

/** 可见范围固定时给一句理由: 后台自身的能力与"站点基本盘"固定下来的原因不同 */
function visibilityFixedHint(item: ModuleInfo): string
{
    if (item.visibility_fixed) return '管理后台自身的内容固定为"仅管理员", 不允许修改'
    return '核心模块是站点基本盘, 可见范围不允许修改'
}

/** 卡片里只放简短的固定原因, 完整说明留给悬停提示 */
function visibilityHint(item: ModuleInfo): string
{
    if (visibilityEditable(item)) return '控制谁可以访问这项功能'
    if (item.visibility_fixed) return '后台能力 · 固定'
    return '核心能力 · 固定'
}

/**
 * 按本地草稿计算每个模块是否真正可用
 *
 * 后端返回的 available 只代表已保存状态; 卡片需要随着用户拨动开关立即反映依赖关系
 */
const draftAvailability = computed<Record<string, boolean>>(() =>
{
    const byId = new Map(modules.value.map((item) => [item.id, item]))
    const resolved: Record<string, boolean> = {}
    const resolving = new Set<string>()

    function resolve(id: string): boolean
    {
        if (id in resolved) return resolved[id]
        const item = byId.get(id)
        if (!item || !draftEnabled.value[id] || resolving.has(id))
        {
            resolved[id] = false
            return false
        }

        resolving.add(id)
        const available = item.depends_on.every((dependency) => resolve(dependency))
        resolving.delete(id)
        resolved[id] = available
        return available
    }

    for (const item of modules.value) resolve(item.id)
    return resolved
})

/** 当前草稿里被禁用的直接依赖 */
function draftDisabledDependencies(item: ModuleInfo): string[]
{
    return item.depends_on.filter((dependency) => !draftAvailability.value[dependency])
}

/** 把依赖 id 转成更容易读的模块名 */
function moduleName(id: string): string
{
    return modules.value.find((item) => item.id === id)?.name || id
}

/** 卡片右上角的状态文案 */
function moduleStatus(item: ModuleInfo): string
{
    if (!draftEnabled.value[item.id]) return '已停用'
    if (!draftAvailability.value[item.id]) return '等待依赖'
    return '已启用'
}

/** 卡片右上角的状态样式 */
function moduleStatusClass(item: ModuleInfo): string
{
    if (!draftEnabled.value[item.id]) return 'is-off'
    if (!draftAvailability.value[item.id]) return 'is-waiting'
    return 'is-on'
}

/** 开关下方的即时提示 */
function enabledHint(item: ModuleInfo): string
{
    if (item.locked) return '核心能力, 不允许禁用'
    if (isDirty(item)) return draftEnabled.value[item.id] ? '保存后生效' : '保存后停用'
    if (!draftEnabled.value[item.id]) return '当前已停用'
    return draftAvailability.value[item.id] ? '当前可用' : '等待依赖启用'
}

/** 更新本地开关草稿 */
function setEnabled(id: string, value: string | number | boolean)
{
    draftEnabled.value[id] = Boolean(value)
}

/** 工具栏里的草稿启用总数 */
const enabledCount = computed(() => modules.value.filter((item) => draftEnabled.value[item.id]).length)

/** 按分类分组展示(顺序由后端给出) */
const groups = computed(() =>
    Object.entries(categories.value)
        .map(([key, name]) => ({ key, name, items: modules.value.filter((item) => item.category === key) }))
        .filter((group) => group.items.length > 0),
)

/** 单个分类下已拨为开启的模块数 */
function groupEnabledCount(items: ModuleInfo[]): number
{
    return items.filter((item) => draftEnabled.value[item.id]).length
}

async function load()
{
    loading.value = true
    try
    {
        const data = await modulesApi.admin()
        modules.value = data.modules
        categories.value = data.categories
        visibilities.value = data.visibilities
        resetDraft(data.modules)
    }
    finally
    {
        loading.value = false
    }
}

async function save()
{
    if (!dirtyIds.value.length) return
    const byId = new Map(modules.value.map((item) => [item.id, item]))
    const payload: Record<string, { enabled?: boolean; visibility?: string }> = {}
    for (const id of dirtyIds.value)
    {
        const patch: { enabled?: boolean; visibility?: string } = { enabled: draftEnabled.value[id] }
        const item = byId.get(id)
        // 固定值来自模块声明, 提交了也会被后端拒绝, 所以只提交可调模块的可见范围
        if (item && visibilityEditable(item)) patch.visibility = draftVisibility.value[id]
        payload[id] = patch
    }
    saving.value = true
    try
    {
        const data = await modulesApi.update(payload)
        modules.value = data.modules
        resetDraft(data.modules)
        // 前台的模块状态要重新拉一次, 侧栏与后台菜单才会立刻跟随
        await moduleStore.load(true)
        ElMessage.success('模块开关已保存')
    }
    catch
    {
        // 拦截器已提示(例如试图禁用核心模块)
        await load()
    }
    finally
    {
        saving.value = false
    }
}

onMounted(load)
</script>

<template>
    <div v-loading="loading" class="module-manage">
        <AdminPageHeader title="模块管理" />

        <AdminPageToolbar filters-label="模块状态" actions-label="页面操作">
            <template #filters>
                <div class="module-overview" aria-live="polite">
                    <span class="module-overview-count">
                        <strong>{{ enabledCount }}</strong>
                        <span>/ {{ modules.length }} 项已启用</span>
                    </span>
                    <span v-if="dirtyIds.length" class="module-unsaved">
                        <i aria-hidden="true"></i>
                        {{ dirtyIds.length }} 项未保存
                    </span>
                </div>
            </template>
            <template #actions>
                <el-button :icon="Refresh" :loading="loading" @click="load">重新载入</el-button>
                <el-button type="primary" :loading="saving" :disabled="!dirtyIds.length" @click="save">保存</el-button>
            </template>
        </AdminPageToolbar>

        <section
            v-for="(group, groupIndex) in groups"
            :key="group.key"
            class="module-category"
            :aria-labelledby="`module-group-${group.key}`"
        >
            <header class="module-category-head">
                <div class="module-category-heading">
                    <span class="module-category-order">{{ String(groupIndex + 1).padStart(2, '0') }}</span>
                    <h3 :id="`module-group-${group.key}`">{{ group.name }}</h3>
                </div>
                <span class="module-category-count">
                    {{ groupEnabledCount(group.items) }} / {{ group.items.length }} 已启用
                </span>
            </header>

            <div class="module-grid">
                <article
                    v-for="item in group.items"
                    :key="item.id"
                    class="module-card"
                    :class="[
                        {
                            'is-draft-off': !draftEnabled[item.id],
                            'is-dirty': isDirty(item),
                        },
                    ]"
                    :aria-labelledby="`module-card-title-${item.id}`"
                >
                    <div class="module-showcase">
                        <header class="module-copy">
                            <div class="module-title-row">
                                <h4 :id="`module-card-title-${item.id}`" :title="item.id">{{ item.name }}</h4>
                                <i
                                    v-if="isDirty(item)"
                                    class="module-dirty-dot"
                                    title="有未保存的改动"
                                    aria-label="有未保存的改动"
                                ></i>
                            </div>

                            <div
                                v-if="item.locked || item.frontend_only || draftDisabledDependencies(item).length"
                                class="module-badges"
                            >
                                <span v-if="item.locked" class="module-badge">核心</span>
                                <span v-if="item.frontend_only" class="module-badge">纯前台</span>
                                <span
                                    v-for="dependency in draftDisabledDependencies(item)"
                                    :key="dependency"
                                    class="module-badge is-warning"
                                >
                                    依赖未启用: {{ moduleName(dependency) }}
                                </span>
                            </div>

                            <p class="module-description" :title="item.description">{{ item.description }}</p>
                        </header>

                        <div class="module-art">
                            <ModuleIllustration :module-id="item.id" />
                        </div>

                        <span class="module-status" :class="moduleStatusClass(item)">
                            <i aria-hidden="true"></i>
                            {{ moduleStatus(item) }}
                        </span>
                    </div>

                    <div class="module-controls">
                        <div class="module-control-row">
                            <div class="module-control-copy">
                                <span class="module-control-label">{{ item.locked ? '核心功能' : '功能开关' }}</span>
                                <span class="module-control-hint">{{ enabledHint(item) }}</span>
                            </div>

                            <el-tooltip
                                :disabled="!item.locked"
                                content="核心模块被其它能力依赖, 不允许禁用"
                                placement="top"
                            >
                                <el-switch
                                    :model-value="draftEnabled[item.id]"
                                    :disabled="item.locked"
                                    :aria-label="`${draftEnabled[item.id] ? '禁用' : '启用'}${item.name}`"
                                    @update:model-value="
                                        (value: string | number | boolean) => setEnabled(item.id, value)
                                    "
                                />
                            </el-tooltip>
                        </div>

                        <div class="module-control-row module-visibility-row">
                            <div class="module-control-copy">
                                <span class="module-control-label">可见范围</span>
                                <span class="module-control-hint">{{ visibilityHint(item) }}</span>
                            </div>

                            <div
                                v-if="visibilityEditable(item)"
                                class="admin-button-group module-visibility-group"
                                role="group"
                                :aria-label="`${item.name}可见范围`"
                            >
                                <el-button
                                    v-for="(label, value) in visibilities"
                                    :key="value"
                                    size="small"
                                    :type="draftVisibility[item.id] === value ? 'primary' : undefined"
                                    :aria-pressed="draftVisibility[item.id] === value"
                                    @click="draftVisibility[item.id] = value"
                                    >{{ label }}</el-button
                                >
                            </div>

                            <el-tooltip v-else :content="visibilityFixedHint(item)" placement="top">
                                <span
                                    class="module-fixed-visibility"
                                    tabindex="0"
                                    :aria-label="`${item.name}可见范围: ${visibilities[item.visibility] || item.visibility}`"
                                >
                                    <el-icon><Lock /></el-icon>
                                    {{ visibilities[item.visibility] || item.visibility }}
                                </span>
                            </el-tooltip>
                        </div>
                    </div>
                </article>
            </div>
        </section>
    </div>
</template>

<style scoped>
.module-manage
{
    padding-bottom: var(--space-2);
}

.module-overview
{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    color: var(--muted);
    font-size: 12.5px;
}

.module-overview-count
{
    display: inline-flex;
    align-items: baseline;
    gap: 4px;
}

.module-overview-count strong
{
    color: var(--text);
    font-family: var(--font-mono);
    font-size: 16px;
    font-weight: 650;
    letter-spacing: -0.03em;
}

.module-unsaved
{
    display: inline-flex;
    min-height: 26px;
    align-items: center;
    gap: 6px;
    padding: 0 10px;
    border: 1px solid color-mix(in srgb, var(--primary) 18%, var(--admin-border));
    border-radius: var(--radius-pill);
    background: color-mix(in srgb, var(--primary) 7%, var(--admin-surface));
    color: var(--primary-strong);
    font-weight: 550;
}

.module-unsaved i,
.module-dirty-dot
{
    display: block;
    width: 6px;
    height: 6px;
    flex: 0 0 6px;
    border-radius: 50%;
    background: var(--primary);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--primary) 13%, transparent);
}

.module-category
{
    margin-top: var(--space-8);
}

.module-category:first-of-type
{
    margin-top: var(--space-6);
}

.module-category-head
{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 14px;
    padding: 0 2px;
}

.module-category-heading
{
    display: flex;
    min-width: 0;
    align-items: center;
    gap: 10px;
}

.module-category-order
{
    display: inline-flex;
    height: 26px;
    align-items: center;
    padding: 0 8px;
    border: 1px solid color-mix(in srgb, var(--primary) 16%, var(--admin-border));
    border-radius: 8px;
    background: var(--admin-accent-soft);
    color: var(--primary);
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.08em;
}

.module-category-head h3
{
    margin: 0;
    color: var(--text);
    font-size: 18px;
    font-weight: 680;
    letter-spacing: -0.02em;
}

.module-category-count
{
    flex: 0 0 auto;
    padding: 5px 10px;
    border: 1px solid var(--admin-border);
    border-radius: var(--radius-pill);
    background: color-mix(in srgb, var(--admin-surface) 82%, transparent);
    color: var(--muted);
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: -0.02em;
    white-space: nowrap;
}

.module-grid
{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr));
    gap: 16px;
    align-items: stretch;
}

.module-card
{
    /* 全页统一跟随主题主色, 不再为每张卡片分配独立色相 */
    --art-accent: var(--primary);
    --art-accent-2: color-mix(in srgb, var(--primary) 48%, var(--admin-surface));
    --art-on-accent: var(--admin-surface);
    --art-surface: var(--admin-surface);
    --art-border: color-mix(in srgb, var(--art-accent) 11%, var(--admin-border));
    position: relative;
    display: flex;
    min-width: 0;
    flex-direction: column;
    overflow: hidden;
    border: 1px solid var(--admin-border);
    border-radius: 16px;
    background: var(--admin-surface);
    transition:
        border-color var(--dur) var(--ease);
}

.module-card:hover
{
    border-color: color-mix(in srgb, var(--art-accent) 22%, var(--admin-border));
}

.module-card.is-dirty
{
    border-color: color-mix(in srgb, var(--primary) 30%, var(--admin-border));
}

.module-showcase
{
    position: relative;
    display: flex;
    min-height: 206px;
    flex: 1;
    flex-direction: column;
    overflow: hidden;
    padding: 14px 15px 0;
    background: color-mix(in srgb, var(--art-accent) 5%, var(--admin-surface));
}

.module-copy
{
    position: relative;
    z-index: 2;
}

.module-title-row
{
    display: flex;
    min-width: 0;
    align-items: center;
    gap: 6px;
    padding-right: 68px;
}

.module-title-row h4
{
    min-width: 0;
    margin: 0;
    overflow: hidden;
    color: var(--text);
    font-size: 16px;
    font-weight: 680;
    letter-spacing: -0.02em;
    line-height: 1.35;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.module-dirty-dot
{
    margin-left: 1px;
}

.module-badges
{
    display: flex;
    min-height: 18px;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
    margin-top: 6px;
    padding-right: 68px;
}

.module-badge
{
    display: inline-flex;
    min-height: 18px;
    align-items: center;
    padding: 0 6px;
    border-radius: var(--radius-pill);
    background: color-mix(in srgb, var(--primary) 7%, var(--admin-surface));
    color: color-mix(in srgb, var(--text) 62%, var(--muted));
    font-size: 10px;
    font-weight: 600;
    line-height: 1;
}

.module-badge.is-warning
{
    background: color-mix(in srgb, var(--warn) 9%, var(--admin-surface));
    color: var(--warn);
}

.module-description
{
    display: -webkit-box;
    min-height: 34px;
    margin: 5px 0 0;
    overflow: hidden;
    color: color-mix(in srgb, var(--text) 54%, var(--muted));
    font-size: 11.5px;
    line-height: 1.5;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
}

.module-art
{
    position: relative;
    z-index: 1;
    width: calc(100% + 4px);
    height: 112px;
    flex: 0 0 112px;
    margin: auto -2px 4px;
    transition:
        opacity var(--dur) var(--ease);
}

.module-card.is-draft-off .module-art
{
    opacity: 0.48;
}

.module-status
{
    position: absolute;
    top: 12px;
    right: 12px;
    z-index: 3;
    display: inline-flex;
    min-height: 22px;
    align-items: center;
    gap: 5px;
    padding: 0 8px;
    border-radius: var(--radius-pill);
    background: var(--admin-surface);
    color: var(--ok);
    font-size: 10px;
    font-weight: 650;
    line-height: 1;
    white-space: nowrap;
}

.module-status i
{
    display: block;
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: currentColor;
}

.module-status.is-waiting
{
    color: var(--warn);
}

.module-status.is-off
{
    color: var(--muted);
}

.module-controls
{
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 7px;
    padding: 10px 13px 12px;
    background: var(--admin-surface);
}

.module-control-row
{
    display: flex;
    min-height: 34px;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
}

.module-control-copy
{
    display: flex;
    min-width: 0;
    flex-direction: column;
    gap: 1px;
}

.module-control-label
{
    color: var(--text);
    font-size: 11.5px;
    font-weight: 650;
    line-height: 1.35;
}

.module-control-hint
{
    overflow: hidden;
    color: var(--muted);
    font-size: 10px;
    line-height: 1.4;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.module-visibility-row
{
    min-height: 36px;
    flex-wrap: wrap;
    row-gap: 6px;
}

.module-visibility-row .module-control-copy
{
    flex: 1 1 96px;
}

.module-visibility-group
{
    flex: 0 0 auto;
}

.module-visibility-group :deep(.el-button)
{
    height: 28px;
    min-width: 50px;
    padding: 0 8px;
    font-size: 11px;
}

.module-fixed-visibility
{
    display: inline-flex;
    min-height: 28px;
    flex: 0 0 auto;
    align-items: center;
    gap: 5px;
    padding: 0 8px;
    border-radius: 8px;
    background: var(--admin-surface-muted);
    color: var(--muted);
    font-size: 10.5px;
    font-weight: 550;
    line-height: 1;
    white-space: nowrap;
    cursor: help;
}

.module-fixed-visibility:focus-visible
{
    outline: 2px solid var(--primary);
    outline-offset: 2px;
}

.module-fixed-visibility .el-icon
{
    font-size: 11px;
}

@media (max-width: 720px)
{
    .module-category
    {
        margin-top: var(--space-6);
    }

    .module-category-head
    {
        align-items: flex-end;
    }

    .module-grid
    {
        grid-template-columns: minmax(0, 1fr);
        gap: 14px;
    }
}

@media (prefers-reduced-motion: reduce)
{
    .module-card,
    .module-art
    {
        transition: none;
    }
}
</style>
