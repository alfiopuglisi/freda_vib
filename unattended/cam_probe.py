"""Run on wsmorfred1: one short extra connection to the C-RED One CLI (192.168.3.40:2636).
Sends the given commands one by one, prints the replies, closes. Never sends 'save'."""
import socket, sys, time
cmds = sys.argv[1:] or ['ptfrequ']
assert not any(c.strip().startswith('save') for c in cmds)
s = socket.create_connection(('192.168.3.40', 2636), timeout=5)
def read():
    buf = b''; t0 = time.time()
    while time.time() - t0 < 5:
        try:
            b = s.recv(1024)
        except socket.timeout:
            break
        if not b:
            print('<connection closed by camera>'); break
        buf += b
        if b'fli-cli>' in buf[1:]:
            break
    return buf.decode(errors='replace')
print('banner:', repr(read()))
for c in cmds:
    s.sendall((c + '\n').encode())
    print(c, '->', repr(read()))
s.close()
