import datetime as dt
import json, os, pathlib, urllib.request, urllib.error

API_URL = "https://api.buffer.com"
TOKEN = os.environ["BUFFER_API_KEY"]
CHANNEL_ID = "6b1a45465ead0a865d7cc02a"
LIMIT = 10
KSA = dt.timezone(dt.timedelta(hours=3))
UTC = dt.timezone.utc
SLOTS = [(0,0),(6,0),(8,0),(10,0),(12,0),(14,0),(16,0),(18,0),(20,0),(22,0)]
BANK = pathlib.Path("data/verified_posts.json")
STATE = pathlib.Path("data/state.json")

def gql(query):
    req = urllib.request.Request(API_URL, data=json.dumps({"query":query}).encode(),
        headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r: payload=json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Buffer HTTP {e.code}: {e.read().decode(errors='replace')[:400]}")
    if payload.get("errors"):
        raise RuntimeError("; ".join(x.get("message","GraphQL error") for x in payload["errors"]))
    return payload.get("data") or {}

def q(s): return json.dumps(s, ensure_ascii=False)

def get_queue(org):
    d=gql(f'''query {{ posts(first:50,input:{{organizationId:"{org}",filter:{{status:[scheduled],channelIds:["{CHANNEL_ID}"]}}}}){{edges{{node{{id text dueAt status channelId}}}} pageInfo{{hasNextPage}}}} }}''').get("posts") or {}
    if d.get("pageInfo",{}).get("hasNextPage"): raise RuntimeError("More than 50 queued posts; stopped for safety.")
    return [x.get("node") or {} for x in d.get("edges") or []]

def due_slots(existing, now, count):
    busy=set()
    for s in existing:
        if s:
            try: busy.add(dt.datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(UTC).replace(second=0,microsecond=0))
            except ValueError: pass
    out=[]
    today=now.astimezone(KSA).date()
    for n in range(5):
        day=today+dt.timedelta(days=n)
        for h,m in SLOTS:
            t=dt.datetime.combine(day,dt.time(h,m),tzinfo=KSA).astimezone(UTC).replace(second=0,microsecond=0)
            if t>now+dt.timedelta(minutes=5) and t not in busy: out.append(t)
    return sorted(out)[:count]

def schedule(text, when):
    stamp=when.isoformat(timespec="milliseconds").replace("+00:00","Z")
    result=gql(f'''mutation {{ createPost(input:{{text:{q(text)},channelId:"{CHANNEL_ID}",schedulingType:automatic,mode:customScheduled,dueAt:"{stamp}"}}){{... on PostActionSuccess{{post{{id text dueAt}}}} ... on MutationError{{message}}}} }}''').get("createPost") or {}
    if result.get("message"): raise RuntimeError("Buffer rejected a post: "+result["message"])
    post=result.get("post")
    if not post or not post.get("id"): raise RuntimeError("No successful post response; stopping.")
    return post

def main():
    bank=json.loads(BANK.read_text(encoding="utf-8"))
    state=json.loads(STATE.read_text(encoding="utf-8"))
    if len(bank)<15: raise RuntimeError("Content bank too small; refusing refill.")
    orgs=(gql("query { account { organizations { id name } } }").get("account") or {}).get("organizations") or []
    if len(orgs)!=1: raise RuntimeError(f"Expected one organization, got {len(orgs)}.")
    org=orgs[0]["id"]
    channels=gql(f'''query {{ channels(input:{{organizationId:"{org}"}}){{id name service}} }}''').get("channels") or []
    if len([c for c in channels if c.get("id")==CHANNEL_ID and str(c.get("service","")).lower() in ("twitter","x")])!=1:
        raise RuntimeError("Configured X channel verification failed.")
    queue=get_queue(org)
    if len(queue)>LIMIT: raise RuntimeError(f"Queue has {len(queue)} posts; limit is {LIMIT}.")
    print("X channel verified. Existing queue:",len(queue))
    slots=due_slots([p.get("dueAt") for p in queue],dt.datetime.now(UTC),LIMIT-len(queue))
    if len(slots)<LIMIT-len(queue): raise RuntimeError("Insufficient future slots; no posts added.")
    queued={str(p.get("text") or "").strip() for p in queue}
    recent=list(state.get("recent_ids",[]))
    idx=int(state.get("next_index",0))%len(bank)
    added=0
    for when in slots:
        chosen=None
        for offset in range(len(bank)):
            k=(idx+offset)%len(bank); item=bank[k]
            if item["id"] not in recent and item["text"].strip() not in queued:
                chosen=item; idx=(k+1)%len(bank); break
        if chosen is None:
            for offset in range(len(bank)):
                k=(idx+offset)%len(bank); item=bank[k]
                if item["text"].strip() not in queued:
                    chosen=item; idx=(k+1)%len(bank); break
        if chosen is None: break
        post=schedule(chosen["text"],when)
        queued.add(chosen["text"].strip()); recent.append(chosen["id"]); recent=recent[-10:]
        added+=1; print("Scheduled",chosen["id"],"at",post.get("dueAt"))
    state["next_index"]=idx; state["recent_ids"]=recent
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("New scheduled posts:",added,"; queue total:",len(queue)+added)

if __name__=="__main__": main()
