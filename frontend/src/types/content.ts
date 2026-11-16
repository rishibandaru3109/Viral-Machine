export type NicheId = "horror" | "drama" | "brainrot" | "facts";

export type NicheOption = {
  id: NicheId;
  label: string;
  subtitle: string;
  icon: string;
  color: string;
  borderColor: string;
  bgColor: string;
};

export type VisualMode =
  | "background_footage"
  | "ai_visuals"
  | "hybrid"
  | "auto"
  | "stickman_animation"
  | "blocky_animation";

export type FootageClipInfo = {
  filename: string;
  path: string;
  category: string;
  duration: number;
  width: number;
  height: number;
  aspect_ratio: string;
  fps: number;
  has_audio: boolean;
  file_size: number;
  is_valid: boolean;
  error?: string;
};

export type FootageCategoryInfo = {
  id: string;
  label: string;
  icon: string;
  description: string;
  recommended_niches: string[];
  clip_count: number;
  total_duration: number;
  has_sufficient_footage: boolean;
  folder_path: string;
  clips: FootageClipInfo[];
};

export type FootageStatusResponse = {
  categories: FootageCategoryInfo[];
  niche_defaults: Record<string, string[]>;
  total_clips: number;
  total_duration: number;
  library_path: string;
};

export type Scene = {
  scene: number;
  narration: string;
};

export type ContentDraft = {
  id: string;
  niche: string;
  niche_label?: string;
  idea: string;
  duration: number;
  style: string;
  title: string;
  hook: string;
  scenes: Scene[];
  cta: string;
  caption: string;
  hashtags: string[];
  visual_mode?: VisualMode;
  footage_category?: string;
  created_at?: string;
  engine?: string;
};

export type GenerateRequest = {
  niche: string;
  idea: string;
  duration: number;
  style: string;
};

export type SaveRequest = {
  content: ContentDraft;
};

export type LibraryResponse = {
  items: ContentDraft[];
  total: number;
};

export type ToastType = "success" | "error" | "info" | "warning";

export type Toast = {
  id: string;
  type: ToastType;
  title: string;
  message?: string;
};

export type VoiceOption = {
  id: string;
  name: string;
  edge_voice: string;
  gender: string;
  accent: string;
  niche_recommendation: string;
  description: string;
};

export type ExportedVideo = {
  id: string;
  video_id?: string;
  script_id?: string;
  title: string;
  niche?: string;
  duration: number;
  duration_seconds?: number;
  duration_formatted?: string;
  duration_compliant?: boolean | null;
  file_size: number;
  file_size_mb?: number;
  resolution?: string;
  fps?: number;
  video_path: string;
  filename?: string;
  url?: string;
  voice?: string;
  voice_name?: string;
  visual_mode?: string;
  category?: string;
  status?: string;
  footage_used?: boolean;
  footage_category?: string;
  created_at: string;
  qc_score?: number;
  staged_id?: string | null;
  missing_file?: boolean;
};

export type ProviderQuotaInfo = {
  requests_per_minute_limit?: number;
  requests_per_day_limit?: number;
  requests_today: number;
  requests_current_minute: number;
  total_cost_inr: number;
  can_request: boolean;
  last_request_time?: string;
  last_error?: string;
};

export type ProviderInfo = {
  id: string;
  name: string;
  description: string;
  capabilities: string[];
  tier: string;
  priority: number;
  auth_type: string;
  is_configured: boolean;
  health: string;
  quota: ProviderQuotaInfo;
  cost_policy: string;
  model?: string;
  has_key?: boolean;
  subscription_note?: string;
};

export type SystemProvidersStatus = {
  total_providers: number;
  spending_policy: string;
  total_cost_inr: number;
  providers: ProviderInfo[];
  active_routes: Record<string, string>;
};

export type QueueJob = {
  id: string;
  job_id: string;
  title: string;
  niche: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled";
  stage: string;
  progress: number;
  message: string;
  error?: string | null;
  retries: number;
  max_retries: number;
  script_data: ContentDraft;
  voice_id?: string;
  style?: string;
  include_music: boolean;
  resolution_preset: string;
  visual_mode?: VisualMode;
  footage_category?: string;
  video_record?: ExportedVideo | null;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
  execution_time_seconds?: number | null;
};

export type QueueSummary = {
  queue_counts: {
    pending: number;
    running: number;
    completed: number;
    failed: number;
    cancelled: number;
    total: number;
  };
  concurrency_limit: number;
  is_busy: boolean;
};

export type ProductionAnalytics = {
  production: {
    total_videos_created: number;
    output_by_niche: Record<string, number>;
    average_generation_time_seconds: number;
    success_rate_percentage: number;
  };
  queue: {
    pending: number;
    running: number;
    completed: number;
    failed: number;
    total_jobs: number;
  };
  providers: {
    usage: Record<string, number>;
    fallback_rate_percentage: number;
    strict_zero_cost_enforced: boolean;
    total_cost_inr: number;
    active_routes: Record<string, string>;
  };
  storage: {
    total_bytes: number;
    audio_bytes: number;
    images_bytes: number;
    videos_bytes: number;
  };
};
