-- Frozen schema as of revision 0006 (pg_dump --schema-only of a database built by the original
-- revisions 0001-0006). Revisions used to call Base.metadata.create_all() on the *live* models, so
-- a fresh database and an upgraded one only matched by accident. {TEXT_DIM} / {VISUAL_DIM} are
-- substituted from settings: an embedding-model swap is a config change plus a fresh database.

CREATE TABLE public.dataset_queries (
    id uuid NOT NULL,
    dataset_id uuid NOT NULL,
    dataset_video_id uuid NOT NULL,
    external_id character varying(256) NOT NULL,
    split character varying(16) NOT NULL,
    text text NOT NULL,
    modality character varying(16),
    relevant jsonb NOT NULL,
    meta jsonb DEFAULT '{}'::jsonb NOT NULL
);

CREATE TABLE public.dataset_videos (
    id uuid NOT NULL,
    dataset_id uuid NOT NULL,
    external_id character varying(256) NOT NULL,
    split character varying(16) NOT NULL,
    duration_s double precision,
    source_url character varying(1024),
    status character varying(16) DEFAULT 'pending'::character varying NOT NULL,
    video_id uuid,
    meta jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.datasets (
    id uuid NOT NULL,
    name character varying(64) NOT NULL,
    version character varying(64) DEFAULT ''::character varying NOT NULL,
    description text DEFAULT ''::text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.embeddings (
    id uuid NOT NULL,
    video_id uuid NOT NULL,
    segment_id uuid,
    chunk_id uuid,
    kind character varying(16) NOT NULL,
    model_key character varying(128) NOT NULL,
    start_s double precision NOT NULL,
    end_s double precision NOT NULL,
    embedding public.vector NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.experiment_results (
    id uuid NOT NULL,
    experiment_id uuid NOT NULL,
    dataset_query_id uuid,
    query_key character varying(256) NOT NULL,
    metrics jsonb DEFAULT '{}'::jsonb NOT NULL,
    lanes jsonb DEFAULT '{}'::jsonb NOT NULL,
    hits jsonb DEFAULT '[]'::jsonb NOT NULL,
    latency_ms double precision
);

CREATE TABLE public.experiments (
    id uuid NOT NULL,
    name character varying(128) NOT NULL,
    dataset_id uuid,
    split character varying(16),
    subset jsonb DEFAULT '{}'::jsonb NOT NULL,
    config jsonb DEFAULT '{}'::jsonb NOT NULL,
    code_sha character varying(64),
    model_versions jsonb DEFAULT '{}'::jsonb NOT NULL,
    metrics jsonb DEFAULT '{}'::jsonb NOT NULL,
    by_group jsonb DEFAULT '{}'::jsonb NOT NULL,
    n_queries integer DEFAULT 0 NOT NULL,
    status character varying(16) DEFAULT 'running'::character varying NOT NULL,
    started_at timestamp with time zone DEFAULT now() NOT NULL,
    finished_at timestamp with time zone
);

CREATE TABLE public.frames (
    id uuid NOT NULL,
    video_id uuid NOT NULL,
    segment_id uuid NOT NULL,
    t_s double precision NOT NULL,
    image_key character varying(1024) NOT NULL,
    visual_embedding public.vector({VISUAL_DIM}),
    visual_model character varying(128),
    ocr_text text DEFAULT ''::text NOT NULL,
    caption text DEFAULT ''::text NOT NULL,
    ocr_boxes jsonb,
    phash character varying(32),
    tags jsonb
);

CREATE TABLE public.index_versions (
    id uuid NOT NULL,
    kind character varying(16) NOT NULL,
    model_key character varying(128) NOT NULL,
    dim integer,
    status character varying(16) DEFAULT 'ready'::character varying NOT NULL,
    index_name character varying(128),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.jobs (
    id uuid NOT NULL,
    type character varying(64) NOT NULL,
    queue character varying(16) DEFAULT 'cpu'::character varying NOT NULL,
    payload jsonb DEFAULT '{}'::jsonb NOT NULL,
    idempotency_key character varying(256) NOT NULL,
    status character varying(16) DEFAULT 'queued'::character varying NOT NULL,
    priority integer DEFAULT 0 NOT NULL,
    attempts integer DEFAULT 0 NOT NULL,
    max_attempts integer DEFAULT 3 NOT NULL,
    run_after timestamp with time zone DEFAULT now() NOT NULL,
    locked_by character varying(128),
    locked_at timestamp with time zone,
    heartbeat_at timestamp with time zone,
    last_error text,
    video_id uuid,
    started_at timestamp with time zone,
    finished_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.metric_samples (
    id bigint NOT NULL,
    name character varying(64) NOT NULL,
    value double precision NOT NULL,
    source character varying(128),
    ts timestamp with time zone DEFAULT now() NOT NULL
);

CREATE SEQUENCE public.metric_samples_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.metric_samples_id_seq OWNED BY public.metric_samples.id;

CREATE TABLE public.segments (
    id uuid NOT NULL,
    video_id uuid NOT NULL,
    chunk_id uuid NOT NULL,
    index integer NOT NULL,
    start_s double precision NOT NULL,
    end_s double precision NOT NULL,
    text text DEFAULT ''::text NOT NULL,
    context_text text DEFAULT ''::text NOT NULL,
    ocr_text text DEFAULT ''::text NOT NULL,
    text_embedding public.vector({TEXT_DIM}),
    caption_text text DEFAULT ''::text NOT NULL,
    caption_embedding public.vector({TEXT_DIM}),
    embedding_model character varying(128),
    ocr_model character varying(128),
    keyframe_key character varying(1024),
    text_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english'::regconfig, text)) STORED,
    ocr_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple'::regconfig, ocr_text)) STORED
);

CREATE TABLE public.topics (
    id uuid NOT NULL,
    video_id uuid NOT NULL,
    index integer NOT NULL,
    start_s double precision NOT NULL,
    end_s double precision NOT NULL,
    label character varying(256) NOT NULL,
    keyphrases jsonb,
    embedding public.vector({TEXT_DIM}),
    source character varying(16) DEFAULT 'extractive'::character varying NOT NULL
);

CREATE TABLE public.training_examples (
    id uuid NOT NULL,
    experiment_id uuid NOT NULL,
    dataset_query_id uuid NOT NULL,
    positive_segment_id uuid,
    negative_segment_id uuid NOT NULL,
    rank integer NOT NULL,
    score double precision,
    kind character varying(16) DEFAULT 'hard'::character varying NOT NULL,
    lanes jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.utterances (
    id uuid NOT NULL,
    video_id uuid NOT NULL,
    chunk_id uuid NOT NULL,
    start_s double precision NOT NULL,
    end_s double precision NOT NULL,
    text text NOT NULL,
    words jsonb
);

CREATE TABLE public.video_chunks (
    id uuid NOT NULL,
    video_id uuid NOT NULL,
    index integer NOT NULL,
    start_s double precision NOT NULL,
    end_s double precision NOT NULL,
    status character varying(16) DEFAULT 'pending'::character varying NOT NULL,
    stage character varying(32),
    attempts integer DEFAULT 0 NOT NULL,
    error text,
    asr_model character varying(128),
    extracted_at timestamp with time zone,
    transcribed_at timestamp with time zone,
    embedded_at timestamp with time zone,
    ocr_at timestamp with time zone,
    captioned_at timestamp with time zone,
    temporal_at timestamp with time zone,
    done_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.videos (
    id uuid NOT NULL,
    title character varying(512) NOT NULL,
    original_key character varying(1024) NOT NULL,
    web_key character varying(1024),
    poster_key character varying(1024),
    content_type character varying(128),
    size_bytes bigint,
    duration_s double precision,
    width integer,
    height integer,
    fps double precision,
    codec character varying(64),
    status character varying(32) DEFAULT 'uploading'::character varying NOT NULL,
    error text,
    chunk_count integer DEFAULT 0 NOT NULL,
    source character varying(32) DEFAULT 'upload'::character varying NOT NULL,
    priority_band integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    upload_completed_at timestamp with time zone,
    processing_started_at timestamp with time zone,
    first_searchable_at timestamp with time zone,
    completed_at timestamp with time zone
);

ALTER TABLE ONLY public.metric_samples ALTER COLUMN id SET DEFAULT nextval('public.metric_samples_id_seq'::regclass);

ALTER TABLE ONLY public.dataset_queries
    ADD CONSTRAINT dataset_queries_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.dataset_videos
    ADD CONSTRAINT dataset_videos_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.datasets
    ADD CONSTRAINT datasets_name_key UNIQUE (name);

ALTER TABLE ONLY public.datasets
    ADD CONSTRAINT datasets_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.embeddings
    ADD CONSTRAINT embeddings_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.experiment_results
    ADD CONSTRAINT experiment_results_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.experiments
    ADD CONSTRAINT experiments_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.frames
    ADD CONSTRAINT frames_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.index_versions
    ADD CONSTRAINT index_versions_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.jobs
    ADD CONSTRAINT jobs_idempotency_key_key UNIQUE (idempotency_key);

ALTER TABLE ONLY public.jobs
    ADD CONSTRAINT jobs_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.metric_samples
    ADD CONSTRAINT metric_samples_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.segments
    ADD CONSTRAINT segments_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.topics
    ADD CONSTRAINT topics_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.training_examples
    ADD CONSTRAINT training_examples_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.video_chunks
    ADD CONSTRAINT uq_chunk_video_index UNIQUE (video_id, index);

ALTER TABLE ONLY public.dataset_queries
    ADD CONSTRAINT uq_dataset_query UNIQUE (dataset_id, external_id);

ALTER TABLE ONLY public.dataset_videos
    ADD CONSTRAINT uq_dataset_video UNIQUE (dataset_id, external_id);

ALTER TABLE ONLY public.index_versions
    ADD CONSTRAINT uq_index_version UNIQUE (kind, model_key);

ALTER TABLE ONLY public.utterances
    ADD CONSTRAINT utterances_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.video_chunks
    ADD CONSTRAINT video_chunks_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.videos
    ADD CONSTRAINT videos_pkey PRIMARY KEY (id);

CREATE INDEX ix_dataset_queries_dataset_video_id ON public.dataset_queries USING btree (dataset_video_id);

CREATE INDEX ix_dataset_queries_split ON public.dataset_queries USING btree (dataset_id, split);

CREATE INDEX ix_dataset_videos_dataset_id ON public.dataset_videos USING btree (dataset_id);

CREATE INDEX ix_dataset_videos_video_id ON public.dataset_videos USING btree (video_id);

CREATE INDEX ix_embeddings_chunk_id ON public.embeddings USING btree (chunk_id);

CREATE INDEX ix_embeddings_kind_model_video ON public.embeddings USING btree (kind, model_key, video_id);

CREATE INDEX ix_embeddings_segment ON public.embeddings USING btree (segment_id);

CREATE INDEX ix_experiment_results_experiment_id ON public.experiment_results USING btree (experiment_id);

CREATE INDEX ix_experiments_name ON public.experiments USING btree (name);

CREATE INDEX ix_frames_segment_id ON public.frames USING btree (segment_id);

CREATE INDEX ix_frames_video_t ON public.frames USING btree (video_id, t_s);

CREATE INDEX ix_frames_visual_embedding ON public.frames USING hnsw (visual_embedding public.vector_cosine_ops);

CREATE INDEX ix_jobs_pickup ON public.jobs USING btree (status, queue, run_after, priority, created_at);

CREATE INDEX ix_jobs_video ON public.jobs USING btree (video_id);

CREATE INDEX ix_metric_samples_name_ts ON public.metric_samples USING btree (name, ts);

CREATE INDEX ix_segments_caption_embedding ON public.segments USING hnsw (caption_embedding public.vector_cosine_ops);

CREATE INDEX ix_segments_chunk_id ON public.segments USING btree (chunk_id);

CREATE INDEX ix_segments_ocr_trgm ON public.segments USING gin (ocr_text public.gin_trgm_ops);

CREATE INDEX ix_segments_ocr_tsv ON public.segments USING gin (ocr_tsv);

CREATE INDEX ix_segments_text_embedding ON public.segments USING hnsw (text_embedding public.vector_cosine_ops);

CREATE INDEX ix_segments_text_tsv ON public.segments USING gin (text_tsv);

CREATE INDEX ix_segments_video_start ON public.segments USING btree (video_id, start_s);

CREATE INDEX ix_topics_video_id ON public.topics USING btree (video_id);

CREATE INDEX ix_training_examples_dataset_query_id ON public.training_examples USING btree (dataset_query_id);

CREATE INDEX ix_training_examples_experiment_id ON public.training_examples USING btree (experiment_id);

CREATE INDEX ix_utterances_chunk_id ON public.utterances USING btree (chunk_id);

CREATE INDEX ix_utterances_video_start ON public.utterances USING btree (video_id, start_s);

CREATE INDEX ix_video_chunks_video_id ON public.video_chunks USING btree (video_id);

ALTER TABLE ONLY public.dataset_queries
    ADD CONSTRAINT dataset_queries_dataset_id_fkey FOREIGN KEY (dataset_id) REFERENCES public.datasets(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.dataset_queries
    ADD CONSTRAINT dataset_queries_dataset_video_id_fkey FOREIGN KEY (dataset_video_id) REFERENCES public.dataset_videos(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.dataset_videos
    ADD CONSTRAINT dataset_videos_dataset_id_fkey FOREIGN KEY (dataset_id) REFERENCES public.datasets(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.dataset_videos
    ADD CONSTRAINT dataset_videos_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE SET NULL;

ALTER TABLE ONLY public.embeddings
    ADD CONSTRAINT embeddings_chunk_id_fkey FOREIGN KEY (chunk_id) REFERENCES public.video_chunks(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.embeddings
    ADD CONSTRAINT embeddings_segment_id_fkey FOREIGN KEY (segment_id) REFERENCES public.segments(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.embeddings
    ADD CONSTRAINT embeddings_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.experiment_results
    ADD CONSTRAINT experiment_results_dataset_query_id_fkey FOREIGN KEY (dataset_query_id) REFERENCES public.dataset_queries(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.experiment_results
    ADD CONSTRAINT experiment_results_experiment_id_fkey FOREIGN KEY (experiment_id) REFERENCES public.experiments(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.experiments
    ADD CONSTRAINT experiments_dataset_id_fkey FOREIGN KEY (dataset_id) REFERENCES public.datasets(id) ON DELETE SET NULL;

ALTER TABLE ONLY public.frames
    ADD CONSTRAINT frames_segment_id_fkey FOREIGN KEY (segment_id) REFERENCES public.segments(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.frames
    ADD CONSTRAINT frames_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.jobs
    ADD CONSTRAINT jobs_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.segments
    ADD CONSTRAINT segments_chunk_id_fkey FOREIGN KEY (chunk_id) REFERENCES public.video_chunks(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.segments
    ADD CONSTRAINT segments_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.topics
    ADD CONSTRAINT topics_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.training_examples
    ADD CONSTRAINT training_examples_dataset_query_id_fkey FOREIGN KEY (dataset_query_id) REFERENCES public.dataset_queries(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.training_examples
    ADD CONSTRAINT training_examples_experiment_id_fkey FOREIGN KEY (experiment_id) REFERENCES public.experiments(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.training_examples
    ADD CONSTRAINT training_examples_negative_segment_id_fkey FOREIGN KEY (negative_segment_id) REFERENCES public.segments(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.training_examples
    ADD CONSTRAINT training_examples_positive_segment_id_fkey FOREIGN KEY (positive_segment_id) REFERENCES public.segments(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.utterances
    ADD CONSTRAINT utterances_chunk_id_fkey FOREIGN KEY (chunk_id) REFERENCES public.video_chunks(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.utterances
    ADD CONSTRAINT utterances_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.video_chunks
    ADD CONSTRAINT video_chunks_video_id_fkey FOREIGN KEY (video_id) REFERENCES public.videos(id) ON DELETE CASCADE;

