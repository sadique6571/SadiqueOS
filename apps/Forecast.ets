interface WeatherNow {
  time: string
  temperature_2m: number
  weather_code: number
  is_day: number
}
interface WeatherHours {
  time: string[]
  temperature_2m: number[]
  weather_code: number[]
  is_day: number[]
}
interface WeatherReport {
  current: WeatherNow
  hourly: WeatherHours
}
