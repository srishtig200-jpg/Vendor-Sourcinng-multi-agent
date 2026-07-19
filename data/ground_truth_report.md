# Ground-Truth Bid Set — Arithmetic Check

Anchored to real GeBIZ awarded-amount p25-p75 bands per category. Every total below is computed in code (see `generate_ground_truth_bids.py`), not hand-typed.

- **IT hardware/equipment**: S$8,360 - S$352,940 (from 235 GeBIZ tenders)
- **Freight/logistics/transport**: S$11,528 - S$570,305 (from 87 GeBIZ tenders)
- **Packaging/materials**: S$43,812 - S$142,099 (from 8 GeBIZ tenders (thin sample))

## IT-EVT-01 — Supply and Delivery of Desktop Computers, Monitors and Printers for Regional Offices
*Category: IT hardware/equipment*

### Meridian InfoTech Pte Ltd — itemized
**Ground truth total: S$156,750.00**
Arithmetic: `120x980.00 + 120x210.00 + 15x650.00 + 4200.00 = 156,750.00`
⚠️ Decoy figure (penalty_clause): S$15,675.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
Dear Sir/Madam,

We are pleased to submit our quotation for the supply and delivery of desktop computers, monitors and printers as per the tender specifications.

  - Desktop PCs: 120 units @ S$980.00 = S$117,600.00
  - Monitors: 120 units @ S$210.00 = S$25,200.00
  - Printers: 15 units @ S$650.00 = S$9,750.00
  - Installation & Setup: S$4,200.00

Liquidated damages for late delivery are capped at 10% of contract value (approx. S$15,675.00) and apply per the standard PSSCOC clause.

Warranty: 3 years onsite, parts and labour.
Delivery: 8 weeks from award.

Regards,
Meridian InfoTech Pte Ltd
```

### Novatek Systems Pte Ltd — lump_sum
**Ground truth total: S$172,500.00**
Arithmetic: `stated lump sum, no components to sum`
⚠️ Decoy figure (coverage_cap): S$20,000.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
Novatek Systems is pleased to offer a total contract price of S$172,500.00 (GST inclusive), covering supply, delivery, installation and a 3-year onsite warranty for all desktop computers, monitors and printers as per tender specifications. Accidental damage coverage is included, capped at S$20,000.00 per incident over the warranty period. Delivery within 6 weeks of award.
```

### Pinnacle Computing Pte Ltd — matrix
**Ground truth total: S$166,650.00**
Arithmetic: `138900.00 + 6400.00 + 8750.00 + 12600.00 = 166,650.00`
⚠️ Decoy figure (budget_ceiling): S$185,000.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
Pinnacle Computing Pte Ltd is pleased to submit our proposal, broken down as follows:

  - Base Hardware Cost: S$138,900.00
  - Logistics & Delivery: S$6,400.00
  - Installation & Configuration: S$8,750.00
  - 3-Year Extended Warranty: S$12,600.00

We understand the agency's indicative budget ceiling for this tender is S$185,000.00; our bid represents a saving against this ceiling.

Warranty: 3 years. Delivery: 7 weeks from award.
```

### Quantum Office Systems Pte Ltd — itemized
**Ground truth total: S$155,830.00**
Arithmetic: `(120x1050.00 + 120x195.00 + 15x720.00 + 3100.00) - 5%x(120x1050.00+120x195.00) = 155,830.00`
Discount applied: Early-bird discount, 5% of hardware subtotal (PCs + monitors) = S$7,470.00

Raw bid text (what the Bid Analysis Agent will receive):
```
Quantum Office Systems is pleased to quote as follows:

  - Desktop PCs: 120 units @ S$1,050.00 = S$126,000.00
  - Monitors: 120 units @ S$195.00 = S$23,400.00
  - Printers: 15 units @ S$720.00 = S$10,800.00
  - Freight & Handling: S$3,100.00

Early-bird discount: 5% off the hardware subtotal (PCs + monitors), a reduction of S$7,470.00.

Warranty: 2 years. Delivery: 9 weeks from award.
```

---

## IT-EVT-02 — Renewal of Network Switches and Server Hardware for Data Centre Technology Refresh
*Category: IT hardware/equipment*

### ServerLine Technologies Pte Ltd — itemized
**Ground truth total: S$42,050.00**
Arithmetic: `4x6200.00 + 2x7900.00 + 1450.00 = 42,050.00`

Raw bid text (what the Bid Analysis Agent will receive):
```
ServerLine Technologies quotation:

  - Core Network Switches: 4 units @ S$6,200.00 = S$24,800.00
  - Server Units: 2 units @ S$7,900.00 = S$15,800.00
  - Rack Accessories: S$1,450.00

All units come with manufacturer's standard 1-year warranty. Delivery: 4 weeks from award.
```

### DataCore Solutions Pte Ltd — lump_sum
**Ground truth total: S$46,800.00**
Arithmetic: `stated lump sum, no components to sum`
⚠️ Decoy figure (reference_number): 52300 (no $ sign in source text) — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
DataCore Solutions is pleased to offer an all-inclusive price of S$46,800.00 covering switches, servers, cabling and 2 years of support. Quotation Reference: Q-2026-52300, valid for 30 days from date of issue. Delivery within 5 weeks of award.
```

### NetSecure Systems Pte Ltd — matrix
**Ground truth total: S$44,900.00**
Arithmetic: `35600.00 + 5200.00 + 4100.00 = 44,900.00`
⚠️ Decoy figure (penalty_clause): S$4,490.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
NetSecure Systems Pte Ltd is pleased to propose the following:

  - Hardware Base Cost: S$35,600.00
  - Configuration & Migration Services: S$5,200.00
  - 2-Year Support Plan: S$4,100.00

Our standard contract includes a penalty clause of 1% per week of delay beyond the commissioning date, capped at S$4,490.00 (10% of bid value).

Delivery: 6 weeks from award.
```

---

## FR-EVT-01 — Provision of Freight Forwarding Services for Overseas Equipment Shipment (12-Month Period Contract)
*Category: Freight/logistics/transport*

### Orion Freight Services Pte Ltd — matrix
**Ground truth total: S$77,450.00**
Arithmetic: `58000.00 + 6400.00 + 9200.00 + 3850.00 = 77,450.00`

Raw bid text (what the Bid Analysis Agent will receive):
```
Orion Freight Services is pleased to quote as follows:

  - Base Freight Rate: S$58,000.00
  - Fuel Surcharge: S$6,400.00
  - Customs Handling & Documentation: S$9,200.00
  - Cargo Insurance: S$3,850.00

Total service price: S$77,450.00 for the 12-month period, all-in.

Transit time: 18-22 days per shipment.
```

### Continental Cargo Logistics Pte Ltd — lump_sum
**Ground truth total: S$98,000.00**
Arithmetic: `stated lump sum, no components to sum`

Raw bid text (what the Bid Analysis Agent will receive):
```
Continental Cargo Logistics offers a total service fee for the 12-month period of S$98,000.00, inclusive of all freight, handling and documentation charges. Transit time: 20-25 days per shipment.
```

### Harbourlink Shipping Pte Ltd — itemized
**Ground truth total: S$89,900.00**
Arithmetic: `20x3650.00 + 20x420.00 + 5600.00 + 2900.00 = 89,900.00`
⚠️ Decoy figure (penalty_clause): S$8,990.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
Harbourlink Shipping quotation, based on an estimated 20 shipments over the contract period:

  - Sea Freight: 20 units @ S$3,650.00 = S$73,000.00
  - Documentation & Customs Clearance: 20 units @ S$420.00 = S$8,400.00
  - Port Handling Charges: S$5,600.00
  - Cargo Insurance: S$2,900.00

In the event of delayed sailing beyond the agreed schedule, a penalty of 0.5% per day (capped at S$8,990.00) applies as per our standard terms.
```

### Trident Logistics Group Pte Ltd — matrix
**Ground truth total: S$81,500.00**
Arithmetic: `64500.00 + 7100.00 + 8900.00 + 4200.00 - 3200.00 = 81,500.00`
Discount applied: Volume discount for period contract = S$3,200.00

Raw bid text (what the Bid Analysis Agent will receive):
```
Trident Logistics Group is pleased to submit the following breakdown:

  - Base Freight Rate: S$64,500.00
  - Fuel Surcharge: S$7,100.00
  - Customs Handling: S$8,900.00
  - Cargo Insurance: S$4,200.00

As a period-contract client, a volume discount of S$3,200.00 applies to the above.

Transit time: 19-24 days per shipment.
```

---

## FR-EVT-02 — Warehousing and Distribution Services for Regional Stockpile (6-Month Contract)
*Category: Freight/logistics/transport*

### Meridian Warehousing Pte Ltd — itemized
**Ground truth total: S$303,500.00**
Arithmetic: `6x32000.00 + 120x850.00 + 9500.00 = 303,500.00`

Raw bid text (what the Bid Analysis Agent will receive):
```
Meridian Warehousing quotation:

  - Warehouse Storage (6 months): 6 units @ S$32,000.00 = S$192,000.00
  - Distribution/Delivery Runs: 120 units @ S$850.00 = S$102,000.00
  - Inventory Management System Setup: S$9,500.00

Contract period: 6 months. Storage capacity: up to 4,000 pallet positions.
```

### Straits Distribution Services Pte Ltd — lump_sum
**Ground truth total: S$318,000.00**
Arithmetic: `stated lump sum, no components to sum`

Raw bid text (what the Bid Analysis Agent will receive):
```
Straits Distribution Services offers a total contract value of S$318,000.00 covering warehousing, inventory management and distribution for the full 6-month period.
```

### Regional Supply Chain Solutions Pte Ltd — matrix
**Ground truth total: S$311,500.00**
Arithmetic: `205000.00 + 88500.00 + 11200.00 + 6800.00 = 311,500.00`
⚠️ Decoy figure (budget_ceiling): S$340,000.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
Regional Supply Chain Solutions proposal:

  - Warehousing Base Cost: S$205,000.00
  - Distribution & Last-Mile Delivery: S$88,500.00
  - Systems & Reporting: S$11,200.00
  - Insurance & Compliance: S$6,800.00

We note the agency's approved budget ceiling for this contract is S$340,000.00 per the tender documents; our proposal is submitted below that ceiling.
```

### Pacific Freight & Warehousing Pte Ltd — itemized
**Ground truth total: S$276,850.00**
Arithmetic: `(6x29800.00 + 120x790.00 + 8900.00) - 2%xsubtotal = 276,850.00`
Discount applied: Early payment discount, 2% of subtotal = S$5,650.00

Raw bid text (what the Bid Analysis Agent will receive):
```
Pacific Freight & Warehousing quotation:

  - Warehouse Storage (6 months): 6 units @ S$29,800.00 = S$178,800.00
  - Distribution Runs: 120 units @ S$790.00 = S$94,800.00
  - Setup & Systems: S$8,900.00

Early payment discount: 2% of the above subtotal, a reduction of S$5,650.00, applies if payment is made within 14 days of invoice.
```

### Horizon Logistics Partners Pte Ltd — matrix
**Ground truth total: S$331,200.00**
Arithmetic: `218000.00 + 95400.00 + 10600.00 + 7200.00 = 331,200.00`

Raw bid text (what the Bid Analysis Agent will receive):
```
Horizon Logistics Partners is pleased to offer a total of S$331,200.00, broken down as follows:

  - Warehousing Base: S$218,000.00
  - Distribution: S$95,400.00
  - Systems Setup: S$10,600.00
  - Insurance: S$7,200.00
```

---

## PK-EVT-01 — Supply and Delivery of Corrugated Carton Boxes (2-Year Period Contract)
*Category: Packaging/materials*

### BoxCraft Packaging Pte Ltd — itemized
**Ground truth total: S$98,500.00**
Arithmetic: `50000x1.45 + 8000x2.80 + 3600.00 = 98,500.00`

Raw bid text (what the Bid Analysis Agent will receive):
```
BoxCraft Packaging quotation, based on estimated annual volumes over the 2-year period:

  - Standard Cartons: 50,000 units @ S$1.45 = S$72,500.00
  - Heavy-Duty Cartons: 8,000 units @ S$2.80 = S$22,400.00
  - Delivery & Logistics: S$3,600.00

Lead time: 3 weeks per order.
```

### EcoPack Solutions Pte Ltd — lump_sum
**Ground truth total: S$104,000.00**
Arithmetic: `stated lump sum, no components to sum`

Raw bid text (what the Bid Analysis Agent will receive):
```
EcoPack Solutions offers a total 2-year contract price of S$104,000.00 for supply and delivery of all carton box requirements as per specifications.
```

### Straits Packaging Supplies Pte Ltd — matrix
**Ground truth total: S$94,700.00**
Arithmetic: `79600.00 + 6900.00 + 8200.00 = 94,700.00`
⚠️ Decoy figure (penalty_clause): S$9,470.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
Straits Packaging Supplies proposal:

  - Material & Production Cost: S$79,600.00
  - Printing & Branding: S$6,900.00
  - Delivery & Warehousing: S$8,200.00

Our standard terms include a late-delivery penalty of 1% per week, capped at S$9,470.00 (10% of bid value).
```

---

## PK-EVT-02 — Supply of Disposable Packaging Materials for Food Distribution Programme
*Category: Packaging/materials*

### GreenWrap Industries Pte Ltd — itemized
**Ground truth total: S$55,100.00**
Arithmetic: `200000x0.22 + 100000x0.09 + 2100.00 = 55,100.00`

Raw bid text (what the Bid Analysis Agent will receive):
```
GreenWrap Industries quotation:

  - Disposable Containers: 200,000 units @ S$0.22 = S$44,000.00
  - Biodegradable Bags: 100,000 units @ S$0.09 = S$9,000.00
  - Delivery: S$2,100.00

All materials are food-grade certified.
```

### SafePack Solutions Pte Ltd — lump_sum
**Ground truth total: S$61,500.00**
Arithmetic: `stated lump sum, no components to sum`

Raw bid text (what the Bid Analysis Agent will receive):
```
SafePack Solutions offers a total price of S$61,500.00 inclusive of all disposable packaging materials and delivery for the programme period.
```

### National Packaging Supplies Pte Ltd — matrix
**Ground truth total: S$56,400.00**
Arithmetic: `48200.00 + 5400.00 + 2800.00 = 56,400.00`

Raw bid text (what the Bid Analysis Agent will receive):
```
National Packaging Supplies is pleased to offer a total of S$56,400.00, broken down as follows:

  - Material Cost: S$48,200.00
  - Delivery & Distribution: S$5,400.00
  - Quality Compliance Testing: S$2,800.00
```

### Continental Wrap & Pack Pte Ltd — itemized
**Ground truth total: S$58,175.00**
Arithmetic: `(200000x0.24 + 100000x0.095 + 2400.00) - 3%x(200000x0.24+100000x0.095) = 58,175.00`
Discount applied: Volume discount, 3% of containers+bags subtotal = S$1,725.00
⚠️ Decoy figure (budget_ceiling): S$70,000.00 — must NOT be included in the bid total.

Raw bid text (what the Bid Analysis Agent will receive):
```
Continental Wrap & Pack quotation:

  - Disposable Containers: 200,000 units @ S$0.24 = S$48,000.00
  - Biodegradable Bags: 100,000 units @ S$0.095 = S$9,500.00
  - Delivery: S$2,400.00

Volume discount: 3% off containers + bags subtotal, a reduction of S$1,725.00.

We understand the agency's indicative budget ceiling communicated during the pre-bid meeting was S$70,000.00.
```

---
