"""Hidden Tk source GUI smoke; no real profile, actual external app, clipboard, or network."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from unittest.mock import Mock
import tempfile,json
import wish_atlas_export as app
real_tk=tk.Tk
with tempfile.TemporaryDirectory(prefix='atlas RC hidden GUI ') as td:
    d=Path(td)
    previous=d/'wish_history.json'
    old=d/'WishAtlas.exe';old.write_bytes(b'SYNTHETIC, NEVER EXECUTE')
    converted=d/'previous atlas result.json';demo_out=d/'synthetic gui demo.json'
    destinations=iter([converted,demo_out])
    consent=[];warnings=[];fake_runner=Mock()
    messagebox.askyesno=lambda *a,**k: consent.append((a[0],a[1])) or True
    messagebox.showinfo=lambda *a,**k: None
    messagebox.showwarning=lambda *a,**k: warnings.append(a[0])
    filedialog.askopenfilename=lambda **kw:str(old)
    filedialog.asksaveasfilename=lambda **kw:str(next(destinations))
    app.expected_previous_output=lambda:previous
    original_bridge=app.launch_external_atlas
    app.launch_external_atlas=lambda p,confirm:original_bridge(p,confirm,fake_runner)
    def create_hidden():
        window=real_tk();window.withdraw()
        def all_widgets(w):
            for c in w.winfo_children():
                yield c
                yield from all_widgets(c)
        def smoke():
            assert window.state()=='withdrawn'
            controls={w.cget('text'):w for w in all_widgets(window) if isinstance(w,ttk.Button)}
            bridge=controls['Открыть прежний локальный Atlas…']
            read=controls['Прочитать журнал прежнего Atlas']
            save=controls['Сохранить новый JSON']
            demo=controls['Симуляция первой истории (ДЕМО)']
            assert save.instate(['disabled'])
            bridge.invoke()
            assert any(str(old) in msg for _,msg in consent)
            fake_runner.assert_called_once_with([str(old)],cwd=str(old.parent),shell=False)
            read.invoke()
            assert not previous.exists() and save.instate(['disabled']) and len(warnings)==1
            # Simulate the old independent app having just created its own new history.
            row={"uid":"123456789","id":"9100000000000000001","gacha_type":"301","time":"2026-12-01 10:00:00","name":"Кадзуха","item_type":"Персонажи","rank_type":"5"}
            previous.write_text(json.dumps({'wishes':[row],'unknown':'SYNTHETIC_NEVER_EXPORT'}),'utf-8')
            before=previous.read_bytes()
            read.invoke()
            assert any(str(previous) in msg for _,msg in consent)
            assert save.instate(['!disabled'])
            save.invoke()
            real_format=json.loads(converted.read_text('utf-8'))
            assert real_format['uid']==row['uid'] and len(real_format['records'])==1 and 'demo' not in real_format
            assert 'SYNTHETIC_NEVER_EXPORT' not in converted.read_text('utf-8') and previous.read_bytes()==before
            demo.invoke()
            assert any(title=='Офлайн-симуляция первого импорта' for title,_ in consent)
            assert save.instate(['!disabled'])
            save.invoke()
            assert json.loads(demo_out.read_text('utf-8'))['demo'] is True
            assert len(json.loads(demo_out.read_text('utf-8'))['records'])==4
            assert len(warnings)==1 and window.state()=='withdrawn'
            window.destroy()
        window.mainloop=smoke
        return window
    tk.Tk=create_hidden
    assert app.gui()==0
    print('Hidden source GUI PASS: mock trusted external app consent -> absent result -> synthetic first result saved -> exact-path consent -> convert/save -> demo remains separate')
