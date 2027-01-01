from pathlib import Path
from dataclasses import asdict
from fastapi import FastAPI,HTTPException,Query
from fastapi.responses import FileResponse,StreamingResponse
from pydantic import BaseModel,ConfigDict,Field,StrictInt,StrictBool
from allocate import Entry,Link,evaluate,fixture,SCENARIOS
import csv,io,json
HERE=Path(__file__).resolve().parent
app=FastAPI(title="Allocation Evidence Desk")
class Row(BaseModel):
    model_config=ConfigDict(extra="forbid")
    id:str=Field(min_length=1,max_length=80)
    cents:StrictInt
class Edge(BaseModel):
    model_config=ConfigDict(extra="forbid")
    receipt:str
    invoice:str
    capacity:StrictInt
class Batch(BaseModel):
    model_config=ConfigDict(extra="forbid")
    receipts:list[Row]=Field(min_length=1,max_length=15)
    invoices:list[Row]=Field(min_length=1,max_length=15)
    links:list[Edge]=Field(max_length=80)
    inventory_verified:StrictBool=True
def run(b):
    try:return evaluate([Entry(**x.model_dump()) for x in b.receipts],[Entry(**x.model_dump()) for x in b.invoices],[Link(**x.model_dump()) for x in b.links],b.inventory_verified)
    except ValueError as e:raise HTTPException(422,str(e))
@app.get("/")
def home():return FileResponse(HERE/"index.html")
@app.get("/ui.js")
def js():return FileResponse(HERE/"ui.js")
@app.get("/style.css")
def css():return FileResponse(HERE/"style.css")
@app.get("/api/scenarios")
def scenarios():return list(SCENARIOS)
@app.get("/api/sample")
def sample(seed:int=Query(4,ge=0,le=10000),scenario:str="greedy_trap"):
    try:r,i,l,inv,_=fixture(seed,scenario)
    except ValueError as e:raise HTTPException(422,str(e))
    return {"receipts":[asdict(x) for x in r],"invoices":[asdict(x) for x in i],"links":[asdict(x) for x in l],"inventory_verified":inv}
@app.get("/api/benchmark")
def bench():return json.loads((HERE/"benchmark.json").read_text())
@app.post("/api/analyze")
def analyze(b:Batch):return run(b)
def safe(s):return "'"+s if s.lstrip().startswith(("=","+","-","@")) or s.startswith(("\t","\r","\n")) else s
@app.post("/api/export")
def export(b:Batch):
    r=run(b);o=io.StringIO();w=csv.writer(o);w.writerow(["receipt","invoice","capacity_cents","witness_cents","lower_cents","upper_cents","status"])
    for e in r["edges"]:w.writerow([safe(e["receipt"]),safe(e["invoice"]),e["capacity"],e["witness"],e["lower"],e["upper"],r["status"]])
    return StreamingResponse(iter([o.getvalue()]),media_type="text/csv",headers={"Content-Disposition":'attachment; filename="allocation-evidence.csv"'})
