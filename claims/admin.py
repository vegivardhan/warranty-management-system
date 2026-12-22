from django.contrib import admin
from .models import Dealer, VehicleSale, Claim


@admin.register(Dealer)
class DealerAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "tier", "state", "region")
    list_filter = ("tier", "region")
    search_fields = ("code", "name", "city")


@admin.register(VehicleSale)
class VehicleSaleAdmin(admin.ModelAdmin):
    list_display = ("month", "model", "dealer", "units")
    list_filter = ("model",)


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ("claim_number", "claim_date", "claim_type", "status", "dealer", "parts_group", "total_cost")
    list_filter = ("status", "claim_type", "pre_authorised", "is_goodwill", "is_commercial", "parts_group")
    search_fields = ("claim_number", "vin", "part_name", "dealer__name")
    date_hierarchy = "claim_date"
