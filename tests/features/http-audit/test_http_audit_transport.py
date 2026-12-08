from dataclasses import replace
import socket

import pytest
from vsph_leads.http_audit.checks import fixture_pages, screen
from vsph_leads.http_audit.transport import TARGET, RecordedResponse, Replay, public_peer, validated_url

@pytest.mark.parametrize('url',['file:///etc/passwd','ftp://aster.example.test/','https://user@aster.example.test/',
    'http://127.0.0.1/','http://[::1]/','http://2130706433/','http://0x7f000001/',
    'https://aster.example.test:444/','https://aster.example.test.evil.com/','https://%61ster.example.test/',
    'https://aster.example.test\\@evil.test/','https://aster.example.test/\n'])
def test_prohibited_url(url):
    with pytest.raises(ValueError): validated_url(url)

@pytest.mark.parametrize('address',['127.0.0.1','10.0.0.1','169.254.169.254','192.168.0.1','100.64.0.1',
    '0.0.0.0','192.0.2.1','224.0.0.1','240.0.0.1','::1','fc00::1','fe80::1','::ffff:8.8.8.8','2001:db8::1','ff02::1'])
def test_restricted_dns_and_peer(address):
    assert not public_peer(('93.184.216.34',address),'93.184.216.34')
    assert not public_peer((address,),address)

def test_simulated_dns_peer_and_redirect_policy():
    assert public_peer(('93.184.216.34',),'93.184.216.34')
    assert not public_peer(('93.184.216.34',),'1.1.1.1')
    assert Replay({TARGET:RecordedResponse(code=302,location='http://127.0.0.1/')}).fetch(TARGET).status=='blocked'
    pages={TARGET:RecordedResponse(code=302,location='/home'),TARGET+'home':RecordedResponse(peer='1.1.1.1')}
    replay=Replay(pages)
    assert replay.fetch(TARGET).status=='blocked'
    assert replay.requests==1
    pages[TARGET+'home']=RecordedResponse()
    result=Replay(pages).fetch(TARGET)
    assert result.status=='pass' and result.chain==(TARGET,TARGET+'home')
    pages[TARGET+'home']=RecordedResponse(code=302,location='/')
    assert Replay(pages).fetch(TARGET).status=='error'
    pages={TARGET:RecordedResponse(code=302,location='/home'),TARGET+'home':RecordedResponse(code=302,location='/about'),
           TARGET+'about':RecordedResponse(code=302,location='/services'),TARGET+'services':RecordedResponse(code=302,location='/contact')}
    assert Replay(pages).fetch(TARGET).detail=='Redirect limit exceeded'

def test_simulated_budget_policy_content_type():
    for response in (RecordedResponse(robots_allowed=False),RecordedResponse(source_allowed=False)):
        replay=Replay({TARGET:response})
        assert replay.fetch(TARGET).status=='blocked' and replay.requests==0
    assert Replay({TARGET:RecordedResponse()},0).fetch(TARGET).status=='not_run'
    for response in (RecordedResponse(elapsed_ms=1001),RecordedResponse(body='é'*16385),
                     RecordedResponse(encoding='gzip')):
        assert Replay({TARGET:response}).fetch(TARGET).status=='error'
    replay=Replay({TARGET:RecordedResponse(body='x'*32768)},12)
    for _ in range(4): assert replay.fetch(TARGET).status=='pass'
    assert replay.fetch(TARGET).status=='not_run' and replay.bytes==131072
    replay=Replay({TARGET:RecordedResponse(elapsed_ms=1000)},12)
    for _ in range(5): assert replay.fetch(TARGET).status=='pass'
    assert replay.fetch(TARGET).status=='not_run' and replay.elapsed_ms==5000
    assert Replay({TARGET:RecordedResponse(content_type='application/pdf',body='not HTML')}).fetch(TARGET).body is None
    assert Replay({}).fetch(TARGET).status=='unknown'

def test_checks_and_actual_no_network(monkeypatch):
    def prohibited(*args,**kwargs): pytest.fail('Fixture audit attempted real network I/O')
    monkeypatch.setattr(socket,'getaddrinfo',prohibited)
    monkeypatch.setattr(socket,'create_connection',prohibited)
    monkeypatch.setattr(socket.socket,'connect',prohibited)
    def by_id(items,cid): return [x for x in items if x.check_id==cid]
    healthy=screen(Replay(fixture_pages('healthy')))
    assert by_id(healthy,'A-01')[0].status=='pass'
    assert by_id(healthy,'A-04')[0].status=='pass'
    assert [x.status for x in by_id(healthy,'A-07')]==['pass','pass']
    assert by_id(healthy,'A-10')[0].status=='pass'
    for cid in ('A-02','A-06','A-08','A-09','A-13'):
        assert by_id(healthy,cid)[0].status=='not_run'
    broken=screen(Replay(fixture_pages('broken')))
    for cid in ('A-04','A-05','A-07'):
        assert by_id(broken,cid)[0].status=='finding'
    for fixture in ('blocked','robots_denied','unsafe_redirect','peer_mismatch','timeout','oversize'):
        items=screen(Replay(fixture_pages(fixture)))
        assert by_id(items,'A-01')[0].status==('error' if fixture in ('timeout','oversize') else 'blocked')
        assert all(x.status!='finding' for x in items)
    replay=Replay(fixture_pages('malicious'))
    items=screen(replay)
    assert replay.requests==2
    assert any(x.status=='not_run' for x in by_id(items,'A-07'))
    assert all('evil.invalid' not in x.excerpt and '<script>' not in x.excerpt for x in items)
    assert all(x.source_url.startswith(TARGET) for x in items)
    assert by_id(screen(Replay(fixture_pages('healthy'),0)),'A-01')[0].status=='not_run'
