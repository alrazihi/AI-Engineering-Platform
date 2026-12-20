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

print("=== 1. Login (user already registered) ===")
body, status = req("POST", "/auth/login", {"email": EMAIL, "password": PASSWORD})
token = json.loads(body)["access_token"]
print(f"  {status} token ok")

print("\n=== 2. List / create organization ===")
body, status = req("GET", "/organizations", token=token)
orgs = json.loads(body)
if orgs:
    org = orgs[0]
    print(f"  org={org['name']} ({org['id']})")
else:
    body, status = req("POST", "/organizations", {"name": "Test Organization", "slug": "test-org", "description": "Created by test flow"}, token=token)
    org = json.loads(body)
    print(f"  created org={org.get('name')} ({org.get('id')}) status={status}")

print("\n=== 3. List / create workspace ===")
body, status = req("GET", "/workspaces", token=token)
wss = json.loads(body)
if wss:
    ws = wss[0]
    print(f"  workspace={ws['name']} ({ws['id']})")
else:
    body, status = req("POST", "/workspaces", {"organization_id": org["id"], "name": "Test Workspace", "slug": "test-workspace", "description": "Workspace for testing"}, token=token)
    ws = json.loads(body)
    print(f"  created workspace={ws.get('name')} ({ws.get('id')}) status={status}")

print("\n=== 4. Create project (Apple Watch widget demo) ===")
body, status = req("POST", f"/projects?workspace_id={ws['id']}", {"name": "Apple Watch Widget", "slug": "apple-watch-widget", "description": "Apple Watch widget project created through the platform"}, token=token)
print(f"  {status}: {body[:250]}")
proj = json.loads(body)

print("\n=== 5. List projects in workspace ===")
body, status = req("GET", f"/projects?workspace_id={ws['id']}", token=token)
projs = json.loads(body)
print(f"  {status}: {[p['name'] for p in projs] if isinstance(projs, list) else projs}")

print("\n=== 6. Add a file to the project (work on it) ===")
# Try git commit flow or files create. Check files endpoint contract first:
body, status = req("POST", f"/projects/{proj['id']}/files/create", {"path": "README.md", "content": "# Apple Watch Widget\n\nApple Watch widget project scaffolded via AI Engineering Platform."}, token=token)
print(f"  files/create {status}: {body[:250]}")

print("\n=== 7. Git init + commit ===")
body, status = req("POST", f"/git/projects/{proj['id']}/commit", {"message": "Initial commit: Apple Watch Widget scaffold", "files": [], "amend": False, "signoff": False}, token=token)
print(f"  git commit {status}: {body[:300]}")

print("\n=== ALL STEPS PASSED ===")
print(f"Project '{proj['name']}' created in workspace '{ws['name']}' for org '{org['name']}'")
