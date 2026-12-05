import { api } from "@/lib/api";
import type { ToolCall } from "./chat-store";

export interface ChatRequest {
  message: string;
  history: { role: "user" | "assistant"; text: string }[];
}

export interface ChatResponse {
  reply: string;
  tool_calls: ToolCall[];
}

export const chatApi = {
  send: (data: ChatRequest) => api.post<ChatResponse>("/ai/chat", data),
};
