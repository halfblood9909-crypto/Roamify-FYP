import {useState} from 'react';
import Image from 'next/image';

export function BannerImage({src, alt, sizes}) {
  const [visible, setVisible] = useState(null);

  function fadeIn(event) {
    const image = event.currentTarget;
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    image.style.opacity = '1';
    if (reducedMotion || !image.animate) {
      setVisible(src);
      return;
    }
    const fade = image.animate(
      [{opacity: 0}, {opacity: 1}],
      {duration: 850, easing: 'ease-in-out'}
    );
    fade.onfinish = () => {
      if (image.isConnected) setVisible(src);
    };
  }

  // Keep the last fully loaded slide underneath until the new one is opaque.
  const layers = visible && visible !== src ? [visible, src] : [src];
  return layers.map(url => (
    <Image key={url} src={url} alt={url === src ? alt : ''} sizes={sizes}
      fill quality={90} loading="eager" fetchPriority="high"
      style={{opacity: url === visible ? 1 : 0}}
      onLoad={url === src ? fadeIn : undefined}/>
  ));
}
