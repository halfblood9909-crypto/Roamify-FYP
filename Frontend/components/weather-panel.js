import { formatDay } from '../lib/trip.mjs';

export default function WeatherPanel({ plan }) {
  const forecast = plan.forecast;
  return <section className="weather" aria-label="Trip weather">
    <p className="eyebrow">BEFORE YOU PACK</p><h3>Weather along the way.</h3>
    <p>{forecast?.message || plan.weather}</p>
    {forecast && <>
      <p className="small">Representative location: {forecast.location}. Conditions can differ across valleys, elevations and roads.</p>
      {forecast.days.length > 0 && <ul className="forecast-days">{forecast.days.map(day => <li key={day.date}>
        <strong>{formatDay(day.date)}</strong><span>{day.condition}</span>
        <span>{day.low_c}–{day.high_c} °C</span>
        <span>{day.precipitation_probability === null ? 'Rain probability unavailable' : `${day.precipitation_probability}% precipitation chance`}</span>
      </li>)}</ul>}
      {forecast.missing_dates.length > 0 && <details><summary>Dates without a forecast ({forecast.missing_dates.length})</summary><p>{forecast.missing_dates.map(formatDay).join(' · ')}</p></details>}
      <p className="small"><a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Weather data by Open-Meteo</a>{forecast.fetched_at ? ` · Fetched ${new Date(forecast.fetched_at).toLocaleString('en-PK', { timeZone: 'Asia/Karachi' })} (Pakistan time)` : ' · No forecast retrieved'}</p>
    </>}
    <p className="small">Forecasts do not confirm road safety or activity availability. Check local advisories before departure.</p>
  </section>;
}
