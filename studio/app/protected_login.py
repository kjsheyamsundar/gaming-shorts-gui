"""Per-user Windows DPAPI. No plaintext token files or access tokens on disk."""
import ctypes as c
import json, re, secrets
from ctypes import wintypes as w
from pathlib import Path

class Blob(c.Structure):
    _fields_=[('length',w.DWORD),('data',c.c_void_p)]

def protect(raw, decrypt=False):
    src=c.create_string_buffer(raw)
    incoming=Blob(len(raw),c.addressof(src))
    result=Blob()
    dll=c.WinDLL('crypt32',use_last_error=True)
    fn=dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    fn.argtypes=[c.POINTER(Blob),c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p,w.DWORD,c.POINTER(Blob)]
    fn.restype=w.BOOL
    free=c.WinDLL('kernel32').LocalFree
    free.argtypes=[c.c_void_p]
    free.restype=c.c_void_p
    try:
        # CRYPTPROTECT_UI_FORBIDDEN only. Never use CRYPTPROTECT_LOCAL_MACHINE.
        if not fn(c.byref(incoming),None,None,None,None,1,c.byref(result)):
            raise c.WinError(c.get_last_error())
        return c.string_at(result.data,result.length)
    finally:
        c.memset(src,0,len(raw))
        if result.data:
            c.memset(result.data,0,result.length)
            free(result.data)

def location(root):
    return root/'youtube-user.dpapi'

def save(root,channel,cred,scopes):
    if not cred.refresh_token or not cred.client_id or not cred.client_secret:
        raise ValueError('No refresh credentials')
    if not re.fullmatch(r'UC[\w-]{22}',channel):raise ValueError('Invalid channel')
    if cred.granted_scopes and set(cred.granted_scopes)!=set(scopes):
        raise ValueError('Unexpected permissions')
    data=dict(channel=channel,client_id=cred.client_id,client_secret=cred.client_secret,
              refresh_token=cred.refresh_token,scopes=list(scopes),version=1)
    ciphertext=protect(json.dumps(data).encode())
    tmp=root/(secrets.token_hex(16)+'.tmp')
    try:
        with tmp.open('xb') as f:f.write(ciphertext)
        tmp.replace(location(root))
    finally:tmp.unlink(missing_ok=True)

def read(root,scopes):
    path=location(root)
    if path.is_symlink() or path.stat().st_size>65536:raise ValueError('Invalid saved account')
    data=json.loads(protect(path.read_bytes(),True))
    if (data['version']!=1 or data['scopes']!=list(scopes) or
        not re.fullmatch(r'UC[\w-]{22}',data['channel'])):
        raise ValueError('Saved account needs new consent')
    return data

def forget(root):
    location(root).unlink(missing_ok=True)
