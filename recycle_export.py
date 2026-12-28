"""Recycle only confirmed, unchanged GUI exports. No permanent-delete fallback."""
import ctypes as c
import hashlib, re, sqlite3, uuid
from contextlib import closing
from pathlib import Path

def recycle(path):
    # IFileOperation with FOFX_RECYCLEONDELETE on Windows 10/11.
    ole=c.OleDLL('ole32')
    shell=c.OleDLL('shell32')
    ptr=c.c_void_p
    guid=lambda s: c.create_string_buffer(uuid.UUID(s).bytes_le)
    def call(obj,index,args,*values):
        vtable=c.cast(obj,c.POINTER(c.POINTER(ptr))).contents
        hr=c.WINFUNCTYPE(c.c_long,ptr,*args)(vtable[index])(obj,*values)
        if hr<0: raise OSError(hr,'Shell operation failed')
    ole.CoInitializeEx(None,2)
    op,item=ptr(),ptr()
    try:
        ole.CoCreateInstance(guid('3ad05575-8857-4850-9277-11b85bdb8e09'),None,1,
                             guid('947aab5f-0a5c-4c13-b4d6-4bf7836fc9f8'),c.byref(op))
        shell.SHCreateItemFromParsingName(str(path),None,guid('43826d1e-e718-42ee-bc55-a1e261c37bfe'),c.byref(item))
        call(op,5,[c.c_uint],0x80000|0x40|0x4|0x400)
        call(op,18,[ptr,ptr],item,None)
        call(op,21,[])
        aborted=c.c_int()
        call(op,22,[ptr],c.byref(aborted))
        if aborted.value or path.exists(): raise OSError('Not recycled')
    finally:
        for obj in (item,op):
            if obj: call(obj,2,[])
        ole.CoUninitialize()

def cleanup(root,key):
    with closing(sqlite3.connect(root/'queue.sqlite',timeout=10,isolation_level=None)) as db:
        db.row_factory=sqlite3.Row
        row=db.execute("SELECT * FROM clips WHERE digest=? AND state='Uploaded'",(key,)).fetchone()
        if not row or not re.match(r'^[A-Za-z0-9_-]{11} ',row['detail'] or ''):
            return 'No confirmed upload'
        if 'Recycle Bin' in row['detail']: return 'Already recycled'
        p=Path(row['output'])
        folder=root/'Shorts'
        if (p.parent!=folder or folder.resolve()!=root.resolve()/'Shorts' or p.resolve()!=p
            or not p.name.endswith('-'+key[:16]+'.mp4') or not p.is_file()
            or p.stat().st_nlink!=1 or p.resolve()==Path(row['source']).resolve()):
            return 'Missing or ineligible export'
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=row['rendered']:
                return 'Changed export kept'
        recycle(p)
        db.execute("UPDATE clips SET detail=detail||' | Recycle Bin' WHERE digest=? AND state='Uploaded'",(key,))
        return 'Recycle Bin'
