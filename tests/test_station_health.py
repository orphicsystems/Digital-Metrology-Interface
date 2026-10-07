"""Software fault/recovery visibility. No physical EMC stress is applied."""
import errno
import hashlib
import json
import sys

import pytest

pytest.importorskip("ciw", reason="Optional NCP package is not installed; installed NCP must provide the required Link APIs")
from gaugelink import station
from test_acquisition import Terminal
from test_station_bounds import inputs


@pytest.mark.parametrize('tail,bounds,restore_failure,expected', [
    ([], {'max_records':1}, False, 'BOUNDED_STOP'),
    ([], {'max_records':1}, True, 'FAULT'),
    ([b''], {}, False, 'FAULT'),
    ([OSError(errno.EIO, 'simulated I/O fault')], {}, False, 'FAULT'),
    ([], {'idle_timeout_s':.02}, False, 'INTERRUPTED'),
    ([], {'cancelled':lambda:True}, False, 'INTERRUPTED'),
])
def test_transport_fault_is_visible_even_when_analysis_completes(tmp_path, monkeypatch, capsys,
                                                                tail, bounds, restore_failure, expected):
    raw=b'1 N\r\n'
    terminal=Terminal(monkeypatch, [raw, *tail])
    if restore_failure:
        def configure(fd, action, attrs):
            if attrs == terminal.old:
                raise OSError('simulated terminal restoration failure')
            terminal.configure(fd, action, attrs)
        monkeypatch.setattr(sys.modules['termios'], 'tcsetattr', configure)
    selected, analysis=inputs()
    root=tmp_path/'run'
    result=station.run(selected, analysis, '/dev/pts/42', root, allow_read=True,
                       synthetic_fixture=raw, **bounds)
    assert result['transport_health']['status']==expected
    assert result['transport_health']['terminal_settings_restore']==('FAILED_OR_DISCONNECTED' if restore_failure else 'RESTORED')
    assert result['inspection_qualification']=='HELD'
    assert terminal.open_flags==[7] and terminal.closed==[42]
    assert result['bytes_transmitted']==0
    if not bounds.get('cancelled'):
        assert result['status']=='COMPLETE' and result['readings']==1
    before={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
    code=station.main(['inspect',str(root)])
    reported=json.loads(capsys.readouterr().out)
    assert code==(0 if expected=='BOUNDED_STOP' else 2)
    assert reported['transport_health']==result['transport_health']
    assert station.finish(root)==reported
    assert before=={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
    # Saved summaries remain in their original format. Health is re-derived on inspection.
    assert 'transport_health' not in json.loads((root/'station.json').read_bytes())['summary']
    station.restore_raw(root,tmp_path/'raw.bin')
    assert (tmp_path/'raw.bin').read_bytes()==(b'' if bounds.get('cancelled') else raw)
