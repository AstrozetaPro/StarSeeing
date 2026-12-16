#!/usr/bin/python3 -I
"""Install or update the current user's on-demand, loopback-only viewer."""
import os, plistlib, socket, subprocess, sys, tempfile
from pathlib import Path

source=Path(__file__).resolve().parent
label='local.starseeing.release'
domain='gui/'+str(os.getuid())
target=domain+'/'+label
runtime=Path.home()/'Library/Application Support/StarSeeingRelease'
agent=Path.home()/'Library/LaunchAgents'/(label+'.plist')
files=('Seeing-service.py','Seeing.html','validation.csv')
config={
    'Label':label,
    'ProgramArguments':['/usr/bin/python3','-I','-B',str(runtime/'Seeing-service.py'),'--launchd'],
    'ThrottleInterval':1,
    'Sockets':{'Forecast':{
        'SockNodeName':'127.0.0.1','SockServiceName':'18638',
        'SockFamily':'IPv4','SockType':'stream','SockProtocol':'TCP'
    }}
}

def ctl(*args,check=True):
    return subprocess.run(['/bin/launchctl',*args],check=check,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)

def atomic_write(path,data):
    if path.is_symlink():raise RuntimeError('Refusing to write to a symlink.')
    if path.exists() and path.read_bytes()==data:return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name,path)

def main():
    if agent.is_symlink() or runtime.is_symlink():raise RuntimeError('Check for a symlink in the installation path.')
    loaded=ctl('print',target,check=False).returncode==0
    if agent.exists():
        existing=plistlib.loads(agent.read_bytes())
        if existing.get('Label')!=label or existing.get('ProgramArguments')!=config['ProgramArguments']:
            raise RuntimeError('Another configuration uses this label. No changes made.')
    elif loaded:raise RuntimeError('Another service uses this label. No changes made.')
    if sys.argv[1:]==['--remove']:
        if loaded:ctl('bootout',target)
        agent.unlink(missing_ok=True)
        for name in files:(runtime/name).unlink(missing_ok=True)
        if runtime.exists() and not any(runtime.iterdir()):runtime.rmdir()
        print('Removed the on-demand service. Browser data is unchanged.')
        return
    payload={name:(source/name).read_bytes() for name in files}
    compile(payload['Seeing-service.py'],'Seeing-service.py','exec')
    if not loaded:
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:probe.bind(('127.0.0.1',18638))
            except OSError:raise RuntimeError('Port 18638 is busy. Stop the previous service and retry.')
    runtime.mkdir(mode=0o700,parents=True,exist_ok=True)
    agent.parent.mkdir(parents=True,exist_ok=True)
    for name,data in payload.items():atomic_write(runtime/name,data)
    data=plistlib.dumps(config)
    if loaded and agent.read_bytes()!=data:
        ctl('bootout',target)
        loaded=False
    atomic_write(agent,data)
    if not loaded:ctl('bootstrap',domain,str(agent))
    ctl('print',target)
    print('StarSeeing is available on demand. Close Terminal and open http://127.0.0.1:18638/ in your browser.')

if __name__=='__main__':
    try:main()
    except subprocess.CalledProcessError as e:sys.exit('Setup failed. '+e.stderr.strip())
    except (OSError,RuntimeError) as e:sys.exit(str(e))
