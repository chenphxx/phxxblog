/** 手机端 File Drop 受限令牌的本地存储 */
const FILEDROP_TOKEN_KEY = 'blog_filedrop_token'

/** 读取当前手机保存的投递令牌 */
export function getFileDropToken(): string
{
    return localStorage.getItem(FILEDROP_TOKEN_KEY) || ''
}

/** 保存配对后签发的投递令牌 */
export function saveFileDropToken(token: string)
{
    localStorage.setItem(FILEDROP_TOKEN_KEY, token)
}

/** 清除已失效或已撤销的投递令牌 */
export function clearFileDropToken()
{
    localStorage.removeItem(FILEDROP_TOKEN_KEY)
}
