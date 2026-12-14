<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { usePostEditor } from '@/composables/usePostEditor'
import { useFileDrop } from '@/composables/useFileDrop'
import FileDropInbox from '@/components/FileDropInbox.vue'
import PostFormFields from '@/components/PostFormFields.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import AdminPageToolbar from '@/components/admin/AdminPageToolbar.vue'
import { useAuthStore } from '@/stores/auth'
import type { FileDropItem } from '@/types'
import type { FileDropDragPayload } from '@/utils/fileDrop'
import { hasPermission } from '@/utils/permission'

const router = useRouter()
const auth = useAuthStore()
const fileDrop = useFileDrop()
const formRef = ref<InstanceType<typeof PostFormFields> | null>(null)
const editor = usePostEditor({
    // 后台编辑器点"取消"回到文章管理列表
    cancelFallback: () => router.push('/admin/posts'),
})
const canUseFileDrop = computed(() =>
    hasPermission(auth.user, 'post:create') || hasPermission(auth.user, 'media:manage'),
)

/** 保存前先把编辑器里的正文同步进表单(理由见 PostFormFields.syncContent) */
function save(targetStatus?: number)
{
    formRef.value?.syncContent()
    return editor.save(targetStatus)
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
    if (!formRef.value?.insertFileDrop(item)) return
    await markFileDropConsumed(item.id)
}

async function markDraggedFileConsumed(payload: FileDropDragPayload)
{
    await markFileDropConsumed(payload.id)
}
</script>

<template>
    <div v-loading="editor.checkingAccess" class="edit-page">
        <el-result v-if="editor.accessDenied" icon="warning" title="无权编辑文章" :sub-title="editor.accessMessage">
            <template #extra>
                <el-button type="primary" @click="router.push('/admin/posts')">返回文章列表</el-button>
            </template>
        </el-result>

        <template v-else-if="!editor.checkingAccess">
            <AdminPageHeader :title="editor.isEdit ? '编辑文章' : '新建文章'" />

            <AdminPageToolbar actions-label="文章编辑操作">
                <template #actions>
                    <el-button @click="editor.cancel">取消</el-button>
                    <el-button :loading="editor.saving" @click="save(0)">存草稿</el-button>
                    <el-button type="primary" :loading="editor.saving" @click="save()">保存</el-button>
                    <el-button v-if="editor.isEdit" type="danger" plain @click="editor.removePost">删除</el-button>
                </template>
            </AdminPageToolbar>

            <FileDropInbox v-if="canUseFileDrop" @insert="insertFileDrop" />

            <div class="card edit-card">
                <PostFormFields ref="formRef" :editor="editor" @filedrop-insert="markDraggedFileConsumed" />
            </div>
        </template>
    </div>
</template>

<style scoped>
/*
 * 与前台写作页一致: 卡片吃掉主内容区的剩余高度(表单与编辑器再逐层吃掉卡片里的剩余高度,
 * 见 PostFormFields / VditorEditor), 打开新建文章时正文编辑框就是铺满的, 不用手动拉
 * 内容变长时按内容继续变高, 由 .admin-main 负责滚动
 */
.edit-page
{
    display: flex;
    flex-direction: column;
    min-height: 100%;
}

.edit-card
{
    display: flex;
    flex-direction: column;
    flex: 1;
}
</style>
