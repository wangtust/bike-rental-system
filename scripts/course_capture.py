"""Actual browser page screenshots + clearly labeled rendering of real experiment logs."""
import html
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from course_common import ROOT,OUT
FIG=ROOT/'report'/'figures';FIG.mkdir(exist_ok=True)

def main():
    errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto('http://127.0.0.1:3001',wait_until='networkidle')
        page.get_by_role('button',name='进入管理平台',exact=False).click()
        page.get_by_role('button',name='数据总览',exact=True).wait_for(timeout=60000)
        page.get_by_text('注册用户',exact=True).wait_for(timeout=60000)
        page.wait_for_function("!document.querySelector('.spin')")
        page.screenshot(path=str(FIG/'dashboard.png'),full_page=True)
        page.get_by_role('button',name='租赁管理',exact=False).click()
        page.get_by_role('heading',name='租赁管理',exact=True).wait_for()
        page.screenshot(path=str(FIG/'rentals.png'),full_page=False)
        page.get_by_role('button',name='数据库实验室',exact=False).click()
        page.screenshot(path=str(FIG/'lab.png'),full_page=True)
        page.goto('http://127.0.0.1:8000/docs',wait_until='networkidle')
        page.screenshot(path=str(FIG/'swagger.png'),full_page=False)
        for name in ['crud','tests','concurrency']:
            content=(OUT/(name+'.log')).read_text()
            page.set_content('<html lang="zh-CN"><meta charset="utf-8"><style>body{padding:28px;background:#f4f6fa;color:#182332;font-family:"Noto Sans CJK SC",sans-serif}pre{background:white;border:1px solid #ccd;padding:20px;font:15px/1.55 monospace;white-space:pre-wrap;overflow-wrap:anywhere}small{color:#456}</style><h2>'+html.escape(name)+'：实验运行输出</h2><small>由本次真实日志排版生成；非原生终端截图。来源：results/course/'+name+'.log</small><pre>'+html.escape(content)+'</pre></html>')
            page.screenshot(path=str(FIG/('evidence_'+name+'.png')),full_page=True)
        browser.close()
    (OUT/'browser.json').write_text(json.dumps({'page_errors':errors,'screenshots':[f.name for f in FIG.glob('*.png')]},ensure_ascii=False,indent=2))
    assert not errors,errors
    print('Browser screenshots captured; page errors:',errors)
if __name__=='__main__':main()
