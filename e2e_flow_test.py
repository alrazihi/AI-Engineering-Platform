"""End-to-end API flow test: register -> login -> workspaces -> create project -> project endpoints."""
import requests
import uuid

BASE = "http://localhost:8003/api/v1"
suffix = uuid.uuid4().hex[:8]
email = f"e2e_{suffix}@example.com"
username = f"e2e_{suffix}"

# 1. Register
r = requests.post(f"{BASE}/auth/register", json={
    "email": email, "username": username, "password": "StrongPass123!", "full_name": "E2E Tester"
})
print("register:", r.status_code)
assert r.status_code == 201, r.text

# 2. Login
r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": "StrongPass123!"})
print("login:", r.status_code)
assert r.status_code == 200, r.text
token = r.json()["access_token"]
H = {"Authorization": f"Bearer {token}"}

# 3. Me
r = requests.get(f"{BASE}/users/me", headers=H)
print("me:", r.status_code, r.json().get("username"))
assert r.status_code == 200

# 4. Organizations (should have auto-provisioned one)
r = requests.get(f"{BASE}/organizations", headers=H)
print("organizations:", r.status_code, [o["name"] for o in r.json()])
assert r.status_code == 200
orgs = r.json()
assert len(orgs) >= 1, "no auto-provisioned organization"
org_id = orgs[0]["id"]

# 5. Workspaces (should have auto-provisioned General)
r = requests.get(f"{BASE}/workspaces", headers=H, params={"organization_id": org_id})
print("workspaces:", r.status_code, [w["name"] for w in r.json()])
assert r.status_code == 200
wss = r.json()
assert len(wss) >= 1, "no auto-provisioned workspace"
ws_id = wss[0]["id"]

# 6. Create project (workspace_id as query param, as frontend does)
r = requests.post(f"{BASE}/projects", headers=H, params={"workspace_id": ws_id}, json={
    "name": "E2E Test Project",
    "slug": f"e2e-{suffix}",
    "description": "Created by end-to-end test",
})
print("create project:", r.status_code, r.text[:200])
assert r.status_code in (200, 201), r.text
project = r.json()
project_id = project.get("id") or project.get("project", {}).get("id")
print("project_id:", project_id)

# 7. List projects for workspace
r = requests.get(f"{BASE}/projects", headers=H, params={"workspace_id": ws_id})
print("list projects:", r.status_code, len(r.json()))
assert r.status_code == 200

# 8. Duplicate register (email)
r = requests.post(f"{BASE}/auth/register", json={
    "email": email, "username": f"x_{suffix}", "password": "StrongPass123!"
})
print("duplicate register:", r.status_code, r.text)
assert r.status_code == 400, r.text

# 9. Duplicate register (username)
r = requests.post(f"{BASE}/auth/register", json={
    "email": f"x_{suffix}@example.com", "username": username, "password": "StrongPass123!"
})
print("duplicate register username:", r.status_code, r.text)
assert r.status_code == 400, r.text

print("\nALL E2E STEPS PASSED")
