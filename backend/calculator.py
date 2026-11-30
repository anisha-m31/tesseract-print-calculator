"""
calculator.py
-------------
The core pricing formula — isolated from routing so it can be tested
independently of the web server.

IMPORTANT: Do not change this formula without explicit approval.
Calculation accuracy is the highest priority in this project.

Original formula (from Print Price Calculator.html):
  mine   = electricity + material + depreciation + maintenance + rent
  dealer = (mine + labour) * dealer_multiplier
  retail = dealer * retail_multiplier

Where:
  electricity  = print_hours  * electricity_per_hour
  material     = weight_grams * material_per_gram
  depreciation = print_hours  * depreciation_per_hour
  maintenance  = print_hours  * maintenance_per_hour
  rent         = print_hours  * rent_per_hour
  labour       = labour_per_job  (fixed charge per job)
"""


def calculate_prices(
    weight_grams: float,
    print_hours: float,
    rates: dict,
) -> dict:
    """
    Calculate all prices using the original formula.

    Args:
        weight_grams: material used in grams
        print_hours:  print duration in hours
        rates:        dict containing all 8 rate values

    Returns a dict with:
        - each cost component (for transparency)
        - mine_price    (admin-only: actual cost)
        - dealer_price
        - retail_price
        - all values rounded to 2 decimal places
    """
    electricity  = round(print_hours  * rates["electricity_per_hour"],  2)
    material     = round(weight_grams * rates["material_per_gram"],      2)
    depreciation = round(print_hours  * rates["depreciation_per_hour"], 2)
    maintenance  = round(print_hours  * rates["maintenance_per_hour"],  2)
    rent         = round(print_hours  * rates["rent_per_hour"],         2)
    labour       = round(rates["labour_per_job"],                       2)

    mine   = round(electricity + material + depreciation + maintenance + rent, 2)
    dealer = round((mine + labour) * rates["dealer_multiplier"],               2)
    retail = round(dealer          * rates["retail_multiplier"],               2)

    return {
        # Cost breakdown
        "electricity":    electricity,
        "material":       material,
        "depreciation":   depreciation,
        "maintenance":    maintenance,
        "rent":           rent,
        "labour":         labour,
        # Final prices
        "mine_price":     mine,
        "dealer_price":   dealer,
        "retail_price":   retail,
    }
