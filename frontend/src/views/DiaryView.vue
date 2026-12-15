<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowRight, Close, Search } from '@element-plus/icons-vue'
import { contributionsApi, diaryApi } from '@/api'
import type
{
    ContributionPoint,
    DiaryContextValue,
    DiaryEditorOptions,
    DiaryEntry,
    DiaryEntryKind,
    DiaryLocationOption,
    DiaryPayload,
    DiaryStatus,
    DiaryWeatherOption,
    FileDropItem,
} from '@/types'
import MarkdownView from '@/components/MarkdownView.vue'
import VditorEditor from '@/components/VditorEditor.vue'
import ContributionsChart from '@/components/ContributionsChart.vue'
import FileDropInbox from '@/components/FileDropInbox.vue'
import DiaryContextBadges from '@/components/diary/DiaryContextBadges.vue'
import DiaryContextEditor from '@/components/diary/DiaryContextEditor.vue'
import DiaryQuickAddDialog from '@/components/diary/DiaryQuickAddDialog.vue'
import DiaryWritingGuide from '@/components/diary/DiaryWritingGuide.vue'
import GezhiImportDialog from '@/components/diary/GezhiImportDialog.vue'
import { useAuthStore } from '@/stores/auth'
import { useModulesStore } from '@/stores/modules'
import ImportExportDialogs from '@/components/ImportExportDialogs.vue'
import { useFileDrop } from '@/composables/useFileDrop'
import { useImportExport } from '@/composables/useImportExport'
import { useSelectPopperWheel } from '@/composables/useSelectPopperWheel'
import { DIARY_WEATHER_OPTIONS } from '@/utils/diaryContext'
import { formatDateTime } from '@/utils/datetime'
import { buildFileDropMarkdown, type FileDropDragPayload } from '@/utils/fileDrop'

const entries = ref<DiaryEntry[]>([])
const contributions = ref<ContributionPoint[]>([])
const loading = ref(true)
const dialog = ref(false)
const saving = ref(false)
const editingId = ref<number | null>(null)
const previewVisible = ref(false)
const previewEntry = ref<DiaryEntry | null>(null)
const editorOptions = ref<DiaryEditorOptions | null>(null)
const quickAddVisible = ref(false)
const quickAddKind = ref<'status' | 'location'>('status')
const contextTouched = ref(false)
const gezhiImportVisible = ref(false)
const keywordFilter = ref('')
const statusFilter = ref<string[]>([])
const weatherFilter = ref<string[]>([])
const locationFilter = ref<string[]>([])
/** 筛选项内部哨兵值: 首尾空格保证不会与已去除首尾空格的配置项冲突 */
const FILTER_WITHOUT_STATUS = ' __diary_filter_without_status__ '
const FILTER_WITHOUT_WEATHER = ' __diary_filter_without_weather__ '
const FILTER_WITHOUT_LOCATION = ' __diary_filter_without_location__ '
const collapsedYears = ref<string[]>([])
const form = ref<DiaryPayload>(
{
    content_md: '',
    entry_kind: 'day',
    entry_date: today(),
    statuses: [],
    weather: null,
    location_address: null,
    location_note: null,
})
const contributionYear = ref<number | null>(null)
const modules = useModulesStore()
const auth = useAuthStore()
const fileDrop = useFileDrop()
const diaryMainRef = ref<HTMLElement | null>(null)

useSelectPopperWheel()

/** 瀑布流的最小列宽与间距, 与下方样式保持一致 */
const MASONRY_MIN_COLUMN_WIDTH = 300
const MASONRY_GAP = 16
const MASONRY_MOBILE_WIDTH = 600

let masonryObserver: ResizeObserver | undefined
let masonryFrame = 0
let bodyOverflowBeforeEdit = ''
let editScrollLocked = false

/**
 * 是否能管理日记(新增/编辑/删除/导入导出)
 *
 * 管理动作在后端要求 diary:manage 权限, 而项目里只有管理员角色持有它 - 因此前台按
 * 管理员身份隐藏这些入口 日记模块配成公开时, 访客仍能看列表, 但看不到管理按钮
 */
const canManage = computed(() => auth.user?.role_codes.includes('admin') ?? false)
const canUseFileDrop = computed(() =>
    canManage.value
    && (auth.user?.permission_codes.includes('post:create') === true
        || auth.user?.permission_codes.includes('media:manage') === true),
)

const WEEKDAY_LABELS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
const ENTRY_KIND_OPTIONS: { value: DiaryEntryKind; label: string; description: string }[] = [
    { value: 'day', label: '日记', description: '记录当天发生的事' },
    { value: 'week', label: '周总结', description: '回顾这一周的经历与状态' },
    { value: 'month', label: '月总结', description: '整理这个月的收获与计划' },
    { value: 'year', label: '年总结', description: '记录一年中最值得留下的事' },
]

/** 发布记录模块未启用时, 日记的热力图取不到数据, 这块整体不渲染(接口会 404) */
/**
 * 日记页要不要展示发布记录
 *
 * 模块未启用时接口会 404; 页面级的"日记页展示"开关关掉时也不取数(与首页那块各自独立)
 */
const contributionsEnabled = computed
(
    () => modules.isEnabled('contributions') && modules.moduleConfig('contributions').show_on_diary !== false,
)

/** 编辑器实例: 保存时直接取编辑器内容, 避免 v-model 尚未同步导致"点两次才保存" */
const editorRef = ref<InstanceType<typeof VditorEditor> | null>(null)
const activeQuestions = computed(() =>
{
    const options = editorOptions.value
    if (!options) return []
    const kind = form.value.entry_kind
    return kind === 'day' ? options.questions : options.summary_questions[kind]
})
const dialogTitle = computed(() =>
{
    const label = entryKindLabel(form.value.entry_kind)
    return editingId.value ? `编辑${label}` : `新增${label}`
})

const io = useImportExport({
    filePrefix: 'phxxblog-diaries',
    entity: '日记',
    unit: '条',
    exportMessage: () => '已导出全部日记',
    exportFile: (fmt) => diaryApi.exportDiaries([], fmt),
    checkImports: (files) => diaryApi.checkImportDiaries(files),
    submitImports: (files, onDuplicate) => diaryApi.importDiaries(files, onDuplicate),
    onImported: load,
})
const contributionYears = computed(() =>
{
    const current = new Date().getFullYear()
    return Array.from({ length: 6 }, (_, i) => current - i)
})

interface DiaryFilterStatus
{
    text: string
    emoji?: string | null
    image_url?: string | null
}

interface DiaryFilterLocation
{
    address: string
    emoji?: string | null
}

const weatherFilterOptions = computed<DiaryWeatherOption[]>(() =>
{
    const configured = editorOptions.value?.weather
    return configured?.length ? configured : DIARY_WEATHER_OPTIONS
})

/** 状态筛选项: 优先沿用配置顺序, 再补充历史快照里仍存在但配置已删除的状态 */
const statusFilterOptions = computed<DiaryFilterStatus[]>(() =>
{
    const result: DiaryFilterStatus[] = []
    const seen = new Set<string>()
    const add = (item: DiaryFilterStatus) =>
    {
        const text = item.text.trim()
        if (!text || seen.has(text)) return
        seen.add(text)
        result.push({ ...item, text })
    }
    for (const item of editorOptions.value?.statuses ?? []) add(item)
    for (const entry of entries.value)
    {
        for (const item of entry.statuses ?? []) add(item)
    }
    return result
})

/** 地点筛选项: 同样覆盖配置地点与历史记录中的地点快照 */
const locationFilterOptions = computed<DiaryFilterLocation[]>(() =>
{
    const result: DiaryFilterLocation[] = []
    const seen = new Set<string>()
    const add = (item: DiaryFilterLocation) =>
    {
        const address = item.address.trim()
        if (!address || seen.has(address)) return
        seen.add(address)
        result.push({ ...item, address })
    }
    for (const item of editorOptions.value?.locations ?? []) add(item)
    for (const entry of entries.value)
    {
        if (!entry.location_address) continue
        add({ address: entry.location_address, emoji: entry.location_emoji })
    }
    return result
})

const hasActiveFilters = computed(() =>
    Boolean(
        keywordFilter.value.trim()
        || statusFilter.value.length
        || weatherFilter.value.length
        || locationFilter.value.length,
    ),
)

/** 关键词, 状态, 天气和地点处于同一层级; 同一维度内多选取并集, 不同维度之间取交集 */
const filteredEntries = computed(() =>
{
    const keyword = keywordFilter.value.trim().toLocaleLowerCase()
    const selectedStatuses = new Set(statusFilter.value)
    const selectedWeathers = new Set(weatherFilter.value)
    const selectedLocations = new Set(locationFilter.value)
    const includeWithoutStatus = selectedStatuses.delete(FILTER_WITHOUT_STATUS)
    const includeWithoutWeather = selectedWeathers.delete(FILTER_WITHOUT_WEATHER)
    const includeWithoutLocation = selectedLocations.delete(FILTER_WITHOUT_LOCATION)
    return entries.value.filter((entry) =>
    {
        if (keyword && !entry.content_md.toLocaleLowerCase().includes(keyword)) return false
        if (selectedStatuses.size || includeWithoutStatus)
        {
            const statuses = (entry.statuses ?? [])
                .map((item) => item.text.trim())
                .filter(Boolean)
            const matchesStatus =
                (includeWithoutStatus && statuses.length === 0)
                || statuses.some((text) => selectedStatuses.has(text))
            if (!matchesStatus) return false
        }
        if (selectedWeathers.size || includeWithoutWeather)
        {
            const weather = entry.weather ?? ''
            const matchesWeather =
                (includeWithoutWeather && !weather)
                || (Boolean(weather) && selectedWeathers.has(weather))
            if (!matchesWeather) return false
        }
        if (selectedLocations.size || includeWithoutLocation)
        {
            const address = (entry.location_address ?? '').trim()
            const matchesLocation =
                (includeWithoutLocation && !address)
                || (Boolean(address) && selectedLocations.has(address))
            if (!matchesLocation) return false
        }
        return true
    })
})

const emptyDescription = computed(() =>
    hasActiveFilters.value ? '没有符合当前筛选条件的记录' : '还没有记录, 点击右上角开始书写',
)

/** 按 年-月 分组用于时间轴 */
const groups = computed(() =>
{
    const map = new Map<string, DiaryEntry[]>()
    for (const entry of filteredEntries.value)
    {
        const key = entry.entry_date.slice(0, 7)
        const list = map.get(key) || []
        list.push(entry)
        map.set(key, list)
    }
    return map
})

const groupsList = computed(() => Array.from(groups.value.entries()))

function statusFilterLabel(item: DiaryFilterStatus): string
{
    if (item.image_url) return item.text
    return item.emoji ? `${item.emoji} ${item.text}` : item.text
}

function weatherFilterLabel(item: DiaryWeatherOption): string
{
    return `${item.emoji} ${item.label}`
}

function locationFilterLabel(item: DiaryFilterLocation): string
{
    return item.emoji ? `${item.emoji} ${item.address}` : item.address
}

function clearFilters()
{
    keywordFilter.value = ''
    statusFilter.value = []
    weatherFilter.value = []
    locationFilter.value = []
}

/**
 * 本地日期(YYYY-MM-DD)
 * 不能用 toISOString(): 它按 UTC 取日期, 在东八区 00:00~08:00 之间会得到"昨天"
 */
function today(): string
{
    const now = new Date()
    const pad = (n: number) => String(n).padStart(2, '0')
    return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

/**
 * @brief 本地日期格式化为 YYYY-MM-DD
 *
 * @param value 本地日期对象
 * @return 不经过 UTC 转换的日期字符串
 */
function formatLocalDate(value: Date): string
{
    const pad = (number: number) => String(number).padStart(2, '0')
    return `${value.getFullYear()}-${pad(value.getMonth() + 1)}-${pad(value.getDate())}`
}

/**
 * @brief 将记录日期归一到周期起点
 *
 * @param kind 记录类型
 * @param value 用户选择的日期
 * @return 周总结为周一, 月总结为月初, 年总结为年初
 */
function periodStart(kind: DiaryEntryKind, value: string): string
{
    const [year, month, day] = value.split('-').map(Number)
    const current = new Date(year, (month || 1) - 1, day || 1)
    if (kind === 'week')
    {
        const mondayOffset = (current.getDay() + 6) % 7
        current.setDate(current.getDate() - mondayOffset)
    } else if (kind === 'month')
    {
        current.setDate(1)
    } else if (kind === 'year')
    {
        current.setMonth(0, 1)
    }
    return formatLocalDate(current)
}

/** 获取 ISO 周年与周序号 */
function isoWeekInfo(value: string): { year: number; week: number }
{
    const date = new Date(`${value}T00:00:00`)
    const target = new Date(date.valueOf())
    const day = (date.getDay() + 6) % 7
    target.setDate(target.getDate() - day + 3)
    const year = target.getFullYear()
    const firstThursday = new Date(year, 0, 4)
    const firstDay = (firstThursday.getDay() + 6) % 7
    firstThursday.setDate(firstThursday.getDate() - firstDay + 3)
    const week = 1 + Math.round((target.valueOf() - firstThursday.valueOf()) / (7 * 24 * 3600 * 1000))
    return { year, week }
}

function entryKindLabel(kind: DiaryEntryKind): string
{
    return ENTRY_KIND_OPTIONS.find((item) => item.value === kind)?.label ?? '日记'
}

/** 卡片左侧主日期 */
function entryPrimary(entry: DiaryEntry): string
{
    if (entry.entry_kind === 'week') return `W${isoWeekInfo(entry.entry_date).week}`
    if (entry.entry_kind === 'month') return `${Number(entry.entry_date.slice(5, 7))}月`
    if (entry.entry_kind === 'year') return entry.entry_date.slice(0, 4)
    return String(Number(entry.entry_date.slice(8, 10)))
}

/** 卡片日期副标题 */
function entrySecondary(entry: DiaryEntry): string
{
    if (entry.entry_kind === 'day') return weekdayLabel(entry.entry_date)
    return entryKindLabel(entry.entry_kind)
}

/** 卡片日期下方的周期或记录时间 */
function entryMeta(entry: DiaryEntry): string
{
    if (entry.entry_kind === 'week')
    {
        const { year, week } = isoWeekInfo(entry.entry_date)
        return `${year} 年 · 第 ${week} 周`
    }
    if (entry.entry_kind === 'month') return `${entry.entry_date.slice(0, 4)} 年`
    if (entry.entry_kind === 'year') return '年度回顾'
    const { year, week } = isoWeekInfo(entry.entry_date)
    const time = createdTime(entry.created_at)
    return time ? `${year} 年第 ${week} 周 · ${time} 记录` : `${year} 年第 ${week} 周`
}

/** 放大预览中的完整周期文案 */
function entryPeriodText(entry: DiaryEntry): string
{
    if (entry.entry_kind === 'week')
    {
        const { year, week } = isoWeekInfo(entry.entry_date)
        return `${year} 年第 ${week} 周`
    }
    if (entry.entry_kind === 'month')
    {
        return `${entry.entry_date.slice(0, 4)} 年 ${Number(entry.entry_date.slice(5, 7))} 月`
    }
    if (entry.entry_kind === 'year') return `${entry.entry_date.slice(0, 4)} 年`
    return entry.entry_date.replaceAll('-', ' / ')
}

/** 放大预览中的记录类型说明 */
function entryContextLabel(entry: DiaryEntry): string
{
    return entry.entry_kind === 'day' ? weekdayLabel(entry.entry_date) : entryKindLabel(entry.entry_kind)
}

/**
 * @brief 日记日期对应的星期
 *
 * @param value 日记归属日期(YYYY-MM-DD)
 * @return 星期文案; 日期不合法时返回空串
 */
function weekdayLabel(value: string): string
{
    const date = new Date(`${value}T00:00:00`)
    return Number.isNaN(date.getTime()) ? '' : (WEEKDAY_LABELS[date.getDay()] ?? '')
}

/**
 * @brief 日记的创建时刻
 *
 * @param value 创建时间
 * @return HH:mm; 无法解析时不展示
 */
function createdTime(value: string): string
{
    const formatted = formatDateTime(value)
    return formatted.length >= 16 ? formatted.slice(11, 16) : ''
}

interface DiaryYearGroup
{
    year: string
    months: string[]
    count: number
}

/** 按年份二次分组, 生成侧边栏锚点与年度计数 */
const yearGroups = computed(() =>
{
    const map = new Map<string, DiaryYearGroup>()
    for (const [month, entries] of groupsList.value)
    {
        const year = month.slice(0, 4)
        const group = map.get(year) ?? { year, months: [], count: 0 }
        group.months.push(month)
        group.count += entries.length
        map.set(year, group)
    }
    return Array.from(map.values())
})

function isYearCollapsed(year: string): boolean
{
    return collapsedYears.value.includes(year)
}

function expandYear(year: string)
{
    if (!isYearCollapsed(year)) return
    collapsedYears.value = collapsedYears.value.filter((item) => item !== year)
}

function toggleYear(year: string)
{
    collapsedYears.value = isYearCollapsed(year)
        ? collapsedYears.value.filter((item) => item !== year)
        : [...collapsedYears.value, year]
}

/**
 * @brief 根据内容区宽度计算瀑布流列数
 *
 * @param width 月份卡片的可用宽度
 * @return 手机端固定一列, 其余宽度最多三列
 */
function masonryColumnCount(width: number): number
{
    if (window.matchMedia(`(max-width: ${MASONRY_MOBILE_WIDTH}px)`).matches) return 1
    return Math.max(1, Math.min(3, Math.floor((width + MASONRY_GAP) / (MASONRY_MIN_COLUMN_WIDTH + MASONRY_GAP))))
}

/**
 * 将每个月的卡片按文档顺序放进当前最短的列
 *
 * 卡片保持源码顺序, 只通过 transform 调整位置, 因此读屏顺序和键盘顺序仍与时间顺序一致
 */
function layoutMasonry()
{
    masonryFrame = 0
    const main = diaryMainRef.value
    if (!main) return

    main.querySelectorAll<HTMLElement>('.diary-list').forEach((list) =>
    {
        const cards = Array.from(list.querySelectorAll<HTMLElement>(':scope > .diary-card'))
        if (!cards.length || list.clientWidth <= 0)
        {
            list.style.removeProperty('height')
            list.classList.remove('is-masonry')
            return
        }

        const columns = masonryColumnCount(list.clientWidth)
        const columnWidth = (list.clientWidth - MASONRY_GAP * (columns - 1)) / columns
        const columnHeights = Array<number>(columns).fill(0)
        list.classList.add('is-masonry')
        list.style.setProperty('--diary-column-width', `${columnWidth}px`)

        cards.forEach((card) =>
        {
            card.style.width = `${columnWidth}px`
            const column = columnHeights.indexOf(Math.min(...columnHeights))
            const top = columnHeights[column] ?? 0
            card.style.transform = `translate3d(${column * (columnWidth + MASONRY_GAP)}px, ${top}px, 0)`
            columnHeights[column] = top + card.getBoundingClientRect().height + MASONRY_GAP
        })

        list.style.height = `${Math.max(0, Math.max(...columnHeights) - MASONRY_GAP)}px`
    })
}

function scheduleMasonryLayout()
{
    if (masonryFrame) return
    masonryFrame = window.requestAnimationFrame(layoutMasonry)
}

async function observeMasonryCards()
{
    await nextTick()
    masonryObserver?.disconnect()
    const main = diaryMainRef.value
    if (!main || !masonryObserver) return
    main.querySelectorAll<HTMLElement>('.diary-card').forEach((card) => masonryObserver?.observe(card))
    scheduleMasonryLayout()
}

function scrollToId(id: string)
{
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function scrollToYear(year: string)
{
    expandYear(year)
    void nextTick(() => scrollToId(`diary-${year}`))
}

function scrollToMonth(month: string)
{
    expandYear(month.slice(0, 4))
    void nextTick(() => scrollToId(`diary-${month}`))
}

async function load()
{
    loading.value = true
    try
    {
        const pageSize = 100
        const firstPage = await diaryApi.list({ page: 1, page_size: pageSize })
        const pageCount = Math.ceil(firstPage.total / pageSize)
        const remaining = await Promise.all(
            Array.from({ length: Math.max(0, pageCount - 1) }, (_, index) =>
                diaryApi.list({ page: index + 2, page_size: pageSize }),
            ),
        )
        entries.value = [firstPage, ...remaining].flatMap((page) => page.items)
        await loadContributions()
    } finally
    {
        loading.value = false
    }
}

async function loadContributions()
{
    // 发布记录模块被禁用时接口会 404: 这里就不取数, 也不渲染下面的热力图
    if (!contributionsEnabled.value)
    {
        contributions.value = []
        return
    }
    contributions.value = await contributionsApi.contributions({
        source: 'diary',
        weeks: 52,
        year: contributionYear.value || undefined,
    })
}

watch(contributionYear, loadContributions)
watch([groupsList, collapsedYears], observeMasonryCards, { flush: 'post' })

function contextFromEntry(entry?: DiaryEntry): DiaryContextValue
{
    return {
        statuses: (entry?.statuses ?? []).map((item) => ({ ...item })),
        weather: entry?.weather ?? null,
        location_address: entry?.location_address ?? null,
        location_note: entry?.location_note ?? null,
    }
}

function contextForDate(value: string): DiaryContextValue
{
    return contextFromEntry(entries.value.find((entry) => entry.entry_date === value))
}

/** 用户修改任一情境字段后, 切换日期不再自动覆盖 */
function updateContext(value: DiaryContextValue)
{
    contextTouched.value = true
    form.value.statuses = value.statuses
    form.value.weather = value.weather
    form.value.location_address = value.location_address
    form.value.location_note = value.location_note
}

async function loadEditorOptions()
{
    if (!canManage.value) return
    editorOptions.value = await diaryApi.options()
}

function openQuickAdd(kind: 'status' | 'location')
{
    quickAddKind.value = kind
    quickAddVisible.value = true
}

function onStatusCreated(status: DiaryStatus, options: DiaryEditorOptions)
{
    editorOptions.value = options
    updateContext
    ({
        statuses: [...form.value.statuses, status],
        weather: form.value.weather,
        location_address: form.value.location_address,
        location_note: form.value.location_note,
    })
}

function onLocationCreated(location: DiaryLocationOption, options: DiaryEditorOptions)
{
    editorOptions.value = options
    updateContext
    ({
        statuses: form.value.statuses,
        weather: form.value.weather,
        location_address: location.address,
        location_note: location.note ?? null,
    })
}

function insertQuestion(question: string)
{
    // Vditor 的即时渲染模式会将该 Markdown 标题显示为 H3 节点
    editorRef.value?.insertValue(`\n### ${question}\n\n`)
}

async function markFileDropConsumed(id: number)
{
    try
    {
        await fileDrop.consumeFile({ id })
    } catch
    {
        // 内容已经插入; API 层提示同步失败, 收件箱状态会在下一次轮询时纠正
    }
}

async function insertFileDrop(item: FileDropItem)
{
    const markdown = buildFileDropMarkdown(item)
    if (!markdown || !editorRef.value?.insertValue(markdown)) return
    await markFileDropConsumed(item.id)
}

async function markDraggedFileConsumed(payload: FileDropDragPayload)
{
    await markFileDropConsumed(payload.id)
}

watch
(
    () => form.value.entry_date,
    (value) =>
    {
        if (!dialog.value || editingId.value || contextTouched.value) return
        Object.assign(form.value, contextForDate(value))
    },
)

watch
(
    canManage,
    (enabled) =>
    {
        if (enabled) void loadEditorOptions()
    },
    { immediate: true },
)

function openCreate(kind: DiaryEntryKind = 'day')
{
    editingId.value = null
    const entryDate = periodStart(kind, today())
    form.value =
    {
        content_md: '',
        entry_kind: kind,
        entry_date: entryDate,
        ...contextForDate(entryDate),
    }
    contextTouched.value = false
    dialog.value = true
    if (canManage.value) void loadEditorOptions()
}

function createFromCommand(command: string)
{
    if (ENTRY_KIND_OPTIONS.some((item) => item.value === command))
    {
        openCreate(command as DiaryEntryKind)
    }
}

function onKindChanged(kind: DiaryEntryKind)
{
    form.value.entry_date = periodStart(kind, form.value.entry_date)
}

function openPreview(entry: DiaryEntry)
{
    previewEntry.value = entry
    previewVisible.value = true
}

/**
 * @brief 点击正文时打开放大预览
 *
 * 正文里的链接, 图片和按钮保留原有交互, 只有普通文字或空白区域才放大卡片
 *
 * @param event 正文区域的鼠标事件
 * @param entry 当前日记
 */
function openPreviewFromContent(event: MouseEvent, entry: DiaryEntry)
{
    const target = event.target
    if (target instanceof Element && target.closest('a, button, input, textarea, select, video, audio, iframe, img'))
    {
        return
    }
    openPreview(entry)
}

/** 从预览切换到编辑窗口 */
function editPreview()
{
    const entry = previewEntry.value
    if (!entry) return
    previewVisible.value = false
    void nextTick(() => openEdit(entry))
}

function openEdit(entry: DiaryEntry)
{
    editingId.value = entry.id
    form.value =
    {
        content_md: entry.content_md,
        entry_kind: entry.entry_kind,
        entry_date: entry.entry_date,
        ...contextFromEntry(entry),
    }
    contextTouched.value = true
    dialog.value = true
    if (canManage.value) void loadEditorOptions()
}

async function save()
{
    // 以编辑器内容为准: 中文输入法组字期间 Vditor 不会回调 input, 此时 v-model 可能还是空的
    const content = editorRef.value?.getValue() ?? form.value.content_md
    if (!content.trim())
    {
        ElMessage.warning('请输入日记内容')
        return
    }
    saving.value = true
    try
    {
        const payload: DiaryPayload = { ...form.value, content_md: content }
        if (editingId.value)
        {
            await diaryApi.update(editingId.value, payload)
        } else
        {
            await diaryApi.create(payload)
        }
        // 同步回模型, 避免下次打开时编辑器与表单不一致
        form.value.content_md = content
        ElMessage.success(`${entryKindLabel(form.value.entry_kind)}已保存`)
        dialog.value = false
        load()
    } finally
    {
        saving.value = false
    }
}

async function remove(entry: DiaryEntry)
{
    await ElMessageBox.confirm(`确定删除这条${entryKindLabel(entry.entry_kind)}吗?`, '确认', {
        type: 'warning',
    })
    await diaryApi.remove(entry.id)
    if (previewEntry.value?.id === entry.id) previewVisible.value = false
    ElMessage.success('删除成功')
    load()
}

/**
 * 锁定编辑弹窗后的页面滚动
 *
 * Element Plus 默认会锁定页面, 但从放大预览切换到编辑时, 两个弹窗的滚动锁
 * 存在交接空档, body 会短暂恢复为可滚动。这里独立记录并恢复原值, 保证编辑
 * 期间页面背景始终不动
 */
function syncEditScrollLock(open: boolean)
{
    if (open && !editScrollLocked)
    {
        bodyOverflowBeforeEdit = document.body.style.overflow
        document.body.style.overflow = 'hidden'
        editScrollLocked = true
        return
    }
    if (!open && editScrollLocked)
    {
        document.body.style.overflow = bodyOverflowBeforeEdit
        editScrollLocked = false
    }
}

/** 阻止弹窗交接或锁失效时, 背景区域继续响应滚轮 */
function preventEditBackgroundWheel(event: WheelEvent)
{
    if (!dialog.value) return
    const target = event.target
    if (!(target instanceof Element)) return
    if
    (
        target.closest('.diary-edit-dialog')
        || target.closest('.el-popper')
        || target.closest('.el-message-box')
        || target.closest('.el-dialog')
    )
    {
        return
    }
    event.preventDefault()
}

watch(dialog, syncEditScrollLock, { flush: 'sync' })

onMounted(() =>
{
    masonryObserver = new ResizeObserver(scheduleMasonryLayout)
    window.addEventListener('resize', scheduleMasonryLayout)
    window.addEventListener('wheel', preventEditBackgroundWheel, { capture: true, passive: false })
    void document.fonts.ready.then(scheduleMasonryLayout)
    void load()
})

onBeforeUnmount(() =>
{
    masonryObserver?.disconnect()
    window.removeEventListener('resize', scheduleMasonryLayout)
    window.removeEventListener('wheel', preventEditBackgroundWheel, true)
    syncEditScrollLock(false)
    if (masonryFrame) window.cancelAnimationFrame(masonryFrame)
})
</script>

<template>
    <div v-loading="loading" class="page-container">
        <div class="page-head diary-header">
            <div>
                <h1 class="page-title">日记</h1>
            </div>
            <div v-if="canManage" class="diary-actions-bar">
                <el-button @click="gezhiImportVisible = true">从格志导入</el-button>
                <el-button @click="io.importDialog = true">导入日记</el-button>
                <el-button @click="io.openExportDialog">导出日记</el-button>
                <el-dropdown trigger="click" @command="createFromCommand">
                    <el-button type="primary">新增记录 ▾</el-button>
                    <template #dropdown>
                        <el-dropdown-menu>
                            <el-dropdown-item
                                v-for="kind in ENTRY_KIND_OPTIONS"
                                :key="kind.value"
                                :command="kind.value"
                            >
                                <span class="create-kind-item">
                                    <strong>{{ kind.label }}</strong>
                                    <small>{{ kind.description }}</small>
                                </span>
                            </el-dropdown-item>
                        </el-dropdown-menu>
                    </template>
                </el-dropdown>
            </div>
        </div>

        <!-- 日记贡献热力图 -->
        <div v-if="contributionsEnabled" class="card" style="margin-top: 16px">
            <p class="eyebrow" style="margin: 0 0 12px">ACTIVITY / 日记记录</p>
            <ContributionsChart
                :points="contributions"
                :years="contributionYears"
                :year="contributionYear"
                @update:year="contributionYear = $event"
            />
        </div>

        <!-- 关键词, 状态, 天气与地点处于同一级; 状态, 天气和地点支持多选及无数据筛选 -->
        <section v-if="entries.length" class="card diary-filter-card" aria-label="筛选日记">
            <div class="diary-filter-heading">
                <div>
                    <span class="eyebrow">FILTER / 筛选日记</span>
                </div>
                <span class="diary-filter-result" aria-live="polite">
                    {{ hasActiveFilters ? `${filteredEntries.length} / ${entries.length}` : entries.length }} 条
                </span>
            </div>

            <div class="diary-filter-controls">
                <el-input
                    v-model="keywordFilter"
                    clearable
                    :prefix-icon="Search"
                    placeholder="输入正文关键词"
                    aria-label="按正文关键词筛选"
                />
                <el-select
                    v-model="statusFilter"
                    multiple
                    collapse-tags
                    collapse-tags-tooltip
                    :max-collapse-tags="2"
                    clearable
                    filterable
                    placeholder="全部状态"
                    aria-label="按状态筛选"
                    popper-class="diary-select-popper is-grid"
                >
                    <el-option label="∅ 无状态" :value="FILTER_WITHOUT_STATUS">
                        <span class="diary-filter-option">
                            <span class="diary-filter-option-icon" aria-hidden="true">∅</span>
                            <span>无状态</span>
                        </span>
                    </el-option>
                    <el-option
                        v-for="item in statusFilterOptions"
                        :key="item.text"
                        :label="statusFilterLabel(item)"
                        :value="item.text"
                    >
                        <span class="diary-filter-option">
                            <img
                                v-if="item.image_url"
                                :src="item.image_url"
                                alt=""
                                aria-hidden="true"
                            />
                            <span v-else class="diary-filter-option-icon" aria-hidden="true">
                                {{ item.emoji || '•' }}
                            </span>
                            <span>{{ item.text }}</span>
                        </span>
                    </el-option>
                </el-select>
                <el-select
                    v-model="weatherFilter"
                    multiple
                    collapse-tags
                    collapse-tags-tooltip
                    :max-collapse-tags="2"
                    clearable
                    filterable
                    placeholder="全部天气"
                    aria-label="按天气筛选"
                    popper-class="diary-select-popper is-grid"
                >
                    <el-option label="∅ 无天气" :value="FILTER_WITHOUT_WEATHER">
                        <span class="diary-filter-option">
                            <span class="diary-filter-option-icon" aria-hidden="true">∅</span>
                            <span>无天气</span>
                        </span>
                    </el-option>
                    <el-option
                        v-for="item in weatherFilterOptions"
                        :key="item.value"
                        :label="weatherFilterLabel(item)"
                        :value="item.value"
                    >
                        <span class="diary-filter-option">
                            <span class="diary-filter-option-icon" aria-hidden="true">
                                {{ item.emoji }}
                            </span>
                            <span>{{ item.label }}</span>
                        </span>
                    </el-option>
                </el-select>
                <el-select
                    v-model="locationFilter"
                    multiple
                    collapse-tags
                    collapse-tags-tooltip
                    :max-collapse-tags="1"
                    clearable
                    filterable
                    placeholder="全部地点"
                    aria-label="按地点筛选"
                    popper-class="diary-select-popper is-grid"
                >
                    <el-option label="∅ 无地点" :value="FILTER_WITHOUT_LOCATION">
                        <span class="diary-filter-option">
                            <span class="diary-filter-option-icon" aria-hidden="true">∅</span>
                            <span>无地点</span>
                        </span>
                    </el-option>
                    <el-option
                        v-for="item in locationFilterOptions"
                        :key="item.address"
                        :label="locationFilterLabel(item)"
                        :value="item.address"
                    >
                        <span class="diary-filter-option">
                            <span class="diary-filter-option-icon" aria-hidden="true">
                                {{ item.emoji || '⌖' }}
                            </span>
                            <span>{{ item.address }}</span>
                        </span>
                    </el-option>
                </el-select>
                <el-button v-if="hasActiveFilters" text @click="clearFilters">清除筛选</el-button>
            </div>
        </section>

        <!-- 按年份和月份分组的日记卡片 -->
        <div class="diary-body">
            <aside class="diary-nav" aria-label="日记时间导航">
                <div v-for="group in yearGroups" :key="group.year" class="nav-year">
                    <div class="nav-year-row">
                        <button
                            type="button"
                            class="nav-toggle"
                            :class="{ 'is-expanded': !isYearCollapsed(group.year) }"
                            :aria-expanded="!isYearCollapsed(group.year)"
                            :aria-controls="`diary-year-${group.year}`"
                            :aria-label="`${isYearCollapsed(group.year) ? '展开' : '收起'} ${group.year} 年`"
                            @click="toggleYear(group.year)"
                        >
                            <el-icon><ArrowRight /></el-icon>
                        </button>
                        <a href="#" class="nav-year-title" @click.prevent="scrollToYear(group.year)">
                            {{ group.year }}
                        </a>
                        <span class="nav-count">{{ group.count }} 条</span>
                    </div>
                    <div v-show="!isYearCollapsed(group.year)" class="nav-months">
                        <div v-for="month in group.months" :key="month" class="nav-month-row">
                            <a
                                href="#"
                                class="nav-month"
                                @click.prevent="scrollToMonth(month)"
                            >
                                {{ Number(month.slice(5, 7)) }} 月
                            </a>
                            <span class="nav-month-count">{{ (groups.get(month) || []).length }} 条</span>
                        </div>
                    </div>
                </div>
            </aside>

            <main ref="diaryMainRef" class="diary-main">
                <template v-for="group in yearGroups" :key="group.year">
                    <h2 :id="`diary-${group.year}`" class="year-title">{{ group.year }}</h2>
                    <div
                        v-show="!isYearCollapsed(group.year)"
                        :id="`diary-year-${group.year}`"
                        class="year-months"
                    >
                        <div v-for="month in group.months" :key="month" class="month-block">
                            <div class="month-heading">
                                <h3 :id="`diary-${month}`" class="month-title">
                                    {{ Number(month.slice(5, 7)) }} 月
                                </h3>
                                <span class="month-count">{{ (groups.get(month) || []).length }} 条</span>
                            </div>
                            <div class="diary-list">
                                <article
                                    v-for="entry in groups.get(month) || []"
                                    :key="entry.id"
                                    class="card diary-card"
                                >
                                    <header class="diary-card-head">
                                        <time :datetime="entry.entry_date" class="diary-date">
                                            <span
                                                class="diary-date-day"
                                                :class="{ 'is-period': entry.entry_kind !== 'day' }"
                                            >
                                                {{ entryPrimary(entry) }}
                                            </span>
                                            <span class="diary-date-copy">
                                                <span class="diary-date-weekday">{{ entrySecondary(entry) }}</span>
                                                <span class="diary-date-note">{{ entryMeta(entry) }}</span>
                                            </span>
                                        </time>
                                        <div v-if="canManage" class="diary-actions">
                                            <el-button text size="small" @click="openEdit(entry)">编辑</el-button>
                                            <el-button text size="small" type="danger" @click="remove(entry)">
                                                删除
                                            </el-button>
                                        </div>
                                    </header>
                                    <div
                                        class="diary-content"
                                        role="button"
                                        tabindex="0"
                                        aria-haspopup="dialog"
                                        :aria-label="`放大阅读 ${entryPeriodText(entry)} 的${entryKindLabel(entry.entry_kind)}`"
                                        title="点击正文放大阅读"
                                        @click="openPreviewFromContent($event, entry)"
                                        @keydown.enter.self.prevent="openPreview(entry)"
                                        @keydown.space.self.prevent="openPreview(entry)"
                                    >
                                        <DiaryContextBadges
                                            :statuses="entry.statuses"
                                            :weather="entry.weather"
                                            :location-address="entry.location_address"
                                            :location-note="entry.location_note"
                                            :location-emoji="entry.location_emoji"
                                            :privacy="editorOptions?.privacy"
                                        />
                                        <MarkdownView :content="entry.content_md" eager-images />
                                    </div>
                                </article>
                            </div>
                        </div>
                    </div>
                </template>
                <el-empty v-if="!loading && filteredEntries.length === 0" :description="emptyDescription">
                    <el-button v-if="hasActiveFilters" @click="clearFilters">清除筛选条件</el-button>
                </el-empty>
            </main>
        </div>

        <ImportExportDialogs
            :io="io"
            import-title="导入日记"
            dup-title="检测到重复日记"
            export-title="导出日记"
            import-hint="支持 .md 文件或 .zip 压缩包(可多选)。zip 内需包含 .md 日记文件; 日记图片可放在任意目录, 在正文中用相对路径引用(如 images/xxx.png), 导入时图片会一并上传到媒体库并自动改写为可访问的 URL。支持 YAML frontmatter 元信息: date(YYYY-MM-DD) / created_at。未提供日期时取文件名开头的日期, 仍取不到则记为今天。导入前会按正文查重(忽略空白与图片地址差异), 有重复时可选择仅导入不重复或全部导入。"
            dup-hint="重复依据为日记正文(忽略空白与图片地址差异)。可跳过重复内容, 也可全部导入。"
            export-hint="导出全部日记为 zip 压缩包, 正文引用的图片会一并打包, 并自动改写为相对路径。"
        />

        <!-- 日记放大预览 -->
        <el-dialog
            v-model="previewVisible"
            class="diary-preview-dialog"
            modal-class="diary-preview-modal"
            width="min(920px, calc(100vw - 40px))"
            align-center
            append-to-body
            destroy-on-close
            :show-close="false"
            aria-label="日记详情"
            @closed="previewEntry = null"
        >
            <template #header="{ close }">
                <header v-if="previewEntry" class="diary-preview-head">
                    <time :datetime="previewEntry.entry_date" class="diary-preview-date">
                        <span class="diary-preview-day" :class="{ 'is-period': previewEntry.entry_kind !== 'day' }">
                            {{ entryPrimary(previewEntry) }}
                        </span>
                        <span class="diary-preview-date-copy">
                            <strong>{{ entryPeriodText(previewEntry) }}</strong>
                            <span>
                                {{ entryContextLabel(previewEntry) }}
                                <template v-if="createdTime(previewEntry.created_at)">
                                    · {{ createdTime(previewEntry.created_at) }} 记录
                                </template>
                            </span>
                        </span>
                    </time>
                    <div class="diary-preview-actions">
                        <template v-if="canManage">
                            <el-button @click="editPreview">编辑</el-button>
                            <el-button type="danger" plain @click="remove(previewEntry)">删除</el-button>
                        </template>
                        <el-button class="diary-preview-close" circle text aria-label="关闭日记预览" @click="close">
                            <el-icon><Close /></el-icon>
                        </el-button>
                    </div>
                </header>
            </template>

            <div v-if="previewEntry" class="diary-preview-body">
                <div class="diary-preview-content">
                    <DiaryContextBadges
                        :statuses="previewEntry.statuses"
                        :weather="previewEntry.weather"
                        :location-address="previewEntry.location_address"
                        :location-note="previewEntry.location_note"
                        :location-emoji="previewEntry.location_emoji"
                        :privacy="editorOptions?.privacy"
                        detailed
                    />
                    <MarkdownView :content="previewEntry.content_md" />
                </div>
            </div>
        </el-dialog>

        <!-- 新增/编辑对话框 -->
        <el-dialog
            v-model="dialog"
            class="diary-edit-dialog"
            modal-class="diary-edit-modal"
            :title="dialogTitle"
            width="min(980px, calc(100vw - 32px))"
            top="4vh"
            append-to-body
            :lock-scroll="false"
        >
            <FileDropInbox
                v-if="canUseFileDrop && dialog"
                @insert="insertFileDrop"
            />
            <el-form label-position="top" class="diary-edit-form">
                <div class="diary-edit-context">
                    <el-form-item label="记录类型">
                        <el-select
                            v-model="form.entry_kind"
                            popper-class="diary-kind-popper is-grid"
                            @change="onKindChanged"
                        >
                            <el-option
                                v-for="kind in ENTRY_KIND_OPTIONS"
                                :key="kind.value"
                                :label="kind.label"
                                :value="kind.value"
                            >
                                <span class="diary-kind-option">
                                    <strong>{{ kind.label }}</strong>
                                    <small>{{ kind.description }}</small>
                                </span>
                            </el-option>
                        </el-select>
                    </el-form-item>
                    <el-form-item label="归属日期">
                        <el-date-picker
                            v-model="form.entry_date"
                            type="date"
                            value-format="YYYY-MM-DD"
                            @change="onKindChanged(form.entry_kind)"
                        />
                        <span v-if="form.entry_kind !== 'day'" class="diary-period-hint">
                            保存时会自动归一到{{ form.entry_kind === 'week' ? '所在周的周一' : '周期起点' }}
                        </span>
                    </el-form-item>
                    <DiaryContextEditor
                        :model-value="form"
                        :options="editorOptions"
                        @update:model-value="updateContext"
                        @quick-add-status="openQuickAdd('status')"
                        @quick-add-location="openQuickAdd('location')"
                    />
                </div>
                <DiaryWritingGuide
                    :questions="activeQuestions"
                    @select="insertQuestion"
                />
                <el-form-item label="内容(Markdown, 支持图片/视频/附件/链接)">
                    <VditorEditor
                        ref="editorRef"
                        v-model="form.content_md"
                        :height="360"
                        @filedrop-insert="markDraggedFileConsumed"
                    />
                </el-form-item>
            </el-form>
            <template #footer>
                <el-button @click="dialog = false">取消</el-button>
                <el-button type="primary" :loading="saving" @click="save">保存</el-button>
            </template>
        </el-dialog>

        <DiaryQuickAddDialog
            v-model="quickAddVisible"
            :kind="quickAddKind"
            @status-created="onStatusCreated"
            @location-created="onLocationCreated"
        />

        <GezhiImportDialog v-model="gezhiImportVisible" @imported="load" />
    </div>
</template>

<style scoped>
.diary-header
{
    flex-wrap: wrap;
    margin-bottom: var(--space-6);
}
.diary-actions-bar
{
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
}
.create-kind-item
{
    display: flex;
    min-width: 190px;
    flex-direction: column;
    gap: 2px;
}
.create-kind-item strong
{
    color: var(--text);
    font-size: 13px;
    font-weight: 650;
}
.create-kind-item small
{
    color: var(--muted);
    font-size: 11px;
}
.diary-filter-card
{
    display: grid;
    gap: 14px;
    margin-top: 16px;
    padding: 16px 18px;
}
.diary-filter-heading
{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
}
.diary-filter-heading p
{
    margin: 4px 0 0;
    color: var(--muted);
    font-size: 12px;
    line-height: 1.5;
}
.diary-filter-result
{
    flex: 0 0 auto;
    padding: 5px 10px;
    border: 1px solid color-mix(in srgb, var(--primary) 14%, var(--border));
    border-radius: var(--radius-pill);
    background: color-mix(in srgb, var(--primary-weak) 54%, transparent);
    color: color-mix(in srgb, var(--primary-strong) 76%, var(--muted));
    font-family: var(--font-mono);
    font-size: 11px;
    line-height: 1;
}
.diary-filter-controls
{
    display: grid;
    grid-template-columns: minmax(200px, 1.4fr) repeat(3, minmax(125px, 1fr)) auto;
    gap: 10px;
    align-items: center;
}
.diary-filter-controls .el-input,
.diary-filter-controls .el-select
{
    width: 100%;
}
.diary-filter-controls :deep(.el-input__wrapper),
.diary-filter-controls :deep(.el-select__wrapper)
{
    min-height: 40px;
}
.diary-filter-option
{
    display: flex;
    min-width: 0;
    align-items: center;
    gap: 8px;
}
.diary-filter-option > span:last-child
{
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.diary-filter-option img,
.diary-filter-option-icon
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
.diary-filter-option img
{
    object-fit: contain;
}
.diary-body
{
    display: grid;
    grid-template-columns: 180px 1fr;
    gap: 12px;
    align-items: start;
    margin-top: 20px;
}
.diary-nav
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
    display: grid;
    grid-template-columns: 18px 38px 42px;
    min-width: 0;
    align-items: center;
    gap: 4px;
}
.nav-month-row
{
    display: grid;
    grid-template-columns: 38px 42px;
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
.nav-count,
.nav-month-count
{
    color: color-mix(in srgb, var(--muted) 86%, transparent);
    font-family: var(--font-mono);
    font-variant-numeric: tabular-nums;
    font-size: 10.5px;
    line-height: 1;
    text-align: right;
    white-space: nowrap;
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
.diary-main
{
    min-width: 0;
}
.year-title
{
    margin: 0 0 var(--space-5);
    border-bottom: 2px solid var(--border);
    padding-bottom: var(--space-2);
    font-size: 24px;
    font-weight: 650;
    letter-spacing: -0.03em;
    scroll-margin-top: var(--space-6);
}
.year-title:not(:first-child)
{
    margin-top: var(--space-10);
}
.month-block + .month-block
{
    margin-top: var(--space-8);
}
.month-heading
{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: var(--space-3);
    margin-bottom: var(--space-3);
}
.month-title
{
    margin: 0;
    color: var(--text);
    font-size: 19px;
    font-weight: 680;
    letter-spacing: -0.025em;
    scroll-margin-top: var(--space-6);
}
.month-count
{
    padding: 4px 9px;
    border: 1px solid color-mix(in srgb, var(--primary) 14%, var(--border));
    border-radius: var(--radius-pill);
    background: color-mix(in srgb, var(--primary-weak) 62%, transparent);
    color: color-mix(in srgb, var(--primary-strong) 76%, var(--muted));
    font-family: var(--font-mono);
    font-size: 10.5px;
    line-height: 1;
}
.diary-list
{
    position: relative;
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
}
.diary-list.is-masonry
{
    display: block;
}
.diary-list.is-masonry .diary-card
{
    position: absolute;
    top: 0;
    left: 0;
    width: var(--diary-column-width);
    margin: 0;
    will-change: transform;
}
.diary-card
{
    position: relative;
    overflow: hidden;
    padding: 0;
    border-color: color-mix(in srgb, var(--border) 76%, transparent);
    border-radius: calc(var(--radius-card) + 2px);
    background:
        linear-gradient(145deg, color-mix(in srgb, var(--card-bg) 95%, var(--primary)), var(--card-bg) 42%),
        var(--card-bg);
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, #fff 58%, transparent),
        0 14px 32px -28px color-mix(in srgb, var(--text) 42%, transparent),
        var(--shadow-panel);
    transition:
        border-color var(--dur) var(--ease),
        box-shadow var(--dur) var(--ease);
}
.diary-card::before
{
    content: '';
    position: absolute;
    z-index: 1;
    top: 22px;
    left: 0;
    width: 3px;
    height: 38px;
    border-radius: 0 var(--radius-pill) var(--radius-pill) 0;
    background: linear-gradient(180deg, var(--primary), color-mix(in srgb, var(--primary) 24%, transparent));
    box-shadow: 0 0 18px color-mix(in srgb, var(--primary) 28%, transparent);
}
.diary-card::after
{
    content: '';
    position: absolute;
    top: -68px;
    right: -50px;
    width: 190px;
    height: 160px;
    border-radius: 50%;
    background: radial-gradient(circle, color-mix(in srgb, var(--primary) 10%, transparent), transparent 70%);
    pointer-events: none;
}
.diary-card > *
{
    position: relative;
    z-index: 1;
}
.diary-card:hover
{
    border-color: color-mix(in srgb, var(--primary) 24%, var(--border-strong));
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, #fff 64%, transparent),
        0 18px 38px -28px color-mix(in srgb, var(--text) 48%, transparent),
        var(--shadow-float);
}
.diary-card-head
{
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: var(--space-3);
    flex-wrap: wrap;
    padding: 19px 20px 17px;
    border-bottom: 1px solid color-mix(in srgb, var(--border) 62%, transparent);
}
.diary-date
{
    display: flex;
    align-items: stretch;
    gap: 13px;
    min-width: 0;
}
.diary-date-day
{
    flex: 0 0 auto;
    color: var(--text);
    font-family: var(--font-mono);
    font-size: 34px;
    font-variant-numeric: tabular-nums;
    font-weight: 650;
    letter-spacing: -0.07em;
    line-height: 0.92;
}
.diary-date-day.is-period
{
    min-width: 2.2em;
    font-size: 27px;
    letter-spacing: -0.04em;
}
.diary-date-copy
{
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 4px;
    min-width: 0;
    padding-left: 13px;
    border-left: 1px solid color-mix(in srgb, var(--border-strong) 66%, transparent);
}
.diary-date-weekday
{
    overflow: hidden;
    color: var(--text);
    font-size: 12.5px;
    font-weight: 650;
    line-height: 1.1;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.diary-date-note
{
    color: var(--muted);
    font-family: var(--font-mono);
    font-size: 10.5px;
    line-height: 1.2;
}
.diary-actions
{
    display: flex;
    align-items: center;
    gap: 1px;
    margin-left: auto;
    padding: 2px;
    border: 1px solid color-mix(in srgb, var(--border) 66%, transparent);
    border-radius: var(--radius-pill);
    background: color-mix(in srgb, var(--card-bg) 76%, transparent);
    flex-shrink: 0;
    opacity: 0;
    transform: translateY(-3px);
    transition:
        opacity var(--dur) var(--ease),
        transform var(--dur) var(--ease);
    backdrop-filter: blur(8px);
}
.diary-card:hover .diary-actions,
.diary-card:focus-within .diary-actions
{
    opacity: 1;
    transform: translateY(0);
}
.diary-actions :deep(.el-button + .el-button)
{
    margin-left: 0;
}
.diary-actions :deep(.el-button)
{
    height: 26px;
    padding: 0 9px;
    border-radius: var(--radius-pill);
    color: var(--muted);
    font-size: 11.5px;
}
.diary-actions :deep(.el-button:hover)
{
    background: color-mix(in srgb, var(--primary) 10%, transparent);
    color: var(--primary-strong);
}
.diary-actions :deep(.el-button--danger)
{
    color: color-mix(in srgb, var(--danger) 72%, var(--muted));
}
.diary-actions :deep(.el-button--danger:hover)
{
    background: color-mix(in srgb, var(--danger) 9%, transparent);
    color: var(--danger);
}
.diary-edit-form
{
    min-width: 0;
}

/* 编辑期间固定背景, 内容超过视口时只滚动弹窗正文 */
:global(.diary-edit-modal)
{
    overscroll-behavior: contain;
}
:global(.diary-edit-dialog)
{
    display: flex;
    max-height: 92vh;
    flex-direction: column;
    overflow: hidden;
}
:global(.diary-edit-dialog .el-dialog__header),
:global(.diary-edit-dialog .el-dialog__footer)
{
    flex: 0 0 auto;
}
:global(.diary-edit-dialog .el-dialog__body)
{
    min-height: 0;
    flex: 1 1 auto;
    overflow-y: auto;
    overscroll-behavior: contain;
}
.diary-edit-context
{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    align-items: start;
    column-gap: 16px;
}
.diary-edit-context > .el-form-item
{
    max-width: 220px;
}
.diary-kind-option
{
    display: flex;
    min-width: 0;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
}
.diary-kind-option strong
{
    color: var(--text);
    font-size: 13px;
    font-weight: 650;
    line-height: 1.3;
}
.diary-kind-option small
{
    color: var(--muted);
    font-size: 10.5px;
    line-height: 1.4;
}
:global(.diary-kind-popper)
{
    width: min(360px, calc(100vw - 24px)) !important;
    min-width: min(300px, calc(100vw - 24px)) !important;
}
:global(.diary-kind-popper .el-select-dropdown__list)
{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
    padding: 8px;
}
:global(.diary-kind-popper .el-select-dropdown__item)
{
    display: flex;
    height: auto;
    min-height: 58px;
    align-items: center;
    margin: 0;
    padding: 9px 10px;
    border: 1px solid color-mix(in srgb, var(--border) 72%, transparent);
    border-radius: var(--radius-control);
    line-height: 1.35;
    white-space: normal;
}
:global(.diary-kind-popper .el-select-dropdown__item.is-hovering)
{
    border-color: color-mix(in srgb, var(--primary) 24%, var(--border));
    background: color-mix(in srgb, var(--primary) 8%, var(--card-bg));
}
:global(.diary-kind-popper .el-select-dropdown__item.is-selected)
{
    background: color-mix(in srgb, var(--primary) 11%, var(--card-bg));
}
:global(.diary-kind-popper .el-select-dropdown__item.is-selected .el-icon)
{
    display: none;
}
.diary-period-hint
{
    display: block;
    margin-top: 5px;
    color: var(--muted);
    font-size: 10.5px;
    line-height: 1.45;
}
.diary-content
{
    padding: 20px 22px 23px;
    border-radius: 0 0 inherit inherit;
    cursor: zoom-in;
    transition: background var(--dur) var(--ease);
}
.diary-content:hover
{
    background: color-mix(in srgb, var(--primary) 2.5%, transparent);
}
.diary-content:focus-visible
{
    outline: 2px solid var(--ring);
    outline-offset: -2px;
}
.diary-content :deep(.markdown-body)
{
    color: color-mix(in srgb, var(--text) 92%, var(--muted));
    font-size: 15px;
    line-height: 1.88;
    text-wrap: pretty;
}
.diary-content :deep(.markdown-body > :first-child)
{
    margin-top: 0;
}
.diary-content :deep(.markdown-body > :last-child)
{
    margin-bottom: 0;
}
:global(.diary-preview-modal)
{
    background: color-mix(in srgb, #0b0d09 58%, transparent);
    backdrop-filter: blur(10px);
}
:global(.diary-preview-dialog)
{
    overflow: hidden;
    border: 1px solid color-mix(in srgb, var(--border) 78%, transparent);
    border-radius: calc(var(--radius-panel) + 2px);
    background:
        radial-gradient(circle at 88% 0, color-mix(in srgb, var(--primary) 10%, transparent), transparent 26%),
        var(--card-bg);
    box-shadow: var(--shadow-float);
}
:global(.diary-preview-dialog .el-dialog__header)
{
    margin: 0;
    padding: 0;
}
:global(.diary-preview-dialog .el-dialog__body)
{
    padding: 0;
}
.diary-preview-head
{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-5);
    padding: 24px 26px 20px;
    border-bottom: 1px solid color-mix(in srgb, var(--border) 64%, transparent);
}
.diary-preview-date
{
    display: flex;
    align-items: center;
    gap: 16px;
    min-width: 0;
}
.diary-preview-day
{
    flex: 0 0 auto;
    color: var(--text);
    font-family: var(--font-mono);
    font-size: 50px;
    font-variant-numeric: tabular-nums;
    font-weight: 650;
    letter-spacing: -0.08em;
    line-height: 0.9;
}
.diary-preview-day.is-period
{
    min-width: 2.1em;
    font-size: 38px;
    letter-spacing: -0.04em;
}
.diary-preview-date-copy
{
    display: flex;
    min-width: 0;
    flex-direction: column;
    gap: 5px;
    padding-left: 16px;
    border-left: 1px solid color-mix(in srgb, var(--border-strong) 70%, transparent);
}
.diary-preview-date-copy strong
{
    color: var(--text);
    font-family: var(--font-mono);
    font-size: 13px;
    font-weight: 650;
    letter-spacing: 0.02em;
}
.diary-preview-date-copy span
{
    color: var(--muted);
    font-size: 12px;
}
.diary-preview-actions
{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
}
.diary-preview-close
{
    margin-left: 4px;
}
.diary-preview-body
{
    display: flex;
    flex-direction: column;
    min-height: 0;
}
.diary-preview-content
{
    max-height: calc(84vh - 104px);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 34px clamp(28px, 7vw, 72px) 42px;
}
.diary-preview-content :deep(.markdown-body)
{
    color: color-mix(in srgb, var(--text) 94%, var(--muted));
    font-size: 16.5px;
    line-height: 2;
    text-wrap: pretty;
}
.diary-preview-content :deep(.markdown-body > :first-child)
{
    margin-top: 0;
}
.diary-preview-content :deep(.markdown-body > :last-child)
{
    margin-bottom: 0;
}
@media (max-width: 900px)
{
    .diary-filter-controls
    {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .diary-filter-controls > .el-input:first-child
    {
        grid-column: 1 / -1;
    }
    .diary-body
    {
        grid-template-columns: 1fr;
        gap: var(--space-6);
    }
    .diary-nav
    {
        position: static;
        flex-direction: row;
        flex-wrap: wrap;
        gap: var(--space-2) var(--space-5);
        max-height: none;
    }
}
@media (max-width: 600px)
{
    .diary-filter-card
    {
        padding: 15px;
    }
    .diary-filter-heading
    {
        align-items: flex-start;
        flex-direction: column;
        gap: 8px;
    }
    .diary-filter-controls
    {
        grid-template-columns: 1fr;
    }
    .diary-filter-controls > .el-input:first-child
    {
        grid-column: auto;
    }
    :global(.diary-preview-dialog)
    {
        width: calc(100vw - 24px) !important;
        border-radius: var(--radius-card);
    }
    .diary-preview-head
    {
        align-items: flex-start;
        gap: var(--space-3);
        padding: 18px;
    }
    .diary-preview-day
    {
        font-size: 40px;
    }
    .diary-preview-date
    {
        gap: 12px;
    }
    .diary-preview-date-copy
    {
        gap: 3px;
        padding-left: 12px;
    }
    .diary-preview-date-copy strong
    {
        font-size: 11px;
    }
    .diary-preview-date-copy span
    {
        font-size: 10.5px;
    }
    .diary-preview-actions
    {
        gap: 4px;
    }
    .diary-preview-actions :deep(.el-button + .el-button)
    {
        margin-left: 0;
    }
    .diary-preview-actions :deep(.el-button:not(.diary-preview-close))
    {
        padding-right: 9px;
        padding-left: 9px;
    }
    .diary-preview-content
    {
        max-height: calc(84vh - 92px);
        padding: 24px 20px 32px;
    }
    .diary-preview-content :deep(.markdown-body)
    {
        font-size: 15.5px;
        line-height: 1.92;
    }
    .diary-card-head
    {
        padding: 17px 18px 15px;
    }
    .diary-actions
    {
        opacity: 1;
        transform: none;
    }
    .diary-content
    {
        padding: 18px;
    }
    :global(.diary-kind-popper .el-select-dropdown__list)
    {
        grid-template-columns: 1fr;
    }
}
@media (hover: none)
{
    .diary-actions
    {
        opacity: 1;
        transform: none;
    }
}
</style>
