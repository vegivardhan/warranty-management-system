import csv
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.contrib.admin.views.decorators import staff_member_required
from django.http import Http404, HttpResponse
from django.shortcuts import render

from .models import CLAIM_TYPES, REGIONS, STATUSES, Claim, Dealer, VehicleSale


def norm(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def to_str(v):
    return "" if v is None else str(v).strip()


def to_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = to_str(v)
    for f in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    raise ValueError(f"cannot read date '{s}' (use DD-MM-YYYY)")


def to_bool(v):
    return to_str(v).lower() in ("yes", "y", "true", "1", "x")


def to_int(v):
    try:
        return int(float(to_str(v).replace(",", "")))
    except ValueError:
        raise ValueError(f"'{to_str(v)}' is not a whole number")


def to_money(v):
    try:
        return Decimal(to_str(v).replace(",", "").replace("₹", ""))
    except InvalidOperation:
        raise ValueError(f"cannot read amount '{to_str(v)}'")


TIERS = {"xplus": 1, "x": 2, "y": 3, "z": 4}


def to_tier(v):
    s = to_str(v).lower().replace(" ", "").replace("tier", "")
    if s in TIERS:
        return TIERS[s]
    try:
        if int(float(s)) in (1, 2, 3, 4):
            return int(float(s))
    except ValueError:
        pass
    raise ValueError(f"city category '{to_str(v)}' is not XPlus, X, Y or Z (or tier 1 to 4)")


def choice(options):
    m = {o[0].lower(): o[0] for o in options}

    def f(v):
        s = to_str(v)
        if s.lower() in m:
            return m[s.lower()]
        raise ValueError(f"'{s}' is not allowed. Use one of: {', '.join(m.values())}")
    return f


# (model field, heading, other accepted headings, converter, required, default)
DEALER_FIELDS = [
    ("code", "dealer_code", ["Dealer code", "code"], to_str, False, ""),
    ("name", "dealer_name", ["Dealership Facade Name", "Dealership Facade Name appproved by DD", "Dealership Facade Name approved by DD", "name"], to_str, True, None),
    ("city", "city", ["Dealership City"], to_str, True, None),
    ("tier", "city_category", ["City Category (as per Volume Plan)", "City Category", "tier"], to_tier, True, None),
    ("state", "state", [], to_str, False, ""),
    ("region", "region", [], choice(REGIONS), False, ""),
]
SALE_FIELDS = [
    ("month", "month", ["sale month"], to_date, True, None),
    ("model", "model", ["vehicle model"], to_str, True, None),
    ("dealer", "dealer_code", ["dealer", "code"], "DEALER", True, None),
    ("units", "units", ["vehicles sold", "quantity", "qty"], to_int, True, None),
]
CLAIM_FIELDS = [
    ("claim_number", "claim_number", ["claim no", "claim id", "claim"], to_str, True, None),
    ("claim_date", "claim_date", ["date of claim"], to_date, True, None),
    ("claim_type", "claim_type", ["type"], choice(CLAIM_TYPES), True, None),
    ("pre_authorised", "pre_authorised", ["pre authorisation", "pre auth", "preauth"], to_bool, False, False),
    ("is_goodwill", "goodwill", ["is goodwill"], to_bool, False, False),
    ("status", "status", [], choice(STATUSES), False, "Pending Approval"),
    ("decision_reason", "decision_reason", ["reason"], to_str, False, ""),
    ("vin", "vin", ["vin number", "chassis no"], to_str, True, None),
    ("model", "model", ["vehicle model"], to_str, True, None),
    ("is_commercial", "commercial", ["is commercial", "commercial vehicle"], to_bool, False, False),
    ("sale_date", "sale_date", ["date of sale", "retail date"], to_date, True, None),
    ("repair_date", "repair_date", ["date of repair", "ro date"], to_date, True, None),
    ("odometer_km", "odometer_km", ["odometer", "kms", "km"], to_int, False, 0),
    ("dealer", "dealer_code", ["dealer", "code"], "DEALER", True, None),
    ("parts_group", "parts_group", ["part group", "assembly"], to_str, True, None),
    ("part_name", "part_name", ["part", "part description"], to_str, True, None),
    ("damage_type", "damage_type", ["damage", "failure type"], to_str, True, None),
    ("failure_description", "failure_description", ["description", "complaint"], to_str, False, ""),
    ("tow_in", "tow_in", ["towin", "towed in"], to_bool, False, False),
    ("labour_cost", "labour_cost", ["labour", "labor cost"], to_money, False, 0),
    ("parts_cost", "parts_cost", ["parts"], to_money, False, 0),
    ("other_cost", "other_cost", ["other"], to_money, False, 0),
]
SPECS = {
    "dealers": dict(label="Dealers", model=Dealer, fields=DEALER_FIELDS, key=["code"],
                    example=["", "Test Auto", "Delhi", "XPlus", "", ""]),
    "sales": dict(label="Vehicle sales (per month)", model=VehicleSale, fields=SALE_FIELDS, key=["month", "model", "dealer"],
                  example=["01-04-2026", "Model A", "D001", 12]),
    "claims": dict(label="Claims", model=Claim, fields=CLAIM_FIELDS, key=["claim_number"],
                   example=["C-0001", "15-10-2026", "Vehicle Warranty", "No", "No", "Pending Approval", "", "TESTVIN0000000001",
                            "Model A", "No", "01-06-2026", "14-10-2026", 12000, "D001", "Electrical", "Alternator", "Failure",
                            "Not charging", "No", 2000, 10000, 0]),
}


CITY_MAP = {
    "bangalore": ("Karnataka", "South"), "mangalore": ("Karnataka", "South"), "hubli": ("Karnataka", "South"),
    "trivandrum": ("Kerala", "South"), "cochin": ("Kerala", "South"), "thrissur": ("Kerala", "South"), "calicut": ("Kerala", "South"),
    "salem": ("Tamil Nadu", "South"), "madurai": ("Tamil Nadu", "South"), "chennai": ("Tamil Nadu", "South"), "coimbatore": ("Tamil Nadu", "South"),
    "hyderabad": ("Telangana", "South"), "vizag": ("Andhra Pradesh", "South"), "vijaywada": ("Andhra Pradesh", "South"), "vijayawada": ("Andhra Pradesh", "South"),
    "pune": ("Maharashtra", "West"), "mumbai": ("Maharashtra", "West"), "nashik": ("Maharashtra", "West"), "nagpur": ("Maharashtra", "West"),
    "ahmedabad": ("Gujarat", "West"), "vadodara": ("Gujarat", "West"), "rajkot": ("Gujarat", "West"), "surat": ("Gujarat", "West"),
    "indore": ("Madhya Pradesh", "West"), "gwalior": ("Madhya Pradesh", "West"), "bhopal": ("Madhya Pradesh", "West"), "jabalpur": ("Madhya Pradesh", "West"),
    "raipur": ("Chhattisgarh", "West"),
    "delhi": ("Delhi", "North"), "gurugram": ("Haryana", "North"), "karnal": ("Haryana", "North"), "hisar": ("Haryana", "North"),
    "noida": ("Uttar Pradesh", "North"), "meerut": ("Uttar Pradesh", "North"), "agra": ("Uttar Pradesh", "North"), "lucknow": ("Uttar Pradesh", "North"),
    "kanpur": ("Uttar Pradesh", "North"), "varanasi": ("Uttar Pradesh", "North"), "dehradun": ("Uttarakhand", "North"),
    "jaipur": ("Rajasthan", "North"), "udaipur": ("Rajasthan", "North"), "jodhpur": ("Rajasthan", "North"), "kota": ("Rajasthan", "North"),
    "ludhiana": ("Punjab", "North"), "jalandhar": ("Punjab", "North"), "jammu": ("Jammu & Kashmir", "North"), "chandigarh": ("Chandigarh", "North"),
    "bhubaneswar": ("Odisha", "East"), "guwahati": ("Assam", "East"), "patna": ("Bihar", "East"), "kolkata": ("West Bengal", "East"),
}


def city_lookup(city):
    c = norm(city)
    return next((v for k, v in CITY_MAP.items() if k in c), None)


def next_code():
    nums = [int(c[2:]) for c in Dealer.objects.filter(code__startswith="D-").values_list("code", flat=True) if c[2:].isdigit()]
    return f"D-{max(nums, default=0) + 1:03d}"


def read_rows(f):
    name = f.name.lower()
    if name.endswith(".csv"):
        rows = list(csv.reader(io.StringIO(f.read().decode("utf-8-sig", errors="replace"))))
    elif name.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        wb = load_workbook(f, read_only=True, data_only=True)
        rows = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    else:
        raise ValueError("Please upload an .xlsx or .csv file.")
    return [r for r in rows if any(c not in (None, "") for c in r)]


def run_import(kind, f):
    spec = SPECS[kind]
    rows = read_rows(f)
    if not rows:
        raise ValueError("The file is empty.")
    head = {norm(h): i for i, h in enumerate(rows[0]) if h not in (None, "")}
    cols, missing = [], []
    for field, heading, alias, conv, req, default in spec["fields"]:
        idx = next((head[norm(h)] for h in [heading] + alias if norm(h) in head), None)
        if idx is None and req:
            missing.append(heading)
        cols.append((field, heading, idx, conv, req, default))
    if missing:
        raise ValueError("Missing column(s): " + ", ".join(missing) + ". Download the template to see the expected headings.")
    dealers = {d.code.lower(): d for d in Dealer.objects.all()}

    def dealer(v):
        d = dealers.get(to_str(v).lower())
        if not d:
            raise ValueError(f"dealer '{to_str(v)}' not found. Upload dealers first")
        return d

    created = updated = 0
    errors = []
    for n, row in enumerate(rows[1:], start=2):
        try:
            vals = {}
            for field, heading, idx, conv, req, default in cols:
                raw = row[idx] if idx is not None and idx < len(row) else None
                if raw is None or to_str(raw) == "":
                    if req:
                        raise ValueError(f"{heading} is empty")
                    vals[field] = default
                else:
                    vals[field] = (dealer if conv == "DEALER" else conv)(raw)
            if kind == "sales":
                vals["month"] = vals["month"].replace(day=1)
            if kind == "dealers":
                if not vals["state"] or not vals["region"]:
                    hit = city_lookup(vals["city"])
                    if not hit:
                        raise ValueError(f"cannot work out state and region for city '{vals['city']}'. Add state and region columns")
                    vals["state"] = vals["state"] or hit[0]
                    vals["region"] = vals["region"] or hit[1]
                code = vals.pop("code")
                obj = Dealer.objects.filter(name=vals["name"], city=vals["city"]).first()
                if obj:
                    for k, v in vals.items():
                        setattr(obj, k, v)
                    if code:
                        obj.code = code
                    obj.save()
                    updated += 1
                else:
                    Dealer.objects.create(code=code or next_code(), **vals)
                    created += 1
                continue
            key = {k: vals.pop(k) for k in spec["key"]}
            _, was_created = spec["model"].objects.update_or_create(defaults=vals, **key)
            created += was_created
            updated += not was_created
        except Exception as e:
            errors.append(f"Row {n}: {e}")
    return dict(created=created, updated=updated, errors=errors[:30], error_count=len(errors))


@staff_member_required
def import_page(request):
    result = None
    if request.method == "POST":
        kind, f = request.POST.get("kind"), request.FILES.get("file")
        if kind in SPECS and f:
            try:
                result = run_import(kind, f)
            except Exception as e:
                result = dict(fatal=str(e))
        else:
            result = dict(fatal="Choose what you are uploading and pick a file.")
    return render(request, "claims/import.html", {"result": result, "kinds": [(k, v["label"]) for k, v in SPECS.items()]})


@staff_member_required
def template_csv(request, kind):
    spec = SPECS.get(kind)
    if not spec:
        raise Http404
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="{kind}_template.csv"'
    w = csv.writer(resp)
    w.writerow([h for _, h, *_ in spec["fields"]])
    w.writerow(spec["example"])
    return resp
