DO $$
DECLARE
  u record;
  org_id uuid;
  ws_id uuid;
BEGIN
  FOR u IN SELECT usr.id, usr.username FROM users usr WHERE NOT EXISTS (SELECT 1 FROM organization_members om WHERE om.user_id = usr.id) LOOP
    org_id := gen_random_uuid();
    INSERT INTO organizations (id, name, slug, description, billing_email, billing_plan, billing_status)
    VALUES (org_id, u.username || '''s Organization', u.username || '-org', 'Default personal organization', NULL, 'free', 'active');

    INSERT INTO organization_members (organization_id, user_id, role, joined_at)
    VALUES (org_id, u.id, 'owner', NOW());

    ws_id := gen_random_uuid();
    INSERT INTO workspaces (id, organization_id, name, slug, description, settings)
    VALUES (ws_id, org_id, 'General', 'general', 'Default workspace', '{}');

    INSERT INTO workspace_members (workspace_id, user_id, role, joined_at)
    VALUES (ws_id, u.id, 'owner', NOW());
  END LOOP;
END $$;
