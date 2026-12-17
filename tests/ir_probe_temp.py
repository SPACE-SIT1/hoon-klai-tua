from urllib.request import Request, urlopen
from urllib.parse import urlparse
from poc.document_discovery import pdf_links
urls = ["https://investor.bjc.co.th/en/downloads/one-reports", "https://www.osotspa.com/en/investor-relations/resource-center", "https://market.sec.or.th/public/idisc/en/FinancialReport/R562-0000000817"]
for url in urls:
    try:
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)"}), timeout=25) as response:
            html = response.read(3000001).decode("utf-8", "replace")
            src = {"url":url,"allowed_hosts":["investor.bjc.co.th","bjc.listedcompany.com","www.osotspa.com","hub.optiwise.io","market.sec.or.th"]}
            links = pdf_links(html, src)
            print("PROBE",url,"status",response.status,"final",response.url,"bytes",len(html),"candidates",len(links),"sample",links[:2], flush=True)
    except Exception as error:
        print("PROBE",url,type(error).__name__,str(error)[:200], flush=True)
