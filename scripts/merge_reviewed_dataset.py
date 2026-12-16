"""Merge the dated public-source reference batch; never change priced demo inventory."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];DATE='2026-11-12'
PC='https://www.pchotels.com/'
SOURCES={
 'pc':(PC,'Pearl-Continental official hotel directory'),
 'serena':('https://www.serenahotels.com/hunza','Hunza Serena official hotel page'),
 'skardu-hotels':('https://e-tourism.visitgilgitbaltistan.gov.pk/plan-trip/hotels-and-resorts?page=3','GB Tourism hotels and resorts register'),
 'shelton':('https://kptourism.com/book-stay/8/?slug=shelton-rezidor-swat-fge2h','KPCTA Shelton Rezidor Swat listing'),
 'natco':('https://natco.gov.pk/','NATCO official services and terminal contacts'),
 'daewoo':('https://daewoo.com.pk/Home/Terminals','Daewoo official terminal directory'),
 'faisal':('https://faisalmovers.com/','Faisal Movers official journey booking'),
 'murree-bus':('https://www.app.com.pk/punjab/bangladeshi-delegation-reviews-tourism-facilities-in-murree-and-patriata/','APP report on TDCP Murree and Patriata facilities'),
 'hunza':('https://www.visitgilgitbaltistan.gov.pk/public/district/id/8','GB Tourism Hunza destination guide'),
 'skardu':('https://www.visitgilgitbaltistan.gov.pk/public/index.php/district/id/3','GB Tourism Skardu destination guide'),
 'murree':('https://tdcp.gop.pk/','TDCP official destination overview'),
 'murree-train':('https://webapi.tdcp.gop.pk/uploads/1769507081355-805516427.pdf','TDCP tourism magazine: softwheel train and Murree Archives'),
 'museum':('https://kparchaeology.gkp.pk/swat-museum/','KP Archaeology Swat Museum'),
 'butkara':('https://doam.gov.pk/public/sites/3304','Department of Archaeology Butkara-I'),
 'amluk':('https://kparchaeology.gkp.pk/amlukdara-stupa/','KP Archaeology Amlukdara Stupa'),
 'shingardar':('https://doam.gov.pk/public/sites/3323','Department of Archaeology Shingardar Stupa'),
 'malam':('https://malamjabbaskiresort.com/shop/','Malam Jabba Ski Resort official activity shop'),
 'lahore':('https://walledcitylahore.gop.pk/monuments/','Punjab Walled Cities and Heritage Areas Authority monuments'),
}

def record(dest,slug,name,kind,source,area,price=None,unit='not_listed',basis=None,limits=None,category='unspecified',weather='unreviewed'):
 url,title=SOURCES[source]
 common=['Public reference only; date-specific opening, access and availability are not confirmed.']
 if kind=='stay':common+=['Room occupancy, date-specific whole-PKR rate, taxes and mandatory charges require a supplier quote.']
 elif kind=='transport':common+=['No dated per-person return fare accepted; terminal presence does not prove a direct route or timetable.']
 else:common+=['Admission, local transfers, opening hours and any guide/equipment charges require confirmation; unknown is not free.']
 return dict(id=f'{dest}-reviewed-{slug}',name=name,kind=kind,advertised_price=price,capacity=None,planning_eligible=False,area=area,category=category,weather_suitability=weather,suitability_basis=None if weather=='unreviewed' else 'Editorial classification from the cited site description; not a weather-safety or operating-status guarantee.',provenance=dict(source_type='curated',source_url=url,source_title=title,recorded_on=DATE,review_status='public_source_reviewed',availability='unverified',currency='PKR',price_unit=unit,price_basis=basis or 'Source confirms the listing/location; no usable dated PKR price is published in the reviewed evidence.',limitations=common+(limits or [])))

HOTELS={
 'hunza':[('serena','Hunza Serena Hotel','serena','Karimabad, Hunza'),('pc-legacy','PC Legacy Hunza','pc','Nasirabad, Hunza'),('pc-attabad','Pearl-Continental Hotel Attabad Lake','pc','Attabad Lake, Hunza')],
 'skardu':[('pc-legacy','PC Legacy Skardu','pc','Skardu'),('snowland','Snowland Resort','skardu-hotels','Skardu'),('harriot','Harriot Skardu','skardu-hotels','Skardu')],
 'murree':[('pc-bhurban','Pearl-Continental Hotel Bhurban','pc','Bhurban, Murree district'),('cecil','Cecil Hotel by Pearl Continental','pc','Murree'),('hotel-one-bhurban','Hotel One Bhurban','pc','Bhurban, Murree district')],
 'swat':[('pc-malam-jabba','Pearl-Continental Hotel Malam Jabba','pc','Malam Jabba, Swat'),('hotel-one','Hotel One Swat','pc','Swat'),('shelton','Shelton Rezidor Swat','shelton','Swat')],
 'lahore':[('pc','Pearl-Continental Hotel Lahore','pc','The Mall, Lahore'),('pc-airport','PC Legacy Lahore Airport','pc','Lahore airport area'),('hotel-one-mall','Hotel One The Mall Lahore','pc','The Mall, Lahore')],
}
ACTIVITIES={
 'hunza':[('baltit','Baltit Fort','hunza','Karimabad, Hunza','culture','mixed'),('altit','Altit Fort','hunza','Altit, Hunza','culture','mixed'),('attabad','Attabad Lake sightseeing','hunza','Gojal, Hunza','outdoor','outdoor'),('duikar','Duikar viewpoint','hunza','Duikar, Hunza','outdoor','outdoor'),('passu','Passu Valley sightseeing','hunza','Passu, Gojal, Hunza','outdoor','outdoor')],
 'skardu':[('kharpocho','Kharpocho Fort','skardu','Skardu','culture','outdoor'),('manthal','Manthal Buddha Rock','skardu','Manthal, Skardu','culture','outdoor'),('satpara','Satpara Lake sightseeing','skardu','Skardu district','outdoor','outdoor'),('kachura','Kachura Lakes sightseeing','skardu','Kachura, Skardu','outdoor','outdoor'),('katpana','Katpana cold-desert sightseeing','skardu','Katpana, Skardu','outdoor','outdoor')],
 'murree':[('mall-road','Mall Road walk','murree','Mall Road, Murree','outdoor','outdoor'),('kashmir-point','Kashmir Point viewpoint','murree','Kashmir Point, Murree','outdoor','outdoor'),('patriata','Patriata chairlift enquiry','murree','Patriata, Murree district','outdoor','outdoor'),('softwheel','TDCP softwheel train enquiry','murree-train','Kashmir Point to Government House, Murree','culture','mixed'),('archives','Murree Archives gallery','murree-train','Kashmir Point, Murree','culture','indoor')],
 'swat':[('museum','Swat Museum','museum','Saidu Sharif Road, Swat','culture','indoor'),('butkara','Butkara-I archaeological site','butkara','Swat','culture','outdoor'),('amluk','Amlukdara Stupa','amluk','Barikot, Swat','culture','outdoor'),('shingardar','Shingardar Stupa','shingardar','Mingora-Barikot road, Swat','culture','outdoor'),('chairlift','Malam Jabba chairlift','malam','Malam Jabba, Swat','outdoor','outdoor')],
 'lahore':[('fort','Lahore Fort','lahore','Walled City, Lahore','culture','mixed'),('badshahi','Badshahi Mosque','lahore','Lahore Fort area, Lahore','culture','mixed'),('wazir-khan','Wazir Khan Mosque','lahore','Walled City, Lahore','culture','mixed'),('shahi-hammam','Shahi Hammam','lahore','Delhi Gate area, Lahore','culture','indoor'),('shalimar','Shalimar Gardens','lahore','Baghbanpura, Lahore','culture','outdoor')],
}
TRANSPORT={
 'hunza':[('natco','NATCO Hunza terminal / bus enquiry','natco','Hunza / Rawalpindi terminals')],
 'skardu':[('natco','NATCO Skardu terminal / bus enquiry','natco','Skardu / Rawalpindi terminals')],
 'murree':[('tdcp-local','TDCP Murree-Patriata sightseeing bus enquiry','murree-bus','Murree and Patriata; local sightseeing, not Islamabad return travel')],
 'swat':[('daewoo','Daewoo Swat terminal / bus enquiry','daewoo','Amankot, GT Road, Mingora, Swat')],
 'lahore':[('daewoo','Daewoo Lahore Thokar terminal / bus enquiry','daewoo','Thokar Niaz Baig, Lahore'),('faisal','Faisal Movers Lahore journey enquiry','faisal','Lahore; route/date selection required')],
}

def main():
 path=ROOT/'Data/destinations.json';data=json.loads(path.read_text(encoding='utf-8'));batch={'schema_version':2,'reviewed_on':DATE,'sources':{k:{'url':v[0],'title':v[1]} for k,v in SOURCES.items()},'destinations':{}}
 for d in data:
  dest=d['id'];groups={}
  groups['reviewed_stays']=[record(dest,*[slug,name,'stay',source,area]) for slug,name,source,area in HOTELS[dest]]
  groups['reviewed_transport']=[record(dest,slug,name,'transport',source,area) for slug,name,source,area in TRANSPORT[dest]]
  groups['reviewed_activities']=[record(dest,slug,name,'activity',source,area,category=category,weather=weather) for slug,name,source,area,category,weather in ACTIVITIES[dest]]
  for r in groups['reviewed_transport']:
   if 'natco' in r['id']:r['provenance']['limitations']+=['Official site states foreign travellers are not permitted on NATCO; confirm current operator policy.']
  for r in groups['reviewed_activities']:
   if r['id']=='swat-reviewed-chairlift':
    r['advertised_price']=1500;r['provenance']['price_unit']='person_visit';r['provenance']['price_basis']='Supplier shop displays PKR 1,500–2,900 chairlift variants. 1,500 is only the lowest advertised variant, not a complete trip quote.';r['provenance']['limitations']+=['Ticket type/age and mandatory entry inclusions must be checked; entry is sold separately on the same shop.']
  for group,records in groups.items():
   old={r['id']:r for r in d.get(group,[])};old.update({r['id']:r for r in records});d[group]=list(old.values())
  batch['destinations'][dest]={g:d[g] for g in groups}
 from Backend.repositories.catalog_snapshot import Catalog
 snapshot=Catalog(data)
 path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
 (ROOT/'Data/curated/reviewed-options-v2.json').write_text(json.dumps(batch,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
 for d in data:print(d['name'],{g:len(d[g]) for g in ('reviewed_stays','reviewed_transport','reviewed_activities')})
 print('Validated catalog revision',snapshot.revision)
if __name__=='__main__':main()
