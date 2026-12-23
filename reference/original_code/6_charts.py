"""Write three A3 vector PDF charts and 300 dpi PNGs. Requires matplotlib 3.11."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import rows

FILES=[
    ("Туристские_сценарии","Туристские сценарии","Т4.1","Сценарии, описанные туристами","#CF721C","#FAE2BC"),
    ("Положительные_оценки","Положительные оценки","Т4.2","Положительные качества городской среды","#238052","#CFEAD6"),
    ("Проблемы_и_неудобства","Проблемы и неудобства","Т4.3","Проблемы и неудобства в отзывах","#A92F69","#F6D7E2"),
]

def main(out):
    plt.rcParams.update({"font.family":"Arial","pdf.fonttype":42,"axes.unicode_minus":False,
                         "text.color":"#25302A","xtick.color":"#4A5850","ytick.color":"#25302A"})
    d=out/"Диаграммы";d.mkdir(exist_ok=True)
    for stem,subtitle,kicker,title,ink,pale in FILES:
        data=rows(out/"tables"/(stem+".csv"))
        domains=("туристская практика","городская среда","туристское обслуживание","условия поездки",
                 "общение с жителями","погодные условия","общая реакция")
        separate=[]
        for dom in domains:
            part=[r for r in data if r["domain"]==dom]
            if part:
                separate.append(dict(category=dom.upper(),unique_reviews=0,local_reviews=0,heading=True))
                separate.extend(part)
        data=separate
        labels=[r["category"] for r in data]
        n=[int(r["unique_reviews"]) for r in data]
        local=[int(r["local_reviews"]) for r in data]
        fig=plt.figure(figsize=(420/25.4,297/25.4),facecolor="#FFFFFF")
        fig.text(.04,.938,f"НИР-3   /   {kicker}",fontsize=12,color=ink,weight="bold")
        fig.text(.04,.878,title,fontsize=26,weight="bold")
        fig.text(.04,.838,"Уникальные отзывы по категории  ·  корпус: 570 текстов",fontsize=13,color="#4A5850")
        ax=fig.add_axes([.36,.146,.595,.624])
        ax.barh(range(len(n)),n,color=pale,height=.69,label="Все отзывы по категории")
        ax.barh(range(len(n)),local,color=ink,height=.36,label="Из них: с привязкой к месту")
        for y,(total,part) in enumerate(zip(n,local)):
            if not data[y].get("heading"):ax.text(total+max(n)*.012,y,f"{total}  /  {part}",fontsize=10.4,va="center",color="#25302A")
        ax.set_yticks(range(len(n)),labels,fontsize=10.3)
        for tick,row in zip(ax.get_yticklabels(),data):
            if row.get("heading"):
                tick.set_color(ink)
                tick.set_fontweight("bold")
                tick.set_fontsize(9.3)
        ax.tick_params(axis="y",length=0,pad=10)
        ax.tick_params(axis="x",labelsize=11,length=0,pad=7)
        ax.set_xlim(0,max(n)*1.24); ax.set_ylim(len(n)-.45,-.55)
        ax.set_axisbelow(True); ax.grid(axis="x",color="#E4E9E5",linewidth=.8)
        for s in ax.spines.values():s.set_visible(False)
        fig.legend(*ax.get_legend_handles_labels(),loc="lower left",bbox_to_anchor=(.358,.772),
                   ncol=2,frameon=False,fontsize=11,borderaxespad=0)
        fig.text(.04,.071,"Значения у полос: всего / с привязкой к месту до отбора для карт. Один отзыв может входить в несколько категорий.",
                 fontsize=11,color="#4A5850")
        fig.text(.04,.045,"Версия 2. Частоты предварительные. Общегородские оценки, проверка и причины исключения с карт — в таблицах Т4.",
                 fontsize=11,color="#4A5850")
        fig.savefig(d/(stem+".pdf"),metadata={"Title":title,"Creator":"НИР-3 / charts.py"})
        fig.savefig(d/(stem+".png"),dpi=300)
        plt.close(fig)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,required=True)
    main(p.parse_args().out)
