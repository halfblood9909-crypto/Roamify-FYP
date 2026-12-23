'use client';
import {useState,useEffect} from 'react';
import Demo from './hunza-plans';
import {demos} from '../../lib/demo-datasets';

export default function DemoPage(){
 const [city,setCity]=useState('Hunza');
 useEffect(()=>{
  const requested=new URLSearchParams(window.location.search).get('destination');
  if(Object.hasOwn(demos,requested))setCity(requested);
 },[]);
 function changeCity(value){
  setCity(value);
  window.history.replaceState(null,'','/demo?destination='+value);
 }
 return <Demo key={city} dataset={demos[city]} onDestination={changeCity}/>;
}
