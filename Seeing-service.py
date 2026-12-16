#!/usr/bin/python3
"""Local viewer for Seeing.html. Manual seeing data and optional 7Timer reference."""
import sys, ctypes, json, os, re, socket, subprocess, time, threading
from concurrent.futures import Future
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from datetime import datetime
from zoneinfo import ZoneInfo

home=Path(__file__).resolve().parent
host='127.0.0.1'
port=18638
base='http://%s:%d'%(host,port)
cache={}
pending={}
slots=threading.BoundedSemaphore(3)
lock=threading.Lock()

def location(lat,lon):
    def part(v):return ('%.5f'%abs(v)).rstrip('0').rstrip('.')
    return ('-' if lat<0 else '')+part(lat)+'N'+('-' if lon<0 else '')+part(lon)+'E'

def parse(page,lat,lon):
    for k,expected in [('latitude',lat),('longitude',lon)]:
        v=re.search(r'property="place:location:'+k+r'" content="([-\d.]+)"',page)
        if not v or abs(float(v[1])-expected)>.001:raise ValueError('location')
    zone=ZoneInfo(re.search(r"timezoneName:\s*'([^']+)'",page)[1])
    if any(v not in page for v in ['Arc Sec.', 'Jet Stream','Bad Layers','Rel. Hum.']):raise ValueError('columns')
    result={}
    for day in re.split(r'<td class="new-day"[^>]*>',page)[1:]:
        date=re.search(r'\d{4}-\d\d-\d\d',day[:300])[0]
        for h,tr in re.findall(r'data-hour="(\d+)">(.+?)</tr>',day,re.S):
            cols=re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)
            if len(cols)<13 or cols[0].strip()!=h:continue
            def num(k):
                m=re.match(r'\s*([+\-−]?[0-9]+(?:\.\d+)?)',cols[k])
                return float(m[1].replace('−','-')) if m else None
            value={}
            arc=num(4)
            if arc is not None and 0<arc<=30:value['arcsec']=arc
            for field,k,lo,hi in [('jet',7,0,160),('bot',8,0,30),('top',9,0,30),('grad',10,0,10),('temp',11,-90,65),('rh',12,0,100)]:
                v=num(k)
                if field=='jet' and 'm/s' not in cols[k]:continue
                if field=='temp' and '°C' not in cols[k]:continue
                if v is not None and lo<=v<=hi:value[field]=v
            if not any(k in value for k in ['temp','jet','rh']):continue
            t=datetime.fromisoformat(date).replace(hour=int(h),tzinfo=zone)
            if t.utcoffset()!=t.replace(fold=1).utcoffset():continue
            result[str(int(t.timestamp()))]=value
    if not result:raise ValueError('empty')
    return {'values':result,'zone':str(zone),'saved':round(time.time()*1000),'lat':lat,'lon':lon}

class SourceError(Exception):pass

def download(lat,lon):
    url='https://www.meteoblue.com/en/weather/outdoorsports/seeing/'+location(lat,lon)
    try:
        r=subprocess.run(['curl','-q','-sSL','--proto','=https','--max-time','16',
                          '--max-filesize','4000000','--write-out','\\n%{http_code}',url],
                         capture_output=True,timeout=18)
    except subprocess.TimeoutExpired:raise SourceError('timeout')
    if r.returncode:raise SourceError('timeout' if r.returncode==28 else 'network')
    page,_,code=r.stdout.rpartition(b'\n')
    if code!=b'200':raise SourceError('http_'+code.decode('ascii'))
    try:return parse(page.decode(),lat,lon)
    except (ValueError,KeyError,IndexError,TypeError) as e:
        raise SourceError('location' if str(e)=='location' else 'format') from e

def getdata(lat,lon):
    # Only identical requests share a download. Never hold the cache lock during I/O.
    key=(lat,lon)
    with lock:
        if time.time()*1000-cache.get(key,{}).get('saved',0)<1800000:return cache[key]
        task=pending.get(key)
        if task is None:pending[key]=mine=Future()
    if task is not None:return task.result()
    try:
        with slots:d=download(lat,lon)
        with lock:
            if len(cache)>=100:cache.pop(next(iter(cache)))
            cache[key]=d
        mine.set_result(d)
        return d
    except Exception as e:
        mine.set_exception(e)
        raise
    finally:
        with lock:pending.pop(key)

def timer(lat,lon):
    # Reference series for prospective scoring only. Keep the original bands.
    url='https://www.7timer.info/bin/api.pl?lon=%.3f&lat=%.3f&product=astro&output=json'%(lon,lat)
    r=subprocess.run(['curl','-q','-fsSL','--proto','=https','--max-time','7',
                      '--max-filesize','500000',url],capture_output=True,timeout=9)
    if r.returncode:raise SourceError('network')
    raw=json.loads(r.stdout)
    if raw.get('product')!='astro':raise SourceError('format')
    start=int(datetime.strptime(raw['init'],'%Y%m%d%H').replace(tzinfo=ZoneInfo('UTC')).timestamp())
    if not -300<=time.time()-start<86400:raise SourceError('period')
    return {'init':start,'values':{str(start+x['timepoint']*3600):x['seeing'] for x in raw['dataseries']
            if type(x.get('timepoint')) is int and 0<x['timepoint']<=72 and x.get('seeing') in range(1,9)}}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,b,typ='application/json',code=200):
        self.send_response(code)
        self.send_header('Content-Type',typ+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.headers.get('Host')!=base[7:]:return self.send_error(403)
        target=urlsplit(self.path)
        if target.path in ('/','/Seeing.html'):
            return self.send((home/'Seeing.html').read_bytes(),'text/html')
        if target.path=='/validation.csv':return self.send((home/'validation.csv').read_bytes(),'text/csv')
        if target.path=='/status':return self.send(b'{"seeing":6}')
        if target.path not in ('/meteoblue','/timer') or self.headers.get('X-Seeing')!='1':return self.send_error(404)
        try:
            q=parse_qs(target.query)
            lat,lon=[float(q[k][0]) for k in ['lat','lon']]
            if not (-90<=lat<=90 and -180<=lon<=180):raise ValueError()
        except (ValueError,KeyError,IndexError):
            return self.send(b'{"error":"coordinates"}',code=400)
        try:
            d=timer(lat,lon) if target.path=='/timer' else getdata(lat,lon)
        except SourceError as e:
            return self.send(json.dumps({'error':str(e)}).encode(),code=502)
        except Exception:
            return self.send(b'{"error":"service"}',code=502)
        self.send(json.dumps(d).encode())

def activated_socket():
    """Take the listening socket already bound by the user launch agent."""
    libc=ctypes.CDLL(None)
    fds=ctypes.POINTER(ctypes.c_int)()
    count=ctypes.c_size_t()
    activate=libc.launch_activate_socket
    activate.argtypes=[ctypes.c_char_p,ctypes.POINTER(type(fds)),ctypes.POINTER(ctypes.c_size_t)]
    error=activate(b'Forecast',ctypes.byref(fds),ctypes.byref(count))
    if error:raise OSError(error,os.strerror(error))
    try:
        if count.value!=1:raise RuntimeError('Expected one IPv4 listener')
        listener=socket.socket(fileno=fds[0])
    finally:
        libc.free.argtypes=[ctypes.c_void_p]
        libc.free.restype=None
        libc.free(fds)
    if listener.getsockname()!=(host,port):raise RuntimeError('Unexpected listener address')
    return listener

class BatchServer(ThreadingHTTPServer):
    # Keep accepting parallel site requests while any download is in flight.
    # launchd retains its copy of the listener between batches.
    daemon_threads=False
    timeout=1
    def __init__(self,listener):
        super().__init__((host,port),Handler,bind_and_activate=False)
        self.socket.close()
        self.socket=listener
        self.active=set()
        self.guard=threading.Lock()
        self.last_done=time.monotonic()

    def get_request(self):
        conn,addr=super().get_request()
        conn.settimeout(5)
        with self.guard:self.active.add(conn)
        return conn,addr

    def shutdown_request(self,conn):
        try:super().shutdown_request(conn)
        finally:
            with self.guard:
                self.active.discard(conn)
                self.last_done=time.monotonic()

    def run(self):
        while True:
            self.handle_request()
            with self.guard:
                if not self.active and time.monotonic()-self.last_done>=self.timeout:
                    return

if __name__=='__main__':
    if sys.argv[1:]==['--launchd']:
        with BatchServer(activated_socket()) as server:
            server.run()
    elif len(sys.argv)==1:
        with ThreadingHTTPServer((host,port),Handler) as server:
            print('Open '+base+'/ in your browser. Press Ctrl+C to stop.')
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    else:
        sys.exit('Usage: python3 Seeing-service.py [--launchd]')
