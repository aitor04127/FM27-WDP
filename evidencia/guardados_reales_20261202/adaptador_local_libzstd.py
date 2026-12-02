# Local Linux analysis adapter; uses real libzstd streaming, not a mock.
import ctypes as C
lib=C.CDLL('libzstd.so.1')
class ZstdError(Exception): pass
class In(C.Structure): _fields_=[('src',C.c_void_p),('size',C.c_size_t),('pos',C.c_size_t)]
class Out(C.Structure): _fields_=[('dst',C.c_void_p),('size',C.c_size_t),('pos',C.c_size_t)]
for name,args,ret in [('ZSTD_createDCtx',[],C.c_void_p),('ZSTD_freeDCtx',[C.c_void_p],C.c_size_t),('ZSTD_decompressStream',[C.c_void_p,C.POINTER(Out),C.POINTER(In)],C.c_size_t),('ZSTD_isError',[C.c_size_t],C.c_uint),('ZSTD_getErrorName',[C.c_size_t],C.c_char_p)]:
 f=getattr(lib,name);f.argtypes=args;f.restype=ret
class ZstdDecompressor:
 def __init__(self): self.eof=False;self.unused_data=b''
 def decompress(self,data,max_length=-1):
  data=bytes(data); src=C.create_string_buffer(data); i=In(C.cast(src,C.c_void_p),len(data),0); ctx=lib.ZSTD_createDCtx(); chunks=[]; total=0
  if not ctx: raise MemoryError()
  try:
   while max_length<0 or total<max_length:
    n=131072 if max_length<0 else min(131072,max_length-total); buf=C.create_string_buffer(n); o=Out(C.cast(buf,C.c_void_p),n,0); before=i.pos
    r=lib.ZSTD_decompressStream(ctx,C.byref(o),C.byref(i))
    if lib.ZSTD_isError(r): raise ZstdError(lib.ZSTD_getErrorName(r).decode())
    chunks.append(buf.raw[:o.pos]);total+=o.pos
    if r==0: self.eof=True;self.unused_data=data[i.pos:];break
    if i.pos==before and not o.pos:break
   return b''.join(chunks)
  finally: lib.ZSTD_freeDCtx(ctx)
