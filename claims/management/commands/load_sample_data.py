import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand

from claims.models import Claim, Dealer, VehicleSale

REG = {"North": ["Delhi", "Haryana", "Uttar Pradesh"], "West": ["Maharashtra", "Gujarat", "Rajasthan"],
       "South": ["Karnataka", "Tamil Nadu", "Telangana"], "East": ["West Bengal", "Odisha", "Bihar"]}
MODELS = ["Model A", "Model B", "Model C", "Model D", "Model E"]
TYPES = ["Vehicle Warranty", "HV Battery / Motors", "Service Action", "Accessories"]
PG = {"Powertrain": ["Engine ECU", "Turbocharger", "Gearbox", "Clutch kit"],
      "HV Battery & Motor": ["Battery pack", "BMS module", "Drive motor", "Inverter"],
      "Electrical": ["Alternator", "Wiring harness", "Sensor set", "Starter motor"],
      "Body": ["Door latch", "Bumper", "Wiper motor"],
      "Suspension & Steering": ["Shock absorber", "Steering rack", "Control arm"],
      "Brakes": ["Brake caliper", "ABS unit", "Brake disc"], "HVAC": ["AC compressor", "Blower motor"],
      "Infotainment": ["Head unit", "Display"], "Accessories": ["Floor mats", "Seat covers", "Dash camera"]}
MAIN = ["Powertrain", "Electrical", "Body", "Suspension & Steering", "Brakes", "HVAC", "Infotainment"]
COST = {"HV Battery & Motor": (40000, 180000), "Powertrain": (8000, 60000), "Accessories": (800, 6000)}
DAMAGE = ["Failure", "Leakage", "Noise", "Wear", "Electrical fault", "Crack"]


class Command(BaseCommand):
    help = "Load made-up sample data (dealer codes start S-, claim numbers start SAMPLE-). Use --clear to remove it."

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="Only remove the sample data")

    def handle(self, *args, **opts):
        Claim.objects.filter(claim_number__startswith="SAMPLE-").delete()
        VehicleSale.objects.filter(dealer__code__startswith="S-").delete()
        Dealer.objects.filter(code__startswith="S-").delete()
        if opts["clear"]:
            self.stdout.write("Sample data removed.")
            return
        rnd = random.Random(7)
        today = date.today()
        start = date(today.year if today.month >= 4 else today.year - 1, 4, 1)

        dealers, n = [], 0
        for region, states in REG.items():
            for state in states:
                for k in (1, 2):
                    n += 1
                    dealers.append(Dealer.objects.create(code=f"S-{n:03d}", name=f"{state} Auto {k}",
                                   tier=rnd.choice([1, 1, 2, 2, 2, 3]), state=state, region=region))
        sales, m = [], start
        while m <= today:
            for i, model in enumerate(MODELS):
                for d in dealers:
                    sales.append(VehicleSale(month=m, model=model, dealer=d, units=rnd.randint(2, 6 + 3 * (i % 3))))
            m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
        VehicleSale.objects.bulk_create(sales)

        span, specs = (today - start).days, []
        for i in range(900):
            ctype = rnd.choices(TYPES, [60, 12, 18, 10])[0]
            group = ("HV Battery & Motor" if ctype == TYPES[1] else "Accessories" if ctype == TYPES[3]
                     else rnd.choices(MAIN, [18, 22, 12, 16, 10, 12, 10])[0])
            if specs and rnd.random() < .07:  # deliberate repeat repair on an earlier vehicle and part
                b = rnd.choice(specs)
                repair = min(today, b["repair"] + timedelta(days=rnd.randint(5, 60)))
                specs.append({**b, "repair": repair, "ctype": ctype})
                continue
            specs.append(dict(ctype=ctype, group=group, part=rnd.choice(PG[group]), model=rnd.choices(MODELS, [30, 25, 20, 15, 10])[0],
                              repair=start + timedelta(days=rnd.randint(0, span)), vin=f"SAMPLEVIN{rnd.randint(0, 99999999):08d}"))
        claims = []
        for i, s in enumerate(specs):
            lo, hi = COST.get(s["group"], (1500, 25000))
            parts = round(lo + rnd.random() ** 2 * (hi - lo))
            age = (today - s["repair"]).days
            status = rnd.choices(["Approved", "Pending Approval", "Rejected", "Supplier Recovery"],
                                 [75, 0, 10, 15] if age > 75 else [40, 35, 10, 15])[0]
            pre = (parts > 25000 and rnd.random() < .8) or rnd.random() < .12
            claims.append(Claim(
                claim_number=f"SAMPLE-{i + 1:04d}", claim_date=s["repair"], claim_type=s["ctype"], pre_authorised=pre,
                is_goodwill=rnd.random() < .1, status=status, vin=s["vin"], model=s["model"],
                is_commercial=rnd.random() < (.6 if s["model"] >= "Model D" else .1),
                sale_date=s["repair"] - timedelta(days=30 * min(36, int(rnd.expovariate(1 / 9)))), repair_date=s["repair"],
                odometer_km=rnd.randint(500, 60000), dealer=rnd.choice(dealers), parts_group=s["group"],
                part_name=s["part"], damage_type=rnd.choice(DAMAGE), failure_description="Sample record",
                tow_in=rnd.random() < (.12 if s["group"] in ("Powertrain", "HV Battery & Motor") else .03),
                labour_cost=round(parts * (.1 + rnd.random() * .25)), parts_cost=parts, other_cost=round(parts * rnd.random() * .05)))
        Claim.objects.bulk_create(claims)
        self.stdout.write(f"Loaded {len(dealers)} dealers, {len(sales)} sales rows and {len(claims)} claims (all sample).")
