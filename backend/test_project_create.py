import urllib.request, urllib.error, json, sys

BASE = "http://localhost:8003/api/v1"
HEADERS = {"Content-Type": "application/json"}

def req(method, path, body=None, token=None):
    url = f"{BASE}{path}"
    hdrs = dict(HEADERS)
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode()
        r = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    else:
        r = urllib.request.Request(url, headers=hdrs, method=method)
    try:
        resp = urllib.request.urlopen(r)
        return resp.read().decode(), resp.status
    except urllib.error.HTTPError as e:
        return e.read().decode(), e.code

EMAIL = "kilo@example.com"
PASSWORD = "StrongPass123!"

body, status = req("POST", "/auth/login", {"email": EMAIL, "password": PASSWORD})
token = json.loads(body)["access_token"]
print(f"Login: {status}, token ok: {bool(token)}")

body, status = req("GET", "/workspaces", token=token)
wss = json.loads(body)
ws = wss[0]
print(f"Workspace: {ws['name']} ({ws['id']})")

print("\n--- Attempt A: workspace_id in body only ---")
body, status = req("POST", "/projects", {"workspace_id": ws["id"], "name": "Apple Watch Widget", "slug": "apple-watch-widget", "description": "Apple Watch widget built via the platform"}, token=token)
print(f"  Status: {status}, Body: {body[:200]}")

print("\n--- Attempt B: workspace_id in query only ---")
body, status = req("POST", f"/projects?workspace_id={ws['id']}", {"name": "QueryParam Project", "slug": "query-param-project", "description": "test"}, token=token)
print(f"  Status: {status}, Body: {body[:200]}")

print("\n--- Attempt C: workspace_id in both ---")
body, status = req("POST", f"/projects?workspace_id={ws['id']}", {"workspace_id": ws["id"], "name": "Both Project", "slug": "both-project", "description": "test"}, token=token)
print(f"  Status: {status}, Body: {body[:200]}")

print("\n--- List projects in workspace ---")
body, status = req("GET", f"/projects?workspace_id={ws['id']}", token=token)
projs = json.loads(body)
print(f"  Status: {status}, Projects: {[p['name'] for p in projs] if isinstance(projs, list) else projs}")
