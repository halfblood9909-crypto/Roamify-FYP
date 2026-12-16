import AppearanceSelect from './appearance-select';
import Image from 'next/image';

export function AppHeader() {
  return <header className="masthead"><a className="wordmark" href="/" aria-label="Roamify home">roamify</a>
    <div className="top-actions"><nav className="nav" aria-label="Main navigation"><a href="#discover">Destinations</a><a href="#how-it-works">How it works</a><a href="#planner" className="nav-plan">Plan a trip ↗</a></nav><AppearanceSelect /></div>
  </header>;
}
export function Hero({ plannerHref = '#planner' }) {
  return <section className="hero" aria-labelledby="hero-title">
    <div className="hero-image"><Image className="hero-photo" src="/images/roamify-hero.png" alt="Generated visual concept of a turquoise lake and mountains in northern Pakistan" fill sizes="(max-width: 1512px) 100vw, 1440px" preload /></div>
    <div className="hero-copy"><p className="eyebrow">A LITTLE FURTHER. A LITTLE FREER.</p><h1 id="hero-title">Go somewhere<br />that <em>stays<br />with you.</em></h1>
      <p className="hero-description">Mountain mornings. Unfamiliar streets. A trip that feels like you, with the planning taken care of.</p>
      <div className="hero-actions"><a className="primary" href={plannerHref}>Plan my trip <span aria-hidden="true">↗</span></a><a className="hero-link" href="#how-it-works">Meet your next adventure ↓</a></div>
    </div><div className="hero-marker"><span>YOUR NEXT CHAPTER</span><p>Out of the ordinary.<br />Into the open.</p></div>
    <p className="hero-caption"><span>EXPLORE PAKISTAN</span>Generated landscape concept · Not a location photograph</p>
  </section>;
}
export function DestinationChoices({ destinations, selected, onSelect, status, onRetry }) {
  return <section className="discover" id="discover" aria-labelledby="discover-title"><div className="discover-head"><div><p className="eyebrow">CLOSER THAN YOU THINK</p><h2 id="discover-title">Find your kind<br />of somewhere.</h2></div><p>Five places to begin. Choose mountain air, a slower pace, or a city with a story on every corner.</p></div>
    {status === 'loading' && <p className="catalog-message" role="status">Loading destinations…</p>}
    {status === 'error' && <p className="catalog-message">Destinations are unavailable right now. <button type="button" className="link-button" onClick={onRetry}>Retry destinations</button></p>}
    {status === 'ready' && !destinations.length && <p className="catalog-message">No destinations are available yet. Please try again later.</p>}
    <div className="destination-ribbon">{destinations.map((item, index) => <button key={item.name} type="button" className="place-link" aria-pressed={selected === item.name} onClick={() => onSelect(item.name)}><span className="place-index">{String(index + 1).padStart(2, '0')}</span><span><strong>{item.name} ↗</strong><small>{item.region}</small></span></button>)}</div>
  </section>;
}
export function HowItWorks({ plannerHref = '#planner' }) {
  return <><section className="how-it-works" id="how-it-works" aria-labelledby="how-title"><div><p className="eyebrow">LESS TABS. MORE TRAVEL.</p><h2 id="how-title">From what if<br />to let’s go.</h2></div>
    <article className="how-step"><span>01</span><h3>A trip that starts with you.</h3><p>Choose your destination, dates and a budget for everyone coming along.</p></article>
    <article className="how-step"><span>02</span><h3>The details, together.</h3><p>Review your daily plan, a place to stay, return transport and the whole-group estimate.</p></article>
    <article className="how-step"><span>03</span><h3>Make room for the good part.</h3><p>Adjust your brief, compare the costs and check the details before you travel.</p></article>
  </section><section className="closing"><div><p className="eyebrow">A CHANGE OF SCENERY STARTS HERE</p><h2>There’s a whole lot<br />of somewhere out there.</h2></div><a className="primary" href={plannerHref}>Let’s find your next trip ↗</a></section></>;
}
