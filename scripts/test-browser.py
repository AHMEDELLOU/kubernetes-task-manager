"""Real browser CRUD test, with screenshots. Run in CI or an unrestricted host."""
import os
import socket
from threading import Thread

import uvicorn
import tempfile
import time
import urllib.request
from pathlib import Path
from contextlib import contextmanager

from playwright.sync_api import sync_playwright
from app.main import create_app

root = Path(__file__).resolve().parents[1]
os.chdir(root)

@contextmanager
def target():
    live_url = os.getenv('TEST_BROWSER_URL')
    if live_url:
        yield live_url.rstrip('/')
        return
    with tempfile.TemporaryDirectory() as folder:
        url = 'sqlite:///'+str(Path(folder)/'browser.db').replace('\\','/')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port = sock.getsockname()[1]
        app = create_app(url, initialize=True)
        server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port))
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            base = f'http://127.0.0.1:{port}'
            for attempt in range(100):
                try:
                    urllib.request.urlopen(base+'/health/ready',timeout=1)
                    break
                except OSError:
                    if not thread.is_alive():
                        raise RuntimeError('Test server exited')
                    time.sleep(.1)
            else:
                raise RuntimeError('Test server did not become ready')
            yield base
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            if thread.is_alive():
                raise RuntimeError('Test server did not stop')


with target() as base:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv('TEST_BROWSER_CHANNEL') or None,
                                    headless=os.getenv('TEST_BROWSER_HEADED') != '1')
        page = browser.new_page(viewport={'width':1440,'height':1000})
        errors = []
        page.on('pageerror',lambda error: errors.append(str(error)))
        page.goto(base)
        page.get_by_role('button',name='New task',exact=False).click()
        page.locator('#title').fill('Deploy the homework to K3s')
        page.locator('#description').fill('Three application pods and a shared PostgreSQL cluster.')
        page.locator('#priority').select_option('high')
        page.locator('#save').click()
        page.get_by_text('Deploy the homework to K3s',exact=True).wait_for()
        page.get_by_role('button',name='Edit Deploy the homework to K3s',exact=True).click()
        page.locator('#title').fill('Verify the K3s deployment')
        page.locator('#save').click()
        page.get_by_text('Verify the K3s deployment',exact=True).wait_for()
        page.get_by_role('button',name='Complete Verify the K3s deployment',exact=True).click()
        page.get_by_role('button',name='Reopen Verify the K3s deployment',exact=True).wait_for()
        page.get_by_role('button',name='In progress',exact=True).click()
        page.get_by_text('No matching tasks',exact=True).wait_for()
        page.get_by_role('button',name='Completed',exact=True).click()
        page.get_by_text('Verify the K3s deployment',exact=True).wait_for()
        page.locator('#search').fill('nonexistent')
        page.get_by_text('No matching tasks',exact=True).wait_for()
        page.locator('#search').fill('K3s')
        page.get_by_text('Verify the K3s deployment',exact=True).wait_for()
        Path('evidence').mkdir(exist_ok=True)
        page.screenshot(path='evidence/frontend-desktop.png',full_page=True)
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path='evidence/frontend-mobile.png',full_page=True)
        page.get_by_role('button',name='Delete Verify the K3s deployment',exact=True).click()
        page.locator('#delete-confirm').click()
        page.get_by_text('No matching tasks',exact=True).wait_for()
        assert not errors, errors
        browser.close()
print('PASS: browser create, edit, complete, filter, search, delete, mobile layout and screenshots.')
