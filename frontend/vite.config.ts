import { existsSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'

/**
 * Element Plus 的组件样式由模板转换阶段动态注入, Vite 的源码入口扫描无法完整提前发现
 * 全部懒加载页面会使用的样式模块. 启动时一次性列入依赖预构建, 避免首次进入后台页面时
 * 触发依赖重优化和整页重载, 中断当前路由.
 */
const ELEMENT_PLUS_COMPONENTS_DIR = fileURLToPath
(
    new URL('./node_modules/element-plus/es/components', import.meta.url),
)
const ELEMENT_PLUS_STYLE_DEPS = readdirSync(ELEMENT_PLUS_COMPONENTS_DIR, { withFileTypes: true })
    .filter
    (
        (entry) =>
            entry.isDirectory()
            && existsSync(join(ELEMENT_PLUS_COMPONENTS_DIR, entry.name, 'style', 'css.mjs')),
    )
    .map((entry) => `element-plus/es/components/${entry.name}/style/css`)

// https://vite.dev/config/
export default defineConfig({
    plugins: [
        vue(),
        // Element Plus 按需引入
        Components({
            dts: 'src/components.d.ts',
            resolvers: [ElementPlusResolver({ importStyle: 'css' })],
        }),
    ],
    // 后台页面均为懒加载, 默认只从 index.html 发现依赖时, 首次进入某些页面会
    // 临时优化新的 Element Plus 依赖并触发整页重载, 导致当前导航被中断而"点不开".
    // 启动时扫描全部源码入口, 把所有路由依赖一次性预构建.
    optimizeDeps:
    {
        entries: ['index.html', 'src/**/*.{vue,ts}'],
        include: ELEMENT_PLUS_STYLE_DEPS,
    },
    resolve:
    {
        alias:
        {
            '@': fileURLToPath(new URL('./src', import.meta.url)),
        },
    },
    server:
    {
        port: 5173,
        // 监听所有地址, 保证 localhost / 127.0.0.1 均可访问
        host: true,
        // 忽略构建产物与"临时配置文件"
        watch:
        {
            ignored: [
                '**/dist/**',
                '**/.vite/**',
                '**/.vite.config.ts.*.tmpdir/**',
                '**/*.tmpdir/**',
                '**/vite.config.ts.tmp*',
            ],
        },
        // 开发环境代理: 前端请求统一转发到 FastAPI 后端
        proxy:
        {
            '/api':
            {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
            '/assets':
            {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
            // API 文档(仅 admin 可访问, 需携带文档鉴权 cookie)
            '/docs':
            {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
            '/redoc':
            {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
            '/openapi.json':
            {
                target: 'http://localhost:8000',
                changeOrigin: true,
            },
        },
    },
})
