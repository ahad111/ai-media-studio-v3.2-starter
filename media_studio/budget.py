"""Local, single-user simulation of atomic spend reservations.
No financial transaction or provider call. Integer micro-USD, explicit date buckets.
Real deployment derives scopes/date/consent/quote hashes from authenticated records.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import date
from media_studio.routing import integer, RouteError

class BudgetError(RouteError):
    pass

class FixtureLedger:
    def __init__(self, path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.tx() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS fixture_caps(
              scope TEXT PRIMARY KEY, day_cap INTEGER NOT NULL, month_cap INTEGER NOT NULL,
              run_cap INTEGER NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS fixture_reservations(
              scope TEXT NOT NULL, job TEXT NOT NULL, run_id TEXT NOT NULL, day TEXT NOT NULL,
              quote_hash TEXT NOT NULL, amount INTEGER NOT NULL, actual INTEGER,
              status TEXT NOT NULL, PRIMARY KEY(scope,job))""")
    @contextmanager
    def tx(self):
        c=sqlite3.connect(self.path,timeout=10,isolation_level=None)
        try:
            c.row_factory=sqlite3.Row
            c.execute("BEGIN IMMEDIATE")
            try:
                yield c
            except BaseException:
                c.rollback()
                raise
            else: c.commit()
        finally: c.close()
    def configure(self,scope,day_cap,month_cap,run_cap):
        if not scope: raise BudgetError("SCOPE_REQUIRED")
        caps=[integer(x,"CAP") for x in (day_cap,month_cap,run_cap)]
        with self.tx() as c:
            existing=c.execute("SELECT * FROM fixture_caps WHERE scope=?",(scope,)).fetchone()
            if existing:
                if tuple(existing[k] for k in ("day_cap","month_cap","run_cap")) != tuple(caps):
                    raise BudgetError("CAP_CHANGE_REQUIRES_NEW_FIXTURE")
                return
            c.execute("INSERT INTO fixture_caps VALUES(?,?,?,?)",(scope,*caps))
    def reserve(self,scope,job,run_id,day,quote_hash,amount,*,paid_authorized=False):
        if not all(isinstance(x,str) and x for x in (scope,job,run_id,day,quote_hash)):
            raise BudgetError("MISSING_BINDING")
        try:
            if date.fromisoformat(day).isoformat()!=day: raise ValueError()
        except ValueError: raise BudgetError("INVALID_DATE")
        integer(amount,"QUOTE")
        if type(paid_authorized) is not bool or (amount and not paid_authorized):
            raise BudgetError("NO_PAID_APPROVAL")
        with self.tx() as c:
            prev=c.execute("SELECT * FROM fixture_reservations WHERE scope=? AND job=?",(scope,job)).fetchone()
            if prev:
                if (prev["run_id"],prev["day"],prev["quote_hash"],prev["amount"])!=(run_id,day,quote_hash,amount):
                    raise BudgetError("IDEMPOTENCY_CONFLICT")
                return dict(prev)
            cap=c.execute("SELECT * FROM fixture_caps WHERE scope=?",(scope,)).fetchone()
            if not cap: raise BudgetError("CAP_REQUIRED")
            # Unknown/reconciling outcomes count as reserved; settled actual supersedes estimate.
            # A recorded overrun blocks all further positive reservations in this scope.
            if amount and c.execute("SELECT 1 FROM fixture_reservations WHERE scope=? AND status='OVERRUN' LIMIT 1",(scope,)).fetchone():
                raise BudgetError("UNRESOLVED_OVERRUN")
            for col,val,limit in [("day",day,"day_cap"),("substr(day,1,7)",day[:7],"month_cap"),("run_id",run_id,"run_cap")]:
                spent=c.execute(f"""SELECT COALESCE(SUM(CASE WHEN status='RELEASED' THEN 0
                  WHEN status IN ('SETTLED','OVERRUN') THEN actual ELSE amount END),0)
                  FROM fixture_reservations WHERE scope=? AND {col}=?""",(scope,val)).fetchone()[0]
                if spent+amount>cap[limit]: raise BudgetError("CAP_EXCEEDED_"+limit.upper())
            c.execute("INSERT INTO fixture_reservations VALUES(?,?,?,?,?,?,NULL,'RESERVED')",(scope,job,run_id,day,quote_hash,amount))
            return dict(c.execute("SELECT * FROM fixture_reservations WHERE scope=? AND job=?",(scope,job)).fetchone())
    def reconcile(self,scope,job,action,actual=None):
        if action not in ("unknown","confirmed_no_charge","settle"): raise BudgetError("INVALID_ACTION")
        if action=="settle": integer(actual,"ACTUAL")
        elif actual is not None: raise BudgetError("UNEXPECTED_ACTUAL")
        with self.tx() as c:
            row=c.execute("SELECT * FROM fixture_reservations WHERE scope=? AND job=?",(scope,job)).fetchone()
            if not row: raise BudgetError("UNKNOWN_JOB")
            status={"unknown":"RECONCILING","confirmed_no_charge":"RELEASED","settle":"OVERRUN" if actual is not None and actual>row["amount"] else "SETTLED"}[action]
            if row["status"] in ("RELEASED","SETTLED","OVERRUN"):
                if row["status"]==status and row["actual"]==actual: return dict(row)
                raise BudgetError("TERMINAL_CONFLICT")
            c.execute("UPDATE fixture_reservations SET status=?,actual=? WHERE scope=? AND job=?",(status,actual,scope,job))
            return dict(c.execute("SELECT * FROM fixture_reservations WHERE scope=? AND job=?",(scope,job)).fetchone())
