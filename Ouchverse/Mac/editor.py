"""Run from a local Codex task with python3 Mac/editor.py status."""
import argparse,json,time,uuid
from pathlib import Path
parser=argparse.ArgumentParser()
actions=parser.add_subparsers(dest='action',required=True)
for action in ('status','screenshot','stop','select','view','light'):
    sub=actions.add_parser(action)
    if action in ('select','view','light'):sub.add_argument('label')
    if action=='light':sub.add_argument('intensity',type=float)
args=vars(parser.parse_args())
folder=Path(__file__).resolve().parents[1]/'Saved'/'OuchControl'
flag=folder/'active'
if not flag.exists():raise SystemExit('Run Content/Python/ouch_control.py in Unreal first.')
req=uuid.uuid4().hex
args.update(session=flag.read_text(),until=time.time()+20)
tmp=folder/(req+'.part')
tmp.write_text(json.dumps(args))
tmp.replace(folder/(req+'.request'))
def wait_for(path,png=False):
    end=time.monotonic()+30
    while time.monotonic()<end:
        if path.is_file() and (not png or path.read_bytes().endswith(b'IEND\xaeB`\x82')):
            return
        time.sleep(.15)
    raise SystemExit('Timed out. Check the Unreal Output Log and ensure the editor is responsive and the viewport visible.')
reply=folder/(req+'.reply')
wait_for(reply)
data=json.loads(reply.read_text())
reply.unlink()
if not data['ok']:raise SystemExit(data['error'])
if args['action']=='screenshot':
    path=folder/(req+'.png')
    wait_for(path,True)
    print(path)
else:print(json.dumps(data['result'],indent=2))
