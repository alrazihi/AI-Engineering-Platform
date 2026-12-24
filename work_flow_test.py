"""Phase 2 E2E: work on a project - files, repository connect, agents."""
import requests
import uuid

BASE = "http://localhost:8003/api/v1"
suffix = uuid.uuid4().hex[:8]
email = f"work_{suffix}@example.com"
username = f"work_{suffix}"

# Register + login
r = requests.post(f"{BASE}/auth/register", json={"email": email, "username": username, "password": "StrongPass123!"})
assert r.status_code == 201, r.text
r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": "StrongPass123!"})
assert r.status_code == 200, r.text
token = r.json()["access_token"]
H = {"Authorization": f"Bearer {token}"}

# Org + workspace
r = requests.get(f"{BASE}/organizations", headers=H)
org_id = r.json()[0]["id"]
r = requests.get(f"{BASE}/workspaces", headers=H, params={"organization_id": org_id})
ws_id = r.json()[0]["id"]

# Project
r = requests.post(f"{BASE}/projects", headers=H, params={"workspace_id": ws_id}, json={
    "name": "Work Project", "slug": f"work-{suffix}", "description": "Work flow test"})
assert r.status_code == 201, r.text
project_id = r.json()["id"]
print("project:", project_id)

# 1. File tree (no repo yet -> should be empty, not error)
r = requests.get(f"{BASE}/projects/{project_id}/files/tree", headers=H)
print("file tree (no repo):", r.status_code, r.text[:100])
assert r.status_code == 200

# 2. Connect repository (record only)
r = requests.post(f"{BASE}/repositories", headers=H, json={
    "project_id": project_id,
    "name": f"work-{suffix}",
    "provider": "github",
    "url": "https://github.com/example/work",
    "full_name": "example/work",
    "clone_url": "https://github.com/example/work.git",
    "default_branch": "main",
})
print("connect repository:", r.status_code, r.text[:150])
assert r.status_code == 201, r.text

# 3. List repositories
r = requests.get(f"{BASE}/repositories", headers=H)
print("list repositories:", r.status_code, len(r.json()))
assert r.status_code == 200

# 4. Create a file in project workspace
r = requests.post(f"{BASE}/projects/{project_id}/files/create", headers=H, json={
    "path": "hello.txt", "content": "hello world"})
print("create file:", r.status_code, r.text[:150])

# 5. Read file content
r = requests.get(f"{BASE}/projects/{project_id}/files/content", headers=H, params={"path": "hello.txt"})
print("read file:", r.status_code, r.text[:100])

# 6. Create agent task
r = requests.post(f"{BASE}/agents/projects/{project_id}/tasks", headers=H, json={
    "title": "Test task", "description": "Do something", "type": "feature"})
print("agent task:", r.status_code, r.text[:200])

# 7. List agent tasks
r = requests.get(f"{BASE}/agents/projects/{project_id}/tasks", headers=H)
print("list tasks:", r.status_code, r.text[:200])

# 8. Git status (no clone -> may error, just check endpoint exists)
r = requests.get(f"{BASE}/git/projects/{project_id}/status", headers=H)
print("git status:", r.status_code, r.text[:150])

print("\nPHASE 2 DONE")
