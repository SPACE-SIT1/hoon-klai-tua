import json
from pathlib import Path
sources = [
    {'id':'bjc-known-2025','company':'bjc','url':'https://bjc.listedcompany.com/misc/one-report/20260403-bjc-one-report2025-en.pdf','permission':'approved','kind':'fixed_pdf'},
    {'id':'osp-resources-trial','company':'osp','url':'https://www.osotspa.com/en/investor-relations/resource-center','allowed_hosts':['www.osotspa.com'],'viewer_hosts':['www.osotspa.com','hub.optiwise.io'],'permission':'approved','kind':'reports'},
]
Path('/tmp/i2-verify-sources.json').write_text(json.dumps(sources))
