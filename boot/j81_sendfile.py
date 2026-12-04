#!/usr/bin/env python3
"""Send a file to the booted J81 stage over the USB serial console (base64 through the BusyBox shell, ~4 KB/s): j81_sendfile.py LOCAL REMOTE. Used for hot-swapping the runner, replays and test scripts without a new DFU boot (2026-12-04). The device node is the stage payload's constant serial /dev/cu.usbmodemj81_gpu_stage1; a large file takes a while (126 KB in ~50 s)."""
import sys, base64, os, termios, time, select
dev="/dev/cu.usbmodemj81_gpu_stage1"
src, dst = sys.argv[1], sys.argv[2]
fd=os.open(dev, os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK)
a=termios.tcgetattr(fd); a[0]=0; a[1]=0; a[2]=termios.CS8|termios.CREAD|termios.CLOCAL; a[3]=0; a[4]=a[5]=termios.B115200
termios.tcsetattr(fd, termios.TCSANOW, a)
def drain(t=0.3):
    end=time.time()+t
    while time.time()<end:
        r,_,_=select.select([fd],[],[],0.05)
        if r:
            try: os.read(fd,65536)
            except BlockingIOError: pass
def send(cmd):
    os.write(fd,(cmd+"\n").encode()); drain(0.15)
data=base64.b64encode(open(src,"rb").read()).decode()
send("stty -echo; rm -f %s.b64"%dst)
for i in range(0,len(data),600):
    send("echo %s >> %s.b64"%(data[i:i+600],dst))
send("base64 -d %s.b64 > %s; chmod +x %s; rm -f %s.b64; stty echo; ls -l %s"%(dst,dst,dst,dst,dst))
drain(1.0)
