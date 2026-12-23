'use client';
import {useRef,useState} from 'react';
import Image from 'next/image';
import photos from '../lib/verified-listing-images.json';

export function Credit({photo}){
 if(photo.location_reference)return <> · <a href={photo.location_reference} target="_blank" rel="noreferrer">Location record ↗</a></>;
 if(!photo.license)return null;
 return <> · <a href={'https://creativecommons.org/licenses/by-sa/'+photo.license+'/'} target="_blank" rel="noreferrer">CC BY-SA {photo.license}</a></>;
}

export default function ListingPhoto({id,kind,destination,detailsUrl,name}){
 const photo=photos[id],[failed,setFailed]=useState(false),dialog=useRef(null);
 const [opened,setOpened]=useState(false);
 if(!photo||failed)return <div className="listing-photo-placeholder eyebrow">
  {destination}{failed?' · Photo unavailable':''}
 </div>;
 const compact=photo.width<600;
 // Cover crops wide landscapes horizontally. Request enough pixels for the visible height too.
 const sizes=photo.width/photo.height>1.8?'(max-width: 640px) 180vw, (max-width: 900px) 90vw, 62vw':'(max-width: 640px) 100vw, (max-width: 900px) 50vw, 34vw';
 const imageClass='real-listing-image '+(kind==='transport'?'transport-photo ':'')+(compact?'compact-photo':'');
 function showPhoto(){
  setOpened(true);
  dialog.current.showModal();
 }
 const picture=<>
   <Image src={photo.src} alt={photo.alt} fill quality={90} sizes={sizes}
    style={compact?{maxWidth:photo.width+'px',maxHeight:photo.height+'px'}:undefined}
    onError={()=>setFailed(true)}/>
   <span>{destination}{photo.match==='official_preview'?' · Coming soon':photo.match==='location_match'?' · Unconfirmed match':''}</span>
 </>;
 return <div className="listing-photo-block">
  {detailsUrl ? <>
   <a className={imageClass} data-photo={id} href={detailsUrl} target="_blank" rel="noreferrer" aria-label={'More details about '+name}>{picture}</a>
   <p className="listing-photo-credit">{photo.caption} · <button type="button" aria-haspopup="dialog" onClick={showPhoto}>View photo &amp; credits</button></p>
  </> : <>
   <button type="button" className={imageClass} data-photo={id} aria-label={'View photo of '+photo.alt} aria-haspopup="dialog" onClick={showPhoto}>{picture}</button>
   <p className="listing-photo-credit">{photo.caption}<Credit photo={photo}/> · <a href={photo.source_page} target="_blank" rel="noreferrer">Photo source ↗</a></p>
  </>}
  <dialog ref={dialog} className="photo-view" aria-label={photo.alt} onClose={()=>setOpened(false)}
    onClick={e=>{if(e.target===dialog.current)dialog.current.close()}}>
   <button type="button" aria-label="Close photo" onClick={()=>dialog.current.close()}>×</button>
   {opened&&<Image src={photo.src} alt={photo.alt} width={photo.width} height={photo.height} unoptimized/>}
   <p>{photo.caption}<Credit photo={photo}/> · <a href={photo.source_page} target="_blank" rel="noreferrer">Original source ↗</a></p>
  </dialog>
 </div>;
}
