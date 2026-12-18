"""Curated display metadata for common battery chemistries.

This catalogue is descriptive only. It does not define certified electrical,
thermal, mechanical or pack-compatibility limits. Always consult the exact
cell and pack manufacturer's datasheet before engineering decisions.
"""

BATTERY_CHEMISTRIES = [
    {
        "code": "LFP",
        "name": "Lithium Iron Phosphate",
        "family": "Lithium-ion",
        "typical_applications": ["Electric vehicles", "Stationary energy storage"],
        "notes": "Often selected where cycle life and thermal stability are important; product-level energy and power limits vary.",
    },
    {
        "code": "NMC",
        "name": "Lithium Nickel Manganese Cobalt Oxide",
        "family": "Lithium-ion",
        "typical_applications": ["Electric vehicles", "Portable and industrial systems"],
        "notes": "A family of formulations with different nickel, manganese and cobalt proportions; use the exact cell datasheet.",
    },
    {
        "code": "NCA",
        "name": "Lithium Nickel Cobalt Aluminium Oxide",
        "family": "Lithium-ion",
        "typical_applications": ["Electric vehicles", "High-energy applications"],
        "notes": "Cell performance and safety requirements are product-specific and require a compatible battery-management system.",
    },
    {
        "code": "LCO",
        "name": "Lithium Cobalt Oxide",
        "family": "Lithium-ion",
        "typical_applications": ["Portable electronics"],
        "notes": "Commonly used in portable electronics; suitability for traction applications must not be assumed.",
    },
    {
        "code": "LMO",
        "name": "Lithium Manganese Oxide",
        "family": "Lithium-ion",
        "typical_applications": ["Power tools", "Some vehicle and hybrid applications"],
        "notes": "May be used alone or in blended cathode systems; verify the exact cell chemistry and ratings.",
    },
    {
        "code": "LEAD_ACID",
        "name": "Lead-acid",
        "family": "Lead-based",
        "typical_applications": ["Starter batteries", "Backup power", "Industrial systems"],
        "notes": "Mature chemistry with established recycling streams in many regions; handling and disposal require applicable controls.",
    },
    {
        "code": "SODIUM_ION",
        "name": "Sodium-ion",
        "family": "Sodium-based",
        "typical_applications": ["Stationary storage", "Selected mobility applications"],
        "notes": "Commercial characteristics are evolving; verify exact product availability, performance and certification.",
    },
]

BATTERY_TYPES = [
    {"code": "EV_TRACTION", "name": "EV traction battery", "description": "High-voltage battery system used to propel an electric vehicle."},
    {"code": "STATIONARY_STORAGE", "name": "Stationary storage battery", "description": "Battery system used for fixed energy storage applications."},
    {"code": "AUXILIARY", "name": "Auxiliary battery", "description": "Low-voltage or auxiliary electrical supply battery."},
    {"code": "INDUSTRIAL", "name": "Industrial battery", "description": "Battery used in industrial equipment or material-handling systems."},
    {"code": "PORTABLE", "name": "Portable battery", "description": "Battery used in portable electronic or power equipment."},
    {"code": "OTHER", "name": "Other", "description": "A battery application not covered by the listed categories."},
]
