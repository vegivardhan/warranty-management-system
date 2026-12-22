from django.db import models

REGIONS = [("North", "North"), ("West", "West"), ("South", "South"), ("East", "East")]
CLAIM_TYPES = [
    ("Vehicle Warranty", "Vehicle Warranty"),
    ("HV Battery / Motors", "HV Battery / Motors"),
    ("Service Action", "Service Action"),
    ("Accessories", "Accessories"),
]
STATUSES = [
    ("Pending Approval", "Pending Approval"),
    ("Approved", "Approved"),
    ("Rejected", "Rejected"),
    ("Supplier Recovery", "Supplier Recovery"),
]


class Dealer(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=60, blank=True, default="")
    tier = models.IntegerField(choices=[(1, "Tier 1 (XPlus)"), (2, "Tier 2 (X)"), (3, "Tier 3 (Y)"), (4, "Tier 4 (Z)")])
    state = models.CharField(max_length=50)
    region = models.CharField(max_length=10, choices=REGIONS)

    def __str__(self):
        return f"{self.code} - {self.name}" + (f", {self.city}" if self.city else "")


class VehicleSale(models.Model):
    """Vehicles sold per month. Needed for cost per vehicle and tow-in per 1,000."""
    month = models.DateField(help_text="First day of the month")
    model = models.CharField(max_length=50)
    dealer = models.ForeignKey(Dealer, on_delete=models.CASCADE)
    units = models.PositiveIntegerField()


class Claim(models.Model):
    claim_number = models.CharField(max_length=30, unique=True)
    claim_date = models.DateField()
    claim_type = models.CharField(max_length=30, choices=CLAIM_TYPES)
    pre_authorised = models.BooleanField(default=False)
    is_goodwill = models.BooleanField(default=False)
    status = models.CharField(max_length=30, choices=STATUSES, default="Pending Approval")
    decision_reason = models.TextField(blank=True, help_text="Reason for approval or rejection")

    vin = models.CharField(max_length=17)
    model = models.CharField(max_length=50)
    is_commercial = models.BooleanField(default=False)
    sale_date = models.DateField()
    repair_date = models.DateField()
    odometer_km = models.PositiveIntegerField(default=0)

    dealer = models.ForeignKey(Dealer, on_delete=models.PROTECT)

    parts_group = models.CharField(max_length=50)
    part_name = models.CharField(max_length=100)
    damage_type = models.CharField(max_length=50)
    failure_description = models.TextField(blank=True)
    tow_in = models.BooleanField(default=False)

    labour_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    parts_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    @property
    def total_cost(self):
        return self.labour_cost + self.parts_cost + self.other_cost

    @property
    def months_in_service(self):
        return (self.repair_date.year - self.sale_date.year) * 12 + (self.repair_date.month - self.sale_date.month)

    def __str__(self):
        return self.claim_number
