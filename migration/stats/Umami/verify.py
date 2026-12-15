from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge',args=['--host-resolver-rules=MAP studio.example.com 127.0.0.1:19080','--no-proxy-server'])
    t=b.new_page(user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36')
    events=[]
    def record(r):
        if '/_studio/collect/' in r.url:
            events.append((r.url.split('/collect/')[1],r.status))
    t.on('response',record)
    t.goto('http://studio.example.com/',wait_until='domcontentloaded')
    t.wait_for_selector('nav [data-app="0"]')
    for k in ['0','1','2','4','home']:
        t.locator('nav [data-app="'+k+'"]').click()
        t.wait_for_timeout(700)
    for _ in range(100):
        if len(events)>=11: break
        t.wait_for_timeout(150)
    print(events)
    assert len(events)==11 and all(200<=code<300 for _,code in events)
    b.close()
