<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { mediaApi, diaryApi } from '@/api'
import type { DiaryEditorOptions, DiaryLocationOption, DiaryStatus } from '@/types'
import { EMOJI_OPTIONS } from '@/utils/emojiOptions'

const props = defineProps<
{
    modelValue: boolean
    kind: 'status' | 'location'
}>()

const emit = defineEmits<
{
    (e: 'update:modelValue', value: boolean): void
    (e: 'status-created', option: DiaryStatus, options: DiaryEditorOptions): void
    (e: 'location-created', option: DiaryLocationOption, options: DiaryEditorOptions): void
}>()

const text = ref('')
const emoji = ref('😄')
const imageUrl = ref('')
const address = ref('')
const locationEmoji = ref('')
const note = ref('')
const uploading = ref(false)
const saving = ref(false)

const visible = computed
({
    get: () => props.modelValue,
    set: (value: boolean) => emit('update:modelValue', value),
})

const title = computed(() => (props.kind === 'status' ? '新增状态' : '新增地点'))

watch
(
    () => props.modelValue,
    (open) =>
    {
        if (!open) return
        text.value = ''
        emoji.value = '😄'
        imageUrl.value = ''
        address.value = ''
        locationEmoji.value = ''
        note.value = ''
    },
)

async function uploadIcon(file: File)
{
    uploading.value = true
    try
    {
        const media = await mediaApi.upload(file, 'diary_status')
        if (media.type !== 'image')
        {
            ElMessage.error('状态图标必须是图片')
            return
        }
        imageUrl.value = media.url
    } finally
    {
        uploading.value = false
    }
}

async function submit()
{
    if (props.kind === 'status')
    {
        const statusText = text.value.trim()
        if (!statusText)
        {
            ElMessage.warning('请输入状态名称')
            return
        }
        if (!emoji.value.trim() && !imageUrl.value)
        {
            ElMessage.warning('请选择 Emoji 或上传图标')
            return
        }
        saving.value = true
        try
        {
            const options = await diaryApi.createStatusOption({
                text: statusText,
                emoji: emoji.value.trim() || null,
                image_url: imageUrl.value || null,
            })
            const created = options.statuses.find((item) => item.text === statusText)
            if (created) emit('status-created', created, options)
            visible.value = false
        } finally
        {
            saving.value = false
        }
        return
    }

    const locationAddress = address.value.trim()
    if (!locationAddress)
    {
        ElMessage.warning('请输入地点地址')
        return
    }
    saving.value = true
    try
    {
        const options = await diaryApi.createLocationOption({
            address: locationAddress,
            emoji: locationEmoji.value.trim() || null,
            note: note.value.trim() || null,
        })
        const created = options.locations.find((item) => item.address === locationAddress)
        if (created) emit('location-created', created, options)
        visible.value = false
    } finally
    {
        saving.value = false
    }
}
</script>

<template>
    <el-dialog v-model="visible" :title="title" width="460px" append-to-body>
        <el-form label-position="top">
            <template v-if="kind === 'status'">
                <el-form-item label="状态名称">
                    <el-input v-model="text" maxlength="20" show-word-limit placeholder="例如：开心、疲惫、灵感爆发" />
                </el-form-item>
                <el-form-item label="Emoji">
                    <div class="emoji-editor">
                        <el-input v-model="emoji" maxlength="16" placeholder="也可以直接输入 Emoji" />
                        <div class="emoji-presets">
                            <button
                                v-for="item in EMOJI_OPTIONS"
                                :key="item"
                                type="button"
                                :class="{ 'is-active': emoji === item }"
                                :aria-label="`选择 Emoji ${item}`"
                                :aria-pressed="emoji === item"
                                @click="emoji = item"
                            >
                                {{ item }}
                            </button>
                        </div>
                    </div>
                </el-form-item>
                <el-form-item label="自定义图标（选填）">
                    <div class="image-editor">
                        <img v-if="imageUrl" :src="imageUrl" alt="状态图标预览" />
                        <span v-else class="image-placeholder">无</span>
                        <el-upload
                            :show-file-list="false"
                            :http-request="(options: { file: File }) => uploadIcon(options.file)"
                            accept="image/png,image/jpeg,image/gif,image/webp"
                        >
                            <el-button :loading="uploading">上传图片</el-button>
                        </el-upload>
                        <el-button v-if="imageUrl" text type="danger" @click="imageUrl = ''">清除</el-button>
                    </div>
                    <p class="form-hint">上传图片后优先显示图片；SVG 不允许上传。</p>
                </el-form-item>
            </template>

            <template v-else>
                <el-form-item label="地址">
                    <el-input v-model="address" maxlength="200" show-word-limit placeholder="例如：公司、家、广州图书馆" />
                </el-form-item>
                <el-form-item label="地点 Emoji（选填）">
                    <div class="emoji-editor">
                        <el-input v-model="locationEmoji" maxlength="16" clearable placeholder="也可以直接输入 Emoji" />
                        <div class="emoji-presets">
                            <button
                                v-for="item in EMOJI_OPTIONS"
                                :key="item"
                                type="button"
                                :class="{ 'is-active': locationEmoji === item }"
                                :aria-label="`选择 Emoji ${item}`"
                                :aria-pressed="locationEmoji === item"
                                @click="locationEmoji = item"
                            >
                                {{ item }}
                            </button>
                        </div>
                    </div>
                </el-form-item>
                <el-form-item label="备注（选填）">
                    <el-input
                        v-model="note"
                        type="textarea"
                        :rows="3"
                        maxlength="255"
                        show-word-limit
                        placeholder="例如：靠窗的位置、雨天、和朋友一起"
                    />
                </el-form-item>
            </template>
        </el-form>

        <template #footer>
            <el-button @click="visible = false">取消</el-button>
            <el-button type="primary" :loading="saving || uploading" @click="submit">添加</el-button>
        </template>
    </el-dialog>
</template>

<style scoped>
.emoji-editor
{
    display: grid;
    gap: 10px;
    width: 100%;
}

.emoji-presets
{
    display: grid;
    max-height: 220px;
    grid-template-columns: repeat(auto-fill, minmax(34px, 1fr));
    gap: 6px;
    overflow-y: auto;
    padding: 2px;
}

.emoji-presets button
{
    display: inline-flex;
    width: 100%;
    height: 34px;
    align-items: center;
    justify-content: center;
    border: 1px solid var(--border);
    border-radius: var(--radius-chip);
    background: var(--card-bg);
    font-size: 18px;
    cursor: pointer;
}

.emoji-presets button:hover,
.emoji-presets button.is-active
{
    border-color: color-mix(in srgb, var(--primary) 34%, var(--border));
    background: color-mix(in srgb, var(--primary) 9%, var(--card-bg));
}

.image-editor
{
    display: flex;
    align-items: center;
    gap: 10px;
}

.image-editor img,
.image-placeholder
{
    width: 42px;
    height: 42px;
    flex: 0 0 42px;
    border: 1px solid var(--border);
    border-radius: var(--radius-chip);
    background: var(--code-bg);
    object-fit: contain;
}

.image-placeholder
{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: var(--muted);
    font-size: 11px;
}

.form-hint
{
    margin: 6px 0 0;
    color: var(--muted);
    font-size: 11px;
}
</style>
