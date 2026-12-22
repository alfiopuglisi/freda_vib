"""Wait until the lab network (VPN) answers (WebDAQ and workstation), then exit 0. Exit 1 after the deadline.
  python wait_vpn.py <max hours>"""
import socket, sys, time
deadline = time.time() + float(sys.argv[1]) * 3600
def up(h, p):
    try:
        socket.create_connection((h, p), timeout=4).close(); return True
    except OSError:
        return False
while time.time() < deadline:
    if up('192.168.30.61', 80) and up('192.168.30.100', 22):
        time.sleep(60)                       # let the VPN settle, then check again
        if up('192.168.30.61', 80) and up('192.168.30.100', 22):
            print(time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime()), 'VPN up', flush=True); sys.exit(0)
    time.sleep(30)
print('VPN not up before the deadline'); sys.exit(1)
