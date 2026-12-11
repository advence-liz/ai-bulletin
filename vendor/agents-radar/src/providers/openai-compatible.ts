/**
 * Base class for OpenAI-compatible providers.
 *
 * Shared by OpenAI, GitHub Copilot, and OpenRouter providers.
 */

import OpenAI from "openai";
import type { LlmProvider } from "./types.ts";

export interface ModelUsage {
  prompt_tokens: number; completion_tokens: number; total_tokens: number;
  prompt_cache_hit_tokens: number | null; prompt_cache_miss_tokens: number | null;
}
export interface ModelReply { content: string; model: string | null; usage: ModelUsage | null }
/** Rejected content, with measured metadata retained and no response body or credentials. */
export class ModelResponseError extends Error {
  constructor(message: string, readonly model: string | null, readonly usage: ModelUsage | null) { super(message); }
}

export abstract class OpenAICompatibleProvider implements LlmProvider {
  abstract readonly name: string;
  protected readonly client: OpenAI;
  protected readonly model: string;

  constructor(opts: { apiKey?: string; baseURL?: string; model: string }) {
    this.model = opts.model;
    this.client = new OpenAI({
      apiKey: opts.apiKey,
      baseURL: opts.baseURL,
      timeout: 90_000,
      maxRetries: 0,
    });
  }

  async call(prompt: string, maxTokens: number): Promise<string> {
    return (await this.callWithUsage(prompt, maxTokens)).content;
  }

  async callWithUsage(prompt: string, maxTokens: number, jsonMode = false): Promise<ModelReply> {
    const response = await this.client.chat.completions.create({
      model: this.model,
      max_tokens: maxTokens,
      messages: [{ role: "user", content: prompt }],
      ...(jsonMode ? { response_format: { type: 'json_object' as const } } : {}),
    });
    const raw = response.usage as unknown as Record<string, unknown> | undefined;
    const integer = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
    let usage: ModelUsage | null = null;
    if (raw && integer(raw.prompt_tokens) && integer(raw.completion_tokens) && integer(raw.total_tokens) &&
        raw.prompt_tokens + raw.completion_tokens === raw.total_tokens) {
      const hit = integer(raw.prompt_cache_hit_tokens) ? raw.prompt_cache_hit_tokens : null;
      const miss = integer(raw.prompt_cache_miss_tokens) ? raw.prompt_cache_miss_tokens : null;
      const coherent = (hit === null || hit <= raw.prompt_tokens) && (miss === null || miss <= raw.prompt_tokens) &&
        (hit === null || miss === null || hit + miss === raw.prompt_tokens);
      usage = { prompt_tokens: raw.prompt_tokens, completion_tokens: raw.completion_tokens, total_tokens: raw.total_tokens,
        prompt_cache_hit_tokens: coherent ? hit : null, prompt_cache_miss_tokens: coherent ? miss : null };
    }
    const model = typeof response.model === 'string' ? response.model : null;
    if (response.choices[0]?.finish_reason !== 'stop') throw new ModelResponseError('Incomplete model response', model, usage);
    const text = response.choices[0]?.message?.content;
    if (!text) throw new ModelResponseError(`Unexpected empty response from ${this.name}`, model, usage);
    return { content: text, model, usage };
  }
}
