import type { DiaryWeather, DiaryWeatherOption } from '@/types'

/** 天气展示顺序与图标, 后端保存时只使用 value */
export const DIARY_WEATHER_OPTIONS: DiaryWeatherOption[] = [
    { value: 'sunny', label: '晴', emoji: '☀️' },
    { value: 'partly_cloudy', label: '多云', emoji: '⛅' },
    { value: 'overcast', label: '阴', emoji: '☁️' },
    { value: 'light_rain', label: '小雨', emoji: '🌦️' },
    { value: 'rainy', label: '下雨', emoji: '☔' },
    { value: 'heavy_rain', label: '大雨', emoji: '🌧️' },
    { value: 'thunderstorm', label: '雷雨', emoji: '⛈️' },
    { value: 'snow', label: '雪', emoji: '❄️' },
    { value: 'fog', label: '雾', emoji: '🌫️' },
    { value: 'windy', label: '风', emoji: '💨' },
    { value: 'cool', label: '凉爽', emoji: '🍃' },
]

/**
 * @brief 根据天气代码获取展示信息
 *
 * @param value 后端保存的天气代码
 * @return 对应的图标与文案; 无法识别时返回 undefined
 */
export function weatherOption(value?: DiaryWeather | null): DiaryWeatherOption | undefined
{
    return DIARY_WEATHER_OPTIONS.find((item) => item.value === value)
}
