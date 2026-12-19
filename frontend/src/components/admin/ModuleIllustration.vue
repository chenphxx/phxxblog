<script setup lang="ts">
/**
 * @brief 模块管理卡片的功能示意图
 *
 * 示意图完全由内联 SVG 绘制, 颜色继承卡片的主题变量, 不依赖外部图片资源
 */
defineProps
<{
    /** 模块 id, 用于选择对应功能的示意场景 */
    moduleId: string
}>()

const contributionPattern =
[
    0, 1, 0, 2, 1, 3, 0,
    1, 2, 1, 3, 2, 1, 0,
    0, 1, 3, 1, 2, 3, 1,
    2, 1, 2, 0, 1, 2, 0,
    1, 3, 2, 3, 1, 2, 1,
    0, 1, 1, 2, 3, 1, 2,
    1, 0, 2, 1, 2, 0, 1,
]

const contributionCells: Array<{ x: number; y: number; level: number }> = []
for (const [index, level] of contributionPattern.entries())
{
    contributionCells.push({ x: 92 + (index % 7) * 25, y: 38 + Math.floor(index / 7) * 16, level })
}
</script>

<template>
    <svg
        class="module-illustration"
        viewBox="0 0 360 164"
        preserveAspectRatio="xMidYMax meet"
        aria-hidden="true"
        focusable="false"
    >
        <!-- 主页简介 -->
        <g v-if="moduleId === 'about'" class="art-scene">
            <g transform="translate(8 8) rotate(-3 180 82)">
                <rect x="67" y="22" width="210" height="122" rx="18" class="art-surface art-shadow" />
            </g>
            <g transform="translate(4 2) rotate(2 180 82)">
                <rect x="83" y="18" width="210" height="126" rx="18" class="art-surface art-shadow" />
                <circle cx="118" cy="53" r="16" class="art-accent-soft" />
                <circle cx="118" cy="49" r="5" class="art-accent" />
                <path d="M108 61c4-7 16-7 20 0" class="art-accent-stroke" />
                <rect x="145" y="39" width="70" height="7" rx="3.5" class="art-accent" />
                <rect x="145" y="54" width="112" height="5" rx="2.5" class="art-ink-soft" />
                <path d="M108 82h162M108 96h132M108 110h148M108 124h94" class="art-stroke" />
                <rect x="245" y="21" width="38" height="18" rx="9" class="art-accent-two" />
            </g>
            <path d="M52 45l7 13 14 3-11 9 3 14-13-7-13 7 3-14-11-9 14-3z" class="art-accent-soft" />
        </g>

        <!-- 管理后台 -->
        <g v-else-if="moduleId === 'admin'" class="art-scene">
            <rect x="46" y="17" width="268" height="131" rx="18" class="art-surface art-shadow" />
            <path d="M46 45h268" class="art-divider" />
            <circle cx="65" cy="31" r="3" class="art-accent" />
            <circle cx="76" cy="31" r="3" class="art-ink-soft" />
            <circle cx="87" cy="31" r="3" class="art-ink-soft" />
            <rect x="47" y="46" width="58" height="101" rx="0" class="art-panel" />
            <rect x="59" y="62" width="34" height="7" rx="3.5" class="art-accent" />
            <rect x="59" y="83" width="28" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="59" y="99" width="34" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="59" y="115" width="24" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="119" y="60" width="78" height="32" rx="10" class="art-panel-strong" />
            <rect x="207" y="60" width="86" height="32" rx="10" class="art-accent-soft" />
            <rect x="119" y="102" width="174" height="34" rx="10" class="art-panel" />
            <path d="M132 124l18-10 18 5 20-14 22 8 27-15 38 9" class="art-accent-stroke" />
            <circle cx="248" cy="76" r="9" class="art-surface" />
            <path d="M248 76v-14M248 76l10 4" class="art-stroke" />
        </g>

        <!-- 认证与会话 -->
        <g v-else-if="moduleId === 'auth'" class="art-scene">
            <path d="M180 14l54 18v38c0 34-21 57-54 72-33-15-54-38-54-72V32z" class="art-accent-soft art-shadow" />
            <path d="M180 31l35 12v27c0 23-13 40-35 51-22-11-35-28-35-51V43z" class="art-surface" />
            <rect x="83" y="72" width="116" height="76" rx="17" class="art-surface art-shadow" />
            <circle cx="116" cy="98" r="12" class="art-accent-soft" />
            <circle cx="116" cy="93" r="4" class="art-accent" />
            <path d="M108 105c5-7 11-7 16 0" class="art-accent-stroke" />
            <rect x="139" y="91" width="44" height="6" rx="3" class="art-ink" />
            <rect x="102" y="119" width="78" height="8" rx="4" class="art-panel" />
            <rect x="172" y="136" width="75" height="23" rx="11" class="art-accent" />
            <path d="M199 147h20m-8-7l8 7-8 7" class="art-light-stroke" />
            <circle cx="180" cy="58" r="7" class="art-surface" />
            <path d="M180 58v-12m0 12l9 5" class="art-accent-stroke" />
            <circle cx="262" cy="54" r="13" class="art-accent-two" />
            <path d="M257 54l4 4 7-8" class="art-light-stroke" />
        </g>

        <!-- 回到顶部 -->
        <g v-else-if="moduleId === 'backtotop'" class="art-scene">
            <rect x="55" y="16" width="250" height="132" rx="18" class="art-surface art-shadow" />
            <rect x="74" y="37" width="145" height="8" rx="4" class="art-ink" />
            <path d="M74 59h184M74 73h153M74 87h177M74 101h126M74 115h161" class="art-stroke" />
            <rect x="266" y="49" width="18" height="84" rx="9" class="art-panel" />
            <rect x="271" y="74" width="8" height="32" rx="4" class="art-accent" />
            <circle cx="275" cy="39" r="21" class="art-accent art-shadow" />
            <path d="M275 49V29m-8 8l8-8 8 8" class="art-light-stroke art-stroke-bold" />
            <path d="M215 120c18 16 40 17 58 2" class="art-accent-stroke art-dashed" />
        </g>

        <!-- 更新日志 -->
        <g v-else-if="moduleId === 'changelog'" class="art-scene">
            <path d="M94 28v108" class="art-stroke art-stroke-bold" />
            <circle cx="94" cy="42" r="7" class="art-accent" />
            <circle cx="94" cy="82" r="7" class="art-surface art-ring" />
            <circle cx="94" cy="122" r="7" class="art-accent-two" />
            <rect x="114" y="25" width="174" height="34" rx="12" class="art-surface art-shadow" />
            <rect x="128" y="36" width="36" height="12" rx="6" class="art-accent-soft" />
            <rect x="174" y="38" width="83" height="7" rx="3.5" class="art-ink" />
            <rect x="114" y="67" width="194" height="34" rx="12" class="art-surface art-shadow" />
            <rect x="128" y="78" width="36" height="12" rx="6" class="art-accent-soft" />
            <rect x="174" y="80" width="101" height="7" rx="3.5" class="art-ink" />
            <rect x="114" y="109" width="156" height="34" rx="12" class="art-surface art-shadow" />
            <rect x="128" y="120" width="36" height="12" rx="6" class="art-accent-soft" />
            <rect x="174" y="122" width="67" height="7" rx="3.5" class="art-ink" />
        </g>

        <!-- 互联网纪事 -->
        <g v-else-if="moduleId === 'chronicles'" class="art-scene">
            <rect x="45" y="24" width="112" height="118" rx="15" class="art-surface art-shadow" />
            <rect x="57" y="36" width="88" height="52" rx="10" class="art-accent-soft" />
            <circle cx="83" cy="56" r="10" class="art-accent-two" />
            <path d="M59 79l24-18 19 11 20-17 23 16v17H59z" class="art-accent" />
            <rect x="57" y="101" width="68" height="8" rx="4" class="art-ink" />
            <rect x="57" y="117" width="48" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="171" y="15" width="140" height="70" rx="15" class="art-surface art-shadow" />
            <circle cx="197" cy="42" r="11" class="art-accent-soft" />
            <rect x="217" y="31" width="70" height="8" rx="4" class="art-ink" />
            <rect x="195" y="61" width="94" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="171" y="94" width="68" height="48" rx="13" class="art-accent-soft" />
            <rect x="249" y="94" width="90" height="48" rx="13" class="art-panel" />
            <path d="M185 116h35m-35 13h22M265 116h54m-54 13h37" class="art-stroke" />
            <path d="M38 102c-14-18-5-45 14-53" class="art-accent-stroke art-dashed" />
        </g>

        <!-- 代码块字体 -->
        <g v-else-if="moduleId === 'codefont'" class="art-scene">
            <rect x="39" y="17" width="214" height="128" rx="18" class="art-surface art-shadow" />
            <path d="M39 45h214" class="art-divider" />
            <circle cx="58" cy="31" r="3" class="art-accent" />
            <circle cx="69" cy="31" r="3" class="art-ink-soft" />
            <circle cx="80" cy="31" r="3" class="art-ink-soft" />
            <path d="M66 72h35M66 91h62M66 110h46M66 129h75" class="art-stroke" />
            <path d="M140 66l-20 22 20 22m38-44l20 22-20 22m-8-54l-18 68" class="art-accent-stroke art-stroke-bold" />
            <rect x="266" y="63" width="54" height="66" rx="15" class="art-accent-soft art-shadow" />
            <text x="293" y="100" text-anchor="middle" class="art-letter">Aa</text>
            <path d="M279 115h28" class="art-accent-stroke art-stroke-bold" />
        </g>

        <!-- 评论 -->
        <g v-else-if="moduleId === 'comments'" class="art-scene">
            <path
                d="M48 34c0-10 8-18 18-18h100c10 0 18 8 18 18v38c0 10-8 18-18 18h-63l-24 18 5-18h-18c-10 0-18-8-18-18z"
                class="art-surface art-shadow"
            />
            <circle cx="82" cy="53" r="11" class="art-accent-soft" />
            <rect x="101" y="45" width="58" height="7" rx="3.5" class="art-ink" />
            <rect x="101" y="61" width="43" height="5" rx="2.5" class="art-ink-soft" />
            <path
                d="M228 71c0-9 7-16 16-16h50c9 0 16 7 16 16v32c0 9-7 16-16 16h-28l-20 15 4-15h-6c-9 0-16-7-16-16z"
                class="art-accent-soft art-shadow"
            />
            <circle cx="251" cy="88" r="9" class="art-accent-two" />
            <rect x="267" y="82" width="29" height="6" rx="3" class="art-ink" />
            <rect x="267" y="96" width="20" height="4" rx="2" class="art-ink-soft" />
            <path d="M64 121c14 0 24 10 25 24M157 77c24 4 41 16 58 16" class="art-accent-stroke art-dashed" />
            <path d="M286 130c5-8 19-8 24 0 5-8 19-8 24 0 0 12-17 23-24 28-7-5-24-16-24-28z" class="art-accent" />
        </g>

        <!-- 文章发布记录 -->
        <g v-else-if="moduleId === 'contributions'" class="art-scene">
            <rect x="55" y="17" width="250" height="131" rx="18" class="art-surface art-shadow" />
            <rect x="73" y="34" width="68" height="8" rx="4" class="art-ink" />
            <rect
                v-for="cell in contributionCells"
                :key="`${cell.x}-${cell.y}`"
                :x="cell.x"
                :y="cell.y"
                width="12"
                height="9"
                rx="3"
                :class="`art-heat art-heat-${cell.level}`"
            />
            <rect x="74" y="130" width="42" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="154" y="130" width="41" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="234" y="130" width="42" height="5" rx="2.5" class="art-ink-soft" />
        </g>

        <!-- 后台看板 -->
        <g v-else-if="moduleId === 'dashboard'" class="art-scene">
            <rect x="41" y="14" width="278" height="136" rx="18" class="art-surface art-shadow" />
            <rect x="57" y="30" width="74" height="30" rx="10" class="art-accent-soft" />
            <rect x="143" y="30" width="74" height="30" rx="10" class="art-panel" />
            <rect x="229" y="30" width="74" height="30" rx="10" class="art-panel" />
            <rect x="57" y="75" width="150" height="58" rx="12" class="art-panel" />
            <path d="M71 117l25-17 21 7 28-24 22 10 25-22" class="art-accent-stroke art-stroke-bold" />
            <circle cx="145" cy="83" r="3" class="art-accent-two" />
            <rect x="220" y="75" width="83" height="58" rx="12" class="art-panel" />
            <circle cx="261" cy="104" r="20" class="art-accent-soft" />
            <path d="M261 84a20 20 0 0 1 18 29l-18-9z" class="art-accent" />
            <circle cx="261" cy="104" r="9" class="art-surface" />
        </g>

        <!-- 日记 -->
        <g v-else-if="moduleId === 'diary'" class="art-scene">
            <g transform="translate(8 0) rotate(-4 180 84)">
                <rect x="96" y="18" width="174" height="128" rx="16" class="art-surface art-shadow" />
                <path d="M129 19v125" class="art-accent-stroke art-stroke-bold" />
                <circle cx="129" cy="43" r="8" class="art-surface art-ring" />
                <circle cx="129" cy="81" r="8" class="art-surface art-ring" />
                <circle cx="129" cy="119" r="8" class="art-surface art-ring" />
                <rect x="151" y="37" width="69" height="9" rx="4.5" class="art-ink" />
                <rect x="239" y="34" width="21" height="17" rx="6" class="art-accent-soft" />
                <path d="M151 66h91M151 81h72M151 96h98M151 111h64" class="art-stroke" />
                <path d="M151 130h34" class="art-accent-stroke art-stroke-bold" />
            </g>
            <g transform="translate(57 52) rotate(38)">
                <rect x="0" y="0" width="15" height="86" rx="7" class="art-accent art-shadow" />
                <path d="M0 15h15" class="art-light-stroke" />
                <path d="M0 86h15l-7.5 17z" class="art-accent-two" />
            </g>
            <circle cx="292" cy="49" r="11" class="art-accent-two" />
            <path d="M275 43l-3-5m30 10l5-4m-35 17l-6 1" class="art-accent-stroke" />
        </g>

        <!-- File Drop -->
        <g v-else-if="moduleId === 'filedrop'" class="art-scene">
            <rect x="44" y="23" width="104" height="118" rx="15" class="art-surface art-shadow" />
            <rect x="66" y="37" width="60" height="8" rx="4" class="art-ink" />
            <g transform="translate(66 57)">
                <rect width="62" height="62" rx="9" class="art-panel" />
                <rect x="7" y="7" width="17" height="17" rx="2" class="art-accent" />
                <rect x="38" y="7" width="17" height="17" rx="2" class="art-accent" />
                <rect x="7" y="38" width="17" height="17" rx="2" class="art-accent" />
                <path
                    d="M31 10h4v4h-4zm0 9h4v12h-4zm9 8h5v5h-5zm6-17h6v6h-6zm7 17h6v8h-6zM31 36h5v5h-5zm10 9h6v6h-6zm8-5h4v4h-4z"
                    class="art-accent"
                />
            </g>
            <rect x="225" y="12" width="81" height="137" rx="18" class="art-surface art-shadow" />
            <rect x="250" y="23" width="31" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="238" y="42" width="55" height="41" rx="10" class="art-accent-soft" />
            <path d="M252 68h27m-10-10l10 10-10 10" class="art-accent-stroke art-stroke-bold" />
            <rect x="239" y="96" width="48" height="8" rx="4" class="art-ink" />
            <rect x="239" y="112" width="33" height="5" rx="2.5" class="art-ink-soft" />
            <path d="M153 78c26-25 43-28 65-17" class="art-accent-stroke art-dashed" />
            <path d="M205 49l15 13-18 6" class="art-accent-stroke art-stroke-bold" />
            <circle cx="196" cy="123" r="17" class="art-accent" />
            <path d="M196 132v-18m-7 7l7-7 7 7" class="art-light-stroke art-stroke-bold" />
        </g>

        <!-- 正文字号 -->
        <g v-else-if="moduleId === 'fontsize'" class="art-scene">
            <rect x="53" y="20" width="254" height="123" rx="19" class="art-surface art-shadow" />
            <text x="89" y="103" class="art-letter art-letter-small">A</text>
            <text x="134" y="105" class="art-letter">a</text>
            <path d="M206 53v42m-8-8l8 8 8-8M195 53h22" class="art-stroke" />
            <path d="M78 126h200" class="art-stroke art-stroke-bold" />
            <path d="M78 126h118" class="art-accent-stroke art-stroke-bold" />
            <circle cx="196" cy="126" r="10" class="art-accent art-shadow" />
            <path d="M78 137h58m-58 0v-4m58 4v-4M220 137h58m-58 0v-4m58 4v-4" class="art-stroke" />
        </g>

        <!-- 页脚 -->
        <g v-else-if="moduleId === 'footer'" class="art-scene">
            <rect x="47" y="16" width="266" height="132" rx="18" class="art-surface art-shadow" />
            <rect x="68" y="34" width="86" height="9" rx="4.5" class="art-ink" />
            <rect x="68" y="52" width="144" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="68" y="65" width="112" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="231" y="34" width="60" height="39" rx="9" class="art-accent-soft" />
            <path d="M47 112h266" class="art-divider" />
            <rect x="47" y="113" width="266" height="34" rx="0" class="art-panel-strong" />
            <circle cx="69" cy="130" r="7" class="art-accent" />
            <rect x="83" y="127" width="70" height="6" rx="3" class="art-ink" />
            <rect x="221" y="126" width="27" height="8" rx="4" class="art-panel" />
            <rect x="256" y="126" width="36" height="8" rx="4" class="art-panel" />
        </g>

        <!-- 历史上的今天 -->
        <g v-else-if="moduleId === 'history'" class="art-scene">
            <rect x="68" y="19" width="224" height="128" rx="18" class="art-surface art-shadow" />
            <path d="M68 53h224" class="art-divider" />
            <path d="M112 14v24M248 14v24" class="art-accent-stroke art-stroke-bold" />
            <rect x="96" y="70" width="48" height="12" rx="6" class="art-accent-soft" />
            <rect x="96" y="92" width="77" height="7" rx="3.5" class="art-ink" />
            <rect x="96" y="109" width="59" height="5" rx="2.5" class="art-ink-soft" />
            <circle cx="238" cy="104" r="35" class="art-accent-soft art-shadow" />
            <circle cx="238" cy="104" r="25" class="art-surface art-ring" />
            <path d="M238 104V86m0 18l13 8" class="art-accent-stroke art-stroke-bold" />
            <circle cx="238" cy="104" r="4" class="art-accent" />
            <path d="M34 89c8-15 18-25 33-33" class="art-accent-stroke art-dashed" />
        </g>

        <!-- 看板娘 -->
        <g v-else-if="moduleId === 'kanbanniang'" class="art-scene">
            <path
                d="M45 34c0-11 9-20 20-20h102c11 0 20 9 20 20v35c0 11-9 20-20 20h-54l-27 19 6-19h-27c-11 0-20-9-20-20z"
                class="art-surface art-shadow"
            />
            <circle cx="91" cy="52" r="12" class="art-accent-soft" />
            <path d="M91 63l-8 11 15-4 15 4-8-11" class="art-accent" />
            <rect x="113" y="40" width="51" height="7" rx="3.5" class="art-ink" />
            <rect x="113" y="56" width="36" height="5" rx="2.5" class="art-ink-soft" />
            <path d="M231 129c0-36 15-62 38-62s38 26 38 62v22h-76z" class="art-accent-soft art-shadow" />
            <circle cx="269" cy="71" r="29" class="art-surface" />
            <path d="M240 67c1-23 14-36 31-36 15 0 27 12 29 31-12-9-26-13-44-12-4 8-10 14-16 17z" class="art-accent" />
            <circle cx="257" cy="75" r="3" class="art-ink" />
            <circle cx="281" cy="75" r="3" class="art-ink" />
            <path d="M262 86c5 4 10 4 15 0" class="art-stroke" />
            <path d="M189 38l4 9 9 4-9 4-4 9-4-9-9-4 9-4zm94 42l3 7 7 3-7 3-3 7-3-7-7-3 7-3z" class="art-accent-two" />
        </g>

        <!-- 外链预览 -->
        <g v-else-if="moduleId === 'links'" class="art-scene">
            <rect x="39" y="39" width="132" height="88" rx="15" class="art-surface art-shadow" />
            <rect x="53" y="53" width="65" height="46" rx="9" class="art-accent-soft" />
            <path d="M58 90l18-18 14 9 13-15 13 16v9H58z" class="art-accent" />
            <rect x="53" y="107" width="86" height="6" rx="3" class="art-ink" />
            <rect x="191" y="23" width="132" height="104" rx="15" class="art-surface art-shadow" />
            <circle cx="215" cy="49" r="12" class="art-accent-two" />
            <rect x="235" y="38" width="55" height="8" rx="4" class="art-ink" />
            <rect x="235" y="53" width="37" height="5" rx="2.5" class="art-ink-soft" />
            <path d="M207 77h100M207 91h74M207 105h87" class="art-stroke" />
            <path d="M145 69c22-10 27-10 46 0" class="art-accent-stroke art-dashed" />
            <g transform="translate(159 66) rotate(-26)">
                <rect x="-20" y="-8" width="31" height="16" rx="8" class="art-accent-stroke art-stroke-bold" />
                <rect x="-4" y="-8" width="31" height="16" rx="8" class="art-accent-stroke art-stroke-bold" />
            </g>
        </g>

        <!-- 操作日志 -->
        <g v-else-if="moduleId === 'logs'" class="art-scene">
            <rect x="49" y="19" width="262" height="128" rx="18" class="art-surface art-shadow" />
            <rect x="68" y="35" width="73" height="22" rx="9" class="art-accent-soft" />
            <path d="M82 46h29m-15-6v12m-6 0h12" class="art-accent-stroke" />
            <rect x="250" y="37" width="42" height="18" rx="9" class="art-panel" />
            <path d="M69 72h222" class="art-divider" />
            <circle cx="79" cy="91" r="5" class="art-accent" />
            <circle cx="79" cy="112" r="5" class="art-accent-two" />
            <circle cx="79" cy="133" r="5" class="art-ink-soft" />
            <rect x="95" y="86" width="46" height="7" rx="3.5" class="art-ink" />
            <rect x="153" y="86" width="112" height="7" rx="3.5" class="art-ink-soft" />
            <rect x="95" y="107" width="62" height="7" rx="3.5" class="art-ink" />
            <rect x="169" y="107" width="91" height="7" rx="3.5" class="art-ink-soft" />
            <rect x="95" y="128" width="39" height="7" rx="3.5" class="art-ink" />
            <rect x="146" y="128" width="122" height="7" rx="3.5" class="art-ink-soft" />
        </g>

        <!-- 媒体库 -->
        <g v-else-if="moduleId === 'media'" class="art-scene">
            <g transform="translate(8 4) rotate(-4 160 84)">
                <rect x="57" y="31" width="134" height="101" rx="16" class="art-surface art-shadow" />
                <rect x="70" y="44" width="108" height="62" rx="10" class="art-accent-soft" />
                <circle cx="97" cy="65" r="10" class="art-accent-two" />
                <path d="M71 96l29-24 24 14 21-18 33 24v14H71z" class="art-accent" />
            </g>
            <rect x="198" y="15" width="118" height="75" rx="16" class="art-surface art-shadow" />
            <rect x="214" y="32" width="36" height="39" rx="9" class="art-accent-soft" />
            <path d="M228 58V40l15-3v20" class="art-accent-stroke art-stroke-bold" />
            <circle cx="224" cy="60" r="5" class="art-accent" />
            <circle cx="239" cy="57" r="5" class="art-accent" />
            <path d="M264 43v15m10-22v29m10-20v11" class="art-accent-stroke art-stroke-bold" />
            <rect x="152" y="94" width="151" height="54" rx="16" class="art-surface art-shadow" />
            <circle cx="185" cy="121" r="19" class="art-accent" />
            <path d="M181 112l13 9-13 9z" class="art-light" />
            <rect x="218" y="110" width="65" height="8" rx="4" class="art-ink" />
            <rect x="218" y="127" width="47" height="5" rx="2.5" class="art-ink-soft" />
        </g>

        <!-- 模块管理 -->
        <g v-else-if="moduleId === 'modules'" class="art-scene">
            <path d="M180 49v22M180 119v18M79 82h22M259 82h22" class="art-stroke art-dashed" />
            <rect x="32" y="42" width="93" height="78" rx="16" class="art-surface art-shadow" />
            <rect x="46" y="56" width="28" height="28" rx="9" class="art-accent-soft" />
            <path d="M56 70h8m-4-4v8" class="art-accent-stroke art-stroke-bold" />
            <rect x="82" y="59" width="29" height="7" rx="3.5" class="art-ink" />
            <rect x="82" y="73" width="19" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="47" y="96" width="35" height="13" rx="6.5" class="art-accent" />
            <circle cx="73" cy="102.5" r="4.5" class="art-light" />
            <rect x="235" y="42" width="93" height="78" rx="16" class="art-surface art-shadow" />
            <rect x="249" y="56" width="28" height="28" rx="9" class="art-accent-two" />
            <path d="M257 70l4 4 8-9" class="art-light-stroke art-stroke-bold" />
            <rect x="285" y="59" width="28" height="7" rx="3.5" class="art-ink" />
            <rect x="285" y="73" width="19" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="250" y="96" width="35" height="13" rx="6.5" class="art-panel-strong" />
            <circle cx="259" cy="102.5" r="4.5" class="art-ink-soft" />
            <rect x="128" y="63" width="104" height="74" rx="18" class="art-accent-soft art-shadow" />
            <rect x="144" y="78" width="72" height="10" rx="5" class="art-accent" />
            <rect x="144" y="96" width="52" height="6" rx="3" class="art-ink" />
            <circle cx="163" cy="119" r="8" class="art-accent-two" />
            <circle cx="182" cy="119" r="8" class="art-surface" />
            <circle cx="201" cy="119" r="8" class="art-surface" />
            <path d="M159 119h8m11 0h8" class="art-light-stroke" />
        </g>

        <!-- 文章 -->
        <g v-else-if="moduleId === 'posts'" class="art-scene">
            <rect x="52" y="13" width="153" height="139" rx="16" class="art-surface art-shadow" />
            <rect x="69" y="31" width="68" height="10" rx="5" class="art-ink" />
            <rect x="69" y="49" width="111" height="43" rx="10" class="art-accent-soft" />
            <path d="M74 84l29-24 25 13 20-18 29 24v10H74z" class="art-accent" />
            <path d="M69 107h106M69 121h88M69 135h98" class="art-stroke" />
            <rect x="226" y="41" width="93" height="95" rx="17" class="art-surface art-shadow" />
            <circle cx="273" cy="76" r="20" class="art-accent-soft" />
            <path d="M264 76l6 6 12-14" class="art-accent-stroke art-stroke-bold" />
            <rect x="246" y="107" width="53" height="7" rx="3.5" class="art-ink" />
            <rect x="237" y="122" width="71" height="5" rx="2.5" class="art-ink-soft" />
            <path d="M205 76c10 0 14-8 21-8" class="art-accent-stroke art-dashed" />
        </g>

        <!-- 个人资料卡 -->
        <g v-else-if="moduleId === 'profile'" class="art-scene">
            <rect x="59" y="17" width="242" height="130" rx="19" class="art-surface art-shadow" />
            <rect x="59" y="17" width="242" height="37" rx="19" class="art-accent-soft" />
            <circle cx="111" cy="72" r="31" class="art-surface art-shadow" />
            <circle cx="111" cy="66" r="9" class="art-accent" />
            <path d="M94 89c7-13 27-13 34 0" class="art-accent-stroke art-stroke-bold" />
            <rect x="157" y="58" width="78" height="10" rx="5" class="art-ink" />
            <rect x="157" y="77" width="107" height="6" rx="3" class="art-ink-soft" />
            <rect x="157" y="91" width="82" height="6" rx="3" class="art-ink-soft" />
            <rect x="156" y="111" width="48" height="20" rx="10" class="art-accent" />
            <rect x="212" y="111" width="48" height="20" rx="10" class="art-panel-strong" />
            <circle cx="273" cy="121" r="11" class="art-accent-two" />
        </g>

        <!-- RSS 与站点地图 -->
        <g v-else-if="moduleId === 'rss'" class="art-scene">
            <rect x="43" y="25" width="121" height="116" rx="18" class="art-surface art-shadow" />
            <circle cx="72" cy="55" r="7" class="art-accent" />
            <path d="M72 76a21 21 0 0 1 21 21M72 93a38 38 0 0 1 38 38" class="art-accent-stroke art-stroke-bold" />
            <rect x="195" y="23" width="121" height="116" rx="18" class="art-panel art-shadow" />
            <circle cx="255" cy="42" r="11" class="art-accent-two" />
            <path d="M255 53v20M220 78h70M220 78v19M255 73v24M290 78v19" class="art-stroke art-stroke-bold" />
            <rect x="204" y="97" width="32" height="25" rx="7" class="art-surface" />
            <rect x="239" y="97" width="32" height="25" rx="7" class="art-surface" />
            <rect x="274" y="97" width="32" height="25" rx="7" class="art-accent-soft" />
            <path d="M167 82h23" class="art-accent-stroke art-dashed" />
            <path d="M183 75l7 7-7 7" class="art-accent-stroke art-stroke-bold" />
        </g>

        <!-- 一言 -->
        <g v-else-if="moduleId === 'saying'" class="art-scene">
            <rect x="61" y="23" width="238" height="116" rx="21" class="art-surface art-shadow" />
            <path
                d="M92 79c0-18 8-30 27-36v15c-7 3-10 8-10 13h11v28H92zm49 0c0-18 8-30 27-36v15c-7 3-10 8-10 13h11v28h-28z"
                class="art-accent-soft"
            />
            <rect x="177" y="54" width="88" height="8" rx="4" class="art-ink" />
            <rect x="177" y="72" width="69" height="6" rx="3" class="art-ink-soft" />
            <rect x="177" y="87" width="78" height="6" rx="3" class="art-ink-soft" />
            <path d="M104 111h77" class="art-accent-stroke art-stroke-bold" />
            <path d="M281 91a31 31 0 1 1-8-34" class="art-accent-stroke art-stroke-bold" />
            <path d="M281 45v15h-15" class="art-accent-stroke art-stroke-bold" />
            <circle cx="76" cy="48" r="11" class="art-accent-two" />
            <path d="M71 48h10m-5-5v10" class="art-light-stroke" />
        </g>

        <!-- 站内搜索 -->
        <g v-else-if="moduleId === 'search'" class="art-scene">
            <rect x="48" y="20" width="264" height="42" rx="21" class="art-surface art-shadow" />
            <circle cx="75" cy="41" r="9" class="art-accent-stroke art-stroke-bold" />
            <path d="M82 48l8 8" class="art-accent-stroke art-stroke-bold" />
            <rect x="103" y="37" width="118" height="8" rx="4" class="art-ink" />
            <rect x="267" y="31" width="29" height="20" rx="10" class="art-accent" />
            <rect x="51" y="78" width="66" height="66" rx="15" class="art-panel art-shadow" />
            <rect x="131" y="78" width="181" height="26" rx="11" class="art-surface art-shadow" />
            <circle cx="149" cy="91" r="5" class="art-accent" />
            <rect x="162" y="87" width="83" height="7" rx="3.5" class="art-ink" />
            <rect x="131" y="118" width="181" height="26" rx="11" class="art-surface art-shadow" />
            <circle cx="149" cy="131" r="5" class="art-accent-two" />
            <rect x="162" y="127" width="112" height="7" rx="3.5" class="art-ink" />
            <rect x="64" y="92" width="39" height="7" rx="3.5" class="art-accent" />
            <rect x="64" y="109" width="34" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="64" y="122" width="39" height="5" rx="2.5" class="art-ink-soft" />
        </g>

        <!-- SEO -->
        <g v-else-if="moduleId === 'seo'" class="art-scene">
            <rect x="49" y="18" width="262" height="128" rx="18" class="art-surface art-shadow" />
            <circle cx="78" cy="47" r="13" class="art-accent-soft" />
            <path d="M78 39v16m-5-5l5 5 5-5" class="art-accent-stroke" />
            <rect x="101" y="36" width="96" height="5" rx="2.5" class="art-ink-soft" />
            <rect x="101" y="49" width="148" height="10" rx="5" class="art-accent" />
            <path d="M73 76h214M73 90h176M73 104h197" class="art-stroke" />
            <rect x="73" y="120" width="52" height="14" rx="7" class="art-accent-soft" />
            <rect x="133" y="120" width="62" height="14" rx="7" class="art-panel-strong" />
            <rect x="203" y="120" width="42" height="14" rx="7" class="art-panel-strong" />
        </g>

        <!-- 终端卡片 -->
        <g v-else-if="moduleId === 'session'" class="art-scene">
            <rect x="42" y="14" width="276" height="136" rx="18" class="art-surface art-shadow" />
            <rect x="42" y="14" width="276" height="29" rx="18" class="art-panel" />
            <circle cx="61" cy="28" r="3" class="art-accent" />
            <circle cx="72" cy="28" r="3" class="art-accent-two" />
            <circle cx="83" cy="28" r="3" class="art-ink-soft" />
            <path d="M64 61l9 7-9 7m16 0h17" class="art-accent-stroke art-stroke-bold" />
            <rect x="113" y="61" width="76" height="8" rx="4" class="art-ink" />
            <path d="M64 90l9 7-9 7m16 0h32" class="art-accent-stroke art-stroke-bold" />
            <rect x="141" y="90" width="106" height="8" rx="4" class="art-ink-soft" />
            <rect x="64" y="116" width="62" height="20" rx="8" class="art-accent-soft" />
            <rect x="134" y="116" width="62" height="20" rx="8" class="art-panel-strong" />
            <rect x="204" y="116" width="93" height="20" rx="8" class="art-accent-soft" />
            <path d="M265 91v17" class="art-accent-stroke art-stroke-bold" />
        </g>

        <!-- 系统设置 -->
        <g v-else-if="moduleId === 'settings'" class="art-scene">
            <rect x="55" y="18" width="250" height="128" rx="19" class="art-surface art-shadow" />
            <circle cx="89" cy="47" r="14" class="art-accent-soft" />
            <path d="M89 36l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z" class="art-accent" />
            <rect x="116" y="39" width="86" height="8" rx="4" class="art-ink" />
            <rect x="116" y="54" width="58" height="5" rx="2.5" class="art-ink-soft" />
            <path d="M81 86h194M81 106h194M81 126h194" class="art-stroke art-stroke-bold" />
            <path d="M81 86h62M81 106h133M81 126h94" class="art-accent-stroke art-stroke-bold" />
            <circle cx="143" cy="86" r="9" class="art-accent art-shadow" />
            <circle cx="214" cy="106" r="9" class="art-accent art-shadow" />
            <circle cx="175" cy="126" r="9" class="art-accent art-shadow" />
        </g>

        <!-- 网站链接 -->
        <g v-else-if="moduleId === 'sitelinks'" class="art-scene">
            <rect x="43" y="17" width="274" height="130" rx="19" class="art-surface art-shadow" />
            <rect x="43" y="17" width="274" height="32" rx="19" class="art-panel" />
            <circle cx="64" cy="33" r="3" class="art-accent" />
            <circle cx="75" cy="33" r="3" class="art-accent-two" />
            <rect x="116" y="26" width="128" height="14" rx="7" class="art-surface" />
            <rect x="76" y="67" width="44" height="44" rx="12" class="art-accent-soft" />
            <circle cx="98" cy="89" r="10" class="art-accent" />
            <rect x="136" y="67" width="44" height="44" rx="12" class="art-panel-strong" />
            <path d="M149 88h18m-9-9v18" class="art-accent-stroke art-stroke-bold" />
            <rect x="196" y="67" width="44" height="44" rx="12" class="art-accent-soft" />
            <path d="M207 96l10-19 12 19z" class="art-accent-two" />
            <rect x="256" y="67" width="40" height="44" rx="12" class="art-panel-strong" />
            <rect x="76" y="122" width="64" height="7" rx="3.5" class="art-ink" />
            <rect x="151" y="122" width="62" height="7" rx="3.5" class="art-ink-soft" />
            <rect x="224" y="122" width="44" height="7" rx="3.5" class="art-ink-soft" />
        </g>

        <!-- 访问统计 -->
        <g v-else-if="moduleId === 'stats'" class="art-scene">
            <rect x="42" y="16" width="276" height="132" rx="19" class="art-surface art-shadow" />
            <rect x="61" y="32" width="74" height="26" rx="9" class="art-accent-soft" />
            <rect x="143" y="32" width="74" height="26" rx="9" class="art-panel" />
            <rect x="225" y="32" width="74" height="26" rx="9" class="art-panel" />
            <rect x="61" y="72" width="158" height="60" rx="12" class="art-panel" />
            <path d="M77 111l26-16 24 6 25-27 23 18 29-19" class="art-accent-stroke art-stroke-bold" />
            <circle cx="128" cy="107" r="4" class="art-accent-two" />
            <path d="M236 121V89m16 32V75m16 46V96m16 25V82" class="art-accent-stroke art-stroke-bold" />
            <path d="M70 121h136" class="art-stroke" />
        </g>

        <!-- 分类与标签 -->
        <g v-else-if="moduleId === 'taxonomy'" class="art-scene">
            <path
                d="M54 37c0-7 6-13 13-13h45l14 15h92c7 0 13 6 13 13v73c0 8-6 14-14 14H68c-8 0-14-6-14-14z"
                class="art-accent-soft art-shadow"
            />
            <path d="M54 56h177" class="art-accent-stroke" />
            <path d="M94 77v47m0-25h46m-46 25h46" class="art-stroke art-stroke-bold" />
            <circle cx="129" cy="52" r="3" class="art-accent" />
            <rect x="145" y="70" width="70" height="23" rx="11" class="art-surface art-shadow" />
            <path d="M157 77h24m-24 7h38" class="art-accent-stroke" />
            <rect x="145" y="99" width="55" height="23" rx="11" class="art-surface art-shadow" />
            <path d="M157 106h18m-18 7h30" class="art-accent-stroke" />
            <g transform="translate(245 76) rotate(8)">
                <path d="M0 15l28-15v40L0 25z" class="art-accent" />
                <circle cx="10" cy="20" r="4" class="art-light" />
            </g>
            <path d="M44 90c8 5 10 12 9 23" class="art-accent-stroke art-dashed" />
        </g>

        <!-- 访问埋点 -->
        <g v-else-if="moduleId === 'tracking'" class="art-scene">
            <rect x="53" y="23" width="157" height="118" rx="18" class="art-surface art-shadow" />
            <circle cx="131" cy="82" r="43" class="art-panel" />
            <circle cx="131" cy="82" r="27" class="art-panel-strong" />
            <path d="M131 39v86M88 82h86" class="art-stroke" />
            <path d="M131 82l30-30" class="art-accent-stroke art-stroke-bold" />
            <circle cx="161" cy="52" r="5" class="art-accent" />
            <circle cx="151" cy="94" r="4" class="art-accent-two" />
            <path d="M210 91c22 0 20-28 43-28h26" class="art-accent-stroke art-dashed" />
            <rect x="252" y="39" width="65" height="67" rx="14" class="art-surface art-shadow" />
            <path d="M264 86l12-14 11 5 16-21" class="art-accent-stroke art-stroke-bold" />
            <circle cx="303" cy="56" r="4" class="art-accent-two" />
            <path d="M50 131l16-8 13 7-17 6z" class="art-accent-soft art-ring" />
        </g>

        <!-- 用户与角色 -->
        <g v-else-if="moduleId === 'users'" class="art-scene">
            <rect x="50" y="22" width="260" height="120" rx="19" class="art-surface art-shadow" />
            <circle cx="98" cy="67" r="20" class="art-accent-soft art-ring" />
            <circle cx="98" cy="61" r="7" class="art-accent" />
            <path d="M84 80c8-10 20-10 28 0" class="art-accent-stroke art-stroke-bold" />
            <circle cx="132" cy="79" r="24" class="art-accent art-shadow" />
            <circle cx="132" cy="72" r="8" class="art-light" />
            <path d="M116 93c9-12 23-12 32 0" class="art-light-stroke art-stroke-bold" />
            <circle cx="166" cy="67" r="20" class="art-accent-two art-ring" />
            <circle cx="166" cy="61" r="7" class="art-accent-two" />
            <path d="M152 80c8-10 20-10 28 0" class="art-accent-stroke art-stroke-bold" />
            <rect x="207" y="42" width="80" height="24" rx="10" class="art-panel" />
            <circle cx="222" cy="54" r="5" class="art-accent" />
            <rect x="234" y="50" width="38" height="7" rx="3.5" class="art-ink" />
            <path d="M218 86l7 7 13-15M218 111l7 7 13-15" class="art-accent-stroke art-stroke-bold" />
            <rect x="248" y="84" width="38" height="8" rx="4" class="art-ink-soft" />
            <rect x="248" y="109" width="28" height="8" rx="4" class="art-ink-soft" />
        </g>

        <!-- 未知模块的通用示意 -->
        <g v-else class="art-scene">
            <rect x="89" y="31" width="182" height="106" rx="18" class="art-surface art-shadow" />
            <rect x="109" y="52" width="48" height="48" rx="13" class="art-accent-soft" />
            <rect x="169" y="52" width="82" height="14" rx="7" class="art-accent" />
            <rect x="169" y="78" width="59" height="7" rx="3.5" class="art-ink" />
            <rect x="169" y="93" width="72" height="7" rx="3.5" class="art-ink-soft" />
            <path d="M121 76h24M133 64v24" class="art-accent-stroke art-stroke-bold" />
        </g>
    </svg>
</template>

<style scoped>
.module-illustration
{
    display: block;
    width: 100%;
    height: 100%;
    overflow: visible;
    transition: opacity var(--dur) var(--ease);
}

.art-surface
{
    fill: var(--art-surface);
    stroke: var(--art-border);
    stroke-width: 0.75;
}

.art-panel
{
    fill: color-mix(in srgb, var(--art-accent) 6%, var(--art-surface));
}

.art-panel-strong
{
    fill: color-mix(in srgb, var(--art-accent-2) 12%, var(--art-surface));
}

.art-accent-soft
{
    fill: color-mix(in srgb, var(--art-accent) 12%, var(--art-surface));
}

.art-accent
{
    fill: var(--art-accent);
}

.art-accent-two
{
    fill: var(--art-accent-2);
}

.art-light
{
    fill: var(--art-on-accent);
}

.art-ink
{
    fill: color-mix(in srgb, var(--text) 72%, var(--art-accent));
}

.art-ink-soft
{
    fill: color-mix(in srgb, var(--text) 25%, transparent);
}

.art-stroke
{
    fill: none;
    stroke: color-mix(in srgb, var(--text) 24%, transparent);
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.art-stroke-bold
{
    stroke-width: 2.25;
}

.art-accent-stroke
{
    fill: none;
    stroke: var(--art-accent);
    stroke-width: 1.75;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.art-light-stroke
{
    fill: none;
    stroke: var(--art-on-accent);
    stroke-width: 1.75;
    stroke-linecap: round;
    stroke-linejoin: round;
}

.art-dashed
{
    stroke-dasharray: none;
}

.art-divider
{
    fill: none;
    stroke: var(--art-border);
    stroke-width: 0.75;
}

.art-ring
{
    stroke: var(--art-accent);
    stroke-width: 1.5;
}

.art-letter
{
    fill: var(--art-accent);
    font-family: var(--font-sans);
    font-size: 42px;
    font-weight: 750;
    letter-spacing: -0.06em;
}

.art-letter-small
{
    fill: color-mix(in srgb, var(--art-accent-2) 78%, var(--text));
    font-size: 32px;
}

.art-heat
{
    fill: var(--art-accent);
}

.art-heat-0
{
    opacity: 0.09;
}

.art-heat-1
{
    opacity: 0.28;
}

.art-heat-2
{
    opacity: 0.52;
}

.art-heat-3
{
    opacity: 0.88;
}
</style>
