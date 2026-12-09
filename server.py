"""MvStudios local backend. Python 3.10+, standard library only."""
import os, json, sqlite3, secrets, time, hashlib, hmac, re, base64, binascii, mimetypes
from pathlib import Path
from datetime import date
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import unquote, urlsplit
ROOT = Path(__file__).resolve().parent
for line in ((ROOT / '.env').read_text() if (ROOT / '.env').is_file() else '').splitlines():
    if line and not line.startswith('#') and '=' in line:
        k,v = line.split('=',1); os.environ.setdefault(k,v)
os.environ.setdefault('ADMIN_USERNAME', 'admin')
if not os.environ.get('ADMIN_PASSWORD'):
    raise RuntimeError('Set a non-empty ADMIN_PASSWORD environment variable or add it to .env.')
USER=os.environ['ADMIN_USERNAME']; PASSWORD=os.environ['ADMIN_PASSWORD']
SALT=secrets.token_bytes(32)
HASH=hashlib.pbkdf2_hmac('sha256',PASSWORD.encode(),SALT,200000)
sessions={}; attempts={}
DB=ROOT/'data'/'mvstudios.sqlite3'; DB.parent.mkdir(exist_ok=True)
legacy_db=ROOT/'data'/'luma.sqlite3'
if not DB.exists() and legacy_db.exists():
    legacy_db.replace(DB)
with sqlite3.connect(DB) as db:
    db.execute('CREATE TABLE IF NOT EXISTS bookings (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS category_images (category TEXT PRIMARY KEY, filename TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS category_image_history (id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL, filename TEXT NOT NULL, caption TEXT NOT NULL DEFAULT \'\', focus INTEGER NOT NULL DEFAULT 35, UNIQUE(category,filename))')
    history_columns={row[1] for row in db.execute('PRAGMA table_info(category_image_history)')}
    if 'caption' not in history_columns:
        db.execute("ALTER TABLE category_image_history ADD COLUMN caption TEXT NOT NULL DEFAULT ''")
    if 'focus' not in history_columns:
        db.execute('ALTER TABLE category_image_history ADD COLUMN focus INTEGER NOT NULL DEFAULT 35')
    db.execute('INSERT OR IGNORE INTO category_image_history (category,filename) SELECT category,filename FROM category_images')
def connect(): return sqlite3.connect(DB)
DEFAULT_IMAGES={'portrait':'02.jpg','editorial':'03.jpg','brand':'04.jpg'}
IMAGE_CATEGORIES=set(DEFAULT_IMAGES)
MAX_CATEGORY_IMAGES=5
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): pass
    def reply(self,code,data,cookie=None):
        body=json.dumps(data).encode(); self.send_response(code)
        self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        if cookie: self.send_header('Set-Cookie',cookie)
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def auth(self):
        c=SimpleCookie();c.load(self.headers.get('Cookie',''))
        token=c['mvstudios_session'].value if 'mvstudios_session' in c else ''
        return sessions.get(token,0)>time.time()
    def origin_allowed(self):
        origin=self.headers.get('Origin')
        if not origin:return True
        scheme=self.headers.get('X-Forwarded-Proto','http').split(',')[0].strip().lower()
        host=self.headers.get('X-Forwarded-Host',self.headers.get('Host','')).split(',')[0].strip()
        return origin==scheme+'://'+host
    def secure_cookie(self):
        return '; Secure' if self.headers.get('X-Forwarded-Proto','').split(',')[0].strip().lower()=='https' else ''
    def do_GET(self):
        if self.path=='/api/images':
            images={key:'/'+filename for key,filename in DEFAULT_IMAGES.items()}
            history={key:[] for key in DEFAULT_IMAGES}
            with connect() as db:
                for category,filename,caption,focus in db.execute('SELECT category,filename,caption,focus FROM category_image_history ORDER BY id DESC'):
                    source='/'+filename if filename in DEFAULT_IMAGES.values() else '/uploads/'+filename
                    history[category].append({'src':source,'caption':caption,'focus':focus})
                for category,filename in db.execute('SELECT category,filename FROM category_images'):
                    images[category]='/uploads/'+filename
                for category,filenames in history.items():
                    if filenames:images[category]=filenames[0]['src']
            return self.reply(200,{**images,'history':history})
        if self.path=='/api/bookings':
            if not self.auth():return self.reply(401,{'error':'Please sign in.'})
            with connect() as db: rows=db.execute('SELECT payload FROM bookings ORDER BY rowid DESC').fetchall()
            return self.reply(200,[json.loads(r[0]) for r in rows])
        self.serve_public_file()
    def serve_public_file(self):
        public=(ROOT/'public').resolve()
        relative=unquote(urlsplit(self.path).path).lstrip('/')
        if not relative:relative='index.html'
        if any(part.startswith('.') for part in Path(relative).parts):
            return self.reply(404,{'error':'Not found'})
        target=(public/relative).resolve()
        try:target.relative_to(public)
        except ValueError:return self.reply(404,{'error':'Not found'})
        if not target.is_file():return self.reply(404,{'error':'Not found'})
        body=target.read_bytes();self.send_response(200)
        content_type=mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
        if target.suffix.lower() in ('.html','.css','.js','.svg'):content_type+='; charset=utf-8'
        self.send_header('Content-Type',content_type)
        self.send_header('Cache-Control','no-cache')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_POST(self):
        if self.path.startswith('/api/images/'):return self.upload_image()
        self.mutate()
    def do_PATCH(self): self.mutate()
    def do_DELETE(self): self.mutate()
    def upload_image(self):
        if not self.origin_allowed():return self.reply(403,{'error':'Origin rejected'})
        if not self.auth():return self.reply(401,{'error':'Please sign in.'})
        category=urlsplit(self.path).path.rsplit('/',1)[-1]
        if category not in IMAGE_CATEGORIES:return self.reply(404,{'error':'Unknown image category'})
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.reply(415,{'error':'JSON required'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=12*1024*1024:raise ValueError()
            body=json.loads(self.rfile.read(length))
            if not isinstance(body,dict) or not isinstance(body.get('image'),str):raise ValueError()
            caption=body.get('caption')
            focus=body.get('focus',35)
            if not isinstance(caption,str) or not caption.strip() or len(caption.strip())>120:raise ValueError()
            if type(focus) is not int or not 10<=focus<=75:raise ValueError()
            match=re.fullmatch(r'data:image/(?:jpeg|png|webp);base64,([A-Za-z0-9+/=]+)',body['image'])
            if not match:raise ValueError()
            image=base64.b64decode(match.group(1),validate=True)
            if not 0<len(image)<=8*1024*1024:raise ValueError()
        except (ValueError,TypeError,binascii.Error,json.JSONDecodeError,UnicodeDecodeError):
            return self.reply(400,{'error':'Add a caption up to 120 characters, choose a focal position, and select a valid image up to 8 MB'})
        if image.startswith(b'\xff\xd8\xff'):extension='.jpg'
        elif image.startswith(b'\x89PNG\r\n\x1a\n'):extension='.png'
        elif len(image)>=12 and image[:4]==b'RIFF' and image[8:12]==b'WEBP':extension='.webp'
        else:return self.reply(400,{'error':'The uploaded file is not a supported image'})
        uploads=ROOT/'public'/'uploads';uploads.mkdir(exist_ok=True)
        filename=secrets.token_hex(16)+extension
        (uploads/filename).write_bytes(image)
        evicted=[]
        with connect() as db:
            old=db.execute('SELECT filename FROM category_images WHERE category=?',(category,)).fetchone()
            previous=old[0] if old else DEFAULT_IMAGES[category]
            db.execute('INSERT OR IGNORE INTO category_image_history (category,filename) VALUES (?,?)',(category,previous))
            db.execute('INSERT INTO category_image_history (category,filename,caption,focus) VALUES (?,?,?,?)',(category,filename,caption.strip(),focus))
            db.execute('INSERT INTO category_images VALUES (?,?) ON CONFLICT(category) DO UPDATE SET filename=excluded.filename',(category,filename))
            obsolete=db.execute('SELECT id,filename FROM category_image_history WHERE category=? ORDER BY id DESC LIMIT -1 OFFSET ?',(category,MAX_CATEGORY_IMAGES)).fetchall()
            if obsolete:
                db.executemany('DELETE FROM category_image_history WHERE id=?',((row[0],) for row in obsolete))
                evicted=[row[1] for row in obsolete]
        for removed in evicted:
            if removed not in DEFAULT_IMAGES.values() and Path(removed).name==removed:
                try:(uploads/removed).unlink()
                except FileNotFoundError:pass
        return self.reply(200,{'ok':True,'src':'/uploads/'+filename,'caption':caption.strip(),'focus':focus})
    def mutate(self):
        # JSON-only mutations and same-origin checks prevent cross-site form submissions.
        if not self.origin_allowed():return self.reply(403,{'error':'Origin rejected'})
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.reply(415,{'error':'JSON required'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=12000: raise ValueError()
            body=json.loads(self.rfile.read(length))
            if not isinstance(body,dict):raise ValueError()
        except (ValueError, json.JSONDecodeError):return self.reply(400,{'error':'Invalid request'})
        if self.path=='/api/login' and self.command=='POST':
            ip=self.client_address[0];now=time.time();recent=[t for t in attempts.get(ip,[]) if now-t<300];attempts[ip]=recent
            if len(recent)>=10:return self.reply(429,{'error':'Too many attempts. Wait five minutes.'})
            recent.append(now)
            valid=hmac.compare_digest(str(body.get('username','')),USER) and hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',str(body.get('password','')).encode(),SALT,200000),HASH)
            if not valid:return self.reply(401,{'error':'Invalid credentials'})
            token=secrets.token_urlsafe(32);sessions[token]=now+28800;attempts[ip]=[]
            return self.reply(200,{'ok':True},'mvstudios_session='+token+'; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'+self.secure_cookie())
        if self.path=='/api/logout' and self.command=='POST':
            c=SimpleCookie();c.load(self.headers.get('Cookie',''))
            if 'mvstudios_session' in c:sessions.pop(c['mvstudios_session'].value,None)
            return self.reply(200,{'ok':True},'mvstudios_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'+self.secure_cookie())
        if self.path=='/api/bookings' and self.command=='POST':
            fields={'name':100,'email':254,'service':100,'date':10,'time':5,'notes':1500}
            if any(not isinstance(body.get(k),str) or len(body[k])>n for k,n in fields.items()):return self.reply(400,{'error':'Invalid booking fields'})
            if not body['name'].strip() or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',body['email']):return self.reply(400,{'error':'Name and valid email required'})
            try:
                if date.fromisoformat(body['date'])<date.today():raise ValueError()
            except ValueError:return self.reply(400,{'error':'Choose today or a future date'})
            if body['service'] not in ['The Essential','The Signature','The Campaign'] or body['time'] not in ['09:00','11:00','14:00','16:00']:return self.reply(400,{'error':'Invalid session or time'})
            item={k:body[k].strip() for k in fields};item.update(id=secrets.token_hex(16),status='Requested')
            with connect() as db:db.execute('INSERT INTO bookings VALUES (?,?)',(item['id'],json.dumps(item)))
            return self.reply(201,{'ok':True,'id':item['id']})
        if self.path.startswith('/api/bookings/'):
            if not self.auth():return self.reply(401,{'error':'Please sign in'})
            ident=self.path.rsplit('/',1)[1]
            with connect() as db:
                row=db.execute('SELECT payload FROM bookings WHERE id=?',(ident,)).fetchone()
                if not row:return self.reply(404,{'error':'Booking not found'})
                if self.command=='DELETE':db.execute('DELETE FROM bookings WHERE id=?',(ident,))
                elif self.command=='PATCH':
                    if body.get('status') not in ['Requested','Confirmed','Cancelled']:return self.reply(400,{'error':'Invalid status'})
                    item=json.loads(row[0]);item['status']=body['status'];db.execute('UPDATE bookings SET payload=? WHERE id=?',(json.dumps(item),ident))
                else:return self.reply(405,{'error':'Method not allowed'})
            return self.reply(200,{'ok':True})
        self.reply(404,{'error':'Not found'})
if __name__=='__main__':
    port=int(os.environ.get('PORT','8000'))
    host=os.environ.get('HOST','127.0.0.1')
    print(f'MvStudios running on {host}:{port} (Ctrl+C to stop)',flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()
