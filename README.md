# Allocation Evidence Desk — Cash Allocation Ambiguity Workbench

A cash application can balance perfectly while receipt-to-invoice mapping remains ambiguous. Greedy first-match algorithms can also leave unexplained cash even when a valid complete allocation exists. This independent AI-assisted full-stack synthetic forensic workbench uses exact integer-cent maximum flow and tests each edge's possible allocation range. It supports finance, audit and investigation reviewers, not automatic posting.

## Application preview

Start with **greedy trap** and observe the difference between greedy allocated cash and maximum feasible allocation. Try **ambiguous** or **partial invoice use** to inspect variable edge ranges. Edit receipts, invoice capacities and allowed links, view a real graph of the computed allocation witness, and export evidence CSV. Genuine running-app screenshots are not included because the development browser runtime is unavailable. Optional `browser_qa.py` captures desktop/mobile screenshots and tests the ambiguity/export workflow; not run here.

## Quickstart

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Unix: source .venv/bin/activate
python -m pip install -r requirements.txt
python allocate.py
python -m unittest -v
python -m uvicorn app:app --host 127.0.0.1 --port 8768
```
Open http://127.0.0.1:8768. No external API keys, paid services, real transactions or private data. Optional screenshots require a supported Playwright Chromium runtime.

## End-to-end design

```text
Receipt amounts + invoice capacities + declared admissible edges
            ↓
FastAPI validation → integral residual network (source/receipt/invoice/sink)
            ↓
Maximum flow = total receipt amount? → complete allocation witness
            ↓
Binary search per-edge minimum / maximum under constrained max flow
            ↓
Unique / ambiguous / infeasible / inventory HOLD → SVG trace + CSV
```
`allocate.py` implements the integer solver, bounds, greedy comparator, fixtures and benchmark. `app.py` exposes sample, analyze, benchmark, export. `index.html`, `style.css`, `ui.js` provide the local interactive evidence desk. `test_allocate.py` compares the algorithm against independent exhaustive small networks and checks the API. `benchmark.json` is reproducible.

Example `POST /api/analyze` JSON:
```json
{"receipts":[{"id":"R1","cents":500},{"id":"R2","cents":700}],"invoices":[{"id":"I1","cents":700},{"id":"I2","cents":500}],"links":[{"receipt":"R1","invoice":"I1","capacity":500},{"receipt":"R1","invoice":"I2","capacity":500},{"receipt":"R2","invoice":"I1","capacity":700}],"inventory_verified":true}
```
Greedy first-link allocation can consume I1 capacity with R1 and leave R2 unapplied. Maximum flow allocates all 1,200 cents. Edge R1→I1 has bounds [0,0] across complete assignments. Unique under the stated links, not independent proof of identity or intent.

## Core algorithm

Construct a directed network with source→receipt capacities equal to receipt cents, receipt→invoice capacities equal to declared edge limits, invoice→sink capacities equal to available invoice cents. Residual augmenting paths use BFS and exact integer arithmetic. A complete allocation saturates every receipt; invoices may be partially used. If not all receipts are allocated, report the maximum compatible partial flow and receipt deficits (not a complete-reconciliation certificate).

When complete, let v be a feasible witness allocation on an edge. To find minimum, binary-search upper cap in [0,v]; feasible if max flow still equals total receipts. To find maximum, constrain a lower bound m in [v,cap], reserve m against the receipt and invoice and reduce that edge capacity, then solve the residual problem. Add m back. Monotonic feasibility permits binary search, giving exact integer extrema. If every interval is a point, all complete edge assignments agree; otherwise they differ. Each endpoint individually achievable, not simultaneously selectable. Incomplete asserted evidence forces HOLD regardless of math. No automatic posting.

Greedy comparator uses deterministic receipt ID/invoice ID order and applies each edge as much as possible without revisiting previous decisions.

## Reproducible benchmark

300 paired seeds × 7 scenarios = 2,100 small independent two-receipt batches (4,200 receipt scenario records). In each scenario amounts are seeded in 10–249 and +1–99 cents. The fictional ground truth routes R1 to I2, R2 to I1, independently of solver. Alternate candidate edges, missing links and altered capacities stress the evidence. No real recovery or accuracy claim.

| Scenario | Greedy incomplete | Max flow incomplete | Unique | Ambiguous | Wrong unique | Holds |
|---|---:|---:|---:|---:|---:|---:|
| Unique | 0 | 0 | 300 | 0 | 0 | 0 |
| Greedy trap | 300 | 0 | 300 | 0 | 0 | 0 |
| Ambiguous | 0 | 0 | 0 | 300 | 0 | 0 |
| Capacity shortage | 300 | 300 | 0 | 0 | 0 | 0 |
| Known inventory gap | 0 | 0 | 0 | 0 | 0 | 300 |
| Hidden wrong links | 0 | 0 | 300 | 0 | 300 | 0 |
| Partial invoice use | 0 | 0 | 0 | 300 | 0 | 0 |

In capacity shortage all 300 explicitly INFEASIBLE; full-edge ranges undefined. In hidden wrong links all 300 mathematically unique but wrong versus planted truth: the declared candidate map is incorrect. In normal and ambiguous fixtures the true amount lies in all reported edge ranges. 250 independent exhaustive random small networks verify max flow and endpoints against enumerated integer assignments. No actual customer data.

## Limits and production safeguards

No multiple currencies, negative payments, refunds, discounts, taxes, tolerances, timing, debtor identity inference or evidence authentication. One currency, positive integer cents, capacities only; no objective for best match. Amount and candidate list are asserted. Independent remittance evidence, customer/account matching and completeness control are prerequisites for production. The exact solver can certify feasible declared allocation, not economic correctness. No actual journal actions, auth, durable storage or external connectors. Input sizes capped to 15 receipts/invoices and 80 edges. Public visibility is not a license grant; dependencies retain their own terms.
