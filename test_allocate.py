import unittest,itertools,random,json
from dataclasses import asdict
from pathlib import Path
from fastapi.testclient import TestClient
from allocate import Entry as E,Link as L,flow,evaluate,fixture,benchmark
from app import app
def run(s,seed=4):
    r,i,l,v,_=fixture(seed,s);return evaluate(r,i,l,v)
class Core(unittest.TestCase):
    def test_unique(self):self.assertEqual(run("unique")["status"],"UNIQUE")
    def test_greedy_trap(self):
        r=run("greedy_trap");self.assertEqual(r["max_flow"],r["receipt_total"]);self.assertLess(r["greedy_flow"],r["max_flow"])
        e=next(x for x in r["edges"] if x["receipt"]=="R1" and x["invoice"]=="I1");self.assertEqual((e["lower"],e["upper"]),(0,0))
    def test_ambiguous(self):
        r=run("ambiguous");self.assertEqual(r["status"],"AMBIGUOUS");self.assertEqual(r["ambiguous_edges"],4)
    def test_capacity_shortage(self):
        r=run("capacity_shortage");self.assertEqual(r["status"],"INFEASIBLE");self.assertEqual(r["unallocated"],1);self.assertTrue(all(e["lower"] is None for e in r["edges"]))
    def test_inventory_gate(self):self.assertEqual(run("known_inventory_gap")["status"],"HOLD")
    def test_partial_invoice_use(self):self.assertEqual(run("partial_invoice_use")["status"],"AMBIGUOUS")
    def test_no_candidates(self):
        r=evaluate([E("r",10)],[E("i",10)],[]);self.assertEqual(r["max_flow"],0);self.assertEqual(r["status"],"INFEASIBLE")
    def test_independent_capacity(self):
        r=evaluate([E("r",10)],[E("i",10)],[L("r","i",6)]);self.assertEqual(r["max_flow"],6)
    def test_flow_lower_constraint(self):
        r,i,l,v,_=fixture(4,"ambiguous");t=sum(x.cents for x in r);f,a=flow(r,i,l,force=("R1","I1",r[0].cents));self.assertEqual(f,t);self.assertEqual(a["R1","I1"],r[0].cents)
    def test_flow_upper_constraint(self):
        r,i,l,v,_=fixture(4,"ambiguous");t=sum(x.cents for x in r);f,a=flow(r,i,l,upper=("R1","I1",0));self.assertEqual(f,t);self.assertEqual(a["R1","I1"],0)
    def test_duplicate_receipt(self):
        with self.assertRaises(ValueError):evaluate([E("r",2),E("r",3)],[E("i",3)],[])
    def test_duplicate_edge(self):
        with self.assertRaises(ValueError):evaluate([E("r",2)],[E("i",3)],[L("r","i",1),L("r","i",1)])
    def test_bad_edge(self):
        with self.assertRaises(ValueError):evaluate([E("r",2)],[E("i",3)],[L("r","j",1)])
    def test_bad_money(self):
        for x in (0,-1,1.3,True):
            with self.assertRaises(ValueError):evaluate([E("r",x)],[E("i",3)],[])
    def test_bad_edge_capacity(self):
        with self.assertRaises(ValueError):evaluate([E("r",2)],[E("i",3)],[L("r","i",0)])
    def test_unverified_flag(self):
        with self.assertRaises(ValueError):evaluate([E("r",2)],[E("i",3)],[],1)
    def test_independent_enumeration(self):
        rng=random.Random(35)
        for case in range(250):
            r=[E(str(i),rng.randint(1,3)) for i in range(2+case%2)];v=[E(str(i),rng.randint(1,3)) for i in range(2)]
            links=[L(a.id,b.id,rng.randint(1,3)) for a in r for b in v if rng.random()<.8]
            feasible=[]
            for nums in itertools.product(*(range(x.capacity+1) for x in links)):
                if all(sum(n for n,e in zip(nums,links) if e.receipt==a.id)<=a.cents for a in r) and all(sum(n for n,e in zip(nums,links) if e.invoice==b.id)<=b.cents for b in v):feasible.append(nums)
            maximum=max(map(sum,feasible));target=sum(a.cents for a in r);z=evaluate(r,v,links)
            self.assertEqual(z["max_flow"],maximum)
            if maximum==target:
                full=[a for a in feasible if sum(a)==target];self.assertEqual(z["status"],"UNIQUE" if len(full)==1 else "AMBIGUOUS")
                for j,e in enumerate(z["edges"]):
                    self.assertEqual((e["lower"],e["upper"]),(min(a[j] for a in full),max(a[j] for a in full)))
                self.assertIn(tuple(e["witness"] for e in z["edges"]),full)
    def test_order_invariance(self):
        r,i,l,v,_=fixture(9,"ambiguous");a=evaluate(r,i,l);b=evaluate(r[::-1],i[::-1],l[::-1])
        self.assertEqual({(x["receipt"],x["invoice"]):(x["lower"],x["upper"]) for x in a["edges"]},{(x["receipt"],x["invoice"]):(x["lower"],x["upper"]) for x in b["edges"]})
    def test_totals(self):
        z=run("capacity_shortage");self.assertEqual(sum(x["allocated"] for x in z["receipts"]),z["max_flow"]);self.assertEqual(sum(x["allocated"] for x in z["invoices"]),z["max_flow"])
    def test_hidden_wrong_links(self):self.assertEqual(benchmark(8)["results"]["hidden_wrong_links"]["false_unique"],8)
    def test_large_integer(self):
        z=evaluate([E("r",10**7)],[E("i",10**7)],[L("r","i",10**7)]);self.assertEqual(z["edges"][0]["upper"],10**7)
class API(unittest.TestCase):
    c=TestClient(app)
    def test_home(self):
        for p in ("/","/style.css","/ui.js"):self.assertEqual(self.c.get(p).status_code,200)
    def test_sample(self):
        q=self.c.get("/api/sample?scenario=ambiguous").json();self.assertNotIn("truth",q);r=self.c.post("/api/analyze",json=q);self.assertEqual(r.status_code,200);self.assertEqual(r.json()["status"],"AMBIGUOUS")
    def test_bad_sample(self):self.assertEqual(self.c.get("/api/sample?scenario=bad").status_code,422)
    def test_bad_schema(self):
        q=self.c.get("/api/sample").json();q["receipts"][0]["cents"]="12";self.assertEqual(self.c.post("/api/analyze",json=q).status_code,422)
    def test_bad_validation(self):
        q=self.c.get("/api/sample").json();q["links"][0]["capacity"]=-1;self.assertEqual(self.c.post("/api/analyze",json=q).status_code,422)
    def test_export(self):
        q={"receipts":[asdict(E("=unsafe",10))],"invoices":[asdict(E("i",10))],"links":[asdict(L("=unsafe","i",10))]};r=self.c.post("/api/export",json=q);self.assertEqual(r.status_code,200);self.assertIn("'=unsafe",r.text);self.assertIn("allocation-evidence.csv",r.headers["Content-Disposition"])
    def test_benchmark_file(self):self.assertEqual(self.c.get("/api/benchmark").json(),json.loads(Path("benchmark.json").read_text()))
if __name__=="__main__":unittest.main()
