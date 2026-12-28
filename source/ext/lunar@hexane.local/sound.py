"""Optional output level meter. Never open the default recording source."""
import sys
import ctypes
import signal
import os
import subprocess
import re
import math
import array

def parent_exit():
    # Close the monitor even if GNOME terminates the helper in mid-read.
    libc=ctypes.CDLL(None)
    if libc.prctl(1,signal.SIGTERM,0,0,0)!=0 or os.getppid()==1:
        os._exit(1)

# Seven low-cost band estimates from adjacent one-pole low passes.
coeff=[1-math.exp(-2*math.pi*f/8000) for f in (90,180,355,710,1420,2840)]
def bands(values,state):
    power=[0.0]*7
    for v in values:
        low=0
        for i,a in enumerate(coeff):
            y=state[i]+a*(v-state[i])
            state[i]=y
            power[i]+=(y-low)*(y-low)
            low=y
        power[6]+=(v-low)*(v-low)
    return [max(0,min(100,round(15*math.log10(max(1,p/len(values)))-7))) for p in power]

def monitor():
    state=[0.0]*6
    sink=subprocess.check_output(['/usr/bin/pactl','get-default-sink'],text=True,timeout=2).strip()
    if not re.fullmatch(r'[A-Za-z0-9_:.+-]{1,240}',sink):
        return
    # An explicit monitor is mandatory. No fallback to a hardware input device.
    device=sink+'.monitor'
    env=dict(os.environ,PULSE_PROP='media.role=production application.name=Hexane-Lunar')
    p=subprocess.Popen(['/usr/bin/parec','--device='+device,'--raw','--rate=8000',
                        '--channels=1','--format=s16le','--latency-msec=80'],
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,preexec_fn=parent_exit)
    try:
        while True:
            chunk=p.stdout.read(1600)
            if len(chunk)!=1600:
                return
            values=array.array('h',chunk)
            if sys.byteorder!='little':
                values.byteswap()
            print(','.join(map(str,bands(values,state))),flush=True)
    except BrokenPipeError:
        pass
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=2)

if __name__=='__main__':
    try:
        monitor()
    except (OSError,subprocess.SubprocessError):
        pass
