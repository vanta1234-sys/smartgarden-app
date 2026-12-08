# Read / replace the cut-hint files of the server TTS cache. The cache lives at an ABSOLUTE FTP path (/video-jobs/_tts-cache/), which ops/ftp_put.cjs cannot reach (it prefixes /httpdocs/).
# usage (cwd = repo root, needs .env.deploy):
#   python hints_ftp.py get    <runFolder> <sha1> [<sha1> ...]   compares the server hint with <runFolder>/prep/narration_work/<sha1>.cuts.json
#   python hints_ftp.py put    <runFolder> <sha1> [<sha1> ...]   uploads <runFolder>/hint_new/<sha1>.cuts.json  (write it as {"cuts":[...],"checked":true})
#   python hints_ftp.py verify <runFolder> <sha1> [<sha1> ...]   downloads again and compares with hint_new
import ftplib, re, sys
mode, S, hs = sys.argv[1], sys.argv[2], sys.argv[3:]
env = {}
for l in open('.env.deploy', encoding='utf-8'):
    m = re.match(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$', l)
    if m and not l.strip().startswith('#'): env[m.group(1)] = m.group(2).strip('"\'')
def conn():
    f = ftplib.FTP(); f.connect('185.29.24.7', 21, timeout=60); f.login(env['FTP_USER'], env['FTP_PASSWORD']); return f
for h in hs:
    f = conn()
    try:
        remote = '/video-jobs/_tts-cache/' + h + '.cuts.json'
        new = S + '/hint_new/' + h + '.cuts.json'
        if mode in ('get', 'verify'):
            data = []; f.retrbinary('RETR ' + remote, data.append); got = b''.join(data)
            ref = open(S + '/prep/narration_work/' + h + '.cuts.json', 'rb').read() if mode == 'get' else open(new, 'rb').read()
            print(h[:10], 'server:', got.decode(), '| equals', 'local original' if mode == 'get' else 'new file', ':', got == ref)
        elif mode == 'put':
            with open(new, 'rb') as fh: f.storbinary('STOR ' + remote, fh)
            print(h[:10], 'uploaded', open(new).read())
    finally:
        try: f.quit()
        except Exception: pass
