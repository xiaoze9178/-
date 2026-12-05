"""Temporary loopback-only demo. Never exposes the documented demo accounts publicly."""
import os
import sys
import threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from run import app
from waitress import create_server

if os.environ.get('HOST','127.0.0.1') != '127.0.0.1':
    raise SystemExit('Temporary demo must bind to loopback.')
server=create_server(app,host='127.0.0.1',port=int(os.environ.get('PORT','5188')),
                     threads=int(os.environ.get('WAITRESS_THREADS','2')))
def expire():
    server.close()
    os._exit(0)
timer=threading.Timer(int(os.environ.get('DEMO_MAX_SECONDS','1800')),expire)
timer.daemon=True
timer.start()
print('Private cloud demo ready on loopback; automatic expiry enabled.',flush=True)
try:
    server.run()
finally:
    timer.cancel()
    server.close()
