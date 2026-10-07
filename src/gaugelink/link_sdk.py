"""Optional GaugeLink One SBC application using the installed public Link SDK.

Private product implementation. No copied NET runtime, new journal, firmware
flasher, gauge commands or machine controller. Earlier GaugeLink v0 recordings
and their existing CLI remain unchanged; this is an explicitly selected path.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import time


def _sdk():
    try:
        from ciw import link_contract as c,link_study
        from ciw.link_serial import capture_serial, acquisition_limits
        from ciw.link_runtime import Authority
        from ciw.link_store import Journal,safe_path
        from ciw.link_gateway import capture
        from ciw.control_contracts import save_new
        from ciw.hardware_workflow import read_bytes
    except ImportError as exc:
        raise RuntimeError('Install the separately reviewed NET Link serial/study candidate; no implicit download') from exc
    return c,link_study,capture_serial,Authority,Journal,safe_path,capture,save_new,read_bytes


def prepare_profile(*,device_id,instrument_id,model,serial,reported_firmware,hardware_revision,procedure:bytes,context:dict):
    c,s,*_= _sdk()
    for item in (device_id,instrument_id,model,serial,reported_firmware,hardware_revision):c.text(item)
    if model!='Mark-10 Series 5':raise ValueError('The first application profile is the reviewed Series 5 text-output subset only')
    c.keys(context,c.CONTEXT_FIELDS)
    for item in context.values():
        if item is not None:c.text(item)
    if type(procedure) is not bytes or not 1<=len(procedure)<=32768:raise ValueError('Retain an explicit bounded procedure document')
    manifest={'schema':c.DEVICE_SCHEMA,'device_id':device_id,'instrument_id':instrument_id,'hardware_revision':hardware_revision,
        'firmware':{'version':'gaugelink-sbc-serial.v1','content_ref':c.bytes_ref(Path(__file__).read_bytes())},'gateware':None,'persona':'GaugeLink',
        'channels':[{'id':'CH0','transducer_id':instrument_id+':reported-force','quantity':'force','unit':'N','frame':'instrument.reported.axis','encoding':'opaque.v1'}],
        'clock':{'id':'link.host.monotonic_ns','tick_hz':1000000000,'timestamp_event':'instrument_report_receipt','sync_reference':None,'uncertainty_ns':None},
        'configuration':{'revision':1,'enabled_channels':['CH0'],'sample_rate_hz':{'CH0':None},'ranges':{'CH0':None}},
        'capabilities':['READ'],'control':'NONE'}
    c.manifest(manifest)
    value={'schema':'gaugelink.link-sdk-profile.v1','manifest':manifest,
        'instrument_declaration':{'model':model,'serial':serial,'reported_firmware':reported_firmware,
            'format':'numeric_and_N_CRLF','mode':'real_time','polarity':'normal_signed','baud':9600,
            'source':'operator_declaration_not_device_authentication'},
        'procedure':c.packed(procedure,32768),'context':context,'net_runtime':s.runtime_identity(),
        'qualification':{'protocol':'documented_subset_software_tests','electrical':'NOT_QUALIFIED','device_model':'NOT_QUALIFIED',
            'calibration':'UNKNOWN','inspection':'HELD','radio':'NOT_USED'}}
    value['profile_id']=c.content_identity(value)
    return value


def validate_profile(profile):
    c,*_=_sdk()
    c.keys(profile,{'schema','manifest','instrument_declaration','procedure','context','net_runtime','qualification','profile_id'})
    c.bounded(profile,65536)
    if profile['schema']!='gaugelink.link-sdk-profile.v1' or profile['profile_id']!=c.content_identity({k:v for k,v in profile.items() if k!='profile_id'}):
        raise ValueError('Invalid or changed profile identity')
    c.manifest(profile['manifest']);c.unpack(profile['procedure'],32768)
    decl=profile['instrument_declaration']
    c.keys(decl,{'model','serial','reported_firmware','format','mode','polarity','baud','source'})
    expected={'model':'Mark-10 Series 5','format':'numeric_and_N_CRLF','mode':'real_time','polarity':'normal_signed','baud':9600,
              'source':'operator_declaration_not_device_authentication'}
    if any(decl[k]!=v for k,v in expected.items()):raise ValueError('Unsupported gauge setup; no implicit polarity/unit/mode conversion')
    for key in ('serial','reported_firmware'):c.text(decl[key])
    if profile['qualification']!={'protocol':'documented_subset_software_tests','electrical':'NOT_QUALIFIED','device_model':'NOT_QUALIFIED',
            'calibration':'UNKNOWN','inspection':'HELD','radio':'NOT_USED'}:
        raise ValueError('A saved profile cannot promote qualification')
    manifest=profile['manifest']
    if manifest['capabilities']!=['READ'] or manifest['gateware'] is not None:raise ValueError('GaugeLink One profile is receive-only without gateware')
    if manifest['channels']!=[{'id':'CH0','transducer_id':manifest['instrument_id']+':reported-force','quantity':'force',
        'unit':'N','frame':'instrument.reported.axis','encoding':'opaque.v1'}]:raise ValueError('Wrong scalar channel declaration')
    if manifest['clock']!={'id':'link.host.monotonic_ns','tick_hz':1000000000,'timestamp_event':'instrument_report_receipt',
        'sync_reference':None,'uncertainty_ns':None}:raise ValueError('Wrong or unqualified timing promotion')
    if manifest['configuration']!={'revision':1,'enabled_channels':['CH0'],'sample_rate_hz':{'CH0':None},'ranges':{'CH0':None}}:
        raise ValueError('Unsupported acquisition configuration')
    if manifest['firmware']['version']!='gaugelink-sbc-serial.v1':raise ValueError('Unsupported SBC application identity')
    c.keys(profile['context'],c.CONTEXT_FIELDS)
    for item in profile['context'].values():
        if item is not None:c.text(item)
    return profile


def validate_acquisition_receipt(receipt, raw=None):
    """Validate optional bounded-receiver metadata; legacy receipts stay readable."""
    if 'acquisition' not in receipt:
        return
    c,*_=_sdk()
    from ciw.link_serial import acquisition_limits
    value=receipt['acquisition']
    fields={'duration_s','max_chunks','max_bytes','max_records','idle_timeout_s'}
    c.keys(value,fields|{'records'})
    acquisition_limits(**{key:value[key] for key in fields})
    c.integer(value['records'],maximum=4096)
    if (c.integer(receipt['bytes'])>value['max_bytes'] or c.integer(receipt['chunks'])>value['max_chunks']
            or (value['max_records'] is not None and value['records']>value['max_records'])):
        raise ValueError('Receipt exceeds selected acquisition bounds')
    if raw is not None and value['records']!=raw.count(b'\r\n'):
        raise ValueError('Receipt record count differs from retained delimiters')
    if (receipt['status']=='SIZE_BOUND_REACHED' and receipt['bytes']!=value['max_bytes']
            and receipt['chunks']!=value['max_chunks']):
        raise ValueError('Size termination does not match a selected byte or chunk bound')
    if receipt['status']=='RECORD_BOUND_REACHED' and value['records']!=value['max_records']:
        raise ValueError('Record termination does not match the selected bound')
    if receipt['status']=='IDLE_TIMEOUT' and value['idle_timeout_s'] is None:
        raise ValueError('Idle termination has no selected timeout')


def acquire(profile,port,outdir,*,duration_s=10,allow_read=False,allow_pty=False,
            max_bytes=8192,max_chunks=64,max_records=32,idle_timeout_s=None,cancelled=None):
    c,s,capture_serial,Authority,Journal,safe_path,capture,save_new,_=_sdk()
    validate_profile(profile)
    if allow_read is not True:raise PermissionError('Explicit operator read approval is required')
    if profile['net_runtime']!=s.runtime_identity():raise ValueError('Installed NET implementation changed; prepare and review a new profile')
    if profile['manifest']['firmware']['content_ref']!=c.bytes_ref(Path(__file__).read_bytes()):
        raise ValueError('SBC application bytes changed; prepare and review a new profile')
    if not 0 < c.finite(duration_s) <= 3600 or type(allow_pty) is not bool:
        raise ValueError('Require finite bounded duration and an explicit PTY flag')
    from ciw.link_serial import acquisition_limits
    acquisition_limits(duration_s=duration_s,max_bytes=max_bytes,max_chunks=max_chunks,
        max_records=max_records,idle_timeout_s=idle_timeout_s,cancelled=cancelled)
    c.integer(max_records,minimum=1,maximum=32)
    root=safe_path(outdir);root.mkdir(parents=True,exist_ok=False)
    save_new(root/'profile.json',profile)
    authority=Authority('gaugelink-local-operator',profile['manifest']['device_id'],frozenset({'READ'}),time.time_ns()+int((duration_s+2)*1e9))
    with Journal(root/'outbox.sqlite',create=True) as journal:
        receipt=capture_serial(port,device=profile['manifest'],journal=journal,authority=authority,channel_id='CH0',
            baud=9600,duration_s=duration_s,allow_pty=allow_pty,context=profile['context'],procedure_ref=profile['procedure']['sha256'],
            max_bytes=max_bytes,max_chunks=max_chunks,max_records=max_records,idle_timeout_s=idle_timeout_s,cancelled=cancelled)
        # Retain an empty session receipt too. No measurement is invented.
        receipt['profile_id']=profile['profile_id']
        receipt['capture_available']=receipt['chunks']>0
        save_new(root/'receipt.json',receipt)
        # This capture remains on the edge. No gateway connection is required.
        if receipt['capture_available']:
            save_new(root/'capture.json',capture(journal,expected_manifest=profile['manifest'],boot_id=receipt['boot_id']))
    return receipt


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare')
    for field in ('device-id','instrument-id','serial','reported-firmware','hardware-revision'):p.add_argument('--'+field,required=True)
    p.add_argument('--procedure',type=Path,required=True);p.add_argument('--context',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p=sub.add_parser('capture');p.add_argument('profile',type=Path);p.add_argument('port');p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--duration',type=float,default=10);p.add_argument('--allow-read',action='store_true');p.add_argument('--allow-pty',action='store_true')
    p.add_argument('--max-bytes',type=int,default=8192);p.add_argument('--max-chunks',type=int,default=64)
    p.add_argument('--max-records',type=int,default=32);p.add_argument('--idle-timeout',type=float)
    args=parser.parse_args(argv)
    try:
        c,_,_,_,_,_,_,save_new,read_bytes=_sdk()
        if args.command=='prepare':
            result=prepare_profile(device_id=args.device_id,instrument_id=args.instrument_id,model='Mark-10 Series 5',serial=args.serial,
                reported_firmware=args.reported_firmware,hardware_revision=args.hardware_revision,
                procedure=read_bytes(args.procedure,limit=32768),context=c.loads(read_bytes(args.context,limit=8192)))
            save_new(args.output,result)
        else:result=acquire(c.loads(read_bytes(args.profile,limit=65536)),args.port,args.output_dir,duration_s=args.duration,
                           allow_read=args.allow_read,allow_pty=args.allow_pty,max_bytes=args.max_bytes,
                           max_chunks=args.max_chunks,max_records=args.max_records,idle_timeout_s=args.idle_timeout)
        print(json.dumps(result,indent=2,allow_nan=False));return 0
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,PermissionError) as exc:
        print(json.dumps({'status':'REFUSED','reason':str(exc),'physical_qualification':'not_established'}),file=sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
