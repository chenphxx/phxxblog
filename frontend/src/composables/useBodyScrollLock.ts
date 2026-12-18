import { onScopeDispose, toValue, watch, type MaybeRefOrGetter } from 'vue'

/** 当前页面共用的滚动锁计数, 允许多层弹层嵌套打开 */
let lockCount = 0
let bodyOverflowBeforeLock = ''

function lockBody()
{
    if (lockCount === 0)
    {
        bodyOverflowBeforeLock = document.body.style.overflow
    }
    lockCount += 1
    document.body.style.overflow = 'hidden'
}

function unlockBody()
{
    if (lockCount === 0) return
    lockCount -= 1
    if (lockCount > 0) return
    document.body.style.overflow = bodyOverflowBeforeLock
    bodyOverflowBeforeLock = ''
}

/**
 * @brief 在弹层打开期间锁定页面主体滚动
 *
 * 多个弹层同时存在时使用引用计数, 只有最后一个弹层关闭后才恢复打开前的样式,
 * 避免嵌套预览或弹窗交接时提前解锁背景
 *
 * @param active 弹层是否处于打开状态, 支持 ref 或 getter
 */
export function useBodyScrollLock(active: MaybeRefOrGetter<boolean>)
{
    let locked = false
    const stop = watch
    (
        () => toValue(active),
        (shouldLock) =>
        {
            if (shouldLock === locked) return
            locked = shouldLock
            if (locked) lockBody()
            else unlockBody()
        },
        { immediate: true, flush: 'sync' },
    )

    onScopeDispose(() =>
    {
        stop()
        if (!locked) return
        locked = false
        unlockBody()
    })
}
