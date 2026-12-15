import console as c
from unittest.mock import patch
import tempfile,socket,time
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp, patch.object(c,'STARTUP',Path(tmp)/'test.cmd'):
    c.auto_enable(True)
    assert c.STARTUP.read_bytes().startswith(c.MARKER)
    c.auto_enable(False)
    assert not c.STARTUP.exists()
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    sock.listen()
    port=sock.getsockname()[1]
    with patch.object(c,'PORTS',{port}),patch.object(c,'APPS',[('test','',(port,),'TEST')]),patch.object(c,'connect') as launch:
        assert not c.check(True)[0][1]
        launch.assert_not_called()
with patch.object(c,'PORTS',{port}),patch.object(c,'APPS',[('test','',(port,),'TEST')]):
    spawned=[]
    orig=c.connect
    def connect(ports):
        proc=orig(ports)
        spawned.append(proc)
        return proc
    try:
        with patch.object(c,'connect',connect),patch.object(c,'probe',lambda app,live:(None,live.get(port))):
            first=c.check(True)[0][1]
            second=c.check(True)[0][1]
            assert first and first==second and len(spawned)==1
    finally:
        for proc in spawned:
            proc.terminate()
            proc.wait(timeout=5)
print('temporary startup, occupied port, reconnect, reuse: PASS')
def inspect(root):
    root.withdraw()
    deadline=time.monotonic()+20
    def widgets(w):
        for item in w.winfo_children():
            yield item
            yield from widgets(item)
    while time.monotonic()<deadline:
        root.update()
        if any('4 / 4' in str(w.cget('text')) for w in widgets(root) if isinstance(w,c.tk.Label)):
            assert len([w for w in widgets(root) if isinstance(w,c.tk.Button) and w.cget('state')=='normal'])==5
            print('UI: PASS',root.winfo_reqwidth(),root.winfo_reqheight())
            root.destroy()
            return
        time.sleep(.1)
    raise TimeoutError()
with patch.object(c,'TITLE','Studio Console Test'),patch.object(c.tk.Tk,'mainloop',inspect):
    c.main()
