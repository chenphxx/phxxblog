<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{ questions: string[] }>()
const emit = defineEmits<{ (e: 'select', question: string): void }>()

const open = ref(false)
const count = computed(() => props.questions.length)
</script>

<template>
    <section v-if="count" class="diary-writing-guide">
        <button type="button" class="diary-guide-toggle" :aria-expanded="open" @click="open = !open">
            <span class="diary-guide-mark" aria-hidden="true">?</span>
            <span>
                <strong>没有思路？看看这些问题</strong>
                <small>{{ count }} 个写作提示，点击后可插入正文</small>
            </span>
            <span class="diary-guide-arrow" :class="{ 'is-open': open }" aria-hidden="true">⌄</span>
        </button>

        <div v-if="open" class="diary-guide-questions">
            <button
                v-for="question in questions"
                :key="question"
                type="button"
                class="diary-guide-question"
                @click="emit('select', question)"
            >
                {{ question }}
            </button>
        </div>
    </section>
</template>

<style scoped>
.diary-writing-guide
{
    margin-bottom: 16px;
    overflow: hidden;
    border: 1px solid color-mix(in srgb, var(--primary) 14%, var(--border));
    border-radius: var(--radius-control);
    background: color-mix(in srgb, var(--primary-weak) 28%, var(--card-bg));
}

.diary-guide-toggle
{
    display: flex;
    width: 100%;
    align-items: center;
    gap: 10px;
    padding: 11px 13px;
    border: 0;
    background: transparent;
    color: var(--text);
    text-align: left;
    cursor: pointer;
}

.diary-guide-toggle:hover
{
    background: color-mix(in srgb, var(--primary) 5%, transparent);
}

.diary-guide-mark
{
    display: inline-flex;
    width: 24px;
    height: 24px;
    flex: 0 0 24px;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    background: color-mix(in srgb, var(--primary) 14%, transparent);
    color: var(--primary-strong);
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 700;
}

.diary-guide-toggle strong,
.diary-guide-toggle small
{
    display: block;
}

.diary-guide-toggle strong
{
    font-size: 12.5px;
    font-weight: 650;
}

.diary-guide-toggle small
{
    margin-top: 2px;
    color: var(--muted);
    font-size: 10.5px;
}

.diary-guide-arrow
{
    margin-left: auto;
    color: var(--muted);
    transition: transform var(--dur) var(--ease);
}

.diary-guide-arrow.is-open
{
    transform: rotate(180deg);
}

.diary-guide-questions
{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
    padding: 0 12px 12px;
}

.diary-guide-question
{
    padding: 9px 11px;
    border: 1px solid color-mix(in srgb, var(--border) 76%, transparent);
    border-radius: var(--radius-chip);
    background: color-mix(in srgb, var(--card-bg) 84%, transparent);
    color: var(--muted);
    font-size: 12px;
    line-height: 1.55;
    text-align: left;
    cursor: pointer;
    transition:
        border-color var(--dur) var(--ease),
        color var(--dur) var(--ease),
        background var(--dur) var(--ease);
}

.diary-guide-question:hover,
.diary-guide-question:focus-visible
{
    border-color: color-mix(in srgb, var(--primary) 28%, var(--border));
    background: var(--card-bg);
    color: var(--text);
}

@media (max-width: 700px)
{
    .diary-guide-questions
    {
        grid-template-columns: 1fr;
    }
}
</style>
