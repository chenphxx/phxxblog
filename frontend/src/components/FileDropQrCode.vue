<script setup lang="ts">
import { computed } from 'vue'
import { renderSVG } from 'uqr'

const props = withDefaults(
    defineProps<{
        value: string
        size?: number
    }>(),
    { size: 240 },
)

/** 用中等纠错等级生成 SVG 数据 URL, 避免把第三方内容直接注入页面 DOM */
const svgDataUrl = computed(() =>
{
    const svg = renderSVG(props.value, {
        ecc: 'M',
        border: 2,
        pixelSize: 8,
        blackColor: '#111827',
        whiteColor: '#ffffff',
    })
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
})
</script>

<template>
    <img
        class="filedrop-qr"
        :style="{ width: `${size}px` }"
        :src="svgDataUrl"
        aria-label="File Drop 配对二维码"
        alt="File Drop 配对二维码"
    />
</template>

<style scoped>
.filedrop-qr
{
    max-width: 100%;
    overflow: hidden;
    border-radius: 18px;
    background: #fff;
    line-height: 0;
}

.filedrop-qr
{
    display: block;
    width: 100%;
    height: auto;
}
</style>
