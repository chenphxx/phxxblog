<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import type
{
    DiaryContextValue,
    DiaryEditorOptions,
    DiaryLocationOption,
    DiaryStatus,
    DiaryWeather,
} from '@/types'
import { DIARY_WEATHER_OPTIONS } from '@/utils/diaryContext'

const props = defineProps<
{
    modelValue: DiaryContextValue
    options: DiaryEditorOptions | null
}>()

const emit = defineEmits<
{
    (e: 'update:modelValue', value: DiaryContextValue): void
    (e: 'quick-add-status'): void
    (e: 'quick-add-location'): void
}>()

const failedImages = ref(new Set<string>())
watch
(
    () => props.options,
    () =>
    {
        failedImages.value = new Set()
    },
)

const statusOptions = computed(() =>
{
    const configured = props.options?.statuses ?? []
    const result = [...configured]
    const texts = new Set(result.map((item) => item.text))
    for (const item of props.modelValue.statuses)
    {
        if (texts.has(item.text)) continue
        result.push(item)
        texts.add(item.text)
    }
    return result
})

const selectedStatusTexts = computed<string[]>
({
    get: () => props.modelValue.statuses.map((item) => item.text),
    set: (texts) =>
    {
        const current = new Map(props.modelValue.statuses.map((item) => [item.text, item]))
        const configured = new Map(statusOptions.value.map((item) => [item.text, item]))
        const statuses = texts
            .map((text) => current.get(text) ?? configured.get(text))
            .filter((item): item is DiaryStatus => Boolean(item))
        update({ statuses })
    },
})

const weatherOptions = computed(() => props.options?.weather?.length ? props.options.weather : DIARY_WEATHER_OPTIONS)

const locationOptions = computed<DiaryLocationOption[]>(() =>
{
    const configured = props.options?.locations ?? []
    if
    (
        !props.modelValue.location_address
        || configured.some((item) => item.address === props.modelValue.location_address)
    )
    {
        return configured
    }
    return [
        ...configured,
        {
            address: props.modelValue.location_address,
            note: props.modelValue.location_note,
        },
    ]
})

const selectedLocationAddress = computed<string | undefined>
({
    get: () => props.modelValue.location_address ?? undefined,
    set: (address) =>
    {
        const location = locationOptions.value.find((item) => item.address === address)
        update({
            location_address: location?.address ?? null,
            location_note: location?.note ?? null,
        })
    },
})

function update(patch: Partial<DiaryContextValue>)
{
    emit('update:modelValue', { ...props.modelValue, ...patch })
}

function locationLabel(item: DiaryLocationOption): string
{
    return item.emoji ? `${item.emoji} ${item.address}` : item.address
}

function markImageFailed(url?: string | null)
{
    if (!url) return
    failedImages.value = new Set([...failedImages.value, url])
}

/** 查找下拉弹层内真正可滚动的容器 */
function dropdownScrollArea(target: Element, popper: Element): HTMLElement | null
{
    let current: HTMLElement | null = target instanceof HTMLElement ? target : target.parentElement
    while (current && current !== popper)
    {
        const overflowY = getComputedStyle(current).overflowY
        if
        (
            (overflowY === 'auto' || overflowY === 'scroll')
            && current.scrollHeight > current.clientHeight
        )
        {
            return current
        }
        current = current.parentElement
    }
    return null
}

/**
 * 下拉选项挂载在 body 下, 直接滚轮会继续传递到页面背景
 *
 * 在捕获阶段接管事件并手动滚动选项容器; 容器没有可滚动内容时也阻止默认行为,
 * 保证鼠标停在下拉层里时页面本身始终不动
 */
function handleDropdownWheel(event: WheelEvent)
{
    const target = event.target
    if (!(target instanceof Element)) return
    const popper = target.closest('.diary-select-popper')
    if (!popper) return

    event.preventDefault()
    event.stopPropagation()

    const scrollArea = dropdownScrollArea(target, popper)
    if (!scrollArea) return
    scrollArea.scrollTop += event.deltaY
    scrollArea.scrollLeft += event.deltaX
}

onMounted(() =>
{
    window.addEventListener('wheel', handleDropdownWheel, { capture: true, passive: false })
})

onBeforeUnmount(() =>
{
    window.removeEventListener('wheel', handleDropdownWheel, true)
})
</script>

<template>
    <div class="diary-context-editor">
        <el-form-item label="状态（可多选）">
            <div class="diary-context-control">
                <el-select
                    v-model="selectedStatusTexts"
                    multiple
                    filterable
                    clearable
                    collapse-tags
                    collapse-tags-tooltip
                    :max-collapse-tags="2"
                    placeholder="选择当天状态"
                    popper-class="diary-select-popper is-grid"
                >
                    <el-option
                        v-for="item in statusOptions"
                        :key="item.text"
                        :label="`${item.emoji ? `${item.emoji} ` : ''}${item.text}`"
                        :value="item.text"
                    >
                        <span class="diary-status-option">
                            <img
                                v-if="item.image_url && !failedImages.has(item.image_url)"
                                :src="item.image_url"
                                :alt="`${item.text}图标`"
                                @error="markImageFailed(item.image_url)"
                            />
                            <span v-else-if="item.emoji" class="diary-option-icon" aria-hidden="true">
                                {{ item.emoji }}
                            </span>
                            <span class="diary-option-text">{{ item.text }}</span>
                        </span>
                    </el-option>
                </el-select>
                <el-button
                    circle
                    :icon="Plus"
                    title="新增状态"
                    aria-label="新增状态"
                    @click="emit('quick-add-status')"
                />
            </div>
        </el-form-item>

        <el-form-item label="天气">
            <el-select
                :model-value="modelValue.weather"
                clearable
                placeholder="选择天气"
                popper-class="diary-select-popper is-grid"
                @update:model-value="(value: DiaryWeather | null) => update({ weather: value })"
            >
                <el-option
                    v-for="item in weatherOptions"
                    :key="item.value"
                    :label="`${item.emoji} ${item.label}`"
                    :value="item.value"
                >
                    <span class="diary-weather-option">
                        <span class="diary-option-icon" aria-hidden="true">{{ item.emoji }}</span>
                        <span class="diary-option-text">{{ item.label }}</span>
                    </span>
                </el-option>
            </el-select>
        </el-form-item>

        <el-form-item label="地点">
            <div class="diary-context-control">
                <el-select
                    v-model="selectedLocationAddress"
                    filterable
                    clearable
                    placeholder="选择常用地点"
                    popper-class="diary-select-popper is-grid"
                >
                    <el-option
                        v-for="item in locationOptions"
                        :key="item.address"
                        :label="locationLabel(item)"
                        :value="item.address"
                    >
                        <span class="diary-location-option">
                            <span v-if="item.emoji" class="diary-location-emoji diary-option-icon" aria-hidden="true">
                                {{ item.emoji }}
                            </span>
                            <span class="diary-location-copy">
                                <span class="diary-location-address">{{ item.address }}</span>
                                <small v-if="item.note">{{ item.note }}</small>
                            </span>
                        </span>
                    </el-option>
                </el-select>
                <el-button
                    circle
                    :icon="Plus"
                    title="新增地点"
                    aria-label="新增地点"
                    @click="emit('quick-add-location')"
                />
            </div>
        </el-form-item>
    </div>
</template>

<style scoped>
.diary-context-editor
{
    display: grid;
    grid-template-columns: minmax(220px, 1.45fr) minmax(150px, 0.65fr) minmax(220px, 1fr);
    gap: 12px 16px;
    grid-column: 1 / -1;
}

.diary-context-control
{
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
}

.diary-context-control .el-select
{
    min-width: 0;
    flex: 1;
}

.diary-status-option,
.diary-location-option,
.diary-weather-option
{
    display: flex;
    width: 100%;
    min-width: 0;
    align-items: center;
    gap: 7px;
}

.diary-option-icon
{
    display: inline-flex;
    width: 20px;
    height: 20px;
    flex: 0 0 20px;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    line-height: 1;
}

.diary-option-text
{
    min-width: 0;
    overflow: hidden;
    line-height: 1.35;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.diary-status-option img
{
    width: 18px;
    height: 18px;
    flex: 0 0 18px;
    object-fit: contain;
}

.diary-location-option
{
    width: 100%;
}

.diary-location-emoji
{
    margin-top: 1px;
}

.diary-location-copy
{
    display: flex;
    min-width: 0;
    flex-direction: column;
    align-items: flex-start;
    gap: 1px;
}

.diary-location-address,
.diary-location-option small
{
    overflow: hidden;
    max-width: 100%;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.diary-location-option small
{
    color: var(--muted);
    line-height: 1.2;
}

:global(.diary-select-popper .el-scrollbar__wrap)
{
    overscroll-behavior: contain;
}

:global(.diary-select-popper.is-grid)
{
    width: min(430px, calc(100vw - 24px)) !important;
    min-width: min(320px, calc(100vw - 24px)) !important;
    max-width: calc(100vw - 24px);
}

:global(.diary-select-popper.is-grid .el-select-dropdown__list)
{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
    padding: 8px;
}

:global(.diary-select-popper.is-grid .el-select-dropdown__wrap)
{
    max-height: min(420px, 60vh);
}

:global(.diary-select-popper.is-grid .el-select-dropdown__item)
{
    display: flex;
    width: auto;
    height: auto;
    min-height: 44px;
    align-items: center;
    margin: 0;
    padding: 8px 10px;
    overflow: hidden;
    border: 1px solid color-mix(in srgb, var(--border) 70%, transparent);
    border-radius: var(--radius-control);
    line-height: 1.35;
    white-space: normal;
}

:global(.diary-select-popper.is-grid .el-select-dropdown__item.is-hovering)
{
    border-color: color-mix(in srgb, var(--primary) 24%, var(--border));
    background: color-mix(in srgb, var(--primary) 8%, var(--card-bg));
}

:global(.diary-select-popper.is-grid .el-select-dropdown__item.is-selected)
{
    background: color-mix(in srgb, var(--primary) 11%, var(--card-bg));
    color: var(--primary-strong);
}

:global(.diary-select-popper.is-grid .el-select-dropdown__item.is-selected .el-icon)
{
    display: none;
}

@media (max-width: 760px)
{
    .diary-context-editor
    {
        grid-template-columns: 1fr;
    }

    :global(.diary-select-popper.is-grid .el-select-dropdown__list)
    {
        grid-template-columns: 1fr;
    }
}
</style>
