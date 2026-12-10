<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { DiaryContextPrivacy, DiaryStatus, DiaryWeather } from '@/types'
import { weatherOption } from '@/utils/diaryContext'

const props = withDefaults
(
    defineProps<
    {
        statuses?: DiaryStatus[] | null
        weather?: DiaryWeather | null
        locationAddress?: string | null
        locationNote?: string | null
        locationEmoji?: string | null
        privacy?: DiaryContextPrivacy
        detailed?: boolean
    }>(),
    {
        statuses: () => [],
        weather: null,
        locationAddress: null,
        locationNote: null,
        locationEmoji: null,
        privacy: undefined,
        detailed: false,
    },
)

const failedImages = ref(new Set<string>())

watch
(
    () => props.statuses,
    () =>
    {
        failedImages.value = new Set()
    },
)

const statuses = computed(() => (props.statuses ?? []).filter((item) => item.text))
const visibleStatuses = computed(() => (props.detailed ? statuses.value : statuses.value.slice(0, 3)))
const overflowCount = computed(() => Math.max(0, statuses.value.length - visibleStatuses.value.length))
const currentWeather = computed(() => weatherOption(props.weather))
const showAddress = computed
(
    () => Boolean(props.locationAddress) && props.privacy?.show_location_address !== false,
)
const showNote = computed
(
    () => Boolean(props.locationNote) && props.privacy?.show_location_note !== false,
)
const hasContext = computed
(
    () =>
        statuses.value.length > 0
        || Boolean(currentWeather.value)
        || showAddress.value
        || showNote.value,
)

function markImageFailed(url?: string | null)
{
    if (!url) return
    failedImages.value = new Set([...failedImages.value, url])
}
</script>

<template>
    <div v-if="hasContext" class="diary-context-badges" :class="{ 'is-detailed': detailed }">
        <span v-for="status in visibleStatuses" :key="status.text" class="diary-context-badge is-status">
            <img
                v-if="status.image_url && !failedImages.has(status.image_url)"
                :src="status.image_url"
                :alt="`${status.text}图标`"
                class="diary-context-icon"
                @error="markImageFailed(status.image_url)"
            />
            <span v-else-if="status.emoji" class="diary-context-emoji" aria-hidden="true">{{ status.emoji }}</span>
            <span>{{ status.text }}</span>
        </span>
        <span v-if="overflowCount" class="diary-context-badge is-more">+{{ overflowCount }}</span>

        <span v-if="currentWeather" class="diary-context-badge">
            <span class="diary-context-emoji" aria-hidden="true">{{ currentWeather.emoji }}</span>
            <span>{{ currentWeather.label }}</span>
        </span>

        <span v-if="showAddress || showNote" class="diary-context-badge is-location">
            <span v-if="locationEmoji" class="diary-context-emoji" aria-hidden="true">{{ locationEmoji }}</span>
            <span v-else class="diary-context-pin" aria-hidden="true">⌖</span>
            <span v-if="showAddress">{{ locationAddress }}</span>
            <span v-if="showAddress && showNote" class="diary-context-separator">·</span>
            <span v-if="showNote" :class="{ 'diary-context-note': showAddress }">{{ locationNote }}</span>
        </span>
    </div>
</template>

<style scoped>
.diary-context-badges
{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 16px;
}

.diary-context-badge
{
    display: inline-flex;
    min-width: 0;
    align-items: center;
    gap: 5px;
    padding: 4px 8px;
    border: 1px solid color-mix(in srgb, var(--border) 72%, transparent);
    border-radius: var(--radius-pill);
    background: color-mix(in srgb, var(--bg) 56%, var(--card-bg));
    color: var(--muted);
    font-size: 11.5px;
    line-height: 1.25;
}

.diary-context-badge.is-status
{
    color: color-mix(in srgb, var(--text) 84%, var(--muted));
}

.diary-context-badge.is-more
{
    padding-inline: 7px;
    font-family: var(--font-mono);
}

.diary-context-badge.is-location
{
    max-width: 100%;
}

.diary-context-icon
{
    width: 16px;
    height: 16px;
    flex: 0 0 16px;
    object-fit: contain;
}

.diary-context-emoji
{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 auto;
    font-size: 14px;
    line-height: 1;
}

.diary-context-pin
{
    color: var(--primary-strong);
    font-size: 13px;
}

.diary-context-separator,
.diary-context-note
{
    color: color-mix(in srgb, var(--muted) 82%, transparent);
}

.diary-context-badge.is-location > span:not(.diary-context-pin)
{
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.diary-context-badges.is-detailed
{
    margin-bottom: 20px;
}

.diary-context-badges.is-detailed .diary-context-badge
{
    padding: 6px 10px;
    font-size: 12.5px;
}
</style>
