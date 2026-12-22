import calendar
from datetime import date

from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

from .models import Claim, Dealer, VehicleSale

REPEAT_DAYS = 90  # same VIN + same part claimed again within this many days = repeat repair


def month_key(d):
    return d.year * 12 + d.month - 1


@staff_member_required
def dashboard(request):
    claims = list(Claim.objects.all())
    dealers = list(Dealer.objects.order_by("code"))
    didx = {d.id: i for i, d in enumerate(dealers)}
    today = date.today()
    latest = max([c.claim_date for c in claims], default=today)

    # Financial year: April to March. The dashboard covers April up to the latest claim month.
    fy = latest.year if latest.month >= 4 else latest.year - 1
    start, end = fy * 12 + 3, month_key(latest)
    n = end - start + 1
    MN = [calendar.month_abbr[k % 12 + 1] for k in range(start, end + 1)]

    last, rep = {}, {}
    for c in sorted(claims, key=lambda c: c.claim_date):
        key = (c.vin, c.part_name)
        prev = last.get(key)
        rep[c.id] = bool(prev and (c.claim_date - prev).days <= REPEAT_DAYS)
        last[key] = c.claim_date

    rows = []
    for c in claims:
        m = month_key(c.claim_date) - start
        if not 0 <= m < n or c.dealer_id not in didx:
            continue
        lab, prt, oth = float(c.labour_cost), float(c.parts_cost), float(c.other_cost)
        rows.append(dict(
            m=m, mo=c.model, d=didx[c.dealer_id], ty=c.claim_type, pg=c.parts_group, pt=c.part_name,
            dm=c.damage_type, lab=lab, prt=prt, oth=oth, tot=lab + prt + oth, pa=c.pre_authorised,
            com=c.is_commercial, g=c.is_goodwill, tow=c.tow_in, rep=rep[c.id],
            mis=max(0, c.months_in_service), stt=c.status, age=(today - c.claim_date).days,
        ))

    sales = []
    for s in VehicleSale.objects.all():
        m = month_key(s.month) - start
        if 0 <= m < n and s.dealer_id in didx:
            sales.append(dict(m=m, mo=s.model, d=didx[s.dealer_id], n=s.units))

    reg = {}
    for d in dealers:
        states = reg.setdefault(d.region, [])
        if d.state not in states:
            states.append(d.state)

    dash = dict(
        REG=reg,
        MODELS=sorted({r["mo"] for r in rows} | {s["mo"] for s in sales}),
        MN=MN,
        TY=["Vehicle Warranty", "HV Battery / Motors", "Service Action", "Accessories"],
        DM=sorted({r["dm"] for r in rows}),
        PGK=sorted({r["pg"] for r in rows}),
        D=[dict(reg=d.region, st=d.state, nm=f"{d.name}, {d.city}" if d.city else d.name, tier=d.tier) for d in dealers],
        S=sales,
        C=rows,
        PS={"QTR": max(0, n - 3), "Half": max(0, n - 6), "YTD": 0},
        LABEL=f"{MN[0]} to {MN[-1]} {latest.year}",
    )
    return render(request, "claims/dashboard.html", {"dash": dash})
