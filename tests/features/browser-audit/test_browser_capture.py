"""Actual Chromium rendering against fixed synthetic content; no external sites."""
import os
import struct
import socket
import threading

import pytest

from vsph_leads.browser_audit import capture

TARGET='https://aster.example.test/'


@pytest.mark.parametrize('fixture', ['healthy','overflow','scrollable','dynamic','broken','blocked','malicious'])
def test_actual_chromium_fixture(fixture):
    captures=capture.render(fixture,TARGET,os.environ.get('CHROMIUM_PATH') or None)
    assert len(captures)==2
    for result,(name,width,height,mobile) in zip(captures,capture.PROFILES):
        m=result.measurement
        assert (m['viewport'],m['width'],m['height'],m['mobile_emulation'])==(name,width,height,mobile)
        assert struct.unpack('>II',result.png[16:24])==(width,height)
        assert result.png.startswith(b'\x89PNG\r\n\x1a\n') and len(result.png)<=capture.MAX_PNG
        assert m['source_url']==TARGET and m['browser_version'] and m['playwright_version']=='1.57.0'
        assert m['captured_at'].endswith('+00:00') and m['viewport_meta']
        assert not m['hostile_script_executed']
        assert sum(n['status']!='not_run' for n in m['sampled_navigation'])<=2
        assert m['denied_requests']<=capture.MAX_REQUESTS
        assert m['enquiry_visible']
        if fixture=='broken': assert any(n['status']=='finding' for n in m['sampled_navigation'])
        if fixture=='blocked': assert any(n['status']=='blocked' for n in m['sampled_navigation'])
        if fixture=='malicious': assert sum(n['status']=='not_run' for n in m['sampled_navigation'])==2
        if name=='mobile':
            if fixture=='overflow': assert m['scroll_width']>m['client_width']
            else: assert m['scroll_width']<=m['client_width']+1
            if fixture=='scrollable': assert m['scrollable_containers']>=1


@pytest.mark.parametrize('target,fixture', [
    (TARGET, 'healthy'),
    (capture.LUMEN, 'broken'),
    (capture.CEDAR, 'healthy'),
])
def test_loopback_tripwire_and_outside_plan(monkeypatch, target, fixture):
    original=capture.markup
    hits=[]
    stop=threading.Event()
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0));listener.listen();listener.settimeout(.1)
        url=f'http://127.0.0.1:{listener.getsockname()[1]}/'
        def accept():
            while not stop.is_set():
                try:
                    conn,_=listener.accept();hits.append(True);conn.close()
                except TimeoutError: pass
        thread=threading.Thread(target=accept,daemon=True);thread.start()
        def hostile(selected_fixture,path,selected_target=TARGET):
            assert selected_target == target
            html=original(selected_fixture,path,selected_target)
            if path!='/': return html
            return html.replace('</main>',f'<img src="{url}"><iframe src="{url}"></iframe><a href="{url}">Local</a></main>')
        monkeypatch.setattr(capture,'markup',hostile)
        try:
            results=capture.render(fixture,target,os.environ.get('CHROMIUM_PATH') or None)
            assert len(results) == 2
            assert all(c.measurement['source_url'] == target for c in results)
            assert all(any(n['url']==url and n['status']=='not_run' for n in c.measurement['sampled_navigation']) for c in results)
            assert not hits
        finally:
            stop.set();thread.join(1)
    assert not hits


@pytest.mark.parametrize('target',['https://example.org/','http://127.0.0.1/','http://[::1]/','file:///etc/passwd','https://aster.example.test/redirect'])
def test_reject_non_fixture_target(target):
    with pytest.raises(ValueError): capture.render('healthy',target)


def test_reject_non_fixture_page():
    with pytest.raises(ValueError): capture.markup('healthy','/redirect')
