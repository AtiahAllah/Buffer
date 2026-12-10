import json
import os
import sys
import urllib.request
import urllib.error

API_URL = "https://api.buffer.com"
TOKEN = os.environ.get("BUFFER_API_KEY")
if not TOKEN:
    raise SystemExit("BUFFER_API_KEY is missing")

def gql(query):
    body = json.dumps({"query": query}).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Buffer API HTTP {exc.code}: {detail[:500]}")
    if payload.get("errors"):
        messages = [e.get("message", "Unknown GraphQL error") for e in payload["errors"]]
        raise SystemExit("Buffer GraphQL error: " + "; ".join(messages))
    return payload.get("data") or {}

org_data = gql("""
query VerifyAccount {
  account {
    organizations {
      id
      name
    }
  }
}
""")
organizations = (org_data.get("account") or {}).get("organizations") or []
if not organizations:
    raise SystemExit("No Buffer organizations found.")

channels = []
for org in organizations:
    org_id = org["id"]
    data = gql(f"""
    query VerifyChannels {{
      channels(input: {{ organizationId: "{org_id}" }}) {{
        id
        name
        service
      }}
    }}
    """)
    for channel in data.get("channels") or []:
        channels.append({
            "organization": org.get("name"),
            "id": channel.get("id"),
            "name": channel.get("name"),
            "service": channel.get("service"),
        })

print("Buffer authentication: OK")
print(f"Organizations found: {len(organizations)}")
print("Connected channels:")
for channel in channels:
    print(f"- {channel['name']} | service={channel['service']} | id={channel['id']}")

x_channels = [
    c for c in channels
    if str(c.get("service", "")).lower() in ("twitter", "x")
]
if len(x_channels) != 1:
    raise SystemExit(
        f"Expected exactly one X/Twitter channel, found {len(x_channels)}. "
        "No posts were created."
    )

selected = x_channels[0]
print("X channel verification: found exactly one X/Twitter channel.")
print(f"Selected channel name: {selected['name']}")
print(f"Selected channel ID: {selected['id']}")
print("Diagnostic only: no posts were created or scheduled.")

# Read-only queue inspection; no posts are created or changed.
org = organizations[0]
queue_query = '''query InspectScheduledQueue { posts(first: 50, input: { organizationId: \"%s\", filter: { status: [scheduled], channelIds: [\"%s\"] } }) { edges { node { id text dueAt status channelId } } pageInfo { hasNextPage } } }''' % (org['id'], selected['id'])
queue_data = gql(queue_query)
queue = (queue_data.get('posts') or {}).get('edges') or []
print('Scheduled queue posts found:', len(queue))
for edge in queue:
    post = edge.get('node') or {}
    print('-', post.get('dueAt'), '|', str(post.get('text') or '')[:90])
if (queue_data.get('posts') or {}).get('pageInfo', {}).get('hasNextPage'):
    print('More than 50 scheduled posts exist; first page only.')

# Read-only diagnostic: queue inspection is performed after channel verification.
