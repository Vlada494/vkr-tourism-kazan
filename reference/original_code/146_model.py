"""Three-valued checks for section 6, with object-level evidence and traceable overlays."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import math
from pathlib import Path
import re

from inspect_data import BASE, LOCAL, OLD, QUAL, ROOT, TOUR, csv_rows, sql

K1=OLD/'НИР-3_К1/Таблицы'
L23=LOCAL/'NIR3_LOCAL_STAGE2_3/03_Таблицы'
L1=LOCAL/'NIR3_LOCAL_STAGE1/Данные'
QA=LOCAL/'NIR3_LOCAL_STAGE1_QA/Данные'
OLD_DB=BASE/'Казань_К1_Пункт6.gpkg'
T1=TOUR/'gis/tourism_series.gpkg'
M_DB=TOUR/'gis/mentions_m.gpkg'
P1P4=ROOT/'2026-11-12/3-3-qgis-4-3-1/outputs/NIR3_P1_4_3/П1–П4_Карты_и_макеты_QGIS.zip'
QUAL_DB=QUAL/'Локальное_поле_Казань.gpkg'
NAMES={'z1':'6.1. Зоны туристского влияния','z2':'6.2. Зоны потенциала',
       'z3':'6.3. Зоны локальной ценности','z4':'6.4. Зоны конфликтов',
       'z5':'6.5. Зоны ограничений'}
RESTRICTIONS=('ACCESS_RESTRICTION','CONNECTION_BREAK','ACCESSIBILITY_RESTRICTION','DOCUMENTED_REGIME')
FOCUS=('baumana','gorkomet','german_switzerland','lyadsky','water_riviera','chasha','smena','alafuzov')


def and3(*values):
    return 0 if 0 in values else None if None in values else 1


def or3(*values):
    return 1 if 1 in values else None if None in values else 0


def ge1(value, lower_bound=0):
    return 1 if lower_bound>0 else None if value is None else int(value>=1)


def low(value, threshold):
    if value == 0:
        return 1
    if value is None or threshold is None:
        return None
    return int(value<=threshold)


def name_key(value):
    return ' '.join(re.findall(r'[a-zа-я0-9]+',(value or '').lower().replace('ё','е')))


def osm_ids(value):
    return set(re.findall(r'\b(?:node|way|relation)/\d+',value or ''))


def ref(path, locator=''):
    path=Path(path)
    try:
        key=path.relative_to(ROOT).as_posix()
    except ValueError:
        key=path.name
    return f'{key}#{locator}' if locator else key


@dataclass
class Unit:
    object_id: str
    name: str
    family: str
    geometry: object = None
    geometry_source: str = ''
    precision: str = ''
    scope: str = ''
    original: dict = field(default_factory=dict)
    result: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=lambda:defaultdict(list))
    uncertain: dict = field(default_factory=dict)
    resident_seen: set = field(default_factory=set)
    intersections: dict = field(default_factory=dict)

    def add(self, metric, entity_id, evidence_id, source, excerpt='', reason='', **extra):
        self.evidence[metric].append(dict(object_id=self.object_id,metric=metric,entity_id=entity_id,
            evidence_id=evidence_id,source=source,excerpt=excerpt,reason=reason,**extra))

    def ids(self, metric):
        return {r['entity_id'] for r in self.evidence[metric]}

    @property
    def geo(self):
        return 1 if self.geometry is not None and not self.scope else None

    @property
    def eligible(self):
        return self.geo==1 and self.family=='named_place'

    @property
    def is_extended(self):
        return self.geometry is not None and self.geometry.geom_type not in ('Point','MultiPoint')


def resident_count(unit, metric):
    identifiers=unit.ids(metric)
    survey={x for x in identifiers if x.startswith('R')}
    interview=identifiers-survey
    lo=max(len(survey),len(interview))
    hi=len(survey)+len(interview)
    if lo!=hi:
        unit.uncertain[metric]='Анкеты и интервью не имеют общего ключа участника. Пересечение неизвестно.'
        return None,lo,hi,len(survey),len(interview)
    if not hi and (metric in unit.uncertain or not unit.resident_seen):
        unit.uncertain.setdefault(metric,'Нет адресной записи жителей, по которой можно проверить критерий.')
        return None,lo,hi,len(survey),len(interview)
    return hi,lo,hi,len(survey),len(interview)


def build_values(unit):
    r=unit.result
    r['GEO']=unit.geo
    if not unit.geo:
        unit.uncertain['GEO']=unit.precision or unit.scope or 'Проверенная геометрия не установлена.'
    for metric in ('O','C','M','V'):
        known=len(unit.ids(metric))
        r[f'{metric}_confirmed_n']=known
        r[metric]=known if metric not in unit.uncertain else None
        r[f'{metric}_ge1']=ge1(r[metric],known)
    for metric in ('REC','L','N_CONFLICT'):
        value,lo,hi,survey,interview=resident_count(unit,metric)
        r.update({metric:value,f'{metric}_min':lo,f'{metric}_max_coded':hi,
                  f'{metric}_survey':survey,f'{metric}_interview':interview,f'{metric}_ge1':ge1(value,lo)})
    r['L_status']=resident_status(r,'L','индивидуальное свидетельство')
    r['conflict_status']=resident_status(r,'N_CONFLICT','единичное зафиксированное свидетельство')
    r['H']=int(bool(unit.evidence['H'])) if unit.family=='named_place' else None
    r['K']=int(bool(unit.evidence['K'])) if unit.family=='named_place' else None
    r['G']=int(bool(unit.evidence['G'])) if unit.family=='named_place' else None
    for metric in ('H','K','G'):
        if metric in unit.uncertain:
            r[metric]=None
        if r[metric] is None:
            unit.uncertain.setdefault(metric,'Самостоятельная проверка этого ресурса для участка не обеспечена.')
    r.setdefault('LINK',None)
    if r['LINK'] is None:
        unit.uncertain.setdefault('LINK','Отдельная связь с двумя проверенными узлами и геометрией не установлена.')
    r['RESOURCE']=or3(ge1(r['H']),ge1(r['K']),r['G'],r['REC_ge1'],r['LINK'])


def resident_status(row, metric, single):
    if row[f'{metric}_min']>=2:
        return 'повторяющиеся свидетельства'
    if row[f'{metric}_min']==1:
        return single if row[metric]==1 else 'подтверждено ≥1, повторяемость не установлена'
    return 'не выявлено в проверенных материалах' if row[metric]==0 else 'недостаточно данных'


def thresholds(units):
    rows=[]
    pool=[u for u in units if u.eligible and u.intersections]
    cuts={}
    for pct in (40,50,60):
        cuts[pct]={}
        for metric in ('O','C','M'):
            positives=sorted(u.result[metric] for u in pool if (u.result[metric] or 0)>0)
            pos=math.ceil(pct*len(positives)/100)
            cut=positives[pos-1] if pos else None
            cuts[pct][metric]=cut
            rows.append(dict(quantile=pct,metric=metric,q=cut,positive_n=len(positives),position=pos or None,
                sample_n=len(pool),zero_n=sum(u.result[metric]==0 for u in pool),
                null_n=sum(u.result[metric] is None for u in pool)))
    return cuts,rows


def classify(unit, cuts):
    r=unit.result
    r['tourist_known']=r['M_ge1']
    r['mention_without_confirmed_visit']=and3(r['M_ge1'],None if r['V_ge1'] is None else 1-r['V_ge1'])
    r['z1']=and3(r['GEO'],or3(*(r[f'{k}_ge1'] for k in ('O','C','V'))))
    basis=[label for k,label in [('O','official_offer'),('C','commercial_offer'),('V','documented_visit')]
           if r[f'{k}_ge1']==1]
    r['tourism_basis']='combination' if len(basis)>1 and r['z1']==1 else basis[0] if r['z1']==1 else ''
    r['tourism_components']=' '.join(basis)
    for pct in (40,50,60):
        for metric in ('O','C','M'):
            r[f'LOW_{metric}_Q{pct}']=low(r[metric],cuts[pct][metric])
        r[f'LOW_TOURISM_Q{pct}']=and3(*(r[f'LOW_{metric}_Q{pct}'] for metric in ('O','C','M')))
        r[f'z2_Q{pct}']=and3(r['GEO'],r['RESOURCE'],r[f'LOW_TOURISM_Q{pct}'])
    r['z2']=r['z2_Q50']
    if r['RESOURCE']==1 and r['z2']!=1:
        fail=[f'{metric}={r[metric]} > q{metric}={cuts[50][metric]}' for metric in ('O','C','M')
              if r[f'LOW_{metric}_Q50']==0]
        pending=[metric for metric in ('O','C','M') if r[f'LOW_{metric}_Q50'] is None]
        r['potential_reason']=' | '.join(fail+[f'{m} — {unit.uncertain.get(m,"порог неизвестен")}' for m in pending]
                                      +(['GEO — '+unit.uncertain['GEO']] if not r['GEO'] else []))
    else:
        r['potential_reason']=''
    r['z3']=and3(r['GEO'],r['L_ge1'])
    r['z4_observed']=and3(r['GEO'],r['N_CONFLICT_ge1'])
    r['z4_risk']=and3(r['GEO'],*(r.get(k) for k in ('SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP')))
    r['z4']=or3(r['z4_observed'],r['z4_risk'])
    for k in RESTRICTIONS:
        r.setdefault(k,None)
    r['z5']=and3(r['GEO'],or3(*(r[k] for k in RESTRICTIONS)))
    for zone in NAMES:
        if r[zone] is None:
            keys={
                'z1':('GEO','O','C','V'),
                'z2':('GEO','H','K','G','REC','LINK','O','C','M'),
                'z3':('GEO','L'),
                'z4':('GEO','N_CONFLICT','SCENARIO','SENSITIVITY','INCOMPATIBILITY','OVERLAP'),
                'z5':('GEO',*RESTRICTIONS),
            }[zone]
            r[f'{zone}_null_reason']=' | '.join(f'{k} — {unit.uncertain[k]}' for k in keys if k in unit.uncertain)
            if not r[f'{zone}_null_reason']:
                r[f'{zone}_null_reason']='Для конкретного объекта, действия или пользователя отсутствует полный комплект сведений.'
        else:
            r[f'{zone}_null_reason']=''


VARIABLES=[
    ('GEO','К1 k1_point/k1_line/k1_area, П1, П3, Т3','Проверенная геометрия с источником и точностью. Контекстные районы и неоднозначные записи исключены из переноса.'),
    ('O','Т1 program_position.program_id, place_id, period, role_in_program; f3_archive_routes','Уникальный ID маршрута на объект. Для именованных мест взят снимок 11.11.2026. Опубликованная архивная линия O34 отмечена отдельно на участках.'),
    ('C','Т1 program_position.program_id, place_id, role_in_program','Уникальный ID экскурсии на объект в раскрытом составе. Неустановленный состав указан отдельно.'),
    ('M','Т2 m_pair_index.review_id, object_id; Т2_Свидетельства_поправок; t2_confirmed_visits','Уникальная пара отзыв–место из проверенной кодировки. Посещение с установленным адресатом также является упоминанием.'),
    ('V','Т2 t2_confirmed_visits.publication_id/place_id; f3_link_sources для V01–V03','Подтверждённое посещение или прохождение, один отзыв на единицу. Осмотр снаружи принят только при наличии кода подтверждённого присутствия Т2.'),
    ('H','П1 heritage_okn.record, heritage_forming; геометрии П1','Учитывается собственная реестровая идентичность объекта, с объединением совпавших записей. Наличие точки в чужом контуре не переносит ресурс.'),
    ('K','П1 heritage_cultural_sites.osm_id, kind','Музеи, театры, галереи и культурные центры. Учитывается именованная площадка.'),
    ('G','П3 service_rest_areas.osm_id/name и проверенные именованные объекты К1','Идентифицированное рекреационное пространство с источником геометрии.'),
    ('REC','Л2.3 AX, AY; проверенные реплики интервью и пояснения к рисункам','Новая кодировка прямых рекомендаций туристам. Сопоставленные рисунок и интервью имеют один ID. Для неустановленного пересечения с анкетой сохранены границы.'),
    ('L','Л2.3 H, AE, AH, BP, таблица 15; интервью, пояснения к рисункам','Новая содержательная кодировка по пяти основаниям. AX и AY дают REC.'),
    ('N_CONFLICT','Л4 AG/AW, исходные ответы, интервью','Новая кодировка пяти условий. Т4 сохраняется как контекст.'),
    ('LINK','Т3 f3_links, f3_routes, f3_node_audit, f3_link_sources','Два разных подтверждённых узла, существующая геометрия и материал обоснования. Последовательность остановок сохраняется отдельно.'),
    ('SCENARIO / SENSITIVITY / INCOMPATIBILITY / OVERLAP','Л4, Т1, Т3, прежние сценарии К1.5','Оценка конкретной пары сценарий–локальный интерес. Отдельные поля проверки и идентификаторы.'),
    ('ACCESS_RESTRICTION','П4 barrier_points.foot, access, wheelchair, osm_id','Явный запрет или режим конкретного прохода с профилем пользователя.'),
    ('CONNECTION_BREAK','П2, П4, адресные свидетельства Л4','Разрыв конкретной проверенной связи. Граф с ограниченным временем поиска служит диагностикой.'),
    ('ACCESSIBILITY_RESTRICTION','П4 steps, ramp, wheelchair; П2','Препятствие, профиль, нужный подход и проверенные альтернативы.'),
    ('DOCUMENTED_REGIME','П1 heritage_okn_territories / heritage_protection_zones, legal_doc, restrictions, border_ref','Проверка архивной реестровой записи и пространственной применимости к названному действию.'),
    ('SUPPORTED_INTERSECTION','Исходные гексагоны 250 м, геометрия единицы','Точка в ячейке, линейное пересечение с ненулевой длиной или площадное пересечение. Типы 6.1–6.5 независимы.'),
]
