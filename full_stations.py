"""Snapshot Pakistan's public reporting catalogue; align hourly means by exact UTC instant."""
from full_archive import *
def main():
    fs=list(frames()); times={f['valid'] for f in fs};dates=sorted({f['day'] for f in fs})
    start,end=dates[0],str(dt.date.fromisoformat(dates[-1])+dt.timedelta(days=1))
    coords={s['id']:s for s in snapshot(API+'stations','mapstations')['stations']}
    cities=snapshot(API+'reports/cities?country=Pakistan','citiesPK')['cities']; meta={};errors={}
    def city(c):
        name=c['city']; url=API+'reports/cities/'+quote(name,safe='')+'/stations?'+urlencode(dict(country='Pakistan',province=c['province'],include_punjab='true',include_test='false'))
        try:return snapshot(url,'city-'+hashlib.sha256(url.encode()).hexdigest()[:14])['stations']
        except Exception as e:errors[name]=str(e);return []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for ls in pool.map(city,cities):
            for s in ls:
                if s.get('country')!='Pakistan':continue
                k=s['station_id'];pos=coords.get(k,{})
                meta[k]=dict(id=k,name=s['station_name'],city=s['city'],provider=s.get('provider'),lat=pos.get('latitude'),lon=pos.get('longitude'))
    # Also include Pakistan entries in the public metadata list if omitted from city listings.
    for s in snapshot(API+'meta/stations','metastations'):
        k=s['station_id']
        if k not in meta and s.get('display_name','').split(',')[-1].strip()=='Pakistan':
            pos=coords.get(k,{});meta[k]=dict(id=k,name=s['station_name'],city=pos.get('city'),provider=None,lat=pos.get('latitude'),lon=pos.get('longitude'))
    print('station ids',len(meta),'cities',len(cities),'with coords',sum(s['lat'] is not None for s in meta.values()),flush=True)
    data={s:{} for s in times};unsupported=sorted(k for k in meta if not re.fullmatch('[0-9a-fA-F]{16}',k));ids=sorted(set(meta)-set(unsupported));rejected=Counter();nrows=0
    def group(args):
        chunk,a,b=args
        u=API+'reports/stations/history?'+urlencode(dict(station_ids=','.join(chunk),start=a,end=b,parameters='pm25',include_punjab='true'))
        label='hist-'+hashlib.sha256(u.encode()).hexdigest()[:20]
        try:
            hist=snapshot(u,label)
            if hist['meta']['truncated'] or hist['meta']['units']['pm25']!='µg/m³':raise ValueError('truncated or wrong units')
            return chunk,hist['rows']
        except Exception as e:errors[label]=str(e);return chunk,[]
    chunks=[ids[i:i+20] for i in range(0,len(ids),20)]
    jobs=[];a=dt.date.fromisoformat(start)
    last_obs=max(dt.datetime.fromisoformat(s['last_reading']) for k,s in coords.items() if k in meta and s.get('last_reading') and dt.datetime.fromisoformat(s['last_reading'])<=dt.datetime.now(dt.timezone.utc))
    cutoff=min(dt.datetime.now(dt.timezone.utc)-dt.timedelta(seconds=1),last_obs+dt.timedelta(seconds=1))
    while str(a)<end:
        b=min(a+dt.timedelta(days=8),dt.date.fromisoformat(end));limit=dt.datetime.combine(b,dt.time(),PK)
        if dt.datetime.combine(a,dt.time(),PK)<cutoff:jobs.extend((c,str(a),str(b) if limit<=cutoff else cutoff.isoformat()) for c in chunks)
        a=b
    with ThreadPoolExecutor(max_workers=4) as pool:
        for chunk,rows in pool.map(group,jobs):
            nrows+=len(rows)
            for r in rows:
                k=r['station_id'];assert k in chunk
                t=dt.datetime.fromisoformat(r['timestamp_utc']).astimezone(PK).isoformat();v=r['pm25']
                if t not in data:continue
                if not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:rejected['invalid']+=1;continue
                if k in data[t] and data[t][k]!=[v,r.get('qc_state')]:raise ValueError('conflicting row '+k+' '+t)
                data[t][k]=[v,r.get('qc_state')]
    for day in dates:write(PUB/'observations'/f'{day}.json',{t:val for t,val in data.items() if t.startswith(day)})
    active=set(k for val in data.values() for k in val); no_geo=[k for k in active if meta[k]['lat'] is None or meta[k]['lon'] is None]
    # Older sites can disappear from today's map. Join coordinates only by identical station ID.
    for day in [dates[len(dates)//2],dates[0],dates[-4]]:
        if not no_geo:break
        try:
            forecast=snapshot(API+'open/forecast/daily/'+day,'stations-geometry-'+day)
            for r in forecast['forecasts']:
                k=r.get('station_id')
                if k in no_geo and isinstance(r.get('latitude'),(int,float)) and isinstance(r.get('longitude'),(int,float)):
                    meta[k].update(lat=r['latitude'],lon=r['longitude'],coordSource='station forecast '+day)
            no_geo=[k for k in no_geo if meta[k]['lat'] is None or meta[k]['lon'] is None]
        except Exception as exc:print('coordinate snapshot unavailable',day,str(exc)[:90])
    write(PUB/'stations.json',dict(meta=meta,unsupported=unsupported,historyErrors=errors,reporting=len(active),unlocated=no_geo,dayCount=len(dates),matched=sum(map(len,data.values())),observedThrough=last_obs.astimezone(PK).isoformat(),sourceRows=nrows,filtered=rejected,first=start,endExclusive=end))
    print('reporting',len(active),'missing coordinates',len(no_geo),'matched station-hours',sum(map(len,data.values())),'source rows',nrows,'failed requests',len(errors),flush=True)
if __name__=='__main__':main()
