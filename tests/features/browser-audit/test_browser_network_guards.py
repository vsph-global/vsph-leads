"""Exercise the real interception layer against a test-owned loopback listener."""
import os
import socket
import threading

from playwright.sync_api import sync_playwright

from vsph_leads.browser_audit.network import install_network_guards


def test_active_websocket_and_http_transport_denied():
    hits = []
    stop = threading.Event()
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        listener.settimeout(.1)
        origin = f'127.0.0.1:{listener.getsockname()[1]}'

        def accept():
            while not stop.is_set():
                try:
                    connection, _ = listener.accept()
                    hits.append(True)
                    connection.close()
                except TimeoutError:
                    pass

        thread = threading.Thread(target=accept, daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,
                    chromium_sandbox=True, timeout=10000,
                    args=['--host-resolver-rules=MAP * ~NOTFOUND'])
                try:
                    # Omit fixture CSP in this test only: independently exercise
                    # the interception layer, not the earlier script/CSP gate.
                    context = browser.new_context(offline=True, service_workers='block', accept_downloads=False)
                    try:
                        denied = []
                        install_network_guards(context, denied, 16)
                        page = context.new_page()
                        page.set_default_timeout(5000)
                        page.set_content('<h1>Network guard test fixture</h1>')
                        page.evaluate('''origin => {
                            window.events = [];
                            const ws = new WebSocket('ws://' + origin + '/probe');
                            ws.onopen = () => { events.push('mock-open'); ws.send('test-only'); ws.close(); };
                            ws.onclose = () => events.push('closed');
                            ws.onerror = () => events.push('error');
                            fetch('http://' + origin + '/probe').then(
                                () => events.push('http-ok'), () => events.push('http-denied'));
                        }''', origin)
                        page.wait_for_function("events.includes('closed') && events.includes('http-denied')")
                        assert 'websocket' in denied
                        assert 'fetch' in denied
                        assert 'http-ok' not in page.evaluate('events')
                        assert not hits
                    finally:
                        context.close()
                finally:
                    browser.close()
        finally:
            stop.set()
            thread.join(1)
    assert not hits
