"""Integer cash allocation feasibility and exact per-edge bounds."""
from dataclasses import dataclass,asdict
from collections import deque
from pathlib import Path
import random,json

@dataclass(frozen=True)
class Entry:
    id:str
    cents:int
@dataclass(frozen=True)
class Link:
    receipt:str
    invoice:str
    capacity:int

def validate(receipts,invoices,links,verified):
    if not 1<=len(receipts)<=15 or not 1<=len(invoices)<=15 or len(links)>80:raise ValueError("1–15 receipts/invoices and at most 80 candidate edges")
    if type(verified)is not bool:raise ValueError("Invalid evidence flag")
    for rows in (receipts,invoices):
        if len({x.id for x in rows})!=len(rows):raise ValueError("Duplicate ID in a side")
        for x in rows:
            if not x.id.strip() or len(x.id)>80 or type(x.cents)is not int or not 1<=x.cents<=10**7:raise ValueError("Invalid entry ID or positive integer cents")
    rid={r.id for r in receipts};iid={i.id for i in invoices}
    if len({(e.receipt,e.invoice) for e in links})!=len(links):raise ValueError("Duplicate candidate edge")
    for e in links:
        if e.receipt not in rid or e.invoice not in iid or type(e.capacity)is not int or not 1<=e.capacity<=10**7:raise ValueError("Invalid candidate edge")

def flow(receipts,invoices,links,force=None,upper=None):
    """Solve integral max flow; optionally force an edge lower bound or upper bound."""
    R={x.id:x.cents for x in receipts};I={x.id:x.cents for x in invoices}
    caps={(e.receipt,e.invoice):e.capacity for e in links}
    offset=0;fixed=None
    if force is not None:
        a,b,m=force;fixed=(a,b);offset=m
        if m>min(R[a],I[b],caps[fixed]):return -1,{}
        R[a]-=m;I[b]-=m;caps[fixed]-=m
    if upper is not None:
        a,b,m=upper;caps[a,b]=min(caps[a,b],m)
    src=("s",);sink=("t",);adj={};res={}
    def add(u,v,c):
        adj.setdefault(u,[]).append(v);adj.setdefault(v,[]).append(u);res[u,v]=c;res[v,u]=0
    for a,c in R.items():add(src,("r",a),c)
    for (a,b),c in caps.items():add(("r",a),("i",b),c)
    for b,c in I.items():add(("i",b),sink,c)
    f=0
    while True:
        parent={src:None};q=deque([src])
        while q and sink not in parent:
            u=q.popleft()
            for v in adj.get(u,[]):
                if v not in parent and res[u,v]>0:parent[v]=u;q.append(v)
        if sink not in parent:break
        v=sink;ds=[]
        while parent[v] is not None:
            u=parent[v];ds.append((u,v));v=u
        inc=min(res[u,v] for u,v in ds);f+=inc
        for u,v in ds:res[u,v]-=inc;res[v,u]+=inc
    allocation={(a,b):c-res[("r",a),("i",b)]+(offset if (a,b)==fixed else 0) for (a,b),c in caps.items()}
    return f+offset,allocation

def greedy(receipts,invoices,links):
    available={i.id:i.cents for i in invoices};by={}
    for e in links:by.setdefault(e.receipt,[]).append(e)
    allocated=0
    for r in sorted(receipts,key=lambda x:x.id):
        left=r.cents
        for e in sorted(by.get(r.id,[]),key=lambda e:e.invoice):
            n=min(left,available[e.invoice],e.capacity);left-=n;available[e.invoice]-=n;allocated+=n
    return allocated

def evaluate(receipts,invoices,links,inventory_verified=True):
    validate(receipts,invoices,links,inventory_verified)
    total=sum(r.cents for r in receipts);maxflow,chosen=flow(receipts,invoices,links);g=greedy(receipts,invoices,links)
    rows=[];ambiguous=0
    if maxflow==total:
        limits={i.id:i.cents for i in invoices};amounts={r.id:r.cents for r in receipts}
        for e in links:
            a,b=e.receipt,e.invoice;v=chosen[a,b];cap=min(e.capacity,amounts[a],limits[b])
            # Feasibility is monotone as lower/upper constraints relax.
            lo,hi=0,v
            while lo<hi:
                mid=(lo+hi)//2
                if flow(receipts,invoices,links,upper=(a,b,mid))[0]==total:hi=mid
                else:lo=mid+1
            low=lo;lo,hi=v,cap
            while lo<hi:
                mid=(lo+hi+1)//2
                if flow(receipts,invoices,links,force=(a,b,mid))[0]==total:lo=mid
                else:hi=mid-1
            high=lo;ambiguous+=low!=high
            rows.append({"receipt":a,"invoice":b,"capacity":e.capacity,"witness":v,"lower":low,"upper":high})
    else:
        rows=[{"receipt":e.receipt,"invoice":e.invoice,"capacity":e.capacity,"witness":chosen[e.receipt,e.invoice],"lower":None,"upper":None} for e in links]
    status="HOLD" if not inventory_verified else "INFEASIBLE" if maxflow!=total else "AMBIGUOUS" if ambiguous else "UNIQUE"
    reason={"HOLD":"Candidate inventory not verified","INFEASIBLE":"Not all receipts can be allocated under declared capacities","AMBIGUOUS":"Multiple complete assignments are compatible with stated links","UNIQUE":"Every edge flow is fixed across complete assignments under stated links"}[status]
    return {"status":status,"reason":reason,"receipt_total":total,"invoice_capacity":sum(i.cents for i in invoices),"max_flow":maxflow,"greedy_flow":g,"unallocated":total-maxflow,
            "ambiguous_edges":ambiguous,"receipts":[{"id":r.id,"cents":r.cents,"allocated":sum(v for (a,b),v in chosen.items() if a==r.id)} for r in receipts],
            "invoices":[{"id":i.id,"capacity":i.cents,"allocated":sum(v for (a,b),v in chosen.items() if b==i.id)} for i in invoices],"edges":rows,"inventory_verified":inventory_verified}

SCENARIOS=("unique","greedy_trap","ambiguous","capacity_shortage","known_inventory_gap","hidden_wrong_links","partial_invoice_use")
def fixture(seed,scenario):
    if scenario not in SCENARIOS:raise ValueError("Unknown scenario")
    rng=random.Random(seed);n=rng.randrange(10,250);m=n+rng.randrange(1,100)
    # Truth: R1 -> I2, R2 -> I1; strict scenario can only have this assignment.
    receipts=[Entry("R1",n),Entry("R2",m)]
    invoices=[Entry("I1",m),Entry("I2",n)]
    real={("R1","I2"):n,("R2","I1"):m}
    links=[Link("R1","I2",n),Link("R2","I1",m)];inv=True
    if scenario=="greedy_trap":links.append(Link("R1","I1",n))
    if scenario=="ambiguous":links.extend([Link("R1","I1",n),Link("R2","I2",n)])
    if scenario=="capacity_shortage":invoices[1]=Entry("I2",n-1)
    if scenario=="known_inventory_gap":inv=False
    if scenario=="hidden_wrong_links":
        # Wrong asserted linkage and loosened I capacities permit unique but false mapping.
        invoices=[Entry("I1",m),Entry("I2",m)];links=[Link("R1","I1",n),Link("R2","I2",m)]
    if scenario=="partial_invoice_use":
        invoices.append(Entry("I3",m));links.append(Link("R2","I3",m))
    return receipts,invoices,links,inv,real

def benchmark(seeds=300):
    result={}
    for sc in SCENARIOS:
        x=dict(greedy_incomplete=0,maxflow_incomplete=0,unique=0,ambiguous=0,holds=0,infeasible=0,false_unique=0,truth_in_ranges=0)
        for s in range(seeds):
            r,i,l,inv,truth=fixture(s,sc);z=evaluate(r,i,l,inv)
            x["greedy_incomplete"]+=z["greedy_flow"]<z["receipt_total"];x["maxflow_incomplete"]+=z["unallocated"]>0
            x[z["status"].lower() if z["status"]!="HOLD" else "holds"]+=1
            contained=(z["unallocated"]==0 and all(e["lower"]<=truth.get((e["receipt"],e["invoice"]),0)<=e["upper"] for e in z["edges"])
                       and all(k in {(a["receipt"],a["invoice"]) for a in z["edges"]} for k in truth))
            x["truth_in_ranges"]+=contained
            x["false_unique"]+=z["status"]=="UNIQUE" and not contained
        result[sc]=x
    return {"seeds":seeds,"results":result}
if __name__=="__main__":Path("benchmark.json").write_text(json.dumps(benchmark(),indent=2)+"\n")
