<script setup lang="ts">
/**
 * 文章表单字段(标题/别名/摘要/分类/标签/可见性/封面/正文)
 *
 * 管理后台文章编辑页使用: 状态由 usePostEditor 持有并通过 editor 传入,
 * 本组件只负责渲染与事件转发, 不持有任何表单状态
 * editor 是稳定的 reactive 对象, 因此这里直接引用 props.editor 而不是解构
 */
import { ref } from 'vue'
import type { PostEditorState } from '@/composables/usePostEditor'
import VditorEditor from '@/components/VditorEditor.vue'
import type { FileDropItem } from '@/types'
import { buildFileDropMarkdown, type FileDropDragPayload } from '@/utils/fileDrop'

const props = defineProps<{ editor: PostEditorState }>()
const emit = defineEmits<{ (e: 'filedrop-insert', payload: FileDropDragPayload): void }>()
const editor = props.editor

const contentEditor = ref<InstanceType<typeof VditorEditor> | null>(null)

/**
 * 取正文的"当前真相"并写回表单
 *
 * 保存前必须调用: 中文输入法组字期间 Vditor 不回调 input, v-model 可能落后于编辑器,
 * 直接用 form.content_md 会丢掉最后输入的内容(见 VditorEditor.getValue 的说明)
 */
function syncContent()
{
    const value = contentEditor.value?.getValue()
    if (typeof value === 'string')
    {
        editor.form.content_md = value
    }
}

/** 在当前 Vditor 光标处插入收件箱文件对应的 Markdown */
function insertFileDrop(item: FileDropItem): boolean
{
    const markdown = buildFileDropMarkdown(item)
    if (!markdown) return false
    return contentEditor.value?.insertValue(markdown) ?? false
}

defineExpose({ syncContent, insertFileDrop })
</script>

<template>
    <el-form label-position="top">
        <el-row :gutter="16">
            <el-col :span="16">
                <el-form-item label="标题">
                    <el-input v-model="editor.form.title" placeholder="文章标题" maxlength="200" show-word-limit />
                </el-form-item>
            </el-col>
            <el-col :span="8">
                <el-form-item label="别名">
                    <el-input v-model="editor.form.slug" placeholder="post-xxxx" />
                </el-form-item>
            </el-col>
        </el-row>

        <el-form-item label="摘要">
            <el-input v-model="editor.form.summary" type="textarea" :rows="2" maxlength="500" show-word-limit />
        </el-form-item>

        <el-row :gutter="16">
            <el-col :span="8">
                <el-form-item label="分类">
                    <el-select
                        v-model="editor.form.category_ids"
                        multiple
                        filterable
                        allow-create
                        default-first-option
                        :reserve-keyword="false"
                        clearable
                        placeholder="选择或输入新分类"
                        style="width: 100%"
                        @change="editor.onCategoriesChange"
                    >
                        <el-option v-for="cat in editor.categories" :key="cat.id" :label="cat.name" :value="cat.id" />
                    </el-select>
                </el-form-item>
            </el-col>
            <el-col :span="8">
                <el-form-item label="标签">
                    <el-select
                        v-model="editor.form.tag_ids"
                        multiple
                        filterable
                        allow-create
                        default-first-option
                        :reserve-keyword="false"
                        clearable
                        placeholder="选择或输入新标签"
                        style="width: 100%"
                        @change="editor.onTagsChange"
                    >
                        <el-option v-for="tag in editor.tags" :key="tag.id" :label="tag.name" :value="tag.id" />
                    </el-select>
                </el-form-item>
            </el-col>
            <el-col :span="8">
                <el-form-item label="可见性">
                    <el-switch
                        v-model="editor.form.public_visible"
                        active-text="公开可见"
                        inactive-text="仅管理员可见"
                        inline-prompt
                    />
                </el-form-item>
            </el-col>
        </el-row>

        <el-form-item label="封面图">
            <div class="cover-row">
                <el-input
                    v-model="editor.form.cover_image"
                    placeholder="/assets/uploads/... 或 https://..."
                    style="flex: 1"
                />
                <el-upload :show-file-list="false" :http-request="editor.uploadCover" accept="image/*">
                    <el-button :loading="editor.uploadingCover">本地上传</el-button>
                </el-upload>
            </div>
        </el-form-item>

        <el-form-item class="content-field" label="正文">
            <VditorEditor
                ref="contentEditor"
                v-model="editor.form.content_md"
                @filedrop-insert="emit('filedrop-insert', $event)"
            />
        </el-form-item>
    </el-form>
</template>

<style scoped>
.cover-row
{
    display: flex;
    gap: 12px;
    width: 100%;
}

/*
 * 表单本身参与"铺满高度": 文章编辑页会把卡片拉满视口, 这里让表单纵向铺开,
 * 由正文(最后一个表单项)吃掉剩余高度, 多出来的高度归编辑器而不是变成卡片里的一块空白
 * 外层不是 flex 容器时(如后台文章编辑页)这些声明不生效, 表单项仍按内容排布
 * el-form-item 内部的 .el-form-item__content 属于 Element Plus 自己的模板, 必须用 :deep
 *
 * 这里必须用 .content-field 这个类而不是 :last-child: "是否公开可见"那一项在它所在的
 * el-row 里也是最后一个 el-col, 用 :last-child 会连它一起变成纵向 flex, 它的 content
 * 又带 align-items: center, 结果 72px 宽的开关被水平居中, 看起来像缩进错位
 */
.el-form
{
    display: flex;
    flex-direction: column;
    flex: 1;
}

.content-field,
.content-field :deep(.el-form-item__content)
{
    display: flex;
    flex-direction: column;
    flex: 1;
}
</style>
