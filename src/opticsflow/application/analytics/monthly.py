from .metrics import totals, ratio


def annual(repo, year, branch="", source=""):
    with repo.snapshot():
        rows=repo.daily(dict(since=f"{year}-01",until=f"{year}-12-31",branch=branch,source=source))
    months=[]
    for month in range(1,13):
        key=f"{year}-{month:02d}"
        values=totals([r for r in rows if r["issued"][:7]==key])
        prev=months[-1]["net"] if months else None
        values["variation"]=ratio((values["net"]-prev)*100,prev) if values["net"] is not None and prev else None
        months.append(dict(month=month,**values))
    known=[m for m in months if m["net"] is not None]
    return dict(months=months,summary=totals(rows),best=max(known,key=lambda m:m["net"])["month"] if known else None)
