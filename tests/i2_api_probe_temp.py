from urllib.request import Request, urlopen
from urllib.error import HTTPError
for url in ['https://secopendata.sec.or.th/', 'https://secopendata.sec.or.th/datasets', 'https://marketplace.set.or.th/api/public/news/IR?stockSymbol=BJC%2CMINT', 'https://weblink.set.or.th/dat/news/202611/0128NWS121120261239213240E.pdf', 'https://weblink.set.or.th/dat/news/202605/0002NWS130520261709391480E.pdf']:
 try:
  with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)'}),timeout=25) as r:
   print('API_PROBE', url, 'HTTP',r.status,'type',r.headers.get('Content-Type'),'prefix',repr(r.read(5)),flush=True)
 except HTTPError as e: print('API_PROBE',url,'HTTP',e.code,flush=True)
 except Exception as e: print('API_PROBE',url,type(e).__name__,flush=True)
