import { computed, nextTick, ref, watch, type Ref } from 'vue'

interface SelectableRow
{
    id: number
}

/** el-table 选择 API 的最小结构, 便于独立复用与类型约束 */
export interface TableSelectionHandle
{
    toggleRowSelection: (row: unknown, selected?: boolean) => void
}

interface UseTableSelectionOptions<T extends SelectableRow>
{
    items: Ref<T[]>
    total: Ref<number>
    fetchAll: () => Promise<T[]>
    tableRef: Ref<TableSelectionHandle | null>
}

/**
 * @brief 表格跨页选择状态
 *
 * 选择集只保存 ID, 翻页时不用保留旧页的对象; 当前页勾选状态通过 el-table API 回填
 * 全选所有时按当前筛选条件读取全部记录, 避免误选筛选范围之外的数据
 */
export function useTableSelection<T extends SelectableRow>(options: UseTableSelectionOptions<T>)
{
    const selectedIds = ref(new Set<number>())
    const selectingAll = ref(false)
    let selectionVersion = 0

    const selectedIdList = computed(() => Array.from(selectedIds.value))
    const selectedCount = computed(() => selectedIds.value.size)
    const allSelected = computed(() =>
        options.total.value > 0 && selectedIds.value.size >= options.total.value,
    )

    function syncCurrentPage()
    {
        const table = options.tableRef.value
        if (!table) return
        for (const row of options.items.value)
        {
            table.toggleRowSelection(row, selectedIds.value.has(row.id))
        }
    }

    function setRowSelected(id: number, selected: boolean)
    {
        if (selectedIds.value.has(id) === selected) return
        const next = new Set(selectedIds.value)
        if (selected) next.add(id)
        else next.delete(id)
        selectedIds.value = next
    }

    function onRowSelect(selection: T[], row: T)
    {
        setRowSelected(row.id, selection.some((item) => item.id === row.id))
    }

    function onSelectAll(selection: T[])
    {
        const shouldSelect = selection.length > 0
        const next = new Set(selectedIds.value)
        for (const row of options.items.value)
        {
            if (shouldSelect) next.add(row.id)
            else next.delete(row.id)
        }
        selectedIds.value = next
    }

    function clearSelection()
    {
        selectionVersion += 1
        selectedIds.value = new Set()
        syncCurrentPage()
    }

    function removeSelected(id: number)
    {
        setRowSelected(id, false)
        syncCurrentPage()
    }

    async function selectAll()
    {
        if (selectingAll.value || options.total.value <= 0) return
        const version = ++selectionVersion
        selectingAll.value = true
        try
        {
            const rows = await options.fetchAll()
            if (version !== selectionVersion) return
            selectedIds.value = new Set(rows.map((row) => row.id))
            await nextTick()
            syncCurrentPage()
        } finally
        {
            selectingAll.value = false
        }
    }

    function toggleAll()
    {
        if (allSelected.value) clearSelection()
        else void selectAll()
    }

    watch
    (
        options.items,
        async () =>
        {
            await nextTick()
            syncCurrentPage()
        },
        { flush: 'post' },
    )

    return {
        selectedIds,
        selectedIdList,
        selectedCount,
        allSelected,
        selectingAll,
        toggleAll,
        clearSelection,
        removeSelected,
        onRowSelect,
        onSelectAll,
    }
}
