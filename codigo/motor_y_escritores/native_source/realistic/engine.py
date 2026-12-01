"""Deterministic FM27 evolution model. No process access or game writes."""
from dataclasses import dataclass, asdict
import math
from typing import Optional

@dataclass(frozen=True)
class Player:
    ca: int
    pa: int
    age: int
    goalkeeper: bool = False

@dataclass(frozen=True)
class Season:
    year: int  # year in which the evaluated season ends
    rating: float
    rated_matches: int
    minutes: Optional[int]
    level: float
    expected: float = 6.85
    award_pa: int = 0
    award_ca: int = 0
    injury: Optional[bool] = None
    promoted: Optional[bool] = None

@dataclass(frozen=True)
class Observation:
    year: int
    relative_rating: float
    participation: float
    level: float

@dataclass(frozen=True)
class Decision:
    status: str
    ca: int
    pa: int
    new_ca: int
    new_pa: int
    reasons: tuple
    observation: Optional[Observation] = None
    @property
    def delta_ca(self): return self.new_ca-self.ca
    @property
    def delta_pa(self): return self.new_pa-self.pa
    def to_dict(self): return dict(asdict(self), delta_ca=self.delta_ca, delta_pa=self.delta_pa)

def rounded(v):
    return int(math.copysign(math.floor(abs(v)+0.5+1e-10),v))

def base(r):
    for threshold,p,c in [(6.40,-5,-3),(6.60,-3,-2),(6.75,-1,-1),(6.95,0,0),(7.10,1,0),(7.30,2,1),(7.50,4,2)]:
        if r < threshold-1e-10: return p,c
    return 6,3

def participation(matches, minutes):
    a=0 if matches<15 else .5 if matches<25 else .75 if matches<35 else 1
    if minutes is None: return a
    m=0 if minutes<900 else .5 if minutes<1800 else .75 if minutes<2700 else 1
    return min(a,m)

def evaluate(p: Player, s: Season, history=(), *, allow_missing_minutes=False):
    def unchanged(status,*reasons): return Decision(status,p.ca,p.pa,p.ca,p.pa,tuple(reasons))
    if not (type(p.ca) is type(p.pa) is type(p.age) is int and 1<=p.ca<=p.pa<=200 and 14<=p.age<=65):
        return unchanged('invalid','CA/PA/edad no validos')
    if not (type(s.year) is int and 1900<=s.year<=2200 and math.isfinite(s.rating) and 1<=s.rating<=10 and math.isfinite(s.expected) and 1<=s.expected<=10 and .5<=s.level<=1 and type(s.rated_matches) is int and s.rated_matches>=0 and (s.minutes is None or (type(s.minutes) is int and s.minutes>=0)) and type(s.award_pa) is type(s.award_ca) is int and 0<=s.award_pa<=2 and 0<=s.award_ca<=1):
        return unchanged('invalid','Estadisticas no validas')
    if s.minutes is None and not allow_missing_minutes: return unchanged('missing_minutes','No se estiman minutos en modo estricto')
    part=participation(s.rated_matches,s.minutes)
    if part==0: return unchanged('insufficient','Menos de 15 partidos valorados o 900 minutos')
    eff=p.age-3 if p.goalkeeper and p.age>=25 else p.age
    af=1 if eff<=21 else .75 if eff<=24 else .5 if eff<=27 else .25 if eff<=30 else 0
    nf=.5 if eff<=18 else .75 if eff<=21 else 1 if eff<=30 else 0
    cf=.75 if eff<=18 else 1 if eff<=24 else .75 if eff<=28 else .5
    pf=1 if p.pa<180 else .5 if p.pa<190 else .25 if p.pa<195 else 0
    gf=1 if p.pa-p.ca<=10 else .75 if p.pa-p.ca<=25 else .5
    r=s.rating-s.expected+6.85
    obs=Observation(s.year,r,part,s.level)
    old={o.year:o for o in history if o.year<s.year}
    prev=old.get(s.year-1); older=old.get(s.year-2)
    points=[(r,.60)]
    if prev: points.append((prev.relative_rating,.25))
    if older: points.append((older.relative_rating,.15))
    blend=sum(x*w for x,w in points)/sum(w for _,w in points)
    bp,_=base(blend); _,bc=base(r)
    if r>=6.75 and bp<0 or r<6.95 and bp>0: bp=0
    reasons=[f'Nota relativa {r:.2f}; memoria {blend:.2f}',f'Participacion {part:.0%}; nivel {s.level:.0%}']
    if s.minutes is None: reasons.append('Solo simulacion: minutos desconocidos; participacion por partidos')
    if s.expected==6.85: reasons.append('Referencia general 6,85 o expectativa coincidente')
    if s.injury is None: reasons.append('Historial de lesiones no disponible')
    if s.promoted is None: reasons.append('Adaptacion de categoria no verificada')
    good=lambda o,threshold: o is not None and o.participation>=.75 and o.relative_rating>=threshold and o.level>=.8
    sustained=part>=.75 and s.level>=.8 and r>=7.20 and good(prev,7.20)
    exceptional=sustained and r>=7.45 and good(prev,7.35) and good(older,7.20)
    if sustained and r>=7.4 and good(prev,7.4) and eff<=27: bp+=2
    if bp<0 and (not prev or prev.relative_rating>=6.75): bp=max(bp,-1)
    if r>=6.95: bp+=s.award_pa; bc+=s.award_ca
    if exceptional and 28<=eff<=33: af=max(af,.25); reasons.append('Excepcion de maduracion tardia')
    dp=rounded(bp*(af*pf*gf if bp>0 else nf)*part*s.level)
    if sustained and (eff<=30 or exceptional and eff<=33) and dp>=0:
        dp+=rounded((2+2*exceptional)*pf*s.level)
        reasons.append('Rendimiento alto sostenido' if not exceptional else 'Tres temporadas de rendimiento excepcional')
    if dp<0 and (r>=6.65 or not prev or prev.relative_rating>=6.75): dp=max(dp,-1)
    if dp<0 and (s.injury is True or s.promoted is True): dp=0; reasons.append('Proteccion de potencial por lesion o adaptacion')
    dc=rounded(bc*cf*part*s.level)
    if dc<0 and (s.injury is True or s.promoted is True): dc=max(dc,-1)
    dp=max(-5,min(8 if exceptional else 6,dp)); dc=max(-3,min(3,dc))
    # Never reduce PA below the existing CA. Do not indirectly force attribute loss.
    pa=max(p.ca,min(200,p.pa+dp)); ca=max(1,min(pa,p.ca+dc))
    return Decision('preview_not_applied',p.ca,p.pa,ca,pa,tuple(reasons),obs)
