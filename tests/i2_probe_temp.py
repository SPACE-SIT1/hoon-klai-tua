from urllib.request import Request, urlopen
from urllib.error import HTTPError
urls = [
 'https://www.minor.com/en/investor-relations/ir-home',
 'https://www.minor.com/en/investor-relations/downloads/yearly-report',
 'https://www.set.or.th/api/set/news/search?symbol=BJC&lang=en',
 'https://weblink.set.or.th/dat/news/202605/0002NWS130520261709391480E.pdf',
 'https://investor.bjc.co.th/en/downloads/one-reports',
]
for url in urls:
 try:
  with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)','Accept':'text/html'}), timeout=30) as r:
   print('I2PROBE', url, r.status, r.geturl(), r.headers.get('content-type'),len(r.read(3000000)),flush=True)
 except HTTPError as e: print('I2PROBE',url,'HTTP',e.code,flush=True)
 except Exception as e: print('I2PROBE',url,type(e).__name__,str(e)[:100],flush=True)
