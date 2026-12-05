import { api } from "@/lib/api";

export interface ActionItem {
  action: string;
  rationale: string;
  confidence_score: number; // 0..1
  estimated_impact: string;
}

export interface ProjectionInsight {
  topic: string;
  summary: string;
  strengths: string[];
  weaknesses: string[];
  points_of_concern: string[];
  opportunities: string[];
  actions: ActionItem[];
}

export const aiApi = {
  generateProjection: (topicId: string) => api.post<ProjectionInsight>(`/ai/projections/${topicId}`, {}),
};
