import Image from 'next/image';
import { travelArt } from '../lib/travel-art.mjs';
export default function TravelImage({ art = travelArt.lake, className = '', sizes = '(max-width: 600px) 100vw, 45vw', preload = false }) {
  return <Image src={art.src} alt={art.alt} fill sizes={sizes} preload={preload} className={`travel-photo ${className}`} style={{ objectFit: 'cover', objectPosition: art.position || 'center' }} />;
}
