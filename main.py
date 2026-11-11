import os, socket, secrets, threading, webbrowser, json, time, sqlite3
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import uvicorn, qrcode
ROOT=Path(__file__).parent; PORT=int(os.getenv('DREAMVERSE_PORT','8000')); ROOM=secrets.token_urlsafe(5)
clients={}; people={}; posts=[]; game={'active':False,'kind':'','prompt':'','ends_at':0,'votes':{}}
def dbinit():
 with sqlite3.connect(ROOT/'dreamverse.db') as c:
  c.execute('CREATE TABLE IF NOT EXISTS participants(id TEXT PRIMARY KEY,name TEXT,joined_at TEXT DEFAULT CURRENT_TIMESTAMP)')
  c.execute('CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,participant_id TEXT,kind TEXT,content TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
def ip():
 s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
 try:s.connect(('1.1.1.1',80)); return s.getsockname()[0]
 except:return '127.0.0.1'
 finally:s.close()
async def broadcast(obj):
 msg=json.dumps(obj,ensure_ascii=False)
 for k,w in list(clients.items()):
  try: await w.send_text(msg)
  except: clients.pop(k,None); people.get(k,{}).update(online=False)
def state():return {'type':'state','participants':list(people.values()),'submissions':posts[-80:],'game':game}
@asynccontextmanager
async def lifespan(app):dbinit();yield
app=FastAPI(lifespan=lifespan); (ROOT/'static').mkdir(exist_ok=True);app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.get('/',response_class=HTMLResponse)
async def home():return (ROOT/'templates/dashboard.html').read_text(encoding='utf8')
@app.get('/join',response_class=HTMLResponse)
async def join():return (ROOT/'templates/phone.html').read_text(encoding='utf8')
@app.get('/api/info')
async def info():return {'room':ROOM,'join_url':f'http://{ip()}:{PORT}/join?room={ROOM}'}
@app.get('/api/state')
async def getstate():return state()
@app.websocket('/ws')
async def wsock(ws:WebSocket):
 await ws.accept(); pid=None
 try:
  while True:
   d=json.loads(await ws.receive_text()); typ=d.get('type')
   if typ=='join':
    if d.get('room')!=ROOM: await ws.send_json({'type':'error','message':'رمز الغرفة غير صحيح؛ امسح QR الحالي.'});continue
    if len(clients)>=10:await ws.send_json({'type':'error','message':'اكتملت الغرفة (10 مشاركين).'});continue
    pid=secrets.token_urlsafe(7); name=(str(d.get('name','مشارك')).strip()[:24] or 'مشارك');people[pid]={'id':pid,'name':name,'online':True,'points':0};clients[pid]=ws
    with sqlite3.connect(ROOT/'dreamverse.db') as c:c.execute('INSERT INTO participants(id,name) VALUES(?,?)',(pid,name))
    await ws.send_json({'type':'joined','id':pid,'name':name});await broadcast(state())
   elif pid and pid in people and typ in ('text','drawing','audio','sticker'):
    item={'id':secrets.token_hex(4),'participant_id':pid,'name':people[pid]['name'],'kind':typ,'content':d.get('content',''),'created':time.time()};posts.append(item);posts[:]=posts[-100:]
    with sqlite3.connect(ROOT/'dreamverse.db') as c:c.execute('INSERT INTO events(participant_id,kind,content) VALUES(?,?,?)',(pid,typ,str(item['content'])[:2000]))
    await broadcast({'type':'submission','item':item})
   elif pid and typ=='vote' and game['active'] and d.get('target') in people and d['target']!=pid:
    game['votes'][pid]=d['target']; target=d['target'];people[target]['points']+=1;await broadcast(state())
   elif typ=='ping':await ws.send_json({'type':'pong'})
 except (WebSocketDisconnect,Exception):pass
 finally:
  if pid:clients.pop(pid,None);people.get(pid,{}).update(online=False);await broadcast(state())
@app.post('/api/game/start')
async def start(d:dict):
 game.update(active=True,kind=str(d.get('kind','تحدي الرسم'))[:40],prompt=str(d.get('prompt','أبدعوا!'))[:150],ends_at=time.time()+max(30,min(600,int(d.get('seconds',120)))),votes={});await broadcast(state());return {'ok':True}
@app.post('/api/game/stop')
async def stop():game['active']=False;await broadcast(state());return {'ok':True}
def main():
 os.chdir(ROOT);url=f'http://{ip()}:{PORT}/join?room={ROOM}';qrcode.make(url).save(ROOT/'static/join.png')
 print('\nDREAMVERSE | عالم الخيال والإبداع التفاعلي');print('لوحة الكمبيوتر: http://127.0.0.1:'+str(PORT));print('رابط الهاتف المحلي:',url);print('للاتصال من خارج Wi-Fi اقرأ README_AR.md');threading.Timer(1.1,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}')).start();uvicorn.run(app,host='0.0.0.0',port=PORT)
if __name__=='__main__':main()
