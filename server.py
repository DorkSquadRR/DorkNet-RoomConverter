"""The converter as a small web service, for the admin page "Import rooms".

  POST /convert[?history=1]   body: a zip with ONE room   ->  the converted zip, with conversion.json in it
  GET  /healthz               ->  ok

conversion.json: {"problems": n, "lines": ["what was changed and what was lost", ...]}
An error is a JSON answer: {"error": "..."} with 400 (not a room), 413 (too big) or 500.
It has no login: keep it on the private network of the containers and never publish the port.
Every room runs in a process of its own, so a broken one can't take the service down."""
import http.server,json,os,re,shutil,subprocess,sys,tempfile,threading,zipfile
HERE=os.path.dirname(os.path.abspath(__file__)); PORT=int(os.environ.get('PORT','8090')); MAX=int(os.environ.get('MAX_MB','8000'))<<20
LIMIT=int(os.environ.get('TIMEOUT_S','1200')); BUSY=threading.BoundedSemaphore(int(os.environ.get('PARALLEL','1')))
def safe(z,to):
    """unpack, refusing names that leave the folder and zips that blow up"""
    if sum(i.file_size for i in z.infolist())>4*MAX: raise ValueError('the zip unpacks to too much')
    for i in z.infolist():
        n=i.filename.replace('\\','/')
        if n.startswith('/') or ':' in n or '..' in n.split('/'): raise ValueError('bad name in the zip')
    z.extractall(to)
class H(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'; timeout=300
    def say(s,code,body,kind='application/json'):
        s.send_response(code); s.send_header('Content-Type',kind); s.send_header('Content-Length',str(len(body))); s.send_header('Connection','close'); s.end_headers(); s.wfile.write(body); s.close_connection=True
    def fail(s,code,why): s.say(code,json.dumps({'error':why}).encode())
    def do_GET(s): s.say(200,b'ok','text/plain') if s.path=='/healthz' else s.fail(404,'not found')
    def chunks(s):
        """the body, with or without a Content-Length"""
        if 'chunked' in (s.headers.get('Transfer-Encoding') or '').lower():
            while True:
                n=int(s.rfile.readline(100).split(b';')[0],16)
                if not n: s.rfile.readline(100); return
                while n:
                    b=s.rfile.read(min(n,1<<20))
                    if not b: raise ValueError('the upload was cut off')
                    n-=len(b); yield b
                s.rfile.readline(10)
        n=int(s.headers.get('Content-Length') or 0)
        while n:
            b=s.rfile.read(min(n,1<<20))
            if not b: raise ValueError('the upload was cut off')
            n-=len(b); yield b
    def do_POST(s):
        if s.path.split('?')[0]!='/convert': return s.fail(404,'not found')
        with tempfile.TemporaryDirectory(prefix='convert-') as T:
            try:
                got=0
                with open(T+'/in.zip','wb') as f:
                    for b in s.chunks():
                        got+=len(b)
                        if got>MAX: return s.fail(413,'too big')
                        f.write(b)
                with zipfile.ZipFile(T+'/in.zip') as z: safe(z,T+'/in')
            except (ValueError,zipfile.BadZipFile,OSError) as e: return s.fail(400,str(e) or 'not a zip')
            os.remove(T+'/in.zip')
            with BUSY:
                try: p=subprocess.run([sys.executable,HERE+'/convert.py',T+'/in','-o',T+'/out']+(['--history'] if re.search(r'[?&]history=1',s.path) else []),capture_output=True,text=True,timeout=LIMIT)
                except subprocess.TimeoutExpired: return s.fail(500,'the conversion took too long')
            L=[f for f in (os.listdir(T+'/out') if os.path.isdir(T+'/out') else []) if f.endswith('.zip')]
            if len(L)!=1:
                print(p.stdout[-2000:],p.stderr[-2000:],flush=True)
                return s.fail(400 if 'no room found' in p.stderr or len(L)>1 else 500,'one room per zip, found %d'%len(L) if len(L)>1 else (p.stderr or p.stdout).strip().split('\n')[-1][:300] or 'the conversion failed')
            out=T+'/out/'+L[0]; lines=open(out[:-4]+'.txt',encoding='utf-8').read().strip().split('\n')
            with zipfile.ZipFile(out,'a') as z: z.writestr('conversion.json',json.dumps({'problems':p.returncode,'lines':lines}))
            s.send_response(200); s.send_header('Content-Type','application/zip'); s.send_header('Content-Length',str(os.path.getsize(out))); s.send_header('Connection','close'); s.end_headers(); s.close_connection=True
            with open(out,'rb') as f: shutil.copyfileobj(f,s.wfile,1<<20)
NEEDED=('chips.json','client2023.binpb','glass.json','modern.binpb','reftypes.pkl','shaders.pkl','swap.json','templates.pkl','typenames.json')
if __name__=='__main__':
    DATA=os.environ.get('CONVERTER_DATA') or HERE+'/data'; missing=[n for n in NEEDED if not os.access(DATA+'/'+n,os.R_OK)]
    if missing: sys.exit('these files are missing or not readable in %s: %s'%(DATA,', '.join(missing)))
    print('room converter on port %d'%PORT,flush=True); http.server.ThreadingHTTPServer(('0.0.0.0',PORT),H).serve_forever()
