"""Version explicitly selected .arkwork files locally, outside Git and the game."""
import argparse, hashlib, json, os, re
from datetime import datetime
from pathlib import Path

STORE=Path(__file__).resolve().parents[1]/'local-data/projects'

def archive(path,root=STORE):
    path=Path(path)
    if path.suffix.casefold()!='.arkwork' or not path.is_file() or path.stat().st_size>48*1024*1024:
        raise ValueError('请选择有效的工坊 .arkwork 工程，单个文件不超过 48 MB')
    data=path.read_bytes()
    src=json.loads(data)
    if not isinstance(src,dict) or src.get('arkArchitect')!=1:raise ValueError('无法识别工程版本')
    t=json.loads(src['templateText']) if 'templateText' in src else src.get('template')
    if not isinstance(t,dict) or not isinstance(t.get('entries'),list):
        raise ValueError('工程缺少构件列表')
    key=hashlib.sha256(data).hexdigest()
    label=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(t.get('name',''))).strip()[:42].rstrip(' .') or '未命名'
    # Prefix avoids Windows-reserved filenames. The date belongs to the backup.
    folder=root/('ARK-'+label)
    if not folder.resolve().is_relative_to(root.resolve()):raise ValueError('目录超出工程归档区')
    folder.mkdir(parents=True,exist_ok=True)
    token=key[:16]
    for file in folder.glob('*-'+token+'.arkwork'):
        if file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest()==key:return file,False
    name=datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-'+str(len(t['entries']))+'pcs-'+token+'.arkwork'
    dest=folder/name
    with dest.open('xb') as out:out.write(data)
    if dest.read_bytes()!=data:raise IOError('校验失败，来源文件仍在原处')
    return dest,True

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('projects',nargs='*',type=Path)
    paths=cli.parse_args().projects
    if paths:
        for file in paths:
            dest,added=archive(file)
            print('SAVED' if added else 'UNCHANGED',dest)
    else:
        import tkinter as tk
        from tkinter import filedialog,messagebox
        window=tk.Tk()
        window.withdraw()
        chosen=filedialog.askopenfilenames(title='选择要存版本的方舟工坊工程',filetypes=[('方舟建筑工坊','*.arkwork')])
        results=[]
        for src in chosen:
            try:
                dest,added=archive(src)
                results.append(('已归档  ' if added else '已有相同版本  ')+dest.parent.name+' / '+dest.name)
            except (OSError,ValueError,TypeError) as e:
                results.append('未归档  '+Path(src).name+'　'+str(e))
        if results:
            messagebox.showinfo('方舟建筑工坊 · 本机工程归档','\n'.join(results)+'\n\n'+str(STORE))
            if STORE.is_dir() and os.name=='nt':os.startfile(STORE)
        window.destroy()
