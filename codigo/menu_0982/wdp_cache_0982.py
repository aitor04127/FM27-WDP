"""Bounded memoization of immutable disk reads by content hash, never live state.
The existing file gate still rehashes the inventory and rereads the live population.
"""
from collections import OrderedDict
from pathlib import Path
from identificar_guardado import inventory, make_guard
from registro import sha_file
from wdp_read_guard_0978 import BoundedDisk

class DiskCache:
    # Bound both count and decoded rows; avoid thrashing when many saves share a date.
    MAX_DECODED_FILES=16
    MAX_DECODED_ROWS=200_000
    def __init__(self, trace, *, scan=inventory, disk_factory=BoundedDisk, hasher=sha_file,preferred_name=lambda:None):
        self.trace=trace;self.scan=scan;self.disk_factory=disk_factory;self.hasher=hasher
        self.headers=OrderedDict();self.decoded=OrderedDict();self.preferred_name=preferred_name
    @staticmethod
    def store(cache,key,value,limit):
        cache[key]=value;cache.move_to_end(key)
        while len(cache)>limit:cache.popitem(last=False)
    def __call__(self,reg,folder):
        disk=self.disk_factory(self.trace); keys={}
        def scan(p):
            self.trace('inventory_start');r=self.scan(p);keys.clear();keys.update({Path(a).resolve():h for h,paths in r.items() for a in paths});self.trace('inventory_ok',distinct=len(r));return r
        def read_cached(op,path):
            path=Path(path).resolve();key=keys.get(path)
            if key is None:raise ValueError('Archivo no inventariado')
            cache,limit=(self.headers,64) if op=='header' else (self.decoded,self.MAX_DECODED_FILES)
            if key in cache:
                self.trace('disk_'+op+'_cache_hit',file=path.name);cache.move_to_end(key);return cache[key]
            value=getattr(disk,op)(path)
            if op=='header':
                if self.hasher(path)[0]!=key:raise ValueError('Cabecera de archivo cambiado')
            elif value.get('sha')!=key:raise ValueError('Decodificacion de archivo cambiado')
            if op=='header':self.store(cache,key,value,limit)
            elif isinstance(value.get('rows'),list) and len(value['rows'])<=self.MAX_DECODED_ROWS:
                self.store(cache,key,value,limit)
                while sum(len(v['rows']) for v in cache.values())>self.MAX_DECODED_ROWS:cache.popitem(last=False)
            return value
        inner=make_guard(reg,folder,decode_file=lambda p:read_cached('decode',p),read_header=lambda p:read_cached('header',p),scan=scan,preferred_name=self.preferred_name())
        def guard(reader,state):
            self.trace('gate_start',initial=state is None)
            r=inner(reader,state)
            self.trace('gate_result',status=r['status'],uncertain=r.get('uncertain',[]),
                       differences=r.get('differences'))
            return r
        return guard
