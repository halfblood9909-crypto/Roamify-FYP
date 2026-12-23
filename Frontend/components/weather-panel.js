import DailyWeather from './daily-weather';
import { formatDay } from '../lib/trip.mjs';

export default function WeatherPanel({ plan }) {
  const forecast = plan.forecast;
  return <section className="weather" aria-label="Trip weather">
    <p className="eyebrow">BEFORE YOU PACK</p><h3>Weather along the way.</h3>
    <p>{forecast?.message || plan.weather}</p>
    {forecast && <>
      <p className="small">Representative location: {forecast.location}. Conditions can differ across valleys, elevations and roads.</p>
      <DailyWeather days={forecast.days}/>
      {forecast.missing_dates.length > 0 && <details><summary>Dates without a forecast ({forecast.missing_dates.length})</summary><p>{forecast.missing_dates.map(formatDay).join(' · ')}</p></details>}
      <p className="small"><a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Weather data by Open-Meteo</a>{forecast.fetched_at ? ` · Fetched ${new Date(forecast.fetched_at).toLocaleString('en-PK', { timeZone: 'Asia/Karachi' })} (Pakistan time)` : ' · No forecast retrieved'}</p>
    </>}
    <p className="small">Forecasts do not confirm road safety or activity availability. Check local advisories before departure.</p>
  </section>;
}
