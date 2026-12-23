'use client';

import {useId, useState} from 'react';
import {weatherScene} from '../lib/weather-scene.mjs';
import styles from './daily-weather.module.css';

// Sky, horizon, distant ridge, forest and foreground.
const palettes = {
  sunny: ['#349ee5','#ffedac','#7dbba8','#307d69','#0e4948'],
  partly: ['#428dcd','#fce1a9','#88adbd','#467d87','#164858'],
  cloudy: ['#6886a8','#e3edf4','#91a9b8','#557788','#254554'],
  fog: ['#90a6a9','#e5e4cf','#b0bfbc','#809b9a','#456668'],
  drizzle: ['#6892ad','#c0dce1','#719ead','#426e83','#193f52'],
  rain: ['#385575','#8bb5cc','#5c839d','#345470','#132c47'],
  storm: ['#302e58','#9387b1','#655f8c','#3e4467','#1c213d'],
  snow: ['#769ac2','#edf7ff','#b4cce2','#7094b1','#364f6f'],
};

export function Landscape({kind}) {
  const id=useId().replaceAll(':','');
  if(kind==='unknown')return null;
  const [sky,horizon,ridge,forest,front]=palettes[kind];
  const sun=kind==='sunny'||kind==='partly';
  const wet=['drizzle','rain','storm'].includes(kind);
  const fog=kind==='fog', snow=kind==='snow';
  const ref=name=>'url(#'+id+name+')';
  return <svg className={styles.sky} data-weather={kind} viewBox="0 0 360 184" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id={id+'sky'} x2="0" y2="1">
        <stop stopColor={sky}/><stop offset=".88" stopColor={horizon}/>
      </linearGradient>
      <radialGradient id={id+'glow'}>
        <stop stopColor="#fffbbc"/><stop offset="1" stopColor="#fff2a1" stopOpacity="0"/>
      </radialGradient>
      <linearGradient id={id+'cloud'} x2="0" y2="1">
        <stop stopColor={wet?'#b9cee3':'white'}/><stop offset="1" stopColor={wet?sky:'#cfdfed'}/>
      </linearGradient>
      <path id={id+'puff'} d="M0 53Q-3 31 23 30Q31 6 55 14C75 -12 114 0 116 29Q144 25 150 53Q86 60 0 53Z"/>
      <path id={id+'fir'} d="M0 0l-6 17h3l-7 13h4l-8 15h12v6h4v-6h12L6 30h4L3 17h3Z"/>
      <pattern id={id+'drops'} width="52" height="60" patternUnits="userSpaceOnUse">
        {snow?<g fill="white"><circle cx="6" cy="9" r="2"/><circle cx="35" cy="33" r="1.5"/><circle cx="15" cy="48" r="1"/></g>:
          <path d={kind==='drizzle'?'M25 6l-2 5M46 39l-2 5':'M7 10l-5 13M28 37l-6 16M47 16l-4 10'} stroke="#e1f7ff" strokeWidth="1.7" strokeLinecap="round"/>}
      </pattern>
    </defs>
    <rect width="360" height="184" fill={ref('sky')}/>
    {sun&&<g transform="translate(247 63)">
      <circle r="107" fill={ref('glow')}/>
      <g className={styles.rays} stroke="#fff7c2" strokeWidth="3" strokeLinecap="round">
        {Array.from({length:12},(_,n)=><path key={n} transform={'rotate('+n*30+')'} d="M0 -39v-10"/>)}
      </g>
      <circle r="30" fill="#fff9d4"/><circle r="26" fill="#ffda62"/>
    </g>}
    {kind==='sunny'?<path className={styles.glide} d="M68 54q7 -4 12 3q4 -8 12 -6M96 38q5 -2 8 2q3 -5 9 -4M105 62q6 -2 9 3q3 -6 9 -5" fill="none" stroke={front} strokeWidth="2"/>:
      <g fill={ref('cloud')}>
        <g className={styles.glide}>
          <use href={'#'+id+'puff'} transform="translate(-22 22) scale(1.15)" opacity=".74"/>
          <use href={'#'+id+'puff'} transform="translate(173 45) scale(1.14)"/>
        </g>
        {!sun&&<g className={styles.reverse}>
          <use href={'#'+id+'puff'} transform="translate(42 -25) scale(1.65)" />
          <use href={'#'+id+'puff'} transform="translate(229 -8) scale(1.25)" opacity=".78"/>
        </g>}
      </g>}
    {kind==='storm'&&<path className={styles.bolt} fill="#ffe999" d="M180 46l-29 48h20l-18 40 48-56h-24l22-32Z"/>}
    <path fill={ridge} d="M0 125L56 92 71 99 115 61 162 104 175 94 224 130 282 87 360 125V184H0Z"/>
    <path fill="#fff" opacity={snow?1:.68} d="M71 99l44-38 47 43-34-20 2 11-16-15-11 16-3-9ZM252 109l30-22 36 18-26-6-10 5-3-7Z"/>
    <path fill={forest} d="M0 103Q70 117 139 147Q239 136 360 97V184H0Z"/>
    {fog&&<g className={styles.mist} fill="#eff7f4" opacity=".7">
      <ellipse cx="122" cy="98" rx="166" ry="9"/><ellipse cx="254" cy="122" rx="203" ry="12"/>
      <ellipse cx="84" cy="145" rx="183" ry="10"/>
    </g>}
    <path fill={front} d="M0 133Q112 173 191 169Q274 155 360 125V184H0Z"/>
    <g fill={front}>
      {[0,11,28,42,61,81,96,116,257,274,290,308,326,343,357].map((x,i)=>{
        const size=.32+((i*7)%11)/15;
        const base=149+Math.min(x,360-x)*.22;
        return <use key={x} href={'#'+id+'fir'} transform={'translate('+x+' '+(base-50*size)+') scale('+size+')'}/>;
      })}
    </g>
    {fog&&<path className={styles.reverse} d="M-50 158Q115 139 243 158T420 147" fill="none" stroke="#e5f3f1" strokeOpacity=".55" strokeWidth="12"/>}
    {(wet||snow)&&<rect className={snow?styles.flakes:styles.rain} x="-52" y="-60" width="464" height="300" fill={ref('drops')}/>}
  </svg>;
}

const dateLabel=new Intl.DateTimeFormat('en-GB',{weekday:'short',day:'numeric',month:'short',timeZone:'UTC'});
export default function DailyWeather({days}){
  const [paused,setPaused]=useState(false);
  if(!days.length)return null;
  return <div className={styles.forecast} data-paused={paused}>
    <div className={styles.toolbar}>
      <strong>Daily forecast</strong>
      <button type="button" onClick={()=>setPaused(!paused)}>{paused?'Play animations':'Pause animations'}</button>
    </div>
    <ul className={styles.days}>
      {days.map(day=><li key={day.date}>
        <Landscape kind={weatherScene(day.code)}/>
        <div className={styles.details}>
          <time dateTime={day.date}>{dateLabel.format(new Date(day.date+'T00:00:00Z'))}</time>
          <strong>{day.condition}</strong>
          <div className={styles.temps}><span>High <b>{day.high_c}°C</b></span><span>Low {day.low_c}°C</span></div>
          <div className={styles.chance}>
            <svg width="15" height="18" viewBox="0 0 16 20" aria-hidden="true"><path d="M8 2Q2 10 2 13a6 6 0 0012 0Q14 10 8 2Z" fill="none" stroke="currentColor" strokeWidth="1.6"/></svg>
            Precipitation <b>{day.precipitation_probability==null?'Unknown':day.precipitation_probability+'%'}</b>
          </div>
        </div>
      </li>)}
    </ul>
  </div>;
}
