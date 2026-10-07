"""Synthetic OS seam; actual Link receiver, journal and NCP consumer execute.

This is NOT a PTY, electrical test, physical capture or Linux qualification.
Only OS calls are replaced, with a receive-only virtual terminal and fake clock.
"""
from collections import deque
from importlib.resources import files
import json
from pathlib import Path
from types import SimpleNamespace
import errno
import sys

import pytest

pytest.importorskip("ciw", reason="Optional NCP package is not installed; installed NCP must provide the required Link APIs")
from ciw import link_contract as c, link_serial, link_study as study, link_study_io as io
from ciw.link_gateway import validate_capture
from gaugelink import link_sdk, pinwheel, station


class TerminalError(Exception):
    """Match the independent exception type of CPython termios.error."""


class Terminal:
    def __init__(self, monkeypatch, chunks):
        self.chunks = deque(chunks)
        self.now = 100.0
        self.read_sizes = []
        self.open_flags = []
        self.closed = []
        self.configurations = []
        self.controls = []
        self.old = [0, 0, 0, 0, 9600, 9600, [0, 0]]
        self.node = SimpleNamespace(st_mode=0o020000, st_dev=1, st_ino=2, st_rdev=3)
        class VirtualPath:
            def __init__(self, value): self.value = str(value)
            def is_absolute(self): return True
            def __str__(self): return self.value
        monkeypatch.setattr(link_serial, 'Path', VirtualPath)
        monkeypatch.setattr(link_serial, 'safe_path', lambda p: p)
        monkeypatch.setattr(link_serial, 'sys', SimpleNamespace(platform='linux'))
        monkeypatch.setattr(link_serial, 'time', SimpleNamespace(
            monotonic=lambda: self.now, monotonic_ns=lambda: 2**54 + int(self.now*1e9),
            time_ns=lambda: 1_000_000_000))
        monkeypatch.setattr(link_serial, 'os', SimpleNamespace(
            O_RDONLY=0, O_NONBLOCK=1, O_NOCTTY=2, O_NOFOLLOW=4,
            stat=lambda *a, **kw: self.node, fstat=lambda fd: self.node,
            isatty=lambda fd: True, open=self.open, read=self.read,
            close=lambda fd: self.closed.append(fd), write=self.forbidden))
        monkeypatch.setattr(link_serial, 'select', SimpleNamespace(select=self.select))
        monkeypatch.setitem(sys.modules, 'fcntl', SimpleNamespace(ioctl=self.ioctl))
        monkeypatch.setitem(sys.modules, 'termios', SimpleNamespace(
            TIOCEXCL=1, TIOCNXCL=2, CS8=8, CREAD=16, CLOCAL=32,
            B9600=9600, VMIN=0, VTIME=1, TCSANOW=0, error=TerminalError,
            tcgetattr=lambda fd: self.old, tcsetattr=self.configure))

    def forbidden(self, *args): raise AssertionError('unexpected device write')
    def open(self, path, flags):
        assert str(path) == '/dev/pts/42'
        self.open_flags.append(flags)
        return 42
    def ioctl(self, fd, action):
        assert action in (1, 2), 'unexpected device control'
        self.controls.append(action)
    def configure(self, fd, action, attrs):
        assert action == 0
        self.configurations.append(attrs)
    def select(self, readers, writers, errors, timeout):
        assert readers == [42] and writers == [] and errors == []
        self.now += min(timeout, .01) if self.chunks else timeout
        return ([42] if self.chunks else [], [], [])
    def read(self, fd, size):
        self.read_sizes.append(size)
        raw = self.chunks.popleft()
        if isinstance(raw, BaseException): raise raw
        if len(raw) > size:
            self.chunks.appendleft(raw[size:])
        return raw[:size]


def profile(context=True):
    fields = dict.fromkeys(c.CONTEXT_FIELDS)
    if context:
        fields.update(part_id='synthetic-polymer-insert', part_revision='fixture-A',
                      lot_id='synthetic-polymer-lot', tool_id='synthetic-compression-fixture')
    return link_sdk.prepare_profile(device_id='synthetic-host', instrument_id='synthetic-gauge',
        model='Mark-10 Series 5', serial='unknown', reported_firmware='unknown',
        hardware_revision='synthetic-os-seam',
        procedure=b'Synthetic polymer compression scenario; no validated physical method. Material unknown.',
        context=fields)


def capture(tmp_path, monkeypatch, chunks, **kwargs):
    terminal = Terminal(monkeypatch, chunks)
    root = tmp_path/'capture'
    receipt = link_sdk.acquire(profile(), '/dev/pts/42', root,
                               allow_read=True, allow_pty=True, **kwargs)
    raw = b''
    if receipt['capture_available']:
        recorded = c.loads((root/'capture.json').read_bytes())
        raw = b''.join(c.unpack(row['raw'], c.MAX_RAW)
                       for row in validate_capture(recorded)['observations'])
    assert terminal.open_flags == [7]
    assert terminal.closed == [42]
    assert terminal.controls == [1, 2]
    assert terminal.configurations[0][:4] == [0, 0, 56, 0]  # no echo / software flow control
    assert terminal.configurations[-1] == terminal.old
    assert receipt['bytes_transmitted'] == 0
    assert receipt['origin'] == 'synthetic'
    return receipt, raw, terminal, root


def test_record_bound_preserves_exact_prefix_without_overread(tmp_path, monkeypatch):
    receipt, raw, terminal, _ = capture(tmp_path, monkeypatch,
        [b'1.00 N\r', b'\n1.00 N\r\n9 N\r\n'], max_records=2)
    assert receipt['status'] == 'RECORD_BOUND_REACHED'
    assert raw == b'1.00 N\r\n1.00 N\r\n'
    assert b''.join(terminal.chunks) == b'9 N\r\n'
    assert receipt['acquisition']['records'] == 2


@pytest.mark.parametrize('ending,status', [([], 'IDLE_TIMEOUT'),
    ([b''], 'DISCONNECTED_OR_EOF'), ([OSError(errno.EIO, 'disconnect')], 'DISCONNECTED_OR_READ_ERROR'),
    ([KeyboardInterrupt()], 'CANCELLED')])
def test_terminal_outcomes_preserve_incomplete_suffix(tmp_path, monkeypatch, ending, status):
    receipt, raw, _, _ = capture(tmp_path, monkeypatch, [b'1 N\r\n2.'] + ending,
                                idle_timeout_s=.2, duration_s=1)
    assert receipt['status'] == status
    assert raw == b'1 N\r\n2.'
    assert receipt['acquisition']['records'] == 1


def test_cancel_callback_keeps_committed_prefix(tmp_path, monkeypatch):
    calls = iter([False, True])
    receipt, raw, _, _ = capture(tmp_path, monkeypatch, [b'1 N\r\n'],
                                cancelled=lambda: next(calls))
    assert receipt['status'] == 'CANCELLED'
    assert raw == b'1 N\r\n'


@pytest.mark.parametrize('bounds,expected', [({'max_bytes': 4}, b'1 N\r'),
                                          ({'max_chunks': 1}, b'1 N\r\n')])
def test_size_bounds_preserve_unconverted_bytes(tmp_path, monkeypatch, bounds, expected):
    receipt, raw, _, _ = capture(tmp_path, monkeypatch, [b'1 N\r\n', b'2 N\r\n'], **bounds)
    assert receipt['status'] == 'SIZE_BOUND_REACHED'
    assert raw == expected


@pytest.mark.parametrize('bounds', [{'max_bytes': True}, {'max_bytes': 8193}, {'max_chunks': 0},
    {'max_records': 33}, {'max_records': 0}, {'idle_timeout_s': float('nan')},
    {'idle_timeout_s': 0}, {'cancelled': 'data is not executable'}])
def test_bad_limits_refuse_before_creating_output(tmp_path, monkeypatch, bounds):
    terminal = Terminal(monkeypatch, [])
    with pytest.raises(ValueError):
        link_sdk.acquire(profile(), '/dev/pts/42', tmp_path/'bad', allow_read=True, **bounds)
    assert not (tmp_path/'bad').exists()
    assert not terminal.open_flags


def test_malformed_adapter_retains_native_refusal(tmp_path, monkeypatch):
    _, raw, _, source = capture(tmp_path, monkeypatch, [b'1 N\r\nOVER\r\n2.', b''])
    spec = pinwheel.analysis_example(instance_id='synthetic-case', expected_mean=1, target_uncertainty=.1)
    output = tmp_path/'analysis'
    result = pinwheel.process(source, c.bounded(spec), output)
    assert result['status'] == 'INCOMPLETE_RETAINED'
    inspected = io.inspect(output/'study')
    assert inspected['status'] == 'incomplete' and not inspected['results']
    assert len(inspected['executions']) == 1
    request = c.loads((output/'study/request.json').read_bytes())
    retained = validate_capture(request['capture'])['observations']
    assert b''.join(c.unpack(row['raw'], c.MAX_RAW) for row in retained) == raw


def test_repeat_equal_values_remain_two_readings(tmp_path, monkeypatch):
    _, _, _, source = capture(tmp_path, monkeypatch, [b'1 N\r\n1 N\r\n', b''])
    spec = pinwheel.analysis_example(instance_id='synthetic-case', expected_mean=1, target_uncertainty=.1)
    result = pinwheel.process(source, c.bounded(spec), tmp_path/'analysis')
    assert result['status'] == 'RETAINED_LOCAL_REVIEW'
    first = io.inspect(tmp_path/'analysis/study')
    decoded = first['results'][study.OPS[0]]['data']
    assert [row['value'] for row in decoded['rows']] == [1, 1]
    assert len({row['id'] for row in decoded['rows']}) == 2
    assert all(row['receipt_tick'] > 2**53 and row['acquired_at'] is None for row in decoded['rows'])
    assert first['results'][study.OPS[2]]['data']['standard_uncertainty'] is None
    replay = io.replay(tmp_path/'analysis/study', tmp_path/'replay')
    assert replay['origin'] == first['origin'] == 'synthetic'
    assert replay['evidence_id'] == first['evidence_id']
    assert set(replay['executions']).isdisjoint(first['executions'])


def corpus():
    return json.loads(files('gaugelink').joinpath('fixtures/acquisition-corpus.json').read_bytes())['cases']


def semantic_result(result, native, captured):
    decoded = native['results'].get(study.OPS[0], {}).get('data', {})
    model = native['results'].get(study.OPS[2], {}).get('data', {})
    audit = native['results'].get(study.OPS[3], {}).get('data', {})
    return dict(status=result['status'], native_status=native['status'],
        origin=validate_capture(captured)['observations'][0]['origin'],
        values=[row['value'] for row in decoded.get('rows', [])],
        unit=model.get('unit'), mean=model.get('mean'), standard_uncertainty=model.get('standard_uncertainty'),
        inspection=model.get('inspection_qualification', 'HELD'), audit=audit.get('status'))


@pytest.mark.parametrize('case', corpus(), ids=lambda case: case['name'])
def test_retained_corpus_golden(tmp_path, monkeypatch, case):
    Terminal(monkeypatch, [part.encode('ascii') for part in case['chunks']] + [b''])
    selected = profile(context=case['context'])
    link_sdk.acquire(selected, '/dev/pts/42', tmp_path/'capture', allow_read=True, allow_pty=True)
    spec = pinwheel.analysis_example(instance_id='synthetic-case', expected_mean=0.03125, target_uncertainty=.1)
    result = pinwheel.process(tmp_path/'capture', c.bounded(spec), tmp_path/'analysis')
    native = io.inspect(tmp_path/'analysis/study')
    captured = c.loads((tmp_path/'capture/capture.json').read_bytes())
    assert semantic_result(result, native, captured) == case['golden']
    observations = validate_capture(captured)['observations']
    assert b''.join(c.unpack(row['raw'], c.MAX_RAW) for row in observations) == ''.join(case['chunks']).encode('ascii')
    assert all(row['context'] == selected['context'] and row['procedure_ref'] == selected['procedure']['sha256'] for row in observations)
    assert all(row['calibration_ref'] is None and row['acquired_at'] is None for row in observations)
    with io.agent(tmp_path/'analysis/study') as host:
        assert host.capabilities()['host_policy']['allowed_operations'] == []


@pytest.mark.parametrize('raw', [b'1 kgF\r\n', b'OVER\r\n', b'*10\r\n', b'1e3 N\r\n',
    b'1,25 N\r\n', b'\xff N\r\n', b'1 N\n', b'1 N\r', b'__import__("os")\r\n', b'9'*129+b' N\r\n'])
def test_ambiguous_status_and_non_numeric_payloads_remain_evidence(tmp_path, monkeypatch, raw):
    _, retained, _, source = capture(tmp_path, monkeypatch, [raw, b''])
    spec = pinwheel.analysis_example(instance_id='negative-case', expected_mean=1, target_uncertainty=.1)
    result = pinwheel.process(source, c.bounded(spec), tmp_path/'analysis')
    assert result['status'] == 'INCOMPLETE_RETAINED'
    assert retained == raw


def test_duration_and_empty_cancellation(tmp_path, monkeypatch):
    receipt, raw, _, _ = capture(tmp_path, monkeypatch, [], duration_s=.03)
    assert receipt['status'] == 'DURATION_BOUND_REACHED' and raw == b''


def test_restore_failure_is_retained_and_descriptor_closed(tmp_path, monkeypatch):
    terminal = Terminal(monkeypatch, [b'1 N\r\n', b''])
    normal = terminal.configure
    def restore_failure(fd, action, attrs):
        if attrs == terminal.old: raise OSError('simulated disconnected restore')
        normal(fd, action, attrs)
    monkeypatch.setattr(sys.modules['termios'], 'tcsetattr', restore_failure)
    receipt = link_sdk.acquire(profile(), '/dev/pts/42', tmp_path/'capture', allow_read=True, allow_pty=True)
    assert receipt['terminal_settings_restore'] == 'FAILED_OR_DISCONNECTED'
    assert receipt['bytes_transmitted'] == 0 and terminal.closed == [42]


def test_initialization_failure_closes_without_writes(tmp_path, monkeypatch):
    terminal = Terminal(monkeypatch, [])
    def fail(*args): raise OSError('simulated configuration failure')
    monkeypatch.setattr(sys.modules['termios'], 'tcsetattr', fail)
    with pytest.raises(OSError):
        link_sdk.acquire(profile(), '/dev/pts/42', tmp_path/'capture', allow_read=True, allow_pty=True)
    assert terminal.closed == [42] and terminal.controls == [1, 2]
    assert not (tmp_path/'capture/receipt.json').exists()


def test_changed_record_count_refuses(tmp_path, monkeypatch):
    _, _, _, source = capture(tmp_path, monkeypatch, [b'1 N\r\n', b''])
    receipt = c.loads((source/'receipt.json').read_bytes())
    receipt['acquisition']['records'] = 2
    (source/'receipt.json').write_bytes(c.bounded(receipt))
    with pytest.raises(ValueError, match='record count'):
        pinwheel._source({name:(source/name).read_bytes() for name in pinwheel.FILES})


def test_legacy_receipt_still_consumes(tmp_path, monkeypatch):
    _, _, _, source = capture(tmp_path, monkeypatch, [b'1 N\r\n', b''])
    receipt = c.loads((source/'receipt.json').read_bytes())
    receipt.pop('acquisition')
    (source/'receipt.json').write_bytes(c.bounded(receipt))
    pinwheel._source({name:(source/name).read_bytes() for name in pinwheel.FILES})


@pytest.mark.parametrize('raw,state', [(b'1 N\r\n', 'COMPLETE'),
    (b'1 N\r\nOVER\r\n2.', 'ANALYSIS_INCOMPLETE'), (b'', 'NO_DATA')])
def test_station_controlled_transport_retains_outcome(tmp_path, monkeypatch, raw, state):
    Terminal(monkeypatch, [raw, b''] if raw else [b''])
    selected = profile()
    spec = pinwheel.analysis_example(instance_id='synthetic-station', expected_mean=1, target_uncertainty=.1)
    root = tmp_path/'station'
    result = station.run(c.bounded(selected), c.bounded(spec), '/dev/pts/42', root,
                         allow_read=True, synthetic_fixture=raw)
    assert result['status'] == state
    assert result['synthetic_fixture_match'] is True
    assert station.inspect(root)['status'] == state
    station.restore_raw(root, tmp_path/'restored.bin')
    assert (tmp_path/'restored.bin').read_bytes() == raw


@pytest.mark.parametrize('field', ['bytes', 'chunks'])
def test_size_termination_requires_a_reached_bound(tmp_path, monkeypatch, field):
    receipt, raw, _, _ = capture(tmp_path, monkeypatch, [b'1 N\r\n', b''])
    receipt['status'] = 'SIZE_BOUND_REACHED'
    # A stopped transport cannot become a healthy bounded stop by changing the
    # status alone. Neither configured byte nor chunk limit was reached.
    with pytest.raises(ValueError, match='Size termination'):
        link_sdk.validate_acquisition_receipt(receipt, raw)
    # Each genuine limiting condition remains admissible independently.
    receipt['acquisition']['max_' + field] = receipt[field]
    link_sdk.validate_acquisition_receipt(receipt, raw)
