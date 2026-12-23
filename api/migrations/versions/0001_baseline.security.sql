-- Row-level security, narrow privileged functions and grants.
-- Written by hand. Every tenant table has RLS enabled and forced; api/tests/db proves it on a live PostgreSQL 17.

-- ---------------------------------------------------------------- transaction-local context
CREATE FUNCTION ascend.current_tenant() RETURNS uuid LANGUAGE sql STABLE PARALLEL SAFE
  AS $$ SELECT NULLIF(pg_catalog.current_setting('app.tenant_id', true), '')::pg_catalog.uuid $$;
CREATE FUNCTION ascend.current_member() RETURNS uuid LANGUAGE sql STABLE PARALLEL SAFE
  AS $$ SELECT NULLIF(pg_catalog.current_setting('app.membership_id', true), '')::pg_catalog.uuid $$;
CREATE FUNCTION ascend.current_user_id() RETURNS uuid LANGUAGE sql STABLE PARALLEL SAFE
  AS $$ SELECT NULLIF(pg_catalog.current_setting('app.user_id', true), '')::pg_catalog.uuid $$;
CREATE FUNCTION ascend.member_role() RETURNS text LANGUAGE sql STABLE PARALLEL SAFE
  AS $$ SELECT COALESCE(pg_catalog.current_setting('app.role', true), '') $$;
CREATE FUNCTION ascend.is_staff() RETURNS boolean LANGUAGE sql STABLE PARALLEL SAFE
  AS $$ SELECT ascend.member_role() IN ('teacher', 'institution_admin', 'owner') $$;
CREATE FUNCTION ascend.is_admin() RETURNS boolean LANGUAGE sql STABLE PARALLEL SAFE
  AS $$ SELECT ascend.member_role() IN ('institution_admin', 'owner') $$;

-- ---------------------------------------------------------------- relationships used by policies
-- These read tables whose own policies would otherwise recurse. They answer only for the current member.
CREATE FUNCTION ascend.taught_classes() RETURNS SETOF uuid
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT g.id FROM ascend.class_groups g
  WHERE g.tenant_id = ascend.current_tenant() AND g.teacher_id = ascend.current_member()
    AND ascend.member_role() = 'teacher'
$$;
CREATE FUNCTION ascend.my_classes() RETURNS SETOF uuid
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT ascend.taught_classes()
  UNION ALL
  SELECT m.class_id FROM ascend.class_members m
  WHERE m.tenant_id = ascend.current_tenant() AND m.learner_id = ascend.current_member()
$$;
CREATE FUNCTION ascend.visible_learners() RETURNS SETOF uuid
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT DISTINCT m.learner_id FROM ascend.class_members m
  WHERE m.tenant_id = ascend.current_tenant() AND m.class_id IN (SELECT ascend.taught_classes())
  UNION
  SELECT p.id FROM ascend.memberships p
  WHERE p.tenant_id = ascend.current_tenant() AND p.role = 'student' AND ascend.is_admin()
$$;
CREATE FUNCTION ascend.assigned_exams() RETURNS SETOF uuid
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT a.exam_id FROM ascend.assignments a
  JOIN ascend.class_members m ON m.tenant_id = a.tenant_id AND m.class_id = a.class_id
  WHERE a.tenant_id = ascend.current_tenant() AND m.learner_id = ascend.current_member()
    AND a.status <> 'draft' AND a.exam_id IS NOT NULL
$$;
-- Exams the learner has opened, optionally only the ones already handed in.
CREATE FUNCTION ascend.opened_exams(p_submitted boolean) RETURNS SETOF uuid
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT t.exam_id FROM ascend.exam_attempts t
  WHERE t.tenant_id = ascend.current_tenant() AND t.learner_id = ascend.current_member()
    AND (NOT p_submitted OR t.status <> 'in_progress')
$$;
CREATE FUNCTION ascend.exam_question_open(p_question uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT EXISTS (
    SELECT 1 FROM ascend.exam_questions q
    WHERE q.tenant_id = ascend.current_tenant() AND q.question_id = p_question
      AND q.exam_id IN (SELECT ascend.opened_exams(false)))
$$;
-- How often past papers asked about each concept. Counts only: which question sits in which paper stays hidden.
CREATE FUNCTION ascend.topic_frequency(p_subject uuid)
  RETURNS TABLE (concept_id uuid, appearances bigint, papers bigint, years integer[], subject_papers bigint, synthetic boolean)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  WITH paper AS (
    SELECT e.id, e.year, e.synthetic FROM ascend.exams e
    WHERE e.tenant_id = ascend.current_tenant() AND e.subject_id = p_subject
      AND e.kind = 'historical' AND e.status = 'published')
  SELECT q.concept_id, count(*), count(DISTINCT p.id),
         array_agg(DISTINCT p.year::integer ORDER BY p.year::integer) FILTER (WHERE p.year IS NOT NULL),
         (SELECT count(*) FROM paper), bool_or(p.synthetic)
  FROM paper p
  JOIN ascend.exam_questions x ON x.tenant_id = ascend.current_tenant() AND x.exam_id = p.id
  JOIN ascend.questions q ON q.tenant_id = x.tenant_id AND q.id = x.question_id
  GROUP BY q.concept_id
$$;
-- "No answer before an attempt" as a database rule: an attempt must exist, and the question must not be part
-- of an exam that is still running.
CREATE FUNCTION ascend.solution_unlocked(p_question uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT NOT EXISTS (
      SELECT 1 FROM ascend.exam_questions q
      JOIN ascend.exam_attempts t ON t.tenant_id = q.tenant_id AND t.exam_id = q.exam_id
      WHERE q.tenant_id = ascend.current_tenant() AND q.question_id = p_question
        AND t.learner_id = ascend.current_member() AND t.status = 'in_progress')
    AND (EXISTS (
      SELECT 1 FROM ascend.recall_attempts r
      WHERE r.tenant_id = ascend.current_tenant() AND r.learner_id = ascend.current_member()
        AND r.question_id = p_question)
    OR EXISTS (
      SELECT 1 FROM ascend.exam_questions q
      WHERE q.tenant_id = ascend.current_tenant() AND q.question_id = p_question
        AND q.exam_id IN (SELECT ascend.opened_exams(true))))
$$;
-- A solutions paper opens after the paired exam was submitted here, or after the learner wrote their own
-- answers to that paper in a note of at least 40 characters.
CREATE FUNCTION ascend.solution_paper_unlocked(p_document uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT EXISTS (
    SELECT 1 FROM ascend.documents d
    WHERE d.tenant_id = ascend.current_tenant() AND d.id = p_document AND d.paired_document_id IS NOT NULL
      AND NOT EXISTS (
        SELECT 1 FROM ascend.exams e JOIN ascend.exam_attempts t ON t.tenant_id = e.tenant_id AND t.exam_id = e.id
        WHERE e.tenant_id = d.tenant_id AND e.document_id = d.paired_document_id
          AND t.learner_id = ascend.current_member() AND t.status = 'in_progress')
      AND (EXISTS (
        SELECT 1 FROM ascend.exams e
        WHERE e.tenant_id = d.tenant_id AND e.document_id = d.paired_document_id
          AND e.id IN (SELECT ascend.opened_exams(true)))
      OR EXISTS (
        SELECT 1 FROM ascend.notes n
        WHERE n.tenant_id = d.tenant_id AND n.learner_id = ascend.current_member()
          AND n.document_id = d.paired_document_id AND length(btrim(n.body)) >= 40)))
$$;

-- ---------------------------------------------------------------- authentication (no direct table access)
CREATE FUNCTION ascend.auth_lookup(p_identifier text)
  RETURNS TABLE (user_id uuid, password_hash text, is_active boolean)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT u.id, u.password_hash::text, u.is_active FROM ascend.users u WHERE u.identifier = p_identifier
$$;

CREATE FUNCTION ascend.auth_open(p_user uuid, p_token bytea, p_now timestamptz, p_idle interval, p_absolute interval)
  RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_total integer; v_tenant uuid; v_member uuid;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM ascend.users WHERE id = p_user AND is_active) THEN RETURN false; END IF;
  SELECT count(*) INTO v_total FROM ascend.memberships WHERE user_id = p_user AND status = 'active';
  IF v_total = 0 THEN RETURN false; END IF;
  IF v_total = 1 THEN
    SELECT tenant_id, id INTO v_tenant, v_member FROM ascend.memberships
    WHERE user_id = p_user AND status = 'active';
  END IF;
  INSERT INTO ascend.sessions (id, token_hash, user_id, active_tenant_id, active_membership_id,
                               created_at, last_seen_at, idle_expires_at, absolute_expires_at)
  VALUES (gen_random_uuid(), p_token, p_user, v_tenant, v_member,
          p_now, p_now, p_now + LEAST(p_idle, p_absolute), p_now + p_absolute);
  RETURN true;
END $$;

-- The only way a request obtains tenant context: a live, unrevoked session of an active user and membership.
CREATE FUNCTION ascend.auth_enter(p_token bytea, p_now timestamptz, p_idle interval)
  RETURNS TABLE (session_id uuid, user_id uuid, display_name text, must_change_password boolean,
                 tenant_id uuid, membership_id uuid, role text)
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v record;
BEGIN
  SELECT s.id AS sid, s.user_id AS uid, s.last_seen_at, s.absolute_expires_at, u.display_name AS name,
         u.must_change_password AS must_change, m.tenant_id AS tid, m.id AS mid, m.role AS mrole,
         m.display_name AS member_name
    INTO v
    FROM ascend.sessions s
    JOIN ascend.users u ON u.id = s.user_id AND u.is_active
    LEFT JOIN ascend.memberships m ON m.tenant_id = s.active_tenant_id AND m.id = s.active_membership_id
                                  AND m.user_id = s.user_id AND m.status = 'active'
   WHERE s.token_hash = p_token AND s.revoked_at IS NULL
     AND s.idle_expires_at > p_now AND s.absolute_expires_at > p_now;
  IF NOT FOUND THEN RETURN; END IF;
  IF v.last_seen_at < p_now - interval '1 minute' THEN
    UPDATE ascend.sessions s SET last_seen_at = p_now, idle_expires_at = LEAST(p_now + p_idle, v.absolute_expires_at)
     WHERE s.id = v.sid;
  END IF;
  PERFORM set_config('app.user_id', v.uid::text, true);
  PERFORM set_config('app.tenant_id', COALESCE(v.tid::text, ''), true);
  PERFORM set_config('app.membership_id', COALESCE(v.mid::text, ''), true);
  PERFORM set_config('app.role', COALESCE(v.mrole, ''), true);
  RETURN QUERY SELECT v.sid, v.uid, COALESCE(v.member_name, v.name)::text, v.must_change, v.tid, v.mid, v.mrole::text;
END $$;

CREATE FUNCTION ascend.auth_memberships(p_token bytea)
  RETURNS TABLE (membership_id uuid, tenant_id uuid, tenant_name text, role text)
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT m.id, m.tenant_id, t.name::text, m.role::text
  FROM ascend.sessions s
  JOIN ascend.memberships m ON m.user_id = s.user_id AND m.status = 'active'
  JOIN ascend.tenants t ON t.id = m.tenant_id
  WHERE s.token_hash = p_token AND s.revoked_at IS NULL
  ORDER BY t.name, m.id
$$;

CREATE FUNCTION ascend.auth_switch(p_token bytea, p_next bytea, p_membership uuid) RETURNS boolean
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_tenant uuid;
BEGIN
  SELECT m.tenant_id INTO v_tenant FROM ascend.sessions s
    JOIN ascend.memberships m ON m.user_id = s.user_id AND m.status = 'active' AND m.id = p_membership
   WHERE s.token_hash = p_token AND s.revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  UPDATE ascend.sessions SET token_hash = p_next, active_tenant_id = v_tenant, active_membership_id = p_membership
   WHERE token_hash = p_token;
  RETURN true;
END $$;

CREATE FUNCTION ascend.auth_revoke(p_token bytea, p_now timestamptz) RETURNS void
  LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  UPDATE ascend.sessions SET revoked_at = p_now WHERE token_hash = p_token AND revoked_at IS NULL
$$;

CREATE FUNCTION ascend.auth_password_hash(p_token bytea) RETURNS text
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
  SELECT u.password_hash::text FROM ascend.sessions s JOIN ascend.users u ON u.id = s.user_id
  WHERE s.token_hash = p_token AND s.revoked_at IS NULL
$$;

-- Changing a password revokes every other session and rotates the current token.
CREATE FUNCTION ascend.auth_set_password(p_token bytea, p_next bytea, p_hash text, p_now timestamptz) RETURNS boolean
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_user uuid;
BEGIN
  SELECT user_id INTO v_user FROM ascend.sessions WHERE token_hash = p_token AND revoked_at IS NULL;
  IF NOT FOUND THEN RETURN false; END IF;
  UPDATE ascend.users SET password_hash = p_hash, must_change_password = false, password_changed_at = p_now
   WHERE id = v_user;
  UPDATE ascend.sessions SET revoked_at = p_now
   WHERE user_id = v_user AND token_hash <> p_token AND revoked_at IS NULL;
  UPDATE ascend.sessions SET token_hash = p_next WHERE token_hash = p_token;
  RETURN true;
END $$;

-- Administrators end a member's sessions in their own tenant after a role or status change.
CREATE FUNCTION ascend.auth_revoke_member(p_membership uuid, p_now timestamptz) RETURNS integer
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_count integer;
BEGIN
  IF NOT ascend.is_admin() THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  UPDATE ascend.sessions s SET revoked_at = p_now
    FROM ascend.memberships m
   WHERE m.tenant_id = ascend.current_tenant() AND m.id = p_membership AND s.user_id = m.user_id
     AND s.revoked_at IS NULL
     AND (s.active_tenant_id IS NULL OR s.active_tenant_id = ascend.current_tenant());
  GET DIAGNOSTICS v_count = ROW_COUNT;
  RETURN v_count;
END $$;

-- No public sign-up: an administrator adds a member with a temporary password that must be changed.
CREATE FUNCTION ascend.auth_add_member(p_identifier text, p_name text, p_role text, p_hash text) RETURNS uuid
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_user uuid := gen_random_uuid(); v_member uuid := gen_random_uuid();
BEGIN
  IF NOT ascend.is_admin() OR ascend.current_tenant() IS NULL OR p_role NOT IN ('student', 'teacher', 'institution_admin')
     OR (p_role = 'institution_admin' AND ascend.member_role() <> 'owner') THEN
    RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501';
  END IF;
  INSERT INTO ascend.users (id, identifier, display_name, password_hash, must_change_password)
  VALUES (v_user, p_identifier, p_name, p_hash, true);
  INSERT INTO ascend.memberships (tenant_id, id, user_id, display_name, role)
  VALUES (ascend.current_tenant(), v_member, v_user, p_name, p_role);
  RETURN v_member;
END $$;

-- Fixed-window counter shared by every API process. Keys are HMACs, so no address or identifier is stored.
CREATE FUNCTION ascend.rate_hit(p_key bytea, p_now timestamptz, p_window interval, p_limit integer)
  RETURNS TABLE (allowed boolean, retry_after integer)
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_start timestamptz := date_bin(p_window, p_now, timestamptz '2000-01-01'); v_hits integer;
BEGIN
  DELETE FROM ascend.rate_limits WHERE key_hash = p_key AND window_start < v_start;
  INSERT INTO ascend.rate_limits (key_hash, window_start, hits) VALUES (p_key, v_start, 1)
  ON CONFLICT (key_hash, window_start) DO UPDATE SET hits = ascend.rate_limits.hits + 1
  RETURNING hits INTO v_hits;
  RETURN QUERY SELECT v_hits <= p_limit, GREATEST(1, ceil(extract(epoch FROM v_start + p_window - p_now)))::integer;
END $$;

-- Sign-in outcomes happen before any tenant context exists.
CREATE FUNCTION ascend.audit_auth(p_action text, p_user uuid, p_details jsonb) RETURNS void
  LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
  IF p_action NOT LIKE 'auth.%' THEN RAISE EXCEPTION 'forbidden' USING ERRCODE = '42501'; END IF;
  INSERT INTO ascend.audit_events (tenant_id, actor_user_id, actor_membership_id, action, details)
  SELECT m.tenant_id, p_user, m.id, p_action, p_details
    FROM (SELECT 1) one LEFT JOIN ascend.memberships m ON m.user_id = p_user AND m.status = 'active';
END $$;

-- ---------------------------------------------------------------- row security
DO $rls$
DECLARE
  t text;
  tenant constant text := 'tenant_id = (SELECT ascend.current_tenant())';
  mine constant text := 'learner_id = (SELECT ascend.current_member())';
BEGIN
  FOR t IN SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'ascend' AND c.relkind = 'r' AND c.relname <> 'alembic_version' LOOP
    EXECUTE format('ALTER TABLE ascend.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE ascend.%I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY maintenance ON ascend.%I TO ascend_v5_maintenance USING (true) WITH CHECK (true)', t);
  END LOOP;

  FOREACH t IN ARRAY ARRAY['subjects', 'chapters', 'concepts', 'concept_edges'] LOOP
    EXECUTE format('CREATE POLICY read_all ON ascend.%I FOR SELECT TO ascend_v5_runtime USING (%s)', t, tenant);
    EXECUTE format('CREATE POLICY staff_insert ON ascend.%I FOR INSERT TO ascend_v5_runtime WITH CHECK (%s AND (SELECT ascend.is_staff()))', t, tenant);
    EXECUTE format('CREATE POLICY staff_update ON ascend.%I FOR UPDATE TO ascend_v5_runtime USING (%s AND (SELECT ascend.is_staff())) WITH CHECK (%s)', t, tenant, tenant);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE ON ascend.%I TO ascend_v5_runtime', t);
  END LOOP;

  -- Links between concepts are replaced as a set; the concepts themselves are never deleted by the application.
  EXECUTE format('CREATE POLICY staff_delete ON ascend.concept_edges FOR DELETE TO ascend_v5_runtime USING (%s AND (SELECT ascend.is_staff()))', tenant);
  GRANT DELETE ON ascend.concept_edges TO ascend_v5_runtime;

  FOREACH t IN ARRAY ARRAY['exam_attempts', 'exam_answers', 'study_sessions', 'recall_attempts', 'mastery_states',
      'mistakes', 'review_items', 'review_logs', 'availability', 'exam_dates', 'plan_items', 'missions', 'achievements',
      'simulation_runs', 'simulation_events', 'strategy_profiles', 'recommendation_decisions'] LOOP
    EXECUTE format('CREATE POLICY read_visible ON ascend.%I FOR SELECT TO ascend_v5_runtime USING (%s AND (%s OR learner_id IN (SELECT ascend.visible_learners())))', t, tenant, mine);
    EXECUTE format('CREATE POLICY own_insert ON ascend.%I FOR INSERT TO ascend_v5_runtime WITH CHECK (%s AND %s)', t, tenant, mine);
    EXECUTE format('CREATE POLICY own_update ON ascend.%I FOR UPDATE TO ascend_v5_runtime USING (%s AND %s) WITH CHECK (%s AND %s)', t, tenant, mine, tenant, mine);
    EXECUTE format('CREATE POLICY own_delete ON ascend.%I FOR DELETE TO ascend_v5_runtime USING (%s AND %s)', t, tenant, mine);
  END LOOP;

  FOREACH t IN ARRAY ARRAY['notes', 'highlights', 'mindmap_nodes', 'palace_loci'] LOOP
    EXECUTE format('CREATE POLICY private_rows ON ascend.%I TO ascend_v5_runtime USING (%s AND %s) WITH CHECK (%s AND %s)', t, tenant, mine, tenant, mine);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON ascend.%I TO ascend_v5_runtime', t);
  END LOOP;

  FOREACH t IN ARRAY ARRAY['users', 'sessions', 'rate_limits', 'memberships', 'tenants', 'audit_events', 'class_groups',
      'class_members', 'assignments', 'questions', 'exams', 'exam_questions', 'exam_attempts', 'recall_attempts', 'documents', 'notes'] LOOP
    EXECUTE format('CREATE POLICY definer_access ON ascend.%I TO ascend_v5_definer USING (true) WITH CHECK (true)', t);
  END LOOP;
END $rls$;

-- Evidence and history are append-only for the application; only what the product deletes is deletable.
GRANT SELECT, INSERT ON ascend.review_logs, ascend.simulation_events, ascend.recommendation_decisions,
  ascend.achievements TO ascend_v5_runtime;
GRANT SELECT, INSERT, UPDATE ON ascend.exam_attempts, ascend.exam_answers, ascend.study_sessions,
  ascend.recall_attempts, ascend.mastery_states, ascend.mistakes, ascend.review_items, ascend.missions,
  ascend.simulation_runs, ascend.strategy_profiles TO ascend_v5_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON ascend.availability, ascend.exam_dates, ascend.plan_items TO ascend_v5_runtime;

-- Teachers grade only answers that wait for a human, and only for learners in their classes.
CREATE POLICY staff_grade ON ascend.exam_answers FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND result = 'needs_review'
         AND learner_id IN (SELECT ascend.visible_learners()))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND graded_by = (SELECT ascend.current_member()));
CREATE POLICY staff_grade ON ascend.exam_attempts FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND status = 'submitted'
         AND learner_id IN (SELECT ascend.visible_learners()))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND status IN ('submitted', 'graded'));

-- tenants, members, settings, audit
CREATE POLICY own_tenant ON ascend.tenants FOR SELECT TO ascend_v5_runtime USING (id = (SELECT ascend.current_tenant()));
CREATE POLICY owner_update ON ascend.tenants FOR UPDATE TO ascend_v5_runtime
  USING (id = (SELECT ascend.current_tenant()) AND ascend.member_role() = 'owner')
  WITH CHECK (id = (SELECT ascend.current_tenant()));
GRANT SELECT, UPDATE (name) ON ascend.tenants TO ascend_v5_runtime;

CREATE POLICY read_directory ON ascend.memberships FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND (id = (SELECT ascend.current_member()) OR role <> 'student' OR (SELECT ascend.is_admin())
              OR id IN (SELECT ascend.visible_learners())));
-- Nobody edits an owner or themselves, and an institution administrator cannot create a peer.
CREATE POLICY admin_update ON ascend.memberships FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin())
         AND id <> (SELECT ascend.current_member()) AND role <> 'owner'
         AND (role <> 'institution_admin' OR ascend.member_role() = 'owner'))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND role <> 'owner'
              AND (role <> 'institution_admin' OR ascend.member_role() = 'owner'));
GRANT SELECT, UPDATE (role, status, display_name) ON ascend.memberships TO ascend_v5_runtime;

CREATE POLICY own_settings ON ascend.user_settings TO ascend_v5_runtime
  USING (user_id = (SELECT ascend.current_user_id())) WITH CHECK (user_id = (SELECT ascend.current_user_id()));
GRANT SELECT, INSERT, UPDATE ON ascend.user_settings TO ascend_v5_runtime;

CREATE POLICY admin_read ON ascend.audit_events FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()));
CREATE POLICY member_insert ON ascend.audit_events FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND actor_membership_id = (SELECT ascend.current_member())
              AND actor_user_id = (SELECT ascend.current_user_id()));
GRANT SELECT, INSERT ON ascend.audit_events TO ascend_v5_runtime;

-- content
CREATE POLICY read_published ON ascend.explanations FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (published OR (SELECT ascend.is_staff())));
CREATE POLICY author_insert ON ascend.explanations FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff())
              AND author_id = (SELECT ascend.current_member()));
CREATE POLICY author_update ON ascend.explanations FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_admin()) OR ((SELECT ascend.is_staff()) AND author_id = (SELECT ascend.current_member()))))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()));
CREATE POLICY author_delete ON ascend.explanations FOR DELETE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff())
         AND author_id = (SELECT ascend.current_member()));
GRANT SELECT, INSERT, UPDATE, DELETE ON ascend.explanations TO ascend_v5_runtime;

CREATE POLICY read_documents ON ascend.documents FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND (visibility = 'everyone' OR (visibility = 'staff' AND (SELECT ascend.is_staff()))
              OR owner_id = (SELECT ascend.current_member())));
CREATE POLICY upload_documents ON ascend.documents FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND owner_id = (SELECT ascend.current_member())
              AND origin = 'upload' AND (visibility = 'private' OR (SELECT ascend.is_staff())));
CREATE POLICY manage_documents ON ascend.documents FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND (owner_id = (SELECT ascend.current_member()) OR ((SELECT ascend.is_admin()) AND visibility <> 'private')))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (visibility = 'private' OR (SELECT ascend.is_staff())));
CREATE POLICY delete_documents ON ascend.documents FOR DELETE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND origin = 'upload'
         AND (owner_id = (SELECT ascend.current_member()) OR ((SELECT ascend.is_admin()) AND visibility <> 'private')));
GRANT SELECT, INSERT, DELETE ON ascend.documents TO ascend_v5_runtime;
GRANT UPDATE (title, year, kind, visibility, paired_document_id, updated_at) ON ascend.documents TO ascend_v5_runtime;

CREATE POLICY read_pages ON ascend.document_pages FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND EXISTS (
    SELECT 1 FROM ascend.documents d WHERE d.tenant_id = document_pages.tenant_id AND d.id = document_pages.document_id
      AND (d.kind <> 'exam_solution' OR (SELECT ascend.is_staff()) OR d.owner_id = (SELECT ascend.current_member())
           OR ascend.solution_paper_unlocked(d.id))));
CREATE POLICY upload_pages ON ascend.document_pages FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND EXISTS (
    SELECT 1 FROM ascend.documents d WHERE d.tenant_id = document_pages.tenant_id AND d.id = document_pages.document_id
      AND d.owner_id = (SELECT ascend.current_member())));
GRANT SELECT, INSERT ON ascend.document_pages TO ascend_v5_runtime;

-- questions, solutions, exams
CREATE POLICY read_questions ON ascend.questions FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_staff())
              OR (status <> 'draft' AND (purpose <> 'exam' OR ascend.exam_question_open(id)))));
CREATE POLICY author_insert ON ascend.questions FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff())
              AND author_id = (SELECT ascend.current_member()));
CREATE POLICY author_update ON ascend.questions FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_admin()) OR ((SELECT ascend.is_staff()) AND author_id = (SELECT ascend.current_member()))))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()));
GRANT SELECT, INSERT, UPDATE ON ascend.questions TO ascend_v5_runtime;

CREATE POLICY read_solutions ON ascend.question_solutions FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND ((SELECT ascend.is_staff()) OR ascend.solution_unlocked(id)));
CREATE POLICY author_insert ON ascend.question_solutions FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff()) AND EXISTS (
    SELECT 1 FROM ascend.questions q WHERE q.tenant_id = question_solutions.tenant_id AND q.id = question_solutions.id
      AND (q.author_id = (SELECT ascend.current_member()) OR (SELECT ascend.is_admin()))));
CREATE POLICY author_update ON ascend.question_solutions FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff()) AND EXISTS (
    SELECT 1 FROM ascend.questions q WHERE q.tenant_id = question_solutions.tenant_id AND q.id = question_solutions.id
      AND (q.author_id = (SELECT ascend.current_member()) OR (SELECT ascend.is_admin()))))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()));
GRANT SELECT, INSERT, UPDATE ON ascend.question_solutions TO ascend_v5_runtime;

CREATE POLICY read_exams ON ascend.exams FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((kind = 'custom' AND owner_id = (SELECT ascend.current_member()))
              OR (kind <> 'custom' AND (SELECT ascend.is_staff()))
              OR (kind IN ('historical', 'mock') AND status = 'published')
              OR (kind = 'class' AND id IN (SELECT ascend.assigned_exams()))
              OR (kind = 'custom' AND owner_id IN (SELECT ascend.visible_learners()))));
CREATE POLICY create_exams ON ascend.exams FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND owner_id = (SELECT ascend.current_member())
              AND (kind = 'custom' OR (SELECT ascend.is_staff())));
CREATE POLICY manage_exams ON ascend.exams FOR UPDATE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff())
         AND (owner_id = (SELECT ascend.current_member()) OR (SELECT ascend.is_admin())))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()));
GRANT SELECT, INSERT, UPDATE ON ascend.exams TO ascend_v5_runtime;

-- A learner sees which questions an exam holds only after opening an attempt.
CREATE POLICY read_exam_questions ON ascend.exam_questions FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_staff()) OR exam_id IN (SELECT ascend.opened_exams(false))));
CREATE POLICY create_exam_questions ON ascend.exam_questions FOR INSERT TO ascend_v5_runtime
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND EXISTS (
    SELECT 1 FROM ascend.exams e WHERE e.tenant_id = exam_questions.tenant_id AND e.id = exam_questions.exam_id
      AND e.owner_id = (SELECT ascend.current_member())));
CREATE POLICY delete_exam_questions ON ascend.exam_questions FOR DELETE TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff()) AND EXISTS (
    SELECT 1 FROM ascend.exams e WHERE e.tenant_id = exam_questions.tenant_id AND e.id = exam_questions.exam_id
      AND e.status = 'draft' AND (e.owner_id = (SELECT ascend.current_member()) OR (SELECT ascend.is_admin()))));
GRANT SELECT, INSERT, DELETE ON ascend.exam_questions TO ascend_v5_runtime;

-- studio
CREATE POLICY read_departments ON ascend.departments FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_staff()));
CREATE POLICY manage_departments ON ascend.departments TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()));
CREATE POLICY read_classes ON ascend.class_groups FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_admin()) OR id IN (SELECT ascend.my_classes())));
CREATE POLICY manage_classes ON ascend.class_groups TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()));
CREATE POLICY read_members ON ascend.class_members FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_admin()) OR learner_id = (SELECT ascend.current_member())
              OR class_id IN (SELECT ascend.taught_classes())));
CREATE POLICY manage_members ON ascend.class_members TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()));
CREATE POLICY read_assignments ON ascend.assignments FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_admin()) OR class_id IN (SELECT ascend.taught_classes())
              OR (status <> 'draft' AND class_id IN (SELECT ascend.my_classes()))));
CREATE POLICY manage_assignments ON ascend.assignments TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_admin()) OR class_id IN (SELECT ascend.taught_classes())))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND author_id = (SELECT ascend.current_member())
              AND ((SELECT ascend.is_admin()) OR class_id IN (SELECT ascend.taught_classes())));
CREATE POLICY read_slots ON ascend.schedule_slots FOR SELECT TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant())
         AND ((SELECT ascend.is_admin()) OR class_id IN (SELECT ascend.my_classes())));
CREATE POLICY manage_slots ON ascend.schedule_slots TO ascend_v5_runtime
  USING (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()))
  WITH CHECK (tenant_id = (SELECT ascend.current_tenant()) AND (SELECT ascend.is_admin()));
GRANT SELECT, INSERT, UPDATE, DELETE ON ascend.departments, ascend.class_groups, ascend.class_members,
  ascend.assignments, ascend.schedule_slots TO ascend_v5_runtime;

-- ---------------------------------------------------------------- ownership and execution rights
GRANT USAGE ON SCHEMA ascend TO ascend_v5_runtime, ascend_v5_definer, ascend_v5_maintenance;
GRANT SELECT, INSERT, UPDATE ON ascend.users, ascend.sessions TO ascend_v5_definer;
GRANT SELECT, INSERT, UPDATE, DELETE ON ascend.rate_limits TO ascend_v5_definer;
GRANT SELECT, INSERT ON ascend.memberships, ascend.audit_events TO ascend_v5_definer;
GRANT SELECT ON ascend.tenants, ascend.class_groups, ascend.class_members, ascend.assignments, ascend.questions, ascend.exams,
  ascend.exam_questions, ascend.exam_attempts, ascend.recall_attempts, ascend.documents, ascend.notes TO ascend_v5_definer;

GRANT CREATE ON SCHEMA ascend TO ascend_v5_definer;
DO $own$
DECLARE f regprocedure;
BEGIN
  FOR f IN SELECT p.oid::regprocedure FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
           WHERE n.nspname = 'ascend' LOOP
    EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', f);
    EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO ascend_v5_runtime, ascend_v5_definer', f);
    IF (SELECT prosecdef FROM pg_proc WHERE oid = f) THEN
      EXECUTE format('ALTER FUNCTION %s OWNER TO ascend_v5_definer', f);
    END IF;
  END LOOP;
END $own$;
REVOKE CREATE ON SCHEMA ascend FROM ascend_v5_definer;
