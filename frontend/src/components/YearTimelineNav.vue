<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'

interface TimelineMonth
{
    key: string | number
    label: string
    targetId: string
}

interface TimelineYear
{
    year: string | number
    targetId: string
    months: TimelineMonth[]
}

const props = withDefaults(defineProps<{ items: TimelineYear[]; idPrefix: string; ariaLabel?: string }>(), {
    ariaLabel: '时间轴导航',
})

const collapsedYears = ref<Array<string | number>>([])

function isYearCollapsed(year: string | number): boolean
{
    return collapsedYears.value.includes(year)
}

function expandYear(year: string | number)
{
    if (!isYearCollapsed(year)) return
    collapsedYears.value = collapsedYears.value.filter((item) => item !== year)
}

function toggleYear(year: string | number)
{
    collapsedYears.value = isYearCollapsed(year)
        ? collapsedYears.value.filter((item) => item !== year)
        : [...collapsedYears.value, year]
}

function controlId(year: string | number): string
{
    return `${props.idPrefix}-nav-year-${year}`
}

function scrollToId(id: string)
{
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function scrollToYear(item: TimelineYear)
{
    expandYear(item.year)
    void nextTick(() => scrollToId(item.targetId))
}
</script>

<template>
    <aside class="year-timeline" :aria-label="ariaLabel">
        <div v-for="item in items" :key="item.year" class="nav-year">
            <div class="nav-year-row">
                <button
                    type="button"
                    class="nav-toggle"
                    :class="{ 'is-expanded': !isYearCollapsed(item.year) }"
                    :aria-expanded="!isYearCollapsed(item.year)"
                    :aria-controls="controlId(item.year)"
                    :aria-label="`${isYearCollapsed(item.year) ? '展开' : '收起'} ${item.year} 年`"
                    @click="toggleYear(item.year)"
                >
                    <el-icon><ArrowRight /></el-icon>
                </button>
                <a href="#" class="nav-year-title" @click.prevent="scrollToYear(item)">{{ item.year }}</a>
            </div>
            <div v-show="!isYearCollapsed(item.year)" :id="controlId(item.year)" class="nav-months">
                <a
                    v-for="month in item.months"
                    :key="month.key"
                    class="nav-month"
                    href="#"
                    @click.prevent="scrollToId(month.targetId)"
                >
                    {{ month.label }}
                </a>
            </div>
        </div>
    </aside>
</template>

<style scoped>
.year-timeline
{
    position: sticky;
    top: var(--space-6);
    display: flex;
    flex-direction: column;
    gap: var(--space-5);
    max-height: calc(100vh - var(--space-12));
    overflow-y: auto;
}

.nav-year
{
    min-width: 0;
}

.nav-year-row
{
    display: flex;
    min-width: 0;
    align-items: center;
    gap: 4px;
}

.nav-year-title
{
    min-width: 0;
    color: var(--text);
    font-size: 14px;
    font-weight: 600;
    white-space: nowrap;
}

.nav-toggle
{
    display: inline-flex;
    width: 18px;
    height: 22px;
    flex: 0 0 18px;
    align-items: center;
    justify-content: center;
    padding: 0;
    border: 0;
    border-radius: var(--radius-chip);
    background: transparent;
    color: var(--muted);
    cursor: pointer;
}

.nav-toggle .el-icon
{
    font-size: 11px;
    transition: transform var(--dur) var(--ease);
}

.nav-toggle.is-expanded .el-icon
{
    transform: rotate(90deg);
}

.nav-toggle:hover
{
    background: color-mix(in srgb, var(--primary) 8%, transparent);
    color: var(--link);
}

.nav-months
{
    display: grid;
    gap: 1px;
    margin: 3px 0 0 9px;
    padding-left: 12px;
    border-left: 1px solid var(--border);
}

.nav-month
{
    display: block;
    min-width: 0;
    padding: 3px 0;
    color: var(--muted);
    font-size: 12.5px;
    white-space: nowrap;
}

.nav-month:hover,
.nav-year-title:hover
{
    color: var(--link);
    text-decoration: none;
}

@media (max-width: 900px)
{
    .year-timeline
    {
        position: static;
        max-height: none;
    }
}
</style>
