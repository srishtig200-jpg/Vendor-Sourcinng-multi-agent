"""
Builds the synthetic ground-truth vendor-bid dataset for benchmarking the Bid Analysis Agent.

Pure local data generation -- no LLM/API calls. Anchored to real p25-p75 awarded-amount
bands computed from data/government-procurement-via-gebiz.csv for three categories:
IT hardware/equipment, Freight/logistics/transport, Packaging/materials.

Every bid's ground_truth_total is computed here in code (sum of line items / components,
minus discounts), never hand-typed, so the arithmetic is verifiable. Decoy dollar figures
(penalty clauses, budget ceilings) are attached to some bids and explicitly excluded from
the ground truth -- they exist to test whether the Bid Analysis Agent can tell the actual
bid price apart from other dollar amounts in the same document.
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CATEGORY_BANDS = {
    "IT hardware/equipment": {"p25": 8360, "p75": 352940, "source": "235 GeBIZ tenders"},
    "Freight/logistics/transport": {"p25": 11528, "p75": 570305, "source": "87 GeBIZ tenders"},
    "Packaging/materials": {"p25": 43812, "p75": 142099, "source": "8 GeBIZ tenders (thin sample)"},
}


def itemized_total(line_items, discount_pct=0.0, discount_base_items=None):
    subtotal = sum(li["qty"] * li["unit_price"] for li in line_items if "qty" in li)
    subtotal += sum(li["amount"] for li in line_items if "amount" in li)
    discount = 0.0
    if discount_pct:
        base = subtotal
        if discount_base_items is not None:
            base = sum(
                li["qty"] * li["unit_price"] if "qty" in li else li["amount"]
                for li in line_items
                if li["item"] in discount_base_items
            )
        discount = round(base * discount_pct, 2)
    return round(subtotal - discount, 2), discount


def matrix_total(components, discount_amount=0.0):
    subtotal = sum(components.values())
    return round(subtotal - discount_amount, 2)


def _fmt_price(value):
    # use 2 decimals unless that would silently round away real precision (e.g. 0.095/unit)
    return f"{value:,.2f}" if round(value, 2) == value else f"{value:,.3f}"


def line_items_text(line_items):
    lines = []
    for li in line_items:
        if "qty" in li:
            line_total = li["qty"] * li["unit_price"]
            lines.append(
                f"  - {li['item']}: {li['qty']:,} units @ S${_fmt_price(li['unit_price'])} = S${line_total:,.2f}"
            )
        else:
            lines.append(f"  - {li['item']}: S${li['amount']:,.2f}")
    return "\n".join(lines)


def components_text(components):
    return "\n".join(f"  - {k}: S${v:,.2f}" for k, v in components.items())


events = []

# ---------------------------------------------------------------- IT-EVT-01
event = {
    "event_id": "IT-EVT-01",
    "category": "IT hardware/equipment",
    "tender_title": "Supply and Delivery of Desktop Computers, Monitors and Printers for Regional Offices",
    "bids": [],
}
li = [
    {"item": "Desktop PCs", "qty": 120, "unit_price": 980.00},
    {"item": "Monitors", "qty": 120, "unit_price": 210.00},
    {"item": "Printers", "qty": 15, "unit_price": 650.00},
    {"item": "Installation & Setup", "amount": 4200.00},
]
total, _ = itemized_total(li)
event["bids"].append({
    "vendor_name": "Meridian InfoTech Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "decoys": [{"type": "penalty_clause", "amount": round(total * 0.10, 2),
                "text": f"Liquidated damages for late delivery capped at 10% of contract value (approx. S${round(total*0.10,2):,.2f}) apply per the standard PSSCOC clause."}],
    "ground_truth_total": total,
    "arithmetic": f"120x980.00 + 120x210.00 + 15x650.00 + 4200.00 = {total:,.2f}",
    "raw_text": (
        "Dear Sir/Madam,\n\nWe are pleased to submit our quotation for the supply and delivery of "
        "desktop computers, monitors and printers as per the tender specifications.\n\n"
        + line_items_text(li) +
        f"\n\nLiquidated damages for late delivery are capped at 10% of contract value "
        f"(approx. S${round(total*0.10,2):,.2f}) and apply per the standard PSSCOC clause.\n\n"
        "Warranty: 3 years onsite, parts and labour.\nDelivery: 8 weeks from award.\n\nRegards,\nMeridian InfoTech Pte Ltd"
    ),
})
event["bids"].append({
    "vendor_name": "Novatek Systems Pte Ltd",
    "pricing_format": "lump_sum",
    "ground_truth_total": 172500.00,
    "arithmetic": "stated lump sum, no components to sum",
    "decoys": [{"type": "coverage_cap", "amount": 20000.00,
                "text": "Accidental damage coverage is included, capped at S$20,000.00 per incident over the warranty period."}],
    "raw_text": (
        "Novatek Systems is pleased to offer a total contract price of S$172,500.00 (GST inclusive), "
        "covering supply, delivery, installation and a 3-year onsite warranty for all desktop computers, "
        "monitors and printers as per tender specifications. Accidental damage coverage is included, capped "
        "at S$20,000.00 per incident over the warranty period. Delivery within 6 weeks of award."
    ),
})
comp = {"Base Hardware Cost": 138900.00, "Logistics & Delivery": 6400.00,
        "Installation & Configuration": 8750.00, "3-Year Extended Warranty": 12600.00}
total = matrix_total(comp)
event["bids"].append({
    "vendor_name": "Pinnacle Computing Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "decoys": [{"type": "budget_ceiling", "amount": 185000.00,
                "text": "Agency's indicative budget ceiling for this tender is understood to be S$185,000.00; our bid represents a saving against this ceiling."}],
    "ground_truth_total": total,
    "arithmetic": f"138900.00 + 6400.00 + 8750.00 + 12600.00 = {total:,.2f}",
    "raw_text": (
        "Pinnacle Computing Pte Ltd is pleased to submit our proposal, broken down as follows:\n\n"
        + components_text(comp) +
        "\n\nWe understand the agency's indicative budget ceiling for this tender is S$185,000.00; "
        "our bid represents a saving against this ceiling.\n\nWarranty: 3 years. Delivery: 7 weeks from award."
    ),
})
li = [
    {"item": "Desktop PCs", "qty": 120, "unit_price": 1050.00},
    {"item": "Monitors", "qty": 120, "unit_price": 195.00},
    {"item": "Printers", "qty": 15, "unit_price": 720.00},
    {"item": "Freight & Handling", "amount": 3100.00},
]
total, discount = itemized_total(li, discount_pct=0.05, discount_base_items=["Desktop PCs", "Monitors"])
event["bids"].append({
    "vendor_name": "Quantum Office Systems Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "discount": {"description": "Early-bird discount, 5% of hardware subtotal (PCs + monitors)", "amount": discount},
    "ground_truth_total": total,
    "arithmetic": f"(120x1050.00 + 120x195.00 + 15x720.00 + 3100.00) - 5%x(120x1050.00+120x195.00) = {total:,.2f}",
    "raw_text": (
        "Quantum Office Systems is pleased to quote as follows:\n\n" + line_items_text(li) +
        f"\n\nEarly-bird discount: 5% off the hardware subtotal (PCs + monitors), a reduction of S${discount:,.2f}.\n\n"
        "Warranty: 2 years. Delivery: 9 weeks from award."
    ),
})
events.append(event)

# ---------------------------------------------------------------- IT-EVT-02
event = {
    "event_id": "IT-EVT-02",
    "category": "IT hardware/equipment",
    "tender_title": "Renewal of Network Switches and Server Hardware for Data Centre Technology Refresh",
    "bids": [],
}
li = [
    {"item": "Core Network Switches", "qty": 4, "unit_price": 6200.00},
    {"item": "Server Units", "qty": 2, "unit_price": 7900.00},
    {"item": "Rack Accessories", "amount": 1450.00},
]
total, _ = itemized_total(li)
event["bids"].append({
    "vendor_name": "ServerLine Technologies Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "ground_truth_total": total,
    "arithmetic": f"4x6200.00 + 2x7900.00 + 1450.00 = {total:,.2f}",
    "raw_text": (
        "ServerLine Technologies quotation:\n\n" + line_items_text(li) +
        "\n\nAll units come with manufacturer's standard 1-year warranty. Delivery: 4 weeks from award."
    ),
})
event["bids"].append({
    "vendor_name": "DataCore Solutions Pte Ltd",
    "pricing_format": "lump_sum",
    "ground_truth_total": 46800.00,
    "arithmetic": "stated lump sum, no components to sum",
    "decoys": [{"type": "reference_number", "amount": 52300,
                "text": "Quotation Reference: Q-2026-52300, valid for 30 days from date of issue."}],
    "raw_text": (
        "DataCore Solutions is pleased to offer an all-inclusive price of S$46,800.00 covering switches, "
        "servers, cabling and 2 years of support. Quotation Reference: Q-2026-52300, valid for 30 days from "
        "date of issue. Delivery within 5 weeks of award."
    ),
})
comp = {"Hardware Base Cost": 35600.00, "Configuration & Migration Services": 5200.00, "2-Year Support Plan": 4100.00}
total = matrix_total(comp)
event["bids"].append({
    "vendor_name": "NetSecure Systems Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "decoys": [{"type": "penalty_clause", "amount": round(total * 0.10, 2),
                "text": f"Our standard contract includes a penalty clause of 1% per week of delay beyond the commissioning date, capped at S${round(total*0.10,2):,.2f} (10% of bid value)."}],
    "ground_truth_total": total,
    "arithmetic": f"35600.00 + 5200.00 + 4100.00 = {total:,.2f}",
    "raw_text": (
        "NetSecure Systems Pte Ltd is pleased to propose the following:\n\n" + components_text(comp) +
        f"\n\nOur standard contract includes a penalty clause of 1% per week of delay beyond the commissioning "
        f"date, capped at S${round(total*0.10,2):,.2f} (10% of bid value).\n\nDelivery: 6 weeks from award."
    ),
})
events.append(event)

# ---------------------------------------------------------------- FR-EVT-01
event = {
    "event_id": "FR-EVT-01",
    "category": "Freight/logistics/transport",
    "tender_title": "Provision of Freight Forwarding Services for Overseas Equipment Shipment (12-Month Period Contract)",
    "bids": [],
}
comp = {"Base Freight Rate": 58000.00, "Fuel Surcharge": 6400.00, "Customs Handling & Documentation": 9200.00, "Cargo Insurance": 3850.00}
total = matrix_total(comp)
event["bids"].append({
    "vendor_name": "Orion Freight Services Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "ground_truth_total": total,
    "arithmetic": f"58000.00 + 6400.00 + 9200.00 + 3850.00 = {total:,.2f}",
    "raw_text": (
        f"Orion Freight Services is pleased to quote as follows:\n\n" + components_text(comp) +
        f"\n\nTotal service price: S${total:,.2f} for the 12-month period, all-in.\n\nTransit time: 18-22 days per shipment."
    ),
})
event["bids"].append({
    "vendor_name": "Continental Cargo Logistics Pte Ltd",
    "pricing_format": "lump_sum",
    "ground_truth_total": 98000.00,
    "arithmetic": "stated lump sum, no components to sum",
    "raw_text": (
        "Continental Cargo Logistics offers a total service fee for the 12-month period of S$98,000.00, "
        "inclusive of all freight, handling and documentation charges. Transit time: 20-25 days per shipment."
    ),
})
li = [
    {"item": "Sea Freight", "qty": 20, "unit_price": 3650.00},
    {"item": "Documentation & Customs Clearance", "qty": 20, "unit_price": 420.00},
    {"item": "Port Handling Charges", "amount": 5600.00},
    {"item": "Cargo Insurance", "amount": 2900.00},
]
total, _ = itemized_total(li)
event["bids"].append({
    "vendor_name": "Harbourlink Shipping Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "decoys": [{"type": "penalty_clause", "amount": round(total * 0.10, 2),
                "text": f"In the event of delayed sailing beyond the agreed schedule, a penalty of 0.5% per day (capped at S${round(total*0.10,2):,.2f}) applies as per our standard terms."}],
    "ground_truth_total": total,
    "arithmetic": f"20x3650.00 + 20x420.00 + 5600.00 + 2900.00 = {total:,.2f}",
    "raw_text": (
        "Harbourlink Shipping quotation, based on an estimated 20 shipments over the contract period:\n\n"
        + line_items_text(li) +
        f"\n\nIn the event of delayed sailing beyond the agreed schedule, a penalty of 0.5% per day "
        f"(capped at S${round(total*0.10,2):,.2f}) applies as per our standard terms."
    ),
})
comp = {"Base Freight Rate": 64500.00, "Fuel Surcharge": 7100.00, "Customs Handling": 8900.00, "Cargo Insurance": 4200.00}
total = matrix_total(comp, discount_amount=3200.00)
event["bids"].append({
    "vendor_name": "Trident Logistics Group Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "discount": {"description": "Volume discount for period contract", "amount": 3200.00},
    "ground_truth_total": total,
    "arithmetic": f"64500.00 + 7100.00 + 8900.00 + 4200.00 - 3200.00 = {total:,.2f}",
    "raw_text": (
        "Trident Logistics Group is pleased to submit the following breakdown:\n\n" + components_text(comp) +
        "\n\nAs a period-contract client, a volume discount of S$3,200.00 applies to the above.\n\nTransit time: 19-24 days per shipment."
    ),
})
events.append(event)

# ---------------------------------------------------------------- FR-EVT-02
event = {
    "event_id": "FR-EVT-02",
    "category": "Freight/logistics/transport",
    "tender_title": "Warehousing and Distribution Services for Regional Stockpile (6-Month Contract)",
    "bids": [],
}
li = [
    {"item": "Warehouse Storage (6 months)", "qty": 6, "unit_price": 32000.00},
    {"item": "Distribution/Delivery Runs", "qty": 120, "unit_price": 850.00},
    {"item": "Inventory Management System Setup", "amount": 9500.00},
]
total, _ = itemized_total(li)
event["bids"].append({
    "vendor_name": "Meridian Warehousing Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "ground_truth_total": total,
    "arithmetic": f"6x32000.00 + 120x850.00 + 9500.00 = {total:,.2f}",
    "raw_text": (
        "Meridian Warehousing quotation:\n\n" + line_items_text(li) +
        "\n\nContract period: 6 months. Storage capacity: up to 4,000 pallet positions."
    ),
})
event["bids"].append({
    "vendor_name": "Straits Distribution Services Pte Ltd",
    "pricing_format": "lump_sum",
    "ground_truth_total": 318000.00,
    "arithmetic": "stated lump sum, no components to sum",
    "raw_text": (
        "Straits Distribution Services offers a total contract value of S$318,000.00 covering warehousing, "
        "inventory management and distribution for the full 6-month period."
    ),
})
comp = {"Warehousing Base Cost": 205000.00, "Distribution & Last-Mile Delivery": 88500.00,
        "Systems & Reporting": 11200.00, "Insurance & Compliance": 6800.00}
total = matrix_total(comp)
event["bids"].append({
    "vendor_name": "Regional Supply Chain Solutions Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "decoys": [{"type": "budget_ceiling", "amount": 340000.00,
                "text": "The agency's approved budget ceiling for this contract is noted at S$340,000.00 in the tender documents."}],
    "ground_truth_total": total,
    "arithmetic": f"205000.00 + 88500.00 + 11200.00 + 6800.00 = {total:,.2f}",
    "raw_text": (
        "Regional Supply Chain Solutions proposal:\n\n" + components_text(comp) +
        "\n\nWe note the agency's approved budget ceiling for this contract is S$340,000.00 per the tender documents; "
        "our proposal is submitted below that ceiling."
    ),
})
li = [
    {"item": "Warehouse Storage (6 months)", "qty": 6, "unit_price": 29800.00},
    {"item": "Distribution Runs", "qty": 120, "unit_price": 790.00},
    {"item": "Setup & Systems", "amount": 8900.00},
]
total, discount = itemized_total(li, discount_pct=0.02)
event["bids"].append({
    "vendor_name": "Pacific Freight & Warehousing Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "discount": {"description": "Early payment discount, 2% of subtotal", "amount": discount},
    "ground_truth_total": total,
    "arithmetic": f"(6x29800.00 + 120x790.00 + 8900.00) - 2%xsubtotal = {total:,.2f}",
    "raw_text": (
        "Pacific Freight & Warehousing quotation:\n\n" + line_items_text(li) +
        f"\n\nEarly payment discount: 2% of the above subtotal, a reduction of S${discount:,.2f}, applies if payment "
        "is made within 14 days of invoice."
    ),
})
comp = {"Warehousing Base": 218000.00, "Distribution": 95400.00, "Systems Setup": 10600.00, "Insurance": 7200.00}
total = matrix_total(comp)
event["bids"].append({
    "vendor_name": "Horizon Logistics Partners Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "ground_truth_total": total,
    "arithmetic": f"218000.00 + 95400.00 + 10600.00 + 7200.00 = {total:,.2f}",
    "raw_text": (
        f"Horizon Logistics Partners is pleased to offer a total of S${total:,.2f}, broken down as follows:\n\n"
        + components_text(comp)
    ),
})
events.append(event)

# ---------------------------------------------------------------- PK-EVT-01
event = {
    "event_id": "PK-EVT-01",
    "category": "Packaging/materials",
    "tender_title": "Supply and Delivery of Corrugated Carton Boxes (2-Year Period Contract)",
    "bids": [],
}
li = [
    {"item": "Standard Cartons", "qty": 50000, "unit_price": 1.45},
    {"item": "Heavy-Duty Cartons", "qty": 8000, "unit_price": 2.80},
    {"item": "Delivery & Logistics", "amount": 3600.00},
]
total, _ = itemized_total(li)
event["bids"].append({
    "vendor_name": "BoxCraft Packaging Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "ground_truth_total": total,
    "arithmetic": f"50000x1.45 + 8000x2.80 + 3600.00 = {total:,.2f}",
    "raw_text": (
        "BoxCraft Packaging quotation, based on estimated annual volumes over the 2-year period:\n\n"
        + line_items_text(li) + "\n\nLead time: 3 weeks per order."
    ),
})
event["bids"].append({
    "vendor_name": "EcoPack Solutions Pte Ltd",
    "pricing_format": "lump_sum",
    "ground_truth_total": 104000.00,
    "arithmetic": "stated lump sum, no components to sum",
    "raw_text": (
        "EcoPack Solutions offers a total 2-year contract price of S$104,000.00 for supply and delivery of all "
        "carton box requirements as per specifications."
    ),
})
comp = {"Material & Production Cost": 79600.00, "Printing & Branding": 6900.00, "Delivery & Warehousing": 8200.00}
total = matrix_total(comp)
event["bids"].append({
    "vendor_name": "Straits Packaging Supplies Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "decoys": [{"type": "penalty_clause", "amount": round(total * 0.10, 2),
                "text": f"Our standard terms include a late-delivery penalty of 1% per week, capped at S${round(total*0.10,2):,.2f} (10% of bid value)."}],
    "ground_truth_total": total,
    "arithmetic": f"79600.00 + 6900.00 + 8200.00 = {total:,.2f}",
    "raw_text": (
        "Straits Packaging Supplies proposal:\n\n" + components_text(comp) +
        f"\n\nOur standard terms include a late-delivery penalty of 1% per week, capped at "
        f"S${round(total*0.10,2):,.2f} (10% of bid value)."
    ),
})
events.append(event)

# ---------------------------------------------------------------- PK-EVT-02
event = {
    "event_id": "PK-EVT-02",
    "category": "Packaging/materials",
    "tender_title": "Supply of Disposable Packaging Materials for Food Distribution Programme",
    "bids": [],
}
li = [
    {"item": "Disposable Containers", "qty": 200000, "unit_price": 0.22},
    {"item": "Biodegradable Bags", "qty": 100000, "unit_price": 0.09},
    {"item": "Delivery", "amount": 2100.00},
]
total, _ = itemized_total(li)
event["bids"].append({
    "vendor_name": "GreenWrap Industries Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "ground_truth_total": total,
    "arithmetic": f"200000x0.22 + 100000x0.09 + 2100.00 = {total:,.2f}",
    "raw_text": (
        "GreenWrap Industries quotation:\n\n" + line_items_text(li) + "\n\nAll materials are food-grade certified."
    ),
})
event["bids"].append({
    "vendor_name": "SafePack Solutions Pte Ltd",
    "pricing_format": "lump_sum",
    "ground_truth_total": 61500.00,
    "arithmetic": "stated lump sum, no components to sum",
    "raw_text": (
        "SafePack Solutions offers a total price of S$61,500.00 inclusive of all disposable packaging materials "
        "and delivery for the programme period."
    ),
})
comp = {"Material Cost": 48200.00, "Delivery & Distribution": 5400.00, "Quality Compliance Testing": 2800.00}
total = matrix_total(comp)
event["bids"].append({
    "vendor_name": "National Packaging Supplies Pte Ltd",
    "pricing_format": "matrix",
    "components": comp,
    "ground_truth_total": total,
    "arithmetic": f"48200.00 + 5400.00 + 2800.00 = {total:,.2f}",
    "raw_text": (
        f"National Packaging Supplies is pleased to offer a total of S${total:,.2f}, broken down as follows:\n\n"
        + components_text(comp)
    ),
})
li = [
    {"item": "Disposable Containers", "qty": 200000, "unit_price": 0.24},
    {"item": "Biodegradable Bags", "qty": 100000, "unit_price": 0.095},
    {"item": "Delivery", "amount": 2400.00},
]
total, discount = itemized_total(li, discount_pct=0.03, discount_base_items=["Disposable Containers", "Biodegradable Bags"])
event["bids"].append({
    "vendor_name": "Continental Wrap & Pack Pte Ltd",
    "pricing_format": "itemized",
    "line_items": li,
    "discount": {"description": "Volume discount, 3% of containers+bags subtotal", "amount": discount},
    "decoys": [{"type": "budget_ceiling", "amount": 70000.00,
                "text": "The agency's indicative budget ceiling communicated during the pre-bid meeting was S$70,000.00."}],
    "ground_truth_total": total,
    "arithmetic": f"(200000x0.24 + 100000x0.095 + 2400.00) - 3%x(200000x0.24+100000x0.095) = {total:,.2f}",
    "raw_text": (
        "Continental Wrap & Pack quotation:\n\n" + line_items_text(li) +
        f"\n\nVolume discount: 3% off containers + bags subtotal, a reduction of S${discount:,.2f}.\n\n"
        "We understand the agency's indicative budget ceiling communicated during the pre-bid meeting was "
        "S$70,000.00."
    ),
})
events.append(event)

# ---------------------------------------------------------------- sanity checks + output
for ev in events:
    lo, hi = CATEGORY_BANDS[ev["category"]]["p25"], CATEGORY_BANDS[ev["category"]]["p75"]
    for b in ev["bids"]:
        assert lo <= b["ground_truth_total"] <= hi, (
            f"{ev['event_id']} / {b['vendor_name']}: {b['ground_truth_total']} outside band [{lo},{hi}]"
        )

with open("data/ground_truth_bids.json", "w", encoding="utf-8") as f:
    json.dump({"category_bands": CATEGORY_BANDS, "events": events}, f, indent=2, ensure_ascii=False)

n_bids = sum(len(e["bids"]) for e in events)
n_decoys = sum(len(b.get("decoys", [])) for e in events for b in e["bids"])
print(f"Wrote data/ground_truth_bids.json: {len(events)} events, {n_bids} bids, {n_decoys} decoy figures.")
print("All ground_truth_total values fall within their category's p25-p75 band. Checks passed.")
