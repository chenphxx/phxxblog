import { onBeforeUnmount, onMounted } from 'vue'

interface PopperWheelGuard
{
    count: number
    listener: (event: WheelEvent) => void
}

const popperWheelGuards = new Map<string, PopperWheelGuard>()

/** 项目使用的可交互 Element Plus 浮层, 都可能在下拉列表滚到边界后带动页面背景 */
const DEFAULT_POPPER_SELECTOR = '.el-select__popper, .el-picker__popper, .el-dropdown__popper'

/** 查找下拉弹层内真正可滚动的容器 */
function findScrollArea(target: Element, popper: Element): HTMLElement | null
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

function createWheelListener(selector: string): (event: WheelEvent) => void
{
    return (event) =>
    {
        const target = event.target
        if (!(target instanceof Element)) return
        const popper = target.closest(selector)
        if (!popper) return

        // 下拉层挂在 body 下, 阻止滚轮穿透到页面背景
        event.preventDefault()
        event.stopPropagation()

        const scrollArea = findScrollArea(target, popper)
        if (!scrollArea) return
        scrollArea.scrollTop += event.deltaY
        scrollArea.scrollLeft += event.deltaX
    }
}

/**
 * @brief 阻止交互式浮层内的滚轮事件穿透到页面背景
 *
 * 同一选择器在多个组件中复用时只注册一个窗口监听器, 避免重复滚动
 *
 * @param selector 浮层选择器, 默认覆盖项目使用的选择器, 日期与下拉菜单
 */
export function useSelectPopperWheel(selector = DEFAULT_POPPER_SELECTOR)
{
    onMounted(() =>
    {
        const guard = popperWheelGuards.get(selector)
        if (guard)
        {
            guard.count += 1
            return
        }
        const listener = createWheelListener(selector)
        window.addEventListener('wheel', listener, { capture: true, passive: false })
        popperWheelGuards.set(selector, { count: 1, listener })
    })

    onBeforeUnmount(() =>
    {
        const guard = popperWheelGuards.get(selector)
        if (!guard) return
        guard.count -= 1
        if (guard.count > 0) return
        window.removeEventListener('wheel', guard.listener, true)
        popperWheelGuards.delete(selector)
    })
}
