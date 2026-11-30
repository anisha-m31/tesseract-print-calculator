from calculator import calculate_prices

rates = {
    "electricity_per_hour":  5.0,
    "material_per_gram":     0.75,
    "depreciation_per_hour": 1.0,
    "maintenance_per_hour":  2.0,
    "labour_per_job":        60.0,
    "rent_per_hour":         8.5,
    "dealer_multiplier":     1.6,
    "retail_multiplier":     1.3,
}

tests = [
    (100, 2,   "100g, 2 hours"),
    (50,  1,   "50g, 1 hour"),
    (200, 5,   "200g, 5 hours"),
    (1,   0.5, "1g, 0.5 hours"),
]

for grams, hours, label in tests:
    r = calculate_prices(grams, hours, rates)
    print(f"=== {label} ===")
    print(f"  Electricity : {r['electricity']}")
    print(f"  Material    : {r['material']}")
    print(f"  Depreciation: {r['depreciation']}")
    print(f"  Maintenance : {r['maintenance']}")
    print(f"  Rent        : {r['rent']}")
    print(f"  Labour      : {r['labour']}")
    print(f"  Mine Price  : {r['mine_price']}")
    print(f"  Dealer Price: {r['dealer_price']}")
    print(f"  Retail Price: {r['retail_price']}")
    print()
