const fs=require('node:fs');
const read=path=>fs.readFileSync('Frontend/'+path,'utf8');
const babel=require('../Frontend/node_modules/next/dist/compiled/babel/core');
const preset=require('../Frontend/node_modules/next/dist/compiled/babel/preset-react');
const data=JSON.parse(read('public/hunza-demo.json'));
const manifest=JSON.parse(read('lib/verified-listing-images.json'));
const photos={};
for(const id of ['attabad','passu','altit',...data.tiers.map(t=>t.photo)]){
 const key='hunza-reviewed-'+id,photo=manifest[key];
 const bytes=fs.readFileSync('Frontend/public'+photo.src);
 photos[key]={...photo,src:'data:image/'+(photo.src.endsWith('.png')?'png':'jpeg')+';base64,'+bytes.toString('base64')};
}
const sources={react:'react/cjs/react.production.js','react-dom':'react-dom/cjs/react-dom.production.js',scheduler:'scheduler/cjs/scheduler.production.js',client:'react-dom/cjs/react-dom-client.production.js'};
let scripts='const modules={}, require=k=>modules[k];';
for(const [name,path] of Object.entries(sources)){
 scripts+='\n(function(exports){\n'+read('node_modules/'+path)+'\n})(modules["'+name+'"]={});';
}
const clean=s=>s.replace(/^import .*$/gm,'').replace(/^export (default )?/gm,'');
const code=[
 'const React=require("react"),{useId,useState,useRef,useEffect}=React;',
 'const data='+JSON.stringify(data)+',photos='+JSON.stringify(photos)+';',
 'const s=new Proxy({},{get:(_,k)=>k}),styles=s;',
 'function Image({src,alt,onLoad,style}){return <img onLoad={onLoad} style={{...style,position:"absolute",inset:0,width:"100%",height:"100%"}} src={src} alt={alt}/>}',
 clean(read('lib/hunza-demo.mjs')),clean(read('lib/weather-scene.mjs')),
 clean(read('lib/trip.mjs')).split('function dateValue')[0],
 clean(read('lib/trip.mjs')).split('\n').find(line=>line.startsWith('const money')),
 clean(read('components/daily-weather.js').split('const dateLabel')[0]),
 clean(read('components/use-banner-rotation.js')),
 clean(read('components/banner-image.js')),
 clean(read('app/demo/hunza-plans.js')).replace('const standalone=false','const standalone=true').replaceAll('href="/planner"','href="http://localhost:3001/planner"').replace('href={`/${destination.toLowerCase()}-demo.json`} download','href={"data:application/json;charset=utf-8,"+encodeURIComponent(JSON.stringify(data,null,2))} download="hunza-demo.json"'),
 'require("client").createRoot(document.getElementById("root")).render(<Demo/>);'
].join('\n');
scripts+=babel.transformSync(code,{configFile:false,babelrc:false,presets:[[preset,{runtime:'classic'}]]}).code;
const css='*{box-sizing:border-box;margin:0}body{--ink:#122e27;--muted:#466157;--surface:white;--field:#f5f8f2;--primary:#1e553f;--on-primary:white;--control:#abc1b6;--line:#d4dfd7;background:#f6f8f4;color:var(--ink);font-family:Segoe UI,Arial,sans-serif}a{color:inherit;text-decoration:none}'+read('app/demo/demo.module.css')+read('components/daily-weather.module.css');
const license=['react','react-dom','scheduler'].map(n=>read('node_modules/'+n+'/LICENSE')).join('\n');
fs.writeFileSync('Docs/Roamify-Hunza-Offline.html','<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Roamify | Hunza demo</title><style>'+css+'</style><body><div id="root"></div><!--'+license+'--><script>'+scripts.replace(/<\/script/gi,'<\\/script')+'</script></body></html>');
