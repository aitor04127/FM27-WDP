"""Explicit per-save configuration and PREVIEW history. Never records game edits as applied."""
import sqlite3, json
from engine import Observation

class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS saves(id TEXT PRIMARY KEY, enabled INTEGER NOT NULL CHECK(enabled IN(0,1)), first_year INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS preview(save_id TEXT NOT NULL REFERENCES saves(id), uid INTEGER NOT NULL, year INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(save_id,uid,year));''')
    def close(self): self.db.close()
    def configure(self,save,enabled,first_year=None):
        if not isinstance(save,str) or not save.strip() or len(save)>128: raise ValueError('Identificador de partida invalido')
        with self.db:
            old=self.db.execute('SELECT first_year FROM saves WHERE id=?',(save,)).fetchone()
            if old:
                if first_year is not None and first_year!=old[0]: raise ValueError('No se puede cambiar el ano inicial de una partida existente')
                self.db.execute('UPDATE saves SET enabled=? WHERE id=?',(int(bool(enabled)),save))
            else:
                if type(first_year) is not int or not 1900<=first_year<=2200: raise ValueError('Indica el primer ano evaluable de la partida')
                self.db.execute('INSERT INTO saves VALUES(?,?,?)',(save,int(bool(enabled)),first_year))
    def first_year(self,save):
        row=self.db.execute('SELECT first_year FROM saves WHERE id=?',(save,)).fetchone()
        return row[0] if row else None
    def enabled(self,save):
        row=self.db.execute('SELECT enabled FROM saves WHERE id=?',(save,)).fetchone()
        return bool(row and row[0])
    def exists(self,save,uid,year):
        return self.db.execute('SELECT 1 FROM preview WHERE save_id=? AND uid=? AND year=?',(save,uid,year)).fetchone() is not None
    def history(self,save,uid,year):
        rows=self.db.execute('SELECT data FROM preview WHERE save_id=? AND uid=? AND year<? AND year>=? ORDER BY year',(save,uid,year,year-2))
        return [Observation(**d['observation']) for (v,) in rows if (d:=json.loads(v)).get('observation')]
    def archive(self,save,rows):
        if not self.enabled(save): raise ValueError('Partida desactivada')
        with self.db:
            for row in rows:
                if row['status']!='preview_not_applied': continue
                if row['year']<self.first_year(save): raise ValueError('Temporada anterior a la activacion')
                self.db.execute('INSERT INTO preview VALUES(?,?,?,?)',(save,row['uid'],row['year'],json.dumps(row,ensure_ascii=False,allow_nan=False)))
    def rows(self,save,uid):
        return [json.loads(v) for (v,) in self.db.execute('SELECT data FROM preview WHERE save_id=? AND uid=? ORDER BY year DESC',(save,uid))]
