"""Local Gurugram conditions. Keep a short, bounded cache of public city data only."""
import concurrent.futures
from datetime import datetime, timezone, timedelta
import http.client
import fcntl
import json
import math
import os
from pathlib import Path
import socket
import ssl
import tempfile
import time
import urllib.parse
import urllib.request
import urllib.error

IST=timezone(timedelta(hours=5,minutes=30))
CITY=dict(latitude=28.46,longitude=77.03,timezone='Asia/Kolkata')
SOURCES={
    'weather':('https://api.open-meteo.com/v1/forecast',
               dict(current='temperature_2m,weather_code',forecast_days=5,
                    daily='weather_code,temperature_2m_min,temperature_2m_max')),
    'air':('https://air-quality-api.open-meteo.com/v1/air-quality',
           dict(current='us_aqi',hourly='us_aqi',past_days=1,forecast_days=1))
}
CACHE=Path(os.getenv('XDG_CACHE_HOME') or Path.home()/'.cache')/'hexane-lunar'/'gurugram.json'

def number(value,low,high):
    if type(value) not in (int,float) or not math.isfinite(value) or not low<=value<=high:
        raise ValueError('Bad observation')
    return round(value)

def moment(t):
    dt=datetime.fromisoformat(t)
    return dt.astimezone(IST) if dt.tzinfo else dt.replace(tzinfo=IST)

def read(kind,data):
    current=data.get('current') or {}
    actual=datetime.now(IST)
    now=moment(current['time']) if current.get('time') else actual
    if kind=='weather':
        if not current.get('time'): raise ValueError('Missing time')
        result=dict(temp=number(current.get('temperature_2m'),-90,65),
                    code=number(current.get('weather_code'),0,99),days=[])
        daily=data.get('daily') or {}
        for i,t in enumerate(daily.get('time',[])[:5]):
            try:
                row=[datetime.fromisoformat(t).strftime('%a'),number(daily['weather_code'][i],0,99),
                     number(daily['temperature_2m_min'][i],-90,65),number(daily['temperature_2m_max'][i],-90,65)]
                result['days'].append(row)
            except (ValueError,KeyError,TypeError,IndexError):continue
    else:
        hours=data.get('hourly') or {}
        items={}
        for t,v in zip(hours.get('time',[]),hours.get('us_aqi',[])):
            try:items[moment(t)]=number(v,0,2000)
            except (ValueError,TypeError,OverflowError):continue
        try:aqi=number(current.get('us_aqi'),0,2000)
        except ValueError:
            valid=[t for t in items if t<=actual]
            if not valid:raise ValueError('Missing AQI')
            now=max(valid)
            aqi=items[now]
        end=now.replace(minute=0,second=0,microsecond=0)
        result={'aqi':aqi,'series':[items.get(end-timedelta(hours=i)) for i in range(23,-1,-1)]}
    result.update(stamp=int(now.timestamp()),time=now.strftime('%H:%M'))
    return result

def network(kind):
    endpoint,params=SOURCES[kind]
    url=endpoint+'?'+urllib.parse.urlencode({**CITY,**params},safe=',')
    req=urllib.request.Request(url,headers={'User-Agent':'Hexane-Lunar/1.1 (GNOME desktop weather)','Accept':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=6) as r:
            data=read(kind,json.loads(r.read(131072)))
        delta=time.time()-data['stamp']
        if delta>7200 or delta< -3600:return None,'Check system time'
        return data,None
    except urllib.error.HTTPError as e:return None,'HTTP '+str(e.code)
    except (urllib.error.URLError,OSError,http.client.HTTPException) as e:
        reason=getattr(e,'reason',e)
        if isinstance(reason,ssl.SSLError):return None,'TLS error'
        if isinstance(reason,socket.gaierror):return None,'DNS unavailable'
        if isinstance(reason,TimeoutError):return None,'Timed out'
        return None,'Network error'
    except (ValueError,KeyError,IndexError,AttributeError,TypeError,OverflowError):return None,'Incomplete data'

def cached():
    try:
        if CACHE.is_symlink() or CACHE.parent.is_symlink() or not CACHE.is_file() or CACHE.stat().st_size>32768:return {}
        data=json.loads(CACHE.read_bytes())
        if not isinstance(data,dict):return {}
        result={}
        for k in SOURCES:
            v=data.get(k)
            if not isinstance(v,dict) or not 0<=time.time()-v.get('saved',0)<21600:continue
            if not -3600<=time.time()-v['stamp']<25200:continue
            if k=='weather' and isinstance(v.get('days'),list) and 'temp' in v and 'code' in v:result[k]=v
            if k=='air' and isinstance(v.get('series'),list) and len(v['series'])==24 and 'aqi' in v:result[k]=v
        return result
    except (OSError,ValueError,KeyError,TypeError):return {}

def store(data):
    if CACHE.is_symlink() or CACHE.parent.is_symlink():return
    try:
        CACHE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile('w',dir=CACHE.parent,delete=False) as f:
            json.dump(data,f,allow_nan=False)
        try:os.replace(f.name,CACHE)
        finally:Path(f.name).unlink(missing_ok=True)
    except (OSError,ValueError):pass

def fetch():
    data=cached()
    result={'errors':{}}
    change=False
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        jobs={k:pool.submit(network,k) for k in SOURCES
              if k not in data or time.time()-data[k]['saved']>=90}
        for k,job in jobs.items():
            value,error=job.result()
            if error:
                result['errors'][k]=error
                if k in data:result[k]=dict(data[k],failed=True)
            else:
                data[k]=dict(value,saved=int(time.time()))
                change=True
    if change:store(data)
    return {**data,**result}

def once():
    # The live Shell refresh and terminal status check can run at the same time.
    # Share the first successful request through the short cache.
    try:
        CACHE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        fd=os.open(CACHE.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    except OSError:
        return fetch()
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX)
        except OSError:pass
        return fetch()
    finally:os.close(fd)

if __name__=='__main__':
    print(json.dumps(once(),allow_nan=False))
