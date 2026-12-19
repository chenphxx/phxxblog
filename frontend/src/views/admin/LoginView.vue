<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi, settingsApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useModulesStore } from '@/stores/modules'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const form = ref({ username: 'admin', password: '' })
const loading = ref(false)

async function login()
{
    if (!form.value.username || !form.value.password)
    {
        ElMessage.warning('请输入用户名和密码')
        return
    }
    loading.value = true
    try
    {
        const result = await authApi.login(form.value)
        auth.setSession(result.tokens.access_token, result.tokens.refresh_token, result.user)
        /*
         * 模块状态是按访问者生成的("仅管理员可见"的模块只对管理员下发): 必须先等它按新身份
         * 刷新完再跳后台, 否则路由守卫会拿上一个身份(匿名)的模块集合判定, 把后台页面挡回去
         */
        await useModulesStore().load(true)
        ElMessage.success('登录成功')
        const redirect = (route.query.redirect as string) || '/admin/dashboard'
        router.push(redirect)
    } catch
    {
        // 拦截器已提示
    } finally
    {
        loading.value = false
    }
}

onMounted(() =>
{
    settingsApi
        .public()
        .then((data) =>
        {
            document.title = data.site_title || data.site_name || 'phxxblog'
        })
        .catch(() =>
        {})
})
</script>

<template>
    <div class="login-page">
        <main class="login-card" aria-label="登录管理后台">
            <el-form class="login-form" label-position="top" @submit.prevent="login">
                <el-form-item label="用户名 / 邮箱">
                    <el-input v-model="form.username" placeholder="admin" />
                </el-form-item>
                <el-form-item label="密码">
                    <el-input
                        v-model="form.password"
                        type="password"
                        show-password
                        placeholder="请输入密码"
                        @keyup.enter="login"
                    />
                </el-form-item>
                <el-button class="login-submit" type="primary" :loading="loading" @click="login">登录</el-button>
            </el-form>

            <p class="login-footer">初始管理员为 admin，初始密码见后端 seed 输出。首次登录后请及时修改密码。</p>
        </main>
    </div>
</template>
