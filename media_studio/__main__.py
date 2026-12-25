import argparse
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from media_studio.core import Studio, StudioError
from media_studio.continuity import normalize_duration, DURATION_QUESTION
import sys

def main():
    p=argparse.ArgumentParser(description="AI Media Studio local mock workflow")
    p.add_argument("--db",default=os.getenv("AMS_DB",".local/demo.sqlite3"))
    sub=p.add_subparsers(dest="cmd",required=True)
    b=sub.add_parser("topics"); b.add_argument("--date")
    sub.add_parser("list")
    for name in ("show","events","gate"):
        s=sub.add_parser(name); s.add_argument("run_id")
    a=sub.add_parser("decide"); a.add_argument("run_id"); a.add_argument("--version",type=int,required=True)
    a.add_argument("--hash",required=True); a.add_argument("--action",choices=["approve","reject_all","cancel"],required=True)
    a.add_argument("--topic"); a.add_argument("--subject"); a.add_argument("--angle")
    a.add_argument("--duration"); a.add_argument("--unit",choices=["seconds","minutes"]); a.add_argument("--clip-seconds")
    d=sub.add_parser("draft"); d.add_argument("run_id"); d.add_argument("--version",type=int,required=True)
    sub.add_parser("demo")
    args=p.parse_args()
    try:
        db=Studio(args.db)
        if args.cmd=="topics":
            try: local=args.date or datetime.now(ZoneInfo("Asia/Riyadh")).date().isoformat()
            except ZoneInfoNotFoundError:
                p.error("Time zone data unavailable: provide --date YYYY-MM-DD or install tzdata")
            result=db.create_batch(local)
        elif args.cmd=="list": result=db.list_runs()
        elif args.cmd=="show": result=db.get(args.run_id)
        elif args.cmd=="events": result=db.events(args.run_id)
        elif args.cmd=="gate": result=db.check_release(args.run_id)
        elif args.cmd=="decide":
            target=clip=None
            if args.action=="approve":
                if sys.stdin.isatty() and (args.duration is None or args.unit is None or args.clip_seconds is None):
                    print(DURATION_QUESTION)
                    if args.duration is None: args.duration=input("Finished duration: ")
                    if args.unit is None: args.unit=input("Unit (seconds/minutes): ").strip()
                    if args.clip_seconds is None: args.clip_seconds=input("Preferred clip seconds: ")
                try:
                    target=normalize_duration(args.duration,args.unit)
                    clip=normalize_duration(args.clip_seconds,"seconds")
                except ValueError as e: raise StudioError("DURATION_REQUIRED_OR_INVALID",DURATION_QUESTION+" "+str(e)) from None
            result=db.decide(args.run_id,args.version,args.hash,args.action,args.topic,args.subject,args.angle,target_duration_ms=target,preferred_clip_ms=clip)
        elif args.cmd=="draft": result=db.draft(args.run_id,args.version)
        else:
            # Clearly labeled deterministic self-test; not a real user decision.
            demo_date="2000-01-01"
            r=db.create_batch(demo_date)
            if r["state"]=="WAIT_TOPIC":
                r=db.decide(r["id"],r["version"],r["proposal_hash"],"approve",topic_id=r["proposals"][0]["id"],target_duration_ms=43000,preferred_clip_ms=10000,actor="AUTOMATED_TEST_FIXTURE")
            if r["state"]=="TOPIC_APPROVED":
                r=db.draft(r["id"],r["version"])
            result={"demo":True,"automated_fixture_decision":True,"run":r,"release":db.check_release(r["id"])}
        print(json.dumps(result,indent=2,ensure_ascii=False))
    except StudioError as e:
        print(json.dumps({"error":e.code,"message":str(e)}))
        return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())
