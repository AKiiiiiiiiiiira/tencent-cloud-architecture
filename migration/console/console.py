"""Local-only launcher for the existing Tencent SSH forwards."""
import ctypes as ct
import os, re, sys, time, threading, queue, subprocess, webbrowser, functools
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import messagebox
import psutil

TITLE = '腾讯云管理中心 · Studio'
ROOT = Path(__file__).resolve().parents[2]
SSH = Path(os.environ['SystemRoot'])/'System32/OpenSSH/ssh.exe'
KEY = Path.home()/'.ssh/studio_ed25519'
HOST = 'ubuntu@studio.example.com'
OPTIONS = [str(SSH),'-i',str(KEY),'-o','IdentitiesOnly=yes','-o','BatchMode=yes',
           '-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','ConnectionAttempts=1']
APPS = [
    ('1Panel','主机与文件管理',(18080,),'/assets/js/index-'),
    ('Coolify','应用部署与运行日志',(8000,6001,6002),'<title>Coolify'),
    ('GoAccess','入口请求与 IP 统计',(18082,),'<title>Studio · 访问统计'),
    ('Umami','访客与应用切换分析',(18083,),'<title>Umami')]
PORTS = {p for _,_,ports,_ in APPS for p in ports}
QUIET = dict(creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
STARTUP = Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup/StudioCloudConsole.cmd'
MARKER = b'@rem StudioCloudConsole-v1\r\n'
def auto_enable(on):
    if STARTUP.exists():
        if not STARTUP.read_bytes().startswith(MARKER):
            raise OSError('同名文件已存在，未修改')
        if not on:
            STARTUP.unlink()
            return
    if on:
        exe=Path(sys.executable).with_name('pythonw.exe')
        line='@echo off\r\n@chcp 65001 >nul\r\nstart "" "'+str(exe)+'" "'+str(Path(__file__).resolve())+'" --quiet\r\n'
        STARTUP.write_bytes(MARKER+line.encode('utf8'))

def forward(p):
    return f'127.0.0.1:{p}:127.0.0.1:{p}'

def trusted(pid,p):
    try:
        proc=psutil.Process(pid)
        args=proc.cmdline()
        return (Path(proc.exe())==SSH and args[-1]==HOST and str(KEY) in args
                and 'StrictHostKeyChecking=yes' in args
                and any(x=='-L' and y==forward(p) for x,y in zip(args,args[1:])))
    except (psutil.Error,IndexError,ValueError,OSError):
        return False

def listeners():
    result={}
    for c in psutil.net_connections('tcp4'):
        if c.status!=psutil.CONN_LISTEN or c.laddr.port not in PORTS or c.laddr.ip not in ('127.0.0.1','0.0.0.0'):
            continue
        p=c.laddr.port
        valid=c.laddr.ip=='127.0.0.1' and c.pid and trusted(c.pid,p)
        result[p]=c.pid if valid and result.get(p,True) else False
    return result

@functools.lru_cache(maxsize=1)
def panel_url():
    command="sudo -n sed -n 's/^URL: //p' /root/1panel-first-login.txt"
    ret=subprocess.run(OPTIONS+[HOST,command],stdout=subprocess.PIPE,timeout=13,**QUIET)
    url=ret.stdout.decode('ascii','ignore').strip()
    if ret.returncode==0 and re.fullmatch(r'http://127\.0\.0\.1:18080/[a-zA-Z0-9_-]+',url):
        return url

def connect(ports):
    flags=['-NT','-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=30','-o','ServerAliveCountMax=3']
    for p in ports: flags+=['-L',forward(p)]
    return subprocess.Popen(OPTIONS+flags+[HOST],stdout=subprocess.DEVNULL,**QUIET)

def probe(app,live):
    name,_,ports,signature=app
    p=ports[0]
    for port in ports:
        if port in live and not live[port]:return f'{port} 端口被占用',None
        if not live.get(port):return f'{port} 未连接',None
    try:
        url=panel_url() if p==18080 else f'http://127.0.0.1:{p}/'
        if not url:
            panel_url.cache_clear()
            return '安全入口读取失败',None
        # Do not follow redirects to another origin.
        import http.client
        from urllib.parse import urlsplit,urljoin
        check=url
        for _ in range(4):
            parsed=urlsplit(check)
            if parsed.scheme!='http' or parsed.netloc!=f'127.0.0.1:{p}':break
            conn=http.client.HTTPConnection('127.0.0.1',p,timeout=6)
            try:
                conn.request('GET',parsed.path or '/')
                response=conn.getresponse()
                if response.status in (301,302,303,307,308):
                    check=urljoin(check,response.getheader('Location',''))
                    continue
                if response.status==200 and signature.encode() in response.read(1500000):
                    return '已连接',url
                break
            finally:conn.close()
        if p==18080:panel_url.cache_clear()
        return '页面校验失败',None
    except Exception:return '连接超时或中断',None

def check(repair):
    live=listeners()
    if repair:
        started=[]
        for _,_,ports,_ in APPS:
            missing=[p for p in ports if p not in live]
            if missing and not any(live.get(p) is False for p in ports):
                started.append(connect(missing))
        if started:
            for _ in range(25):
                time.sleep(.4)
                live=listeners()
                if PORTS.issubset(live) or all(proc.poll() is not None for proc in started):break
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(lambda a:probe(a,live),APPS))

def main():
    user=ct.windll.user32
    kernel=ct.windll.kernel32
    kernel.CreateMutexW.restype=ct.c_void_p
    mutex=kernel.CreateMutexW(None,False,'Local\\StudioCloudConsole_124_221_19_221')
    if mutex and kernel.GetLastError()==183:
        h=user.FindWindowW(None,TITLE)
        if h:
            user.ShowWindow(h,9)
            user.SetForegroundWindow(h)
        return
    user.SetProcessDPIAware()
    root=tk.Tk()
    root.title(TITLE)
    bg='#eff3f5';ink='#132f39';teal='#087460'
    root.configure(bg=bg)
    root.resizable(False,False)
    def label(parent,text,size=10,fg=ink,bold=False,**kw):
        return tk.Label(parent,text=text,bg=parent['bg'],fg=fg,font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),**kw)
    def button(parent,text,cb):
        return tk.Button(parent,text=text,command=cb,relief='flat',bd=0,padx=16,pady=7,bg=ink,fg='white',disabledforeground='#9aacae',activebackground=teal,activeforeground='white',cursor='hand2',font=('Microsoft YaHei UI',10))
    bar=tk.Frame(root,bg=ink)
    bar.pack(fill='x')
    label(bar,'腾讯云管理中心',17,'white',True).pack(side='left',padx=22,pady=17)
    counter=label(bar,'正在检测…',10,'#a5e5d5')
    counter.pack(side='right',padx=20)
    pane=tk.Frame(root,bg=bg)
    pane.pack(padx=20,pady=13)
    states=[];buttons=[];urls=[None]*4
    def launch(i):
        current=listeners()
        if urls[i] and all(current.get(p) for p in APPS[i][2]):
            webbrowser.open_new_tab(urls[i])
        else:refresh()
    for i,(name,desc,ports,_) in enumerate(APPS):
        row=tk.Frame(pane,bg='white')
        row.pack(fill='x',pady=4)
        left=tk.Frame(row,bg='white')
        left.pack(side='left',padx=16,pady=11)
        label(left,name,13,bold=True,width=19,anchor='w').pack()
        label(left,desc+'  ·  '+str(ports[0]),9,'#526a77',anchor='w').pack(fill='x')
        status=label(row,'检测中',10,'#607985',width=19)
        status.pack(side='left')
        states.append(status)
        b=button(row,'打开  ↗',lambda i=i:launch(i))
        b.pack(side='right',padx=16)
        b.config(state='disabled')
        buttons.append(b)
    events=queue.Queue()
    busy=False
    def work():
        try:events.put(check(True))
        except Exception:events.put([('请检查本机 SSH',None)]*4)
    def refresh():
        nonlocal busy
        if busy:return
        busy=True
        retry.config(state='disabled')
        counter.config(text='正在检测与补连…')
        threading.Thread(target=work,daemon=True).start()
        root.after(150,poll)
    def poll():
        nonlocal busy
        try:results=events.get_nowait()
        except queue.Empty:
            root.after(150,poll)
            return
        busy=False
        retry.config(state='normal')
        for i,(msg,url) in enumerate(results):
            urls[i]=url
            states[i].config(text='●  '+msg,fg=teal if url else '#aa5120')
            buttons[i].config(state='normal' if url else 'disabled')
        counter.config(text=f'{sum(bool(v) for v in urls)} / 4 已连接    ·    '+time.strftime('%H:%M:%S'))
    def toggle():
        try:auto_enable(auto.get())
        except OSError:
            auto.set(not auto.get())
            messagebox.showerror(TITLE,'无法更新登录启动项，请检查启动目录或同名文件。')
    footer=tk.Frame(root,bg=bg)
    footer.pack(fill='x',padx=20)
    auto=tk.BooleanVar(value=STARTUP.exists() and STARTUP.read_bytes().startswith(MARKER))
    tk.Checkbutton(footer,variable=auto,text='登录 Windows 后自动连接',command=toggle,bg=bg,fg=ink,font=('Microsoft YaHei UI',10)).pack(side='left')
    retry=button(footer,'检测并补连',refresh)
    retry.pack(side='right')
    label(root,'仅限本机访问  ·  关闭窗口后保留连接  ·  断线时请重新打开管理中心',9,'#536674').pack(pady=13)
    def periodic():
        refresh()
        root.after(90000,periodic)
    if '--quiet' in sys.argv:root.iconify()
    periodic()
    root.mainloop()

if __name__=='__main__':
    if '--check' in sys.argv:
        for app,(status,_) in zip(APPS,check(False)):print(app[0],status)
    else:main()
