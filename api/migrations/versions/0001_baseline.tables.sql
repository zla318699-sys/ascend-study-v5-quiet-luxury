-- Rendered by scripts/render_baseline.py, then frozen. Later changes go into new migrations.

CREATE TABLE ascend.rate_limits (
	key_hash BYTEA NOT NULL,
	window_start TIMESTAMP WITH TIME ZONE NOT NULL,
	hits INTEGER NOT NULL,
	CONSTRAINT pk_rate_limits PRIMARY KEY (key_hash, window_start)
);

CREATE TABLE ascend.tenants (
	id UUID NOT NULL,
	name VARCHAR(160) NOT NULL,
	slug VARCHAR(60) NOT NULL,
	synthetic BOOLEAN DEFAULT 'false' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_tenants PRIMARY KEY (id),
	CONSTRAINT uq_tenants_slug UNIQUE (slug)
);

CREATE TABLE ascend.users (
	id UUID NOT NULL,
	identifier VARCHAR(254) NOT NULL,
	display_name VARCHAR(160) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	is_active BOOLEAN DEFAULT 'true' NOT NULL,
	must_change_password BOOLEAN DEFAULT 'false' NOT NULL,
	password_changed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_users PRIMARY KEY (id),
	CONSTRAINT uq_users_identifier UNIQUE (identifier)
);

CREATE TABLE ascend.audit_events (
	id BIGINT GENERATED ALWAYS AS IDENTITY,
	tenant_id UUID,
	actor_user_id UUID,
	actor_membership_id UUID,
	action VARCHAR(60) NOT NULL,
	target_type VARCHAR(40),
	target_id VARCHAR(80),
	details JSONB DEFAULT '{}' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_audit_events PRIMARY KEY (id),
	CONSTRAINT fk_audit_events_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_audit_events_tenant_id_created_at ON ascend.audit_events (tenant_id, created_at);

CREATE TABLE ascend.memberships (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	user_id UUID NOT NULL,
	display_name VARCHAR(160) NOT NULL,
	role VARCHAR(20) NOT NULL,
	status VARCHAR(12) DEFAULT 'active' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_memberships PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_memberships_tenant_id_user_id UNIQUE (tenant_id, user_id),
	CONSTRAINT ck_memberships_role CHECK (role IN ('student','teacher','institution_admin','owner')),
	CONSTRAINT ck_memberships_status CHECK (status IN ('active','suspended')),
	CONSTRAINT fk_memberships_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE,
	CONSTRAINT fk_memberships_user_id FOREIGN KEY(user_id) REFERENCES ascend.users (id) ON DELETE CASCADE
);

CREATE INDEX ix_memberships_user_id ON ascend.memberships (user_id);

CREATE TABLE ascend.sessions (
	id UUID NOT NULL,
	token_hash BYTEA NOT NULL,
	user_id UUID NOT NULL,
	active_tenant_id UUID,
	active_membership_id UUID,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL,
	idle_expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	absolute_expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	revoked_at TIMESTAMP WITH TIME ZONE,
	CONSTRAINT pk_sessions PRIMARY KEY (id),
	CONSTRAINT uq_sessions_token_hash UNIQUE (token_hash),
	CONSTRAINT fk_sessions_user_id FOREIGN KEY(user_id) REFERENCES ascend.users (id) ON DELETE CASCADE
);

CREATE INDEX ix_sessions_user_id ON ascend.sessions (user_id);

CREATE TABLE ascend.subjects (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	code VARCHAR(40) NOT NULL,
	title_ar VARCHAR(120) NOT NULL,
	title_en VARCHAR(120) NOT NULL,
	summary_ar TEXT NOT NULL,
	sort_order SMALLINT NOT NULL,
	lab_id VARCHAR(40),
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_subjects PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_subjects_tenant_id_code UNIQUE (tenant_id, code),
	CONSTRAINT fk_subjects_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.user_settings (
	user_id UUID NOT NULL,
	values JSONB NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_user_settings PRIMARY KEY (user_id),
	CONSTRAINT fk_user_settings_user_id FOREIGN KEY(user_id) REFERENCES ascend.users (id) ON DELETE CASCADE
);

CREATE TABLE ascend.availability (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	weekday SMALLINT NOT NULL,
	start_minute SMALLINT NOT NULL,
	end_minute SMALLINT NOT NULL,
	kind VARCHAR(8) NOT NULL,
	energy VARCHAR(8) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_availability PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_availability_weekday CHECK (weekday BETWEEN 0 AND 6),
	CONSTRAINT ck_availability_range CHECK (start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute),
	CONSTRAINT ck_availability_kind CHECK (kind IN ('study','work','sleep')),
	CONSTRAINT ck_availability_energy CHECK (energy IN ('low','medium','high')),
	CONSTRAINT fk_availability_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_availability_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_availability_tenant_id_learner_id_weekday ON ascend.availability (tenant_id, learner_id, weekday);

CREATE TABLE ascend.chapters (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	subject_id UUID NOT NULL,
	title_ar VARCHAR(160) NOT NULL,
	title_en VARCHAR(160) NOT NULL,
	sort_order SMALLINT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_chapters PRIMARY KEY (tenant_id, id),
	CONSTRAINT fk_chapters_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_chapters_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_chapters_tenant_id_subject_id_sort_order ON ascend.chapters (tenant_id, subject_id, sort_order);

CREATE TABLE ascend.departments (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	name VARCHAR(120) NOT NULL,
	head_id UUID,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_departments PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_departments_tenant_id_name UNIQUE (tenant_id, name),
	CONSTRAINT fk_departments_tenant_id_head_id FOREIGN KEY(tenant_id, head_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE SET NULL (head_id),
	CONSTRAINT fk_departments_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.documents (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	subject_id UUID NOT NULL,
	kind VARCHAR(20) NOT NULL,
	title VARCHAR(200) NOT NULL,
	year SMALLINT,
	origin VARCHAR(12) NOT NULL,
	visibility VARCHAR(12) NOT NULL,
	owner_id UUID,
	paired_document_id UUID,
	page_count INTEGER NOT NULL,
	byte_size INTEGER,
	sha256 VARCHAR(64),
	storage_key VARCHAR(80),
	extraction VARCHAR(40) NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_documents PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_documents_kind CHECK (kind IN ('study_guide','exam','exam_solution','other')),
	CONSTRAINT ck_documents_origin CHECK (origin IN ('synthetic','library','upload')),
	CONSTRAINT ck_documents_visibility CHECK (visibility IN ('everyone','staff','private')),
	CONSTRAINT ck_documents_private_owner CHECK (visibility <> 'private' OR owner_id IS NOT NULL),
	CONSTRAINT fk_documents_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_documents_tenant_id_owner_id FOREIGN KEY(tenant_id, owner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_documents_tenant_id_paired_document_id FOREIGN KEY(tenant_id, paired_document_id) REFERENCES ascend.documents (tenant_id, id) ON DELETE SET NULL (paired_document_id),
	CONSTRAINT fk_documents_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE,
	CONSTRAINT uq_documents_storage_key UNIQUE (storage_key)
);

CREATE INDEX ix_documents_tenant_id_subject_id_kind ON ascend.documents (tenant_id, subject_id, kind);

CREATE TABLE ascend.exam_dates (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	subject_id UUID NOT NULL,
	exam_on DATE NOT NULL,
	priority SMALLINT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_exam_dates PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_exam_dates_tenant_id_learner_id_subject_id UNIQUE (tenant_id, learner_id, subject_id),
	CONSTRAINT ck_exam_dates_priority CHECK (priority BETWEEN 1 AND 3),
	CONSTRAINT fk_exam_dates_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_dates_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_dates_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.recommendation_decisions (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	code VARCHAR(120) NOT NULL,
	engine VARCHAR(16) NOT NULL,
	decision VARCHAR(10) NOT NULL,
	snapshot JSONB NOT NULL,
	learner_note TEXT,
	at TIMESTAMP WITH TIME ZONE NOT NULL,
	quiet_until TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_recommendation_decisions PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_recommendation_decisions_decision CHECK (decision IN ('accepted','dismissed','snoozed')),
	CONSTRAINT fk_recommendation_decisions_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_recommendation_decisions_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_recommendation_decisions_tenant_id_learner_id_at ON ascend.recommendation_decisions (tenant_id, learner_id, at);

CREATE TABLE ascend.simulation_runs (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	lab_id VARCHAR(40) NOT NULL,
	scenario_id VARCHAR(60) NOT NULL,
	inputs JSONB NOT NULL,
	status VARCHAR(10) NOT NULL,
	predictions_total SMALLINT DEFAULT '0' NOT NULL,
	predictions_correct SMALLINT DEFAULT '0' NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE NOT NULL,
	completed_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_simulation_runs PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_simulation_runs_status CHECK (status IN ('running','completed')),
	CONSTRAINT ck_simulation_runs_predictions CHECK (predictions_correct BETWEEN 0 AND predictions_total),
	CONSTRAINT fk_simulation_runs_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_simulation_runs_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_simulation_runs_tenant_id_learner_id_started_at ON ascend.simulation_runs (tenant_id, learner_id, started_at);

CREATE TABLE ascend.strategy_profiles (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	values JSONB NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_strategy_profiles PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_strategy_profiles_tenant_id_learner_id UNIQUE (tenant_id, learner_id),
	CONSTRAINT fk_strategy_profiles_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_strategy_profiles_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.class_groups (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	department_id UUID,
	subject_id UUID NOT NULL,
	teacher_id UUID,
	name VARCHAR(120) NOT NULL,
	term VARCHAR(60) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_class_groups PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_class_groups_tenant_id_name_term UNIQUE (tenant_id, name, term),
	CONSTRAINT fk_class_groups_tenant_id_department_id FOREIGN KEY(tenant_id, department_id) REFERENCES ascend.departments (tenant_id, id) ON DELETE SET NULL (department_id),
	CONSTRAINT fk_class_groups_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_class_groups_tenant_id_teacher_id FOREIGN KEY(tenant_id, teacher_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE SET NULL (teacher_id),
	CONSTRAINT fk_class_groups_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_class_groups_tenant_id_teacher_id ON ascend.class_groups (tenant_id, teacher_id);

CREATE TABLE ascend.concepts (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	subject_id UUID NOT NULL,
	chapter_id UUID NOT NULL,
	code VARCHAR(80) NOT NULL,
	title_ar VARCHAR(160) NOT NULL,
	title_en VARCHAR(160) NOT NULL,
	summary_ar TEXT NOT NULL,
	difficulty SMALLINT NOT NULL,
	importance SMALLINT NOT NULL,
	minutes SMALLINT NOT NULL,
	sort_order SMALLINT NOT NULL,
	lab_id VARCHAR(40),
	lab_scenario VARCHAR(60),
	visual JSONB,
	synthetic BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_concepts PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_concepts_tenant_id_code UNIQUE (tenant_id, code),
	CONSTRAINT ck_concepts_scales CHECK (difficulty BETWEEN 1 AND 5 AND importance BETWEEN 1 AND 5),
	CONSTRAINT fk_concepts_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_concepts_tenant_id_chapter_id FOREIGN KEY(tenant_id, chapter_id) REFERENCES ascend.chapters (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_concepts_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_concepts_tenant_id_chapter_id_sort_order ON ascend.concepts (tenant_id, chapter_id, sort_order);

CREATE INDEX ix_concepts_tenant_id_subject_id ON ascend.concepts (tenant_id, subject_id);

CREATE TABLE ascend.document_pages (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	document_id UUID NOT NULL,
	page_number INTEGER NOT NULL,
	section VARCHAR(200),
	body TEXT NOT NULL,
	confidence NUMERIC(4, 3),
	search_text TEXT NOT NULL,
	search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('pg_catalog.simple'::regconfig, search_text)) STORED NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_document_pages PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_document_pages_tenant_id_document_id_page_number UNIQUE (tenant_id, document_id, page_number),
	CONSTRAINT ck_document_pages_page_number CHECK (page_number > 0),
	CONSTRAINT fk_document_pages_tenant_id_document_id FOREIGN KEY(tenant_id, document_id) REFERENCES ascend.documents (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_document_pages_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_document_pages_search_vector ON ascend.document_pages USING gin (search_vector);

CREATE TABLE ascend.exams (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	subject_id UUID NOT NULL,
	title VARCHAR(200) NOT NULL,
	kind VARCHAR(12) NOT NULL,
	minutes SMALLINT NOT NULL,
	status VARCHAR(10) NOT NULL,
	year SMALLINT,
	document_id UUID,
	owner_id UUID,
	question_count SMALLINT NOT NULL,
	total_points NUMERIC(7, 2) NOT NULL,
	synthetic BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_exams PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_exams_kind CHECK (kind IN ('historical','mock','custom','class')),
	CONSTRAINT ck_exams_status CHECK (status IN ('draft','published','archived')),
	CONSTRAINT ck_exams_minutes CHECK (minutes BETWEEN 1 AND 300),
	CONSTRAINT fk_exams_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exams_tenant_id_document_id FOREIGN KEY(tenant_id, document_id) REFERENCES ascend.documents (tenant_id, id) ON DELETE SET NULL (document_id),
	CONSTRAINT fk_exams_tenant_id_owner_id FOREIGN KEY(tenant_id, owner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE SET NULL (owner_id),
	CONSTRAINT fk_exams_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_exams_tenant_id_subject_id_status ON ascend.exams (tenant_id, subject_id, status);

CREATE TABLE ascend.simulation_events (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	run_id UUID NOT NULL,
	sequence INTEGER NOT NULL,
	kind VARCHAR(24) NOT NULL,
	payload JSONB NOT NULL,
	at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_simulation_events PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_simulation_events_tenant_id_run_id_sequence UNIQUE (tenant_id, run_id, sequence),
	CONSTRAINT fk_simulation_events_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_simulation_events_tenant_id_run_id FOREIGN KEY(tenant_id, run_id) REFERENCES ascend.simulation_runs (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_simulation_events_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.achievements (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	kind VARCHAR(12) NOT NULL,
	code VARCHAR(100) NOT NULL,
	subject_id UUID,
	concept_id UUID,
	evidence JSONB NOT NULL,
	earned_at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_achievements PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_achievements_tenant_id_learner_id_code UNIQUE (tenant_id, learner_id, code),
	CONSTRAINT ck_achievements_kind CHECK (kind IN ('crystal','badge','milestone','record','collection','summit')),
	CONSTRAINT fk_achievements_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_achievements_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE SET NULL (subject_id),
	CONSTRAINT fk_achievements_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE SET NULL (concept_id),
	CONSTRAINT fk_achievements_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.assignments (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	class_id UUID NOT NULL,
	author_id UUID,
	title VARCHAR(200) NOT NULL,
	instructions TEXT NOT NULL,
	kind VARCHAR(10) NOT NULL,
	concept_id UUID,
	exam_id UUID,
	lab_id VARCHAR(40),
	target SMALLINT NOT NULL,
	due_at TIMESTAMP WITH TIME ZONE NOT NULL,
	status VARCHAR(10) NOT NULL,
	published_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_assignments PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_assignments_kind CHECK (kind IN ('concept','exam','lab')),
	CONSTRAINT ck_assignments_status CHECK (status IN ('draft','published','closed')),
	CONSTRAINT ck_assignments_published CHECK (status = 'draft' OR published_at IS NOT NULL),
	CONSTRAINT ck_assignments_subject CHECK ((kind = 'concept' AND concept_id IS NOT NULL) OR (kind = 'exam' AND exam_id IS NOT NULL) OR (kind = 'lab' AND lab_id IS NOT NULL)),
	CONSTRAINT fk_assignments_tenant_id_class_id FOREIGN KEY(tenant_id, class_id) REFERENCES ascend.class_groups (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_assignments_tenant_id_author_id FOREIGN KEY(tenant_id, author_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE SET NULL (author_id),
	CONSTRAINT fk_assignments_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_assignments_tenant_id_exam_id FOREIGN KEY(tenant_id, exam_id) REFERENCES ascend.exams (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_assignments_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_assignments_tenant_id_class_id_due_at ON ascend.assignments (tenant_id, class_id, due_at);

CREATE TABLE ascend.class_members (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	class_id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_class_members PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_class_members_tenant_id_class_id_learner_id UNIQUE (tenant_id, class_id, learner_id),
	CONSTRAINT fk_class_members_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_class_members_tenant_id_class_id FOREIGN KEY(tenant_id, class_id) REFERENCES ascend.class_groups (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_class_members_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_class_members_tenant_id_learner_id ON ascend.class_members (tenant_id, learner_id);

CREATE TABLE ascend.concept_edges (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	from_id UUID NOT NULL,
	to_id UUID NOT NULL,
	kind VARCHAR(16) NOT NULL,
	reason_ar TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_concept_edges PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_concept_edges_tenant_id_from_id_to_id UNIQUE (tenant_id, from_id, to_id),
	CONSTRAINT ck_concept_edges_kind CHECK (kind IN ('prerequisite','related')),
	CONSTRAINT ck_concept_edges_distinct CHECK (from_id <> to_id),
	CONSTRAINT fk_concept_edges_tenant_id_from_id FOREIGN KEY(tenant_id, from_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_concept_edges_tenant_id_to_id FOREIGN KEY(tenant_id, to_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_concept_edges_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_concept_edges_tenant_id_to_id ON ascend.concept_edges (tenant_id, to_id);

CREATE TABLE ascend.exam_attempts (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	exam_id UUID NOT NULL,
	status VARCHAR(12) NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE NOT NULL,
	deadline_at TIMESTAMP WITH TIME ZONE NOT NULL,
	submitted_at TIMESTAMP WITH TIME ZONE,
	submitted_by VARCHAR(8),
	score NUMERIC(7, 2),
	max_score NUMERIC(7, 2) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_exam_attempts PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_exam_attempts_status CHECK (status IN ('in_progress','submitted','graded')),
	CONSTRAINT ck_exam_attempts_submitted_by CHECK (submitted_by IS NULL OR submitted_by IN ('learner','deadline')),
	CONSTRAINT ck_exam_attempts_deadline CHECK (deadline_at > started_at),
	CONSTRAINT fk_exam_attempts_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_attempts_tenant_id_exam_id FOREIGN KEY(tenant_id, exam_id) REFERENCES ascend.exams (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_attempts_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_exam_attempts_tenant_id_learner_id_status ON ascend.exam_attempts (tenant_id, learner_id, status);

CREATE UNIQUE INDEX uq_exam_attempts_one_running ON ascend.exam_attempts (tenant_id, learner_id) WHERE status = 'in_progress';

CREATE TABLE ascend.explanations (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	concept_id UUID NOT NULL,
	variant VARCHAR(16) NOT NULL,
	body TEXT NOT NULL,
	document_id UUID,
	page_number INTEGER,
	author_id UUID,
	published BOOLEAN DEFAULT 'true' NOT NULL,
	synthetic BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_explanations PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_explanations_variant CHECK (variant IN ('primary','alternate','analogy','mnemonic')),
	CONSTRAINT fk_explanations_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_explanations_tenant_id_document_id FOREIGN KEY(tenant_id, document_id) REFERENCES ascend.documents (tenant_id, id) ON DELETE SET NULL (document_id),
	CONSTRAINT fk_explanations_tenant_id_author_id FOREIGN KEY(tenant_id, author_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE SET NULL (author_id),
	CONSTRAINT fk_explanations_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_explanations_tenant_id_concept_id ON ascend.explanations (tenant_id, concept_id);

CREATE TABLE ascend.highlights (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	page_id UUID NOT NULL,
	start_offset INTEGER NOT NULL,
	end_offset INTEGER NOT NULL,
	quote TEXT NOT NULL,
	tone VARCHAR(12) NOT NULL,
	comment TEXT,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_highlights PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_highlights_range CHECK (start_offset >= 0 AND end_offset > start_offset),
	CONSTRAINT ck_highlights_tone CHECK (tone IN ('key','question','definition')),
	CONSTRAINT fk_highlights_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_highlights_tenant_id_page_id FOREIGN KEY(tenant_id, page_id) REFERENCES ascend.document_pages (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_highlights_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_highlights_tenant_id_learner_id_page_id ON ascend.highlights (tenant_id, learner_id, page_id);

CREATE TABLE ascend.mastery_states (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	concept_id UUID NOT NULL,
	subject_id UUID NOT NULL,
	state VARCHAR(10) NOT NULL,
	score NUMERIC(4, 3) NOT NULL,
	attempts INTEGER NOT NULL,
	correct INTEGER NOT NULL,
	distinct_days INTEGER NOT NULL,
	last_result VARCHAR(12) NOT NULL,
	last_attempt_at TIMESTAMP WITH TIME ZONE NOT NULL,
	mastered_at TIMESTAMP WITH TIME ZONE,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_mastery_states PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_mastery_states_tenant_id_learner_id_concept_id UNIQUE (tenant_id, learner_id, concept_id),
	CONSTRAINT ck_mastery_states_state CHECK (state IN ('learning','weak','review','mastered')),
	CONSTRAINT ck_mastery_states_score CHECK (score BETWEEN 0 AND 1),
	CONSTRAINT fk_mastery_states_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mastery_states_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mastery_states_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mastery_states_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.mindmap_nodes (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	subject_id UUID NOT NULL,
	parent_id UUID,
	concept_id UUID,
	label VARCHAR(200) NOT NULL,
	link_label VARCHAR(200),
	x NUMERIC(8, 2),
	y NUMERIC(8, 2),
	sort_order SMALLINT DEFAULT '0' NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_mindmap_nodes PRIMARY KEY (tenant_id, id),
	CONSTRAINT fk_mindmap_nodes_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mindmap_nodes_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mindmap_nodes_tenant_id_parent_id FOREIGN KEY(tenant_id, parent_id) REFERENCES ascend.mindmap_nodes (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mindmap_nodes_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE SET NULL (concept_id),
	CONSTRAINT fk_mindmap_nodes_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_mindmap_nodes_tenant_id_learner_id_subject_id ON ascend.mindmap_nodes (tenant_id, learner_id, subject_id);

CREATE UNIQUE INDEX uq_mindmap_nodes_concept ON ascend.mindmap_nodes (tenant_id, learner_id, concept_id) WHERE concept_id IS NOT NULL;

CREATE TABLE ascend.missions (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	mission_on DATE NOT NULL,
	slot SMALLINT NOT NULL,
	kind VARCHAR(12) NOT NULL,
	subject_id UUID,
	concept_id UUID,
	target SMALLINT NOT NULL,
	progress SMALLINT DEFAULT '0' NOT NULL,
	reasons JSONB NOT NULL,
	completed_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_missions PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_missions_tenant_id_learner_id_mission_on_slot UNIQUE (tenant_id, learner_id, mission_on, slot),
	CONSTRAINT ck_missions_kind CHECK (kind IN ('understand','recall','repair','apply')),
	CONSTRAINT ck_missions_progress CHECK (target BETWEEN 1 AND 20 AND progress BETWEEN 0 AND target),
	CONSTRAINT fk_missions_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_missions_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_missions_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_missions_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.notes (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	subject_id UUID,
	concept_id UUID,
	document_id UUID,
	page_number INTEGER,
	body TEXT NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_notes PRIMARY KEY (tenant_id, id),
	CONSTRAINT fk_notes_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_notes_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE SET NULL (subject_id),
	CONSTRAINT fk_notes_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE SET NULL (concept_id),
	CONSTRAINT fk_notes_tenant_id_document_id FOREIGN KEY(tenant_id, document_id) REFERENCES ascend.documents (tenant_id, id) ON DELETE SET NULL (document_id),
	CONSTRAINT fk_notes_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_notes_tenant_id_learner_id_updated_at ON ascend.notes (tenant_id, learner_id, updated_at);

CREATE TABLE ascend.palace_loci (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	place VARCHAR(24) NOT NULL,
	position SMALLINT NOT NULL,
	concept_id UUID NOT NULL,
	image TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_palace_loci PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_palace_loci_tenant_id_learner_id_place_position UNIQUE (tenant_id, learner_id, place, position),
	CONSTRAINT uq_palace_loci_tenant_id_learner_id_concept_id UNIQUE (tenant_id, learner_id, concept_id),
	CONSTRAINT ck_palace_loci_place CHECK (place IN ('desk','library','computer','whiteboard','clock','calendar','cabinet','window')),
	CONSTRAINT fk_palace_loci_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_palace_loci_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_palace_loci_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.plan_items (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	plan_on DATE NOT NULL,
	start_minute SMALLINT NOT NULL,
	minutes SMALLINT NOT NULL,
	kind VARCHAR(10) NOT NULL,
	subject_id UUID,
	concept_id UUID,
	reasons JSONB NOT NULL,
	status VARCHAR(10) NOT NULL,
	pinned BOOLEAN DEFAULT 'false' NOT NULL,
	completed_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_plan_items PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_plan_items_kind CHECK (kind IN ('learn','review','practice','exam','lab','break')),
	CONSTRAINT ck_plan_items_status CHECK (status IN ('planned','done','skipped')),
	CONSTRAINT ck_plan_items_time CHECK (minutes BETWEEN 5 AND 240 AND start_minute BETWEEN 0 AND 1435),
	CONSTRAINT fk_plan_items_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_plan_items_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_plan_items_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_plan_items_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_plan_items_tenant_id_learner_id_plan_on_start_minute ON ascend.plan_items (tenant_id, learner_id, plan_on, start_minute);

CREATE TABLE ascend.questions (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	subject_id UUID NOT NULL,
	concept_id UUID NOT NULL,
	code VARCHAR(100),
	kind VARCHAR(16) NOT NULL,
	prompt TEXT NOT NULL,
	payload JSONB NOT NULL,
	hint TEXT,
	difficulty SMALLINT NOT NULL,
	expected_seconds SMALLINT NOT NULL,
	purpose VARCHAR(10) NOT NULL,
	status VARCHAR(10) NOT NULL,
	document_id UUID,
	page_number INTEGER,
	author_id UUID,
	synthetic BOOLEAN NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_questions PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_questions_tenant_id_code UNIQUE (tenant_id, code),
	CONSTRAINT ck_questions_kind CHECK (kind IN ('mcq', 'true_false', 'cloze', 'ordering', 'matching', 'short', 'simulation', 'code_trace', 'sql')),
	CONSTRAINT ck_questions_difficulty CHECK (difficulty BETWEEN 1 AND 5),
	CONSTRAINT ck_questions_purpose CHECK (purpose IN ('practice','exam','both')),
	CONSTRAINT ck_questions_status CHECK (status IN ('draft','published','archived')),
	CONSTRAINT fk_questions_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_questions_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_questions_tenant_id_document_id FOREIGN KEY(tenant_id, document_id) REFERENCES ascend.documents (tenant_id, id) ON DELETE SET NULL (document_id),
	CONSTRAINT fk_questions_tenant_id_author_id FOREIGN KEY(tenant_id, author_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE SET NULL (author_id),
	CONSTRAINT fk_questions_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_questions_tenant_id_concept_id_status ON ascend.questions (tenant_id, concept_id, status);

CREATE INDEX ix_questions_tenant_id_subject_id ON ascend.questions (tenant_id, subject_id);

CREATE TABLE ascend.schedule_slots (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	class_id UUID NOT NULL,
	weekday SMALLINT NOT NULL,
	start_minute SMALLINT NOT NULL,
	end_minute SMALLINT NOT NULL,
	room VARCHAR(60) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_schedule_slots PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_schedule_slots_weekday CHECK (weekday BETWEEN 0 AND 6),
	CONSTRAINT ck_schedule_slots_range CHECK (start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute),
	CONSTRAINT fk_schedule_slots_tenant_id_class_id FOREIGN KEY(tenant_id, class_id) REFERENCES ascend.class_groups (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_schedule_slots_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_schedule_slots_tenant_id_weekday ON ascend.schedule_slots (tenant_id, weekday);

CREATE TABLE ascend.study_sessions (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	subject_id UUID NOT NULL,
	concept_id UUID NOT NULL,
	mode VARCHAR(12) NOT NULL,
	goal VARCHAR(300) NOT NULL,
	planned_minutes SMALLINT NOT NULL,
	step VARCHAR(16) NOT NULL,
	status VARCHAR(12) NOT NULL,
	state JSONB NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE NOT NULL,
	resumed_at TIMESTAMP WITH TIME ZONE,
	active_seconds INTEGER DEFAULT '0' NOT NULL,
	finished_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_study_sessions PRIMARY KEY (tenant_id, id),
	CONSTRAINT ck_study_sessions_mode CHECK (mode IN ('focus','explore','revision','exam','relaxed','challenge')),
	CONSTRAINT ck_study_sessions_status CHECK (status IN ('active','paused','completed','abandoned')),
	CONSTRAINT fk_study_sessions_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_study_sessions_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_study_sessions_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_study_sessions_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_study_sessions_tenant_id_learner_id_started_at ON ascend.study_sessions (tenant_id, learner_id, started_at);

CREATE UNIQUE INDEX uq_study_sessions_one_open ON ascend.study_sessions (tenant_id, learner_id) WHERE status IN ('active','paused');

CREATE TABLE ascend.exam_answers (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	attempt_id UUID NOT NULL,
	question_id UUID NOT NULL,
	answer JSONB,
	revision INTEGER NOT NULL,
	saved_at TIMESTAMP WITH TIME ZONE NOT NULL,
	confidence SMALLINT,
	flagged BOOLEAN DEFAULT 'false' NOT NULL,
	result VARCHAR(12),
	points NUMERIC(6, 2),
	feedback JSONB,
	graded_by UUID,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_exam_answers PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_exam_answers_tenant_id_attempt_id_question_id UNIQUE (tenant_id, attempt_id, question_id),
	CONSTRAINT ck_exam_answers_result CHECK (result IS NULL OR result IN ('correct','partial','incorrect','needs_review')),
	CONSTRAINT ck_exam_answers_confidence CHECK (confidence IS NULL OR confidence BETWEEN 1 AND 3),
	CONSTRAINT fk_exam_answers_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_answers_tenant_id_attempt_id FOREIGN KEY(tenant_id, attempt_id) REFERENCES ascend.exam_attempts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_answers_tenant_id_question_id FOREIGN KEY(tenant_id, question_id) REFERENCES ascend.questions (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_answers_tenant_id_graded_by FOREIGN KEY(tenant_id, graded_by) REFERENCES ascend.memberships (tenant_id, id) ON DELETE SET NULL (graded_by),
	CONSTRAINT fk_exam_answers_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_exam_answers_tenant_id_learner_id_question_id ON ascend.exam_answers (tenant_id, learner_id, question_id);

CREATE INDEX ix_exam_answers_tenant_id_result ON ascend.exam_answers (tenant_id, result) WHERE result = 'needs_review';

CREATE TABLE ascend.exam_questions (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	exam_id UUID NOT NULL,
	question_id UUID NOT NULL,
	position SMALLINT NOT NULL,
	points NUMERIC(6, 2) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_exam_questions PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_exam_questions_tenant_id_exam_id_question_id UNIQUE (tenant_id, exam_id, question_id),
	CONSTRAINT uq_exam_questions_tenant_id_exam_id_position UNIQUE (tenant_id, exam_id, position),
	CONSTRAINT ck_exam_questions_points CHECK (points > 0),
	CONSTRAINT fk_exam_questions_tenant_id_exam_id FOREIGN KEY(tenant_id, exam_id) REFERENCES ascend.exams (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_questions_tenant_id_question_id FOREIGN KEY(tenant_id, question_id) REFERENCES ascend.questions (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_exam_questions_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_exam_questions_tenant_id_question_id ON ascend.exam_questions (tenant_id, question_id);

CREATE TABLE ascend.question_solutions (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	answer JSONB NOT NULL,
	explanation TEXT NOT NULL,
	rubric JSONB NOT NULL,
	error_tags JSONB NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_question_solutions PRIMARY KEY (tenant_id, id),
	CONSTRAINT fk_question_solutions_tenant_id_id FOREIGN KEY(tenant_id, id) REFERENCES ascend.questions (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_question_solutions_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE TABLE ascend.recall_attempts (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	question_id UUID NOT NULL,
	concept_id UUID NOT NULL,
	subject_id UUID NOT NULL,
	session_id UUID,
	exam_attempt_id UUID,
	origin VARCHAR(10) NOT NULL,
	answer JSONB NOT NULL,
	result VARCHAR(12),
	score NUMERIC(4, 3),
	confidence SMALLINT,
	response_ms INTEGER,
	difficulty SMALLINT NOT NULL,
	wording_flagged BOOLEAN DEFAULT 'false' NOT NULL,
	feedback JSONB,
	idempotency_key VARCHAR(80) NOT NULL,
	at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_recall_attempts PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_recall_attempts_tenant_id_learner_id_idempotency_key UNIQUE (tenant_id, learner_id, idempotency_key),
	CONSTRAINT ck_recall_attempts_origin CHECK (origin IN ('session','review','practice','exam','lab')),
	CONSTRAINT ck_recall_attempts_result CHECK (result IS NULL OR result IN ('correct','partial','incorrect','needs_review')),
	CONSTRAINT ck_recall_attempts_confidence CHECK (confidence IS NULL OR confidence BETWEEN 1 AND 3),
	CONSTRAINT fk_recall_attempts_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_recall_attempts_tenant_id_question_id FOREIGN KEY(tenant_id, question_id) REFERENCES ascend.questions (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_recall_attempts_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_recall_attempts_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_recall_attempts_tenant_id_session_id FOREIGN KEY(tenant_id, session_id) REFERENCES ascend.study_sessions (tenant_id, id) ON DELETE SET NULL (session_id),
	CONSTRAINT fk_recall_attempts_tenant_id_exam_attempt_id FOREIGN KEY(tenant_id, exam_attempt_id) REFERENCES ascend.exam_attempts (tenant_id, id) ON DELETE SET NULL (exam_attempt_id),
	CONSTRAINT fk_recall_attempts_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_recall_attempts_tenant_id_learner_id_at ON ascend.recall_attempts (tenant_id, learner_id, at);

CREATE INDEX ix_recall_attempts_tenant_id_learner_id_concept_id_at ON ascend.recall_attempts (tenant_id, learner_id, concept_id, at);

CREATE INDEX ix_recall_attempts_tenant_id_learner_id_question_id ON ascend.recall_attempts (tenant_id, learner_id, question_id);

CREATE TABLE ascend.review_items (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	concept_id UUID NOT NULL,
	subject_id UUID NOT NULL,
	step SMALLINT NOT NULL,
	interval_days SMALLINT NOT NULL,
	due_on DATE NOT NULL,
	anchored_on DATE NOT NULL,
	lapses SMALLINT DEFAULT '0' NOT NULL,
	last_reviewed_at TIMESTAMP WITH TIME ZONE,
	last_question_id UUID,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_review_items PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_review_items_tenant_id_learner_id_concept_id UNIQUE (tenant_id, learner_id, concept_id),
	CONSTRAINT ck_review_items_interval CHECK (interval_days BETWEEN 1 AND 365),
	CONSTRAINT ck_review_items_due CHECK (due_on > anchored_on),
	CONSTRAINT fk_review_items_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_review_items_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_review_items_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_review_items_tenant_id_last_question_id FOREIGN KEY(tenant_id, last_question_id) REFERENCES ascend.questions (tenant_id, id) ON DELETE SET NULL (last_question_id),
	CONSTRAINT fk_review_items_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_review_items_tenant_id_learner_id_due_on ON ascend.review_items (tenant_id, learner_id, due_on);

CREATE TABLE ascend.mistakes (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	concept_id UUID NOT NULL,
	subject_id UUID NOT NULL,
	question_id UUID NOT NULL,
	last_attempt_id UUID NOT NULL,
	suspects JSONB NOT NULL,
	confirmed_kind VARCHAR(20),
	status VARCHAR(12) NOT NULL,
	occurrences SMALLINT NOT NULL,
	correct_since SMALLINT DEFAULT '0' NOT NULL,
	learner_note TEXT,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	resolved_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_mistakes PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_mistakes_tenant_id_learner_id_question_id UNIQUE (tenant_id, learner_id, question_id),
	CONSTRAINT ck_mistakes_status CHECK (status IN ('suspected','confirmed','resolved')),
	CONSTRAINT ck_mistakes_confirmed_kind CHECK (confirmed_kind IS NULL OR confirmed_kind IN ('forgetting', 'confusion', 'misunderstanding', 'application', 'phrasing', 'recurrence', 'prerequisite', 'interpretation')),
	CONSTRAINT ck_mistakes_confirm CHECK (status = 'suspected' OR confirmed_kind IS NOT NULL OR status = 'resolved'),
	CONSTRAINT fk_mistakes_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mistakes_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mistakes_tenant_id_subject_id FOREIGN KEY(tenant_id, subject_id) REFERENCES ascend.subjects (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mistakes_tenant_id_question_id FOREIGN KEY(tenant_id, question_id) REFERENCES ascend.questions (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mistakes_tenant_id_last_attempt_id FOREIGN KEY(tenant_id, last_attempt_id) REFERENCES ascend.recall_attempts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_mistakes_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_mistakes_tenant_id_learner_id_status ON ascend.mistakes (tenant_id, learner_id, status);

CREATE TABLE ascend.review_logs (
	tenant_id UUID NOT NULL,
	id UUID NOT NULL,
	learner_id UUID NOT NULL,
	item_id UUID NOT NULL,
	concept_id UUID NOT NULL,
	attempt_id UUID NOT NULL,
	grade VARCHAR(6) NOT NULL,
	step_before SMALLINT NOT NULL,
	step_after SMALLINT NOT NULL,
	interval_days SMALLINT NOT NULL,
	due_on DATE NOT NULL,
	reasons JSONB NOT NULL,
	at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_review_logs PRIMARY KEY (tenant_id, id),
	CONSTRAINT uq_review_logs_tenant_id_attempt_id UNIQUE (tenant_id, attempt_id),
	CONSTRAINT ck_review_logs_grade CHECK (grade IN ('again','hard','good','easy')),
	CONSTRAINT fk_review_logs_tenant_id_learner_id FOREIGN KEY(tenant_id, learner_id) REFERENCES ascend.memberships (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_review_logs_tenant_id_item_id FOREIGN KEY(tenant_id, item_id) REFERENCES ascend.review_items (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_review_logs_tenant_id_concept_id FOREIGN KEY(tenant_id, concept_id) REFERENCES ascend.concepts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_review_logs_tenant_id_attempt_id FOREIGN KEY(tenant_id, attempt_id) REFERENCES ascend.recall_attempts (tenant_id, id) ON DELETE CASCADE,
	CONSTRAINT fk_review_logs_tenant_id FOREIGN KEY(tenant_id) REFERENCES ascend.tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_review_logs_tenant_id_learner_id_at ON ascend.review_logs (tenant_id, learner_id, at);
