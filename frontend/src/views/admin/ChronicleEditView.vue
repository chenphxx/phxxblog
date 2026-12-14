<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { chronicleApi, mediaApi } from '@/api'
import FileDropInbox from '@/components/FileDropInbox.vue'
import VditorEditor from '@/components/VditorEditor.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import AdminPageToolbar from '@/components/admin/AdminPageToolbar.vue'
import { useFileDrop } from '@/composables/useFileDrop'
import { useAuthStore } from '@/stores/auth'
import type { FileDropItem } from '@/types'
import { buildFileDropMarkdown, type FileDropDragPayload } from '@/utils/fileDrop'
import { hasPermission } from '@/utils/permission'
import { POST_STATUS_TEXT } from '@/utils/postStatus'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const fileDrop = useFileDrop()
const editorRef = ref<InstanceType<typeof VditorEditor> | null>(null)
const loading = ref(false)
const checkingAccess = ref(true)
const accessDenied = ref(false)
const accessMessage = ref('')
const saving = ref(false)
const uploadingCover = ref(false)

const form = reactive
(
    {
        title: '',
        summary: '',
        cover_image: '',
        content_md: '',
        status: 0,
        public_visible: true,
    }
)

const currentId = computed(() => Number(route.params.id) || 0)
const isEdit = computed(() => currentId.value > 0)
const canUseFileDrop = computed(() =>
    hasPermission(auth.user, 'post:create') || hasPermission(auth.user, 'media:manage'),
)

function resetForm()
{
    form.title = ''
    form.summary = ''
    form.cover_image = ''
    form.content_md = ''
    form.status = 0
    form.public_visible = true
}

async function load()
{
    checkingAccess.value = true
    accessDenied.value = false
    accessMessage.value = ''
    if (!isEdit.value) resetForm()
    try
    {
        const user = await auth.fetchMe()
        if (!hasPermission(user, 'post:manage'))
        {
            accessDenied.value = true
            accessMessage.value = '当前账号缺少文章管理权限(post:manage), 无法新增或编辑互联网纪事。'
            return
        }
        if (!isEdit.value) return

        loading.value = true
        const item = await chronicleApi.detail(currentId.value)
        form.title = item.title
        form.summary = item.summary
        form.cover_image = item.cover_image || ''
        form.content_md = item.content_md
        form.status = item.status
        form.public_visible = item.status !== 3
    }
    catch
    {
        accessDenied.value = true
        accessMessage.value = '无法加载纪事或确认当前账号权限, 请重新登录后再试。'
    }
    finally
    {
        loading.value = false
        checkingAccess.value = false
    }
}

watch(currentId, load, { immediate: true })

async function uploadCover(options: { file: File })
{
    uploadingCover.value = true
    try
    {
        const media = await mediaApi.upload(options.file)
        form.cover_image = media.url
        ElMessage.success('封面上传成功')
    }
    finally
    {
        uploadingCover.value = false
    }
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

async function save(targetStatus?: number)
{
    if (accessDenied.value) return
    // 中文输入法组字期间 v-model 可能落后于编辑器, 保存时直接读取编辑器内容
    form.content_md = editorRef.value?.getValue() ?? form.content_md
    if (!form.title.trim())
    {
        ElMessage.warning('请填写纪事标题')
        return
    }
    if (!form.summary.trim())
    {
        ElMessage.warning('请填写卡片概览')
        return
    }
    if (!form.content_md.trim())
    {
        ElMessage.warning('请填写纪事正文')
        return
    }

    const status = targetStatus ?? (form.public_visible ? 2 : 3)
    saving.value = true
    try
    {
        const payload =
        {
            title: form.title.trim(),
            summary: form.summary.trim(),
            cover_image: form.cover_image.trim() || null,
            content_md: form.content_md,
            status,
        }
        if (isEdit.value) await chronicleApi.update(currentId.value, payload)
        else await chronicleApi.create(payload)
        ElMessage.success(`已保存为${POST_STATUS_TEXT[status] ?? ''}`)
        router.push('/admin/chronicles')
    } finally
    {
        saving.value = false
    }
}

async function remove()
{
    if (accessDenied.value) return
    await ElMessageBox.confirm(`确定删除《${form.title}》吗? 将移入回收站。`, '删除纪事', {
        type: 'warning',
        confirmButtonText: '删除',
    })
    await chronicleApi.remove(currentId.value)
    ElMessage.success('已移入回收站')
    router.push('/admin/chronicles')
}
</script>

<template>
    <div v-loading="checkingAccess || loading" class="edit-page">
        <el-result v-if="accessDenied" icon="warning" title="无权编辑互联网纪事" :sub-title="accessMessage">
            <template #extra>
                <el-button type="primary" @click="router.push('/admin/chronicles')">返回纪事列表</el-button>
            </template>
        </el-result>

        <template v-else-if="!checkingAccess && !loading">
            <AdminPageHeader :title="isEdit ? '编辑纪事' : '新建纪事'" />

            <AdminPageToolbar actions-label="纪事编辑操作">
                <template #actions>
                    <el-button @click="router.push('/admin/chronicles')">取消</el-button>
                    <el-button :loading="saving" @click="save(0)">存草稿</el-button>
                    <el-button type="primary" :loading="saving" @click="save()">保存</el-button>
                    <el-button v-if="isEdit" type="danger" plain @click="remove">删除</el-button>
                </template>
            </AdminPageToolbar>

            <FileDropInbox v-if="canUseFileDrop" @insert="insertFileDrop" />

            <div class="card edit-card">
                <el-form label-position="top">
                    <el-form-item label="标题">
                        <el-input
                            v-model="form.title"
                            placeholder="给这段纪事一个标题"
                            maxlength="200"
                            show-word-limit
                        />
                    </el-form-item>

                    <el-form-item label="概览">
                        <el-input
                            v-model="form.summary"
                            type="textarea"
                            :rows="3"
                            placeholder="用一句话概括人物或事件"
                            maxlength="500"
                            show-word-limit
                        />
                    </el-form-item>

                    <el-form-item label="封面图">
                        <div class="cover-field">
                            <div class="cover-input-row">
                                <el-input v-model="form.cover_image" placeholder="/assets/uploads/... 或 https://..." />
                                <el-upload :show-file-list="false" :http-request="uploadCover" accept="image/*">
                                    <el-button :loading="uploadingCover">本地上传</el-button>
                                </el-upload>
                            </div>
                            <div v-if="form.cover_image" class="cover-preview">
                                <img :src="form.cover_image" alt="纪事封面预览" decoding="async" />
                            </div>
                        </div>
                    </el-form-item>

                    <el-form-item label="可见性">
                        <el-switch
                            v-model="form.public_visible"
                            active-text="公开可见"
                            inactive-text="仅管理员可见"
                            inline-prompt
                        />
                    </el-form-item>

                    <el-form-item class="content-field" label="正文">
                        <VditorEditor
                            ref="editorRef"
                            v-model="form.content_md"
                            @filedrop-insert="markDraggedFileConsumed"
                        />
                    </el-form-item>
                </el-form>
            </div>
        </template>
    </div>
</template>

<style scoped>
.edit-page
{
    display: flex;
    min-height: 100%;
    flex-direction: column;
}

.edit-card
{
    display: flex;
    flex: 1;
    flex-direction: column;
}

.el-form
{
    display: flex;
    flex: 1;
    flex-direction: column;
}

.content-field,
.content-field :deep(.el-form-item__content)
{
    display: flex;
    flex: 1;
    flex-direction: column;
}

.cover-field
{
    display: flex;
    width: 100%;
    flex-direction: column;
    gap: var(--space-3);
}

.cover-input-row
{
    display: flex;
    width: 100%;
    gap: var(--space-3);
}

.cover-input-row .el-input
{
    flex: 1;
}

.cover-preview
{
    width: min(100%, 560px);
    aspect-ratio: 16 / 8;
    overflow: hidden;
    border: 1px solid var(--border);
    border-radius: var(--radius-control);
    background: var(--code-bg);
}

.cover-preview img
{
    width: 100%;
    height: 100%;
    object-fit: cover;
}

@media (max-width: 600px)
{
    .cover-input-row
    {
        flex-direction: column;
    }
}
</style>
