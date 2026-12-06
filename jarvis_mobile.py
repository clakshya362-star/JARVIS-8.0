"""Opt-in mobile dashboard, intended for a trusted private network."""
import secrets, threading, ipaddress, queue
from tkinter import simpledialog, messagebox
from flask import Flask, request, render_template_string, abort
from werkzeug.serving import make_server

server = None
pending = queue.Queue(maxsize=4)
PAGE = '''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>JARVIS Mobile</title><style>body{background:#030912;color:#b7f5ff;font:18px system-ui;max-width:600px;margin:30px auto;padding:20px}h1{color:#38dfff}input,button,textarea{font:inherit;padding:12px;margin:8px 0;box-sizing:border-box;width:100%}button{background:#12445b;color:white;border:1px solid cyan}pre{white-space:pre-wrap}</style><h1>J.A.R.V.I.S. MOBILE</h1><p>Private network dashboard</p><pre>{{ result }}</pre><form method="post"><input name="key" type="password" placeholder="Session password" required><button name="action" value="status">System status</button><textarea name="question" maxlength="1000" placeholder="Ask local AI"></textarea><button name="action" value="ask">Ask AI (laptop approval)</button></form>'''

def build_app(key):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 8192
    @app.after_request
    def headers(r):
        r.headers['Cache-Control']='no-store'
        r.headers['X-Frame-Options']='DENY'
        r.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
        return r
    @app.route('/', methods=['GET','POST'])
    def home():
        result='Enter your session password.'
        if request.method=='POST':
            if not secrets.compare_digest(request.form.get('key','').encode(),key.encode()): abort(403)
            action=request.form.get('action')
            if action=='status':
                import psutil
                b=psutil.sensors_battery()
                result=f'CPU: {psutil.cpu_percent()}%\nRAM: {psutil.virtual_memory().percent}%\nBattery: {b.percent if b else "N/A"}'
            elif action=='ask':
                q=request.form.get('question','').strip()
                if not q or len(q)>1000: abort(400)
                try: pending.put_nowait(q)
                except queue.Full: abort(429)
                result='Request queued for laptop approval. Answer appears on laptop.'
            else: abort(400)
        return render_template_string(PAGE,result=result)
    return app

def stop():
    global server
    if server is not None:
        server.shutdown(); server.server_close(); server=None
    while True:
        try: pending.get_nowait()
        except queue.Empty: break

def command(text,speak):
    global server
    if text=='mobile status': speak('Mobile dashboard '+('running' if server else 'off')); return True
    if text=='mobile off': stop(); speak('Mobile dashboard stopped.'); return True
    if text!='mobile on': return False
    if server: speak('Mobile dashboard already running.'); return True
    if not messagebox.askyesno('Mobile dashboard','Use only your own trusted private network. HTTP is not encrypted. Start dashboard?'): return True
    host=simpledialog.askstring('Private network','Enter laptop IPv4 address from ipconfig:')
    if not host: return True
    addr=ipaddress.IPv4Address(host)
    if not any(addr in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')): raise ValueError('Private IPv4 address required.')
    key=secrets.token_urlsafe(24)
    server=make_server(host,8765,build_app(key),threaded=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    messagebox.showinfo('Mobile connection',f'Open http://{host}:8765 on your phone.\nSession password: {key}\nDo not share it.')
    speak('Mobile dashboard started.'); return True

def poll(start_ai):
    try: q=pending.get_nowait()
    except queue.Empty: return
    if server and messagebox.askyesno('Mobile AI request',q+'\n\nSend to local AI?'):
        start_ai(q)
