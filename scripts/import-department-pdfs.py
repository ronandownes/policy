"""Download the explicitly listed Department PDFs. Run locally in a clean clone, then review and commit the files. Never overwrite an existing archived PDF."""
import json, hashlib, urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'documents/manifest.json').read_text(encoding='utf-8'))
for item in manifest:
    dest=root/item['file']
    if dest.exists():
        print('EXISTS',item['file']); continue
    if not item['url'].startswith(('https://assets.gov.ie/','https://oide.ie/wp-content/uploads/')):
        print('SKIP unapproved domain',item['url']); continue
    try:
        req=urllib.request.Request(item['url'],headers={'User-Agent':'WellConnected-Education-Reference/1.0'})
        with urllib.request.urlopen(req,timeout=60) as response:
            if not response.geturl().startswith(('https://assets.gov.ie/','https://oide.ie/wp-content/uploads/')):
                raise ValueError('Unexpected redirect')
            data=response.read(50_000_001)
        if len(data)>50_000_000 or not data.startswith(b'%PDF-'):
            raise ValueError('Not a valid PDF or exceeds size limit')
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
        print('DOWNLOADED',item['file'],hashlib.sha256(data).hexdigest())
    except Exception as exc:
        print('FAILED',item['file'],exc)
