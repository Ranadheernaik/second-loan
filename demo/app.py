"""Live demo on your own computer: python demo/app.py, then open http://localhost:8000. Standard library only."""
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from run import decide
from second_loan.policy import ladder
from second_loan.risk import default_chance, facts

PAGE = (Path(__file__).resolve().parent / 'page.html').read_text(encoding='utf-8')


class H(BaseHTTPRequestHandler):
    def send(self, body, kind):
        body = body.encode('utf-8')
        self.send_response(200); self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        self.send(PAGE, 'text/html')

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        amount, tenure, en, hi = decide(b)
        f = facts(b)
        self.send(json.dumps(dict(amount=amount, tenure=tenure, en=en, hi=hi, ladder=ladder(f), ask=f['ask'],
                                  risk=default_chance(f, f['last']))), 'application/json')

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    print('Open http://localhost:8000')
    HTTPServer(('127.0.0.1', 8000), H).serve_forever()
