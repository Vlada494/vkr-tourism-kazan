"""Адресное исправление Л1 с сохранением идентификаторов и следа решений."""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from hashlib import sha1, sha256
from pathlib import Path

from openpyxl import load_workbook

from decisions import NAMED, TYPES, NO_INFERENCE, UNMATCHED, PLACES, TYPE_NAMES, EXTRA
from geometry import load_geometry, make_catalog
from interview_qa import audit_interviews, audit_maps
from report_qa import write_report

PACKAGE=Path(__file__).resolve().parent.parent
BASE=PACKAGE.parent/"NIR3_LOCAL_STAGE1"
OUT=PACKAGE
CURRENT="Нынешние"
TYPE={"Именованный объект":"o","Протяжённый объект":"l","Территория":"a",
      "Неопределённый объект":"u","Тип мест":"t","За пределами Казани":"x"}
TYPE_LABEL={v:k for k,v in TYPE.items()}
CATS={
 "H":"Использование","AE":"Использование","AH":"Использование","AD":"Структура города",
 "AX":"Рекомендация впервые","AY":"Рекомендация знакомому с городом","AZ":"Редко показывают",
 "AG":"Названо в вопросе об избегании","AW":"Неприятная оценка","AF":"Перемещения",
 "BB":"Туристская многолюдность","BP":"Ограничить популяризацию",
}
MAP_CATS={"Использование","Положительная оценка","Явное избегание","Конкретное неудобство",
          "Неприятная оценка","Рекомендация впервые","Рекомендация знакомому с городом",
          "Редко показывают","Туристская многолюдность","Ограничить популяризацию"}
SPLITS={"AE24":"maximus","AH24":"maximilians","AZ37":"makary","AF68":"maksimova"}
GOOD_STATUS={"Содержательно","Прямое отрицание","Не знаю / не помню","Затруднение","Отсылка","Отказ"}
POSITIVE={"Да","Скорее да"}
QA_SPECS={
 "kazanka_bank":("Набережная Казанки — берег не уточнён","u",""),
 "kazanka_bank_hakim":("Набережная Казанки вдоль улицы Сибгата Хакима","l",""),
 "koltso_area":("Окрестности ТРК «Кольцо» — границы не заданы","u",""),
 "yuzhny_area":("Окрестности ТЦ «Южный» — границы не заданы","u",""),
 "kreml_vague":("«Кремлёвская» — улица или станция","u",""),
 "market_set":("Район между Московской, Казанкой, Карла Маркса и улицами к югу","u",""),
}
BANK_ANCHORS={"AX6","AE10","AX10","AX19","AX31","AF35","AD40","AH45","AX47","AH50","AD59",
              "AF59","AC61","AD61","AH61","AX61","AE68","AH68","AF72"}
NCC_BANKS={"AH60","AX51","AX60"}
SPECIFIC_BANKS={
 "AH50":"набережные вокруг Кабана и у Казанки",
 "AD59":"Набарежные оз. Кабан и р. Казанки",
 "AC61":"набережная Кабана и Казанки",
 "AD61":"Набережная Кабана, Казанки",
 "AF72":"набережная Казанки вдоль ул. Сибгата Хакима",
}
RESIDUAL_NOTE={
 17:"Личный эпизод на Зур Урам. Точный адрес в выгрузке изъят.",
 35:"Локальное имя. Привязка по словам «бревно бабая» требует уточнения.",
 48:"Хоккей — сценарий. Конкретная арена в ответе отсутствует.",
 69:"Соседние слова про парки уточняют имя; точный исходный фрагмент сохранён.",
 70:"Парк — направление затруднённого доступа, а не избегаемый парк.",
 97:"Групповая формулировка относится к двум улицам. Присвоены два ID.",
 104:"Качество и обобщённое описание городской среды.",
 144:"Указано «реже». Частота посещений города в целом не меняется.",
 169:"В перечне городских частей и именованных точек.",
 186:"Признак устройства города, отдельная геометрия не следует.",
 220:"Оговорка о функции улицы после названия. BB69 сохраняется как ответ о многолюдности.",
 224:"Обрывок ASR/опечатка. Референт не восстанавливается из текста.",
 240:"Городская артерия, личное использование не утверждается.",
 248:"Пространственный образ с субъективной границей. Кремль как комплекс — отдельная сущность.",
}

def digest(x):
    return sha1(x.encode("utf-8")).hexdigest()[:12]

def norm(value):
    return " ".join(re.findall(r"\w+", str(value).casefold().replace("ё","е")))

def literal(text, hint):
    m=re.search(re.escape(hint).replace("е","[её]").replace("Е","[ЕЁ]"),text,re.I)
    if not m:
        m=re.search(re.escape(hint),text,re.I)
    assert m, (hint,text)
    return m.group()

def write_csv(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        csv.writer(f,delimiter=";").writerows(rows)

def stats_from_answers(answer, people, previous):
    stats={(r[0],r[1]):r[2:7] for r in previous[1:]}
    for group in set(p[3] for p in people):
        members=[p[0] for p in people if p[3]==group]
        ids={rid for rid in members if any(answer[rid,"Q_"+col][4] in GOOD_STATUS for col in ("H","AE","AH"))}
        raw_states=[[answer[rid,"Q_"+col][4] for col in ("H","AE","AH")] for rid in members if rid not in ids]
        tech=sum("Технический символ" in v for v in raw_states)
        stats[group,"H+AE+AH"]=[len(members),len(ids),len(members)-len(ids)-tech,0,tech]
    return stats

def build_places(rows, meta, stats):
    index=defaultdict(lambda:defaultdict(list))
    for row in rows:
        eid,rid,group,question,anchor,category,*_=row
        pid=row[8]
        if not pid:
            continue
        index[group,category,question,pid][rid].append((eid,anchor))
        if category=="Использование" and question in {"Q_H","Q_AE","Q_AH"}:
            index[group,category,"H+AE+AH",pid][rid].append((eid,anchor))
    counts=[]
    refs={}
    for (group,category,question,pid),people in index.items():
        ids=sorted(people)
        ids_e=" ".join(sorted({eid for record in people.values() for eid,_ in record}))
        anchors=" ".join(sorted({cell for record in people.values() for _,cell in record},
                                key=lambda c:(re.sub(r"\d","",c),int(re.search(r"\d+",c)[0]))))
        n=stats[group,question]
        name,kind,_=meta[pid]
        counts.append([group,category,question,pid,name,TYPE_LABEL[kind],len(ids),*n,
                       len(ids)/n[1] if n[1] else None," ".join(ids),ids_e])
        refs[group,category,question,pid]=anchors
    return sorted(counts,key=lambda x:(x[0]!=CURRENT,x[0],x[1],x[2],-x[6],x[4],x[3])),refs

def audit_survey(t, raw_sheet):
    evidence=t["04_Опрос_свидетельства"]
    historic=[row[:] for row in evidence[1:]]
    answers=t["14_Ответы_и_статусы"]
    answer={(r[0],r[2]):r for r in answers[1:]}
    open_by_cell={r[3]:r for r in answers[1:] if re.fullmatch(r"[A-Z]+\d+",r[3])}
    places=t["11_Справочник_мест"]
    meta={r[0]:(r[2],TYPE.get(r[3],"u"),r[4]) for r in places[1:]}
    initial_names=defaultdict(set)
    for pid,(name,kind,_) in meta.items():
        initial_names[norm(name)].add(pid)
    by_pair={(r[0],r[1]):r for r in places[1:]}
    by_cell=defaultdict(list)
    for row in evidence[1:]:
        by_cell[row[4]].append(row)
    changes=[["Действие","ID свидетельства","Участник","Ячейка S01","Старый ID","Новый ID","Извлечено","Решение"]]
    remap=[]

    def place_id(name,kind,pid="",force=False):
        if pid and (pid in meta or not pid.startswith("L1_")):
            result=pid
        else:
            candidates=initial_names[norm(name)]
            result=next(iter(candidates)) if len(candidates)==1 and not force else "QA_"+digest(name+"|"+kind)
        if result not in meta:
            meta[result]=(name,kind,result if result==pid else "")
        return result

    def add_variant(pid,raw,note):
        name,kind,project=meta[pid]
        if (pid,raw) not in by_pair:
            row=[pid,raw,name,TYPE_LABEL[kind],project,"Сверка Л1.1", "Требует локализации" if kind=="u" else "По исходному тексту","",note]
            places.append(row)
            by_pair[pid,raw]=row

    def update(row,pid,raw,note,category=None):
        previous=row[8]
        oldcat=row[5]
        if previous==pid and row[7]==raw and (not category or category==oldcat):
            return
        row[7]=raw
        row[8]=pid
        row[9]=meta[pid][0] if pid else ""
        if pid:
            kind=meta[pid][1]
            row[10]="Тип мест" if kind=="t" else "Одно место / территория"
            row[15]="Неопределённый объект" if kind=="u" else "Сверено с формулировкой"
            add_variant(pid,raw,note)
        else:
            row[10]="Группа мест / ответ целиком"
            row[15]="Контекст ответа"
        if category:
            row[5]=category
        if raw and raw not in row[6]:
            row[6]=open_by_cell[row[4]][5]
        row[16]=note
        changes.append(["Исправлено",row[0],row[1],row[4],previous,pid,raw,note])
        if previous and previous!=pid:
            remap.append([previous,pid,row[0],row[4],oldcat,row[5],note])

    def create(anchor, key, snippet="", category="", reason=""):
        rid,group,question,_,state,text,_=open_by_cell[anchor]
        assert state=="Содержательно"
        col=question[2:]
        if key in PLACES:
            name,kind,wanted,hint,note=PLACES[key]
        elif key in TYPE_NAMES:
            name,kind,wanted,hint,note=TYPE_NAMES[key],"t","","","Обобщение из текста. Без точной локализации"
            if key=="embankments":
                wanted="L1_f2fde8bbe227"
                kind="u"
        else:
            name,kind,wanted,*_=QA_SPECS[key]
            hint,note="","Сверено с исходным контекстом"
        raw=literal(text,hint) if hint else literal(text,snippet) if snippet else text
        pid=place_id(name,kind,wanted)
        category=category or CATS[col]
        if key=="voznesensky":
            category="Городская артерия по оценке"
        if key in {"bad_roads","toll"}:
            category="Явное избегание" if key=="toll" else "Названо в вопросе об избегании"
        for prior in by_cell[anchor]:
            if prior[5]==category and prior[8]==pid:
                return prior
        eid="E_QA_"+digest("|".join((rid,anchor,pid,category)))
        when={"AX":"Гипотетическая рекомендация","AY":"Гипотетическая рекомендация",
              "AZ":"Оценка / предложение","BP":"Пожелание","BB":"Оценка на момент опроса"}.get(col,"По формулировке ответа")
        row=[eid,rid,group,question,anchor,category,text,raw,pid,meta[pid][0],
             "Тип мест" if kind=="t" else "Одно место / территория","",reason,when,
             "Из вопроса" if col in {"BB","BP","AZ"} else "",
             "Неопределённый объект" if kind=="u" else "Сверено с формулировкой",note]
        evidence.append(row)
        by_cell[anchor].append(row)
        add_variant(pid,raw,note)
        changes.append(["Добавлено",eid,rid,anchor,"",pid,raw,note])
        return row

    for row in evidence[1:]:
        anchor=row[4]
        pid,name=row[8:10]
        text=open_by_cell[anchor][5] if anchor in open_by_cell else row[6]
        if anchor=="BB73" and row[5]=="Улица воспринимается как туристская":
            update(row,"baumana",literal(text,"улица Баумана"),
                   "Явно названа туристская функция улицы. В частоту многолюдности не включено.")
        elif pid=="L1_8163ea1f090b":
            assert anchor in SPLITS
            cname,kind,wanted,hint,note=PLACES[SPLITS[anchor]]
            update(row,place_id(cname,kind,wanted),literal(text,hint),note)
        elif pid and name=="Казанка" and anchor in BANK_ANCHORS:
            if anchor in SPECIFIC_BANKS:
                raw=literal(text,SPECIFIC_BANKS[anchor])
            else:
                match=re.search(r"на(?:ба|бе)режн\w*\s+казанк\w*",text,re.I)
                raw=match.group() if match else ""
            if raw:
                spec=QA_SPECS["kazanka_bank_hakim"] if anchor=="AF72" else QA_SPECS["kazanka_bank"]
                update(row,place_id(*spec),raw,"Названа набережная. Имя реки задаёт уточнение линии.")
        elif pid=="L1_f2fde8bbe227" and anchor in BANK_ANCHORS|NCC_BANKS:
            update(row,"",row[7],"Родовое слово относится к набережной, уточнённой в другом свидетельстве этой ячейки.",
                   "Часть уточнённого названия")
        elif pid=="L1_94bd7ee0f5a6" and anchor in {"AH50","AD59","AH68"}:
            update(row,"L1_dd47752dfe56",row[7],"Общее слово «набережные» относится к обоим водоёмам.")
        elif pid=="koltso" and anchor=="BB32":
            n,k,_=QA_SPECS["koltso_area"]
            update(row,place_id(n,k),literal(text,"территориально тц кольцо"),
                   "Фраза задаёт ориентир многолюдности возле ТРК, посещение здания не утверждается.")
        elif pid=="kreml_street" and anchor in {"AF3","AE12","AE61"}:
            n,k,_=QA_SPECS["kreml_vague"]
            update(row,place_id(n,k),row[7],"Без родового слова возможны станция и улица.")
        elif name.startswith("НКЦ") and anchor in NCC_BANKS:
            update(row,"","","НКЦ в этом ответе — ориентир участка набережной.", "Ориентир участка")
        elif row[5]=="Конкретное неудобство" and anchor in {"AG47","AG51","AW40"}:
            update(row,pid,row[7],"В тексте указаны знакомство, отсутствие дел или удалённость без конкретного затруднения.",
                   "Причина / пространственная характеристика")
        elif anchor=="AE69" and pid:
            if row[7] in ("Московская","Казанкой","Маркса","Татарстана","Бутлерова"):
                update(row,"","","Граница описанного района. Использование этой линии отдельно не следует.", "Ориентир территории")
        elif anchor=="AE73" and pid:
            if pid in {"gorkomet","gorky","L1_dd47752dfe56"}:
                update(row,pid,row[7],"В ответе прямо дана положительная оценка. Регулярное использование отдельно не описано.","Положительная оценка")
            elif name=="Проспект Победы":
                n="Метро «Проспект Победы»"
                new=place_id(n,"o","metro_prospect")
                update(row,new,row[7],"Говорит о станции и трудности ориентирования.","Неприятная оценка")
            elif pid=="tukay_square":
                n="Метро «Площадь Тукая»"
                new=place_id(n,"o","metro_tukay")
                update(row,new,row[7],"Положительная оценка станции по личным соображениям.","Положительная оценка")
    # Набережная как протяжённый участок при НКЦ. Историческое название
    # сохраняется в остальных ответах. Подтверждённый сегмент не придумывается.
    for anchor in ("AH60","AX51","AX60"):
        name="Набережная от НКЦ — участок по ориентирам"
        QA_SPECS["ncc_bank"]=(name,"u","")
        txt=open_by_cell[anchor][5]
        chunk=re.search(r"набережн\w* от нкц(?: до кремля)?",txt,re.I)[0]
        create(anchor,"ncc_bank",chunk)
    create("AE69","market_set","Район между улицами Московская с Запада, Казанкой с Севера, Карла Маркса с Востока и улицами Бутлерова Татарстана с Юга")
    create("AG72","yuzhny_area","Область вокруг Южного")
    create("AW72","yuzhny_area","Область вокруг Южного")
    PLACES["museum_hermitage"]=("Центр «Эрмитаж-Казань»","o","hermitage_museum","Эрмитажный центр","Формулировка указывает на музейный центр внутри Кремля")
    create("AX60","museum_hermitage")
    PLACES["peter_ax38"]=("Петербургская улица","l","petersburg","Петребуржской","От театра кукол. Восстановлена опечатка")
    create("AX38","peter_ax38")
    for anchor,pairs in EXTRA.items():
        for key,snippet in pairs:
            create(anchor,key,snippet)

    frag_review=[["ID проверки","Ячейка S01","ID анкеты","Остаток Л1","Контекст ответа","Классификация","Связанные ID","Решение"]]
    fragments=[r for r in t["12_Проверка"][1:] if r[0]=="Фрагмент вне словаря"]
    assert len(fragments)==261
    for i,(_,anchor,rid,_,snippet,_) in enumerate(fragments,1):
        response=open_by_cell[anchor][5]
        original=str(raw_sheet[anchor].value)
        assert original.strip()
        assert snippet in response or " ".join(snippet.split()) in " ".join(response.split()),(i,anchor,snippet)
        keys=NAMED.get(i) or TYPES.get(i)
        ids=[]
        if keys:
            if keys=="red_streets":
                keys="red_big+red_small"
            for key in keys.split("+"):
                selected=create(anchor,key,snippet)
                ids.append(selected[0])
            cat="Именованное место / территориальный референт" if i in NAMED else "Обобщённый тип мест"
            note=RESIDUAL_NOTE.get(i,"Связан с записью по полному ответу. Точность геометрии проверяется отдельно.")
        elif i in NO_INFERENCE:
            cat="Без пригодного места"
            note=RESIDUAL_NOTE.get(i,"Общая формулировка, описание занятия или часть фразы. Новое место не выделяется.")
        else:
            cat="Причина, оценка или описание"
            note=RESIDUAL_NOTE.get(i,"Сохранено в контексте исходного ответа, без дополнительной пространственной записи.")
        frag_review.append([f"F{i:03}",anchor,rid,snippet,response,cat," ".join(ids),note])
    for anchor,keys in UNMATCHED.items():
        for key in keys.split("+"):
            create(anchor,key)
    # Полностью пересчитываем пространственные частоты после адресной правки.
    for row in evidence[1:]:
        assert row[6] in answer[row[1],row[3]][5], (row[4],row[6])
        assert not row[7] or row[7] in row[6], (row[4],row[7],row[6])
    # В архивной строке словаря сохраняется старый ID с пояснением об исключении.
    for row in places[1:]:
        if row[0]=="L1_8163ea1f090b":
            row[5]="Архивное ошибочное правило mac. Отключено"
            row[6]="Исключён из сводок"
            row[8]="См. таблицу соответствия ID"
    places[1:]=sorted(places[1:],key=lambda r:(r[2],r[1]))
    return meta,historic,answer,frag_review,changes,remap

def audit_ambiguities(old_reviews, answer, evidence, catalog):
    by_id={r[0]:r for r in evidence}
    out=[["Ячейка","ID анкеты","ID свидетельства","Чтение в Л1","Фрагмент Л1","Исходный ответ",
          "Референт QA","ID места QA","Статус карты","Основание"]]
    for item in old_reviews[1:]:
        if item[0]!="Название":
            continue
        _,anchor,rid,old_name,raw,eid=item
        row=by_id[eid]
        if row[8]:
            state=catalog[row[8]][3]
            reason=row[16] if row[9]!=old_name else catalog[row[8]][14]
        else:
            state="Только контекст"
            reason=row[16]
        assert raw in answer[rid,row[3]][5],(anchor,raw)
        out.append([anchor,rid,eid,old_name,raw,answer[rid,row[3]][5],row[9],row[8],state,reason])
    assert len(out)==195
    return out

def key_metrics(people,raw,prior_e,evidence,answer,prior_themes):
    ids={p[0]:(p[1],p[2]) for p in people if p[3]==CURRENT}
    metrics=[("M01","Ответили «да» / «скорее да» о многолюдности","BA",lambda txt:txt in POSITIVE),
             ("M02","Баумана в контексте многолюдности","BB",lambda txt:bool(re.search(r"бауман\w*|\bбау\b",txt,re.I))),
             ("M03","Ответили «да» / «скорее да» об ограничении популяризации","BO",lambda txt:txt in POSITIVE),
             ("M04","Казанский Кремль в рекомендации впервые приехавшему","AX",lambda txt:bool(re.search(r"\bкремл[ьяеюем]+\b",txt,re.I))),
             ("M05","Выбрали «Красиво»","AI",lambda txt:txt=="Красиво"),
             ("M06","Выбрали «Хорошо гулять пешком»","AR",lambda txt:txt=="Хорошо гулять пешком")]
    out=[["ID показателя","Показатель","До Л1","По S01 до смыслового отбора","После QA","Δ","Знаменатель","Обоснование"]]
    refs=[["ID показателя","Показатель","ID анкеты","Исходный ID","Ячейка S01","Учитывается","Исходный ответ","Смысловое решение","ID свидетельств"]]
    for key,label,col,pattern in metrics:
        hit={}
        for rid,(sid,i) in ids.items():
            txt=str(raw[f"{col}{i}"].value or "")
            if pattern(txt):
                hit[rid]=(sid,i,txt)
        if key=="M02":
            selected={r for r,(_,i,txt) in hit.items() if i!=73 and raw[f"BA{i}"].value in POSITIVE}
            old={r[1] for r in prior_e if r[2]==CURRENT and r[3]=="Q_BB" and r[8]=="baumana" and r[5]=="Туристская многолюдность"}
            now={r[1] for r in evidence if r[2]==CURRENT and r[3]=="Q_BB" and r[8]=="baumana" and r[5]=="Туристская многолюдность"}
            assert now==selected
            note="BB73 описывает туристскую функцию улицы. BB69 прямо называет Баумана в условной ветви, оговорка о претензиях сохранена."
        elif key=="M04":
            # AX15 называет набережную у Кремля. Кремль служит уточнением
            # набережной. Ссылка сохраняется среди рассмотренных ответов.
            selected={rid for rid,(_,i,_) in hit.items() if i!=15}
            old={r[1] for r in prior_e if r[2]==CURRENT and r[3]=="Q_AX" and r[8]=="kremlin"}
            now={r[1] for r in evidence if r[2]==CURRENT and r[3]=="Q_AX" and r[8]=="kremlin"}
            assert now==selected,(now-selected,selected-now)
            note="Комплекс назван прямо. Кремлёвская улица, набережная и Кул Шариф без названия комплекса отдельно не считаются."
        else:
            selected=set(hit)
            q="Q_AI" if col=="AR" else "Q_"+col
            options=POSITIVE if col in {"BA","BO"} else {"Красиво"} if col=="AI" else {"Хорошо гулять пешком"}
            old={rid for r in prior_themes if r[0]==CURRENT and r[2]==q and r[3] in options for rid in r[-2].split()}
            note="Прямой выбор из исходного столбца."
            if col in {"AI","AR"}:
                note+=" Отметки относятся к группе мест ответа AH."
        out.append([key,label,len(old),len(hit),len(selected),len(selected)-len(old),len(ids),note])
        for rid,(sid,i,txt) in hit.items():
            rr=[r for r in evidence if r[1]==rid and r[4]==col+str(i) and
                (r[8]=="baumana" if key=="M02" else r[8]=="kremlin" if key=="M04" else True)]
            safe=answer[rid,"Q_AI" if col=="AR" else "Q_"+col][5]
            shown=txt if txt in safe else safe
            refs.append([key,label,rid,sid,f"{col}{i}","Да" if rid in selected else "Нет",
                         shown,"Исходный выбор / место" if rid in selected else
                         "Только туристская функция улицы" if key=="M02" else "Кремль только как ориентир набережной",
                         " ".join(r[0] for r in rr)])
    assert [r[4] for r in out[1:]]==[46,37,10,35,45,41]
    return out,refs

def top_audit(counts, prior, refs, evidence, open_lookup):
    """Трассировка первых пяти мест с включением ничьих на границе."""
    matched=defaultdict(list)
    for r in counts:
        if r[0]==CURRENT and r[1] in MAP_CATS:
            matched[r[1],r[2]].append(r)
    old={tuple(r[:4]):r[6] for r in prior[1:]}
    by_eid={r[0]:r for r in evidence}
    result=[["Показатель","Вопрос","ID места","Место","До","После","ID анкеты","S01","Фрагмент","Контроль связи","ID свидетельства"]]
    for rows in matched.values():
        floor=rows[min(4,len(rows)-1)][6]
        for row in rows:
            if row[6]<floor:
                break
            chosen=[by_eid[e] for e in row[-1].split()]
            assert {r[1] for r in chosen}==set(row[-2].split())
            for ev in chosen:
                assert ev[7] and ev[7] in open_lookup[ev[4]][5]
                result.append([row[1],row[2],row[3],row[4],old.get(tuple(row[:4]),0),row[6],
                               ev[1],ev[4],ev[6],ev[16] or ev[15],ev[0]])
    return result

def run(base, out):
    global OUT
    OUT=out
    t=json.loads((base/"Данные/tables.json").read_text("utf-8"))["sheets"]
    paths={r[0]:Path(r[3]) for r in t["01_Источники"][1:] if r[3]}
    paths["S25"]=paths["S02"].parent/"интервью Данила/полное.docx"
    for key in ("S01","S02","S03","S04","S05","S07","S08","S09","S10","S11","S12","S13","S14","S15","S16","S17","S21"):
        previous=next(row for row in t["01_Источники"][1:] if row[0]==key)
        assert sha256(paths[key].read_bytes()).hexdigest()==previous[5],key
    raw=load_workbook(paths["S01"],data_only=True).active
    people=t["02_Участники"][1:75]
    assert len({r[1] for r in people})==74
    assert all(str(raw[f"A{r[2]}"].value)==r[1] and raw[f"E{r[2]}"].value==r[4] for r in people)
    prior_counts=t["05_Опрос_места"]
    places,historic,answer,frags,changes,remap=audit_survey(t,raw)
    evidence=t["04_Опрос_свидетельства"][1:]
    assert {r[0] for r in historic}<={r[0] for r in evidence}
    assert len({r[0] for r in evidence})==len(evidence)
    assert not any(r[8]=="L1_8163ea1f090b" for r in evidence)
    assert not any(r[8] for r in evidence if r[3]=="Q_AI")
    stats=stats_from_answers(answer,people,t["18_Знаменатели"])
    counts,refs=build_places(evidence,places,stats)
    t["05_Опрос_места"]=[prior_counts[0],*counts]
    catalog=make_catalog(places,counts,load_geometry(paths["S17"],norm),norm)
    geometry_header=["ID места","Название","Тип геометрии","Готовность","Подтверждена геометрия",
                     "ID геометрии","Слой S17","FID","ID в GPKG","Название в GPKG","EPSG",
                     "Происхождение геометрии","Точность в GPKG","Определённость QA","Ограничение","Кандидаты"]
    t["20_Геометрии"]=[geometry_header,*catalog.values()]
    ready_header=geometry_header+["Группа","Показатель","Вопрос","Уникальные участники","Ответили",
                                  "Размер группы","Пусто","Не применимо","Технические","ID анкет","Ячейки S01","ID свидетельств",
                                  "GeoPackage S17","Excel S01","Лист S01"]
    ready=[ready_header]
    for row in counts:
        assert row[6]==len(set(row[-2].split()))<=row[8]
        ready.append([*catalog[row[3]],row[0],row[1],row[2],row[6],row[8],row[7],row[9],row[10],row[11],
                      row[-2],refs[tuple(row[:4])],row[-1],str(paths["S17"]) if catalog[row[3]][3]=="А" else "",
                      str(paths["S01"]),raw.title])
    t["21_Для_карт"]=ready
    t["22_Остатки_261"]=frags
    t["23_Журнал"]=changes
    t["24_Соответствие_ID"]=[["Старый ID","Новый ID","ID свидетельства","Ячейка","Старый показатель","Новый показатель","Основание"],*remap]
    metrics, metric_refs=key_metrics(people,raw,historic,evidence,answer,t["06_Опрос_темы"][1:])
    t["25_Частоты_до_после"]=metrics
    t["26_Анкеты_показателей"]=metric_refs
    t["27_Проверка_лидеров"]=top_audit(counts,prior_counts,refs,evidence,{r[3]:r for r in answer.values()})
    roles,alt=audit_interviews(t,paths,digest)
    map_cases=audit_maps(t)
    t["28_Роли_реплик"]=roles
    t["29_Сверка_источников"]=[["Источник","Случай","Локатор","Решение"],*alt]
    t["30_Сверка_рисунков"]=[["Карта","Элемент","Область листа","Чтение","Статус Л1","Статус QA","Текстовая опора","Решение"],*map_cases]
    t["31_Неоднозначные_Л1"]=audit_ambiguities(t["12_Проверка"],answer,evidence,catalog)
    assert len(t["02_Участники"][-6:])==6 and len({r[0] for r in t["02_Участники"][-6:]})==6
    assert len({r[1] for r in t["08_Ментальные_карты"][1:]})==6
    assert len(t["08_Ментальные_карты"])-1==7
    # Актуальная очередь заменяет закрытые строки старой проверки. Полный
    # исходный остаток доступен в 22, сведения о переименованиях в 23–24.
    old_reviews=t["12_Проверка"]
    keep={"Отсылка","Ветвление","Сочетание вариантов","Смысл","Чтение рисунка","Сверка рисунка"}
    review=[old_reviews[0],*[r for r in old_reviews[1:] if r[0] in keep or r[0]=="Без установленного объекта" and r[1] not in UNMATCHED]]
    review += [["Геометрия",r[0],"",r[1],r[15],r[14]] for r in catalog.values() if r[3]!="А"]
    review += [["Роль реплики",r[3],r[1],r[0],r[2],r[-1]] for r in roles[1:] if "не установлена" in r[5]]
    t["12_Проверка"]=review
    t["13_Методика"].extend([
        ["Л1.1 · идентификаторы","Существующие R, E, I, M и hex_id сохраняются. При разделении референта применяется таблица 24. Для дополнительных свидетельств введены E_QA и IV_QA."],
        ["Л1.1 · остатки","Все 261 случая рассмотрены по полному ответу. Типы мест и пояснения остаются различимыми. В сводку мест попадают только записи с установленным референтом или явно обозначенным обобщением."],
        ["Л1.1 · геометрии","A означает существующую геометрию корректного типа с происхождением. Б требует уточнения объекта, контура или версии. В сохраняется для анализа вне точной карты. Слои и сетка прочитаны без записи."],
        ["Л1.1 · счёт","Строки отдельных вопросов и H+AE+AH самостоятельны. Для объединения используется множество ID участников по месту. Числа разных показателей и вопросов не складываются."],
    ])
    metrics_summary={
        "before_e":len(historic),"after_e":len(evidence),"new_e":sum(r[0]=="Добавлено" for r in changes[1:]),
        "corrected_e":len({r[1] for r in changes[1:] if r[0]=="Исправлено"}),
        "before_places":len({r[8] for r in historic if r[8]}),"after_places":len(catalog),
        "new_places":len(set(catalog)-{r[8] for r in historic if r[8]}),
        "corrected_old_places":len({r[4] for r in changes[1:] if r[4]}),
        "unresolved_e":sum(r[8] and catalog[r[8]][3]=="В" for r in evidence if r[8]),
        "geo":dict(Counter(r[3] for r in catalog.values())),
        "frags":dict(Counter(r[5] for r in frags[1:])),
        "voice_remaining":sum("не установлена" in r[5] for r in roles[1:]),
        "map":dict(Counter(r[10] for r in t["09_Элементы_карт"][1:])),
        "groups":dict(Counter(r[3] for r in people)),
        "top_rows":len(t["27_Проверка_лидеров"])-1,
    }
    out.mkdir(parents=True,exist_ok=True)
    data=out/"Данные"
    data.mkdir(exist_ok=True)
    (data/"tables.json").write_text(json.dumps({"sheets":t,"summary":metrics_summary},ensure_ascii=False),encoding="utf-8")
    write_csv(out/"Л1_Готовность_картографирования.csv",ready)
    write_csv(out/"Л1_Журнал_исправлений.csv",changes)
    for sheet in ("04_Опрос_свидетельства","22_Остатки_261","24_Соответствие_ID","26_Анкеты_показателей","28_Роли_реплик","30_Сверка_рисунков","31_Неоднозначные_Л1"):
        write_csv(data/(sheet+".csv"),t[sheet])
    map_rows=t["09_Элементы_карт"]
    for state,name in (("Читается, роль по источнику","Подтверждённое_чтение"),
                       ("Предварительно","Предварительное_чтение"),
                       ("Не установлено","Неустановленное_чтение")):
        write_csv(data/("Элементы_"+name+".csv"),[map_rows[0],*[r for r in map_rows[1:] if r[10]==state]])
    write_report(out/"Л1_Проверка_результатов.html",t,metrics_summary,prior_counts)
    print(json.dumps(metrics_summary,ensure_ascii=False))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",type=Path,default=BASE)
    parser.add_argument("--out",type=Path,default=PACKAGE)
    args=parser.parse_args()
    run(args.base.resolve(),args.out.resolve())
