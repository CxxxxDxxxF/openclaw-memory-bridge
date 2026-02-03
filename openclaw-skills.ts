/**
 * OpenClaw Skill: Memory Bridge Integration
 * 
 * This skill allows OpenClaw agents to save memories to and retrieve context from
 * the FastAPI Memory Bridge Service.
 * 
 * Usage in OpenClaw:
 * - Save memory: await skills.saveMemory.save({ narrative: "User decided on..." })
 * - Chat with memory: await skills.memoryChat.chat({ message: "What did we decide?" })
 */

import { Skill, SkillContext } from '@openclaw/core';
import axios, { AxiosInstance, AxiosError } from 'axios';

// Configuration interface
interface MemoryBridgeConfig {
  baseUrl: string;
  apiKey: string;
  agentId: string;
  sessionId: string;
  defaultTier?: 'FAST' | 'DEEP';
}

// Request/Response types
interface SaveMemoryRequest {
  narrative: string;
}

interface SaveMemoryResponse {
  success: boolean;
  triplesExtracted: number;
  totalTokens: number;
  message: string;
}

interface GetContextResponse {
  context: string;
  tokenCount: number;
  rawTriplesCount: number;
  dailySummariesCount: number;
  weeklySummariesCount: number;
}

interface ChatRequest {
  message: string;
  tier?: 'FAST' | 'DEEP';
  systemPrompt?: string;
  maxTokens?: number;
  temperature?: number;
}

interface ChatResponse {
  response: string;
  tierUsed: string;
  modelUsed: string;
  tokensUsed: number;
  tokensSaved: number;
  compressionRatio: number;
}

/**
 * Memory Bridge Client
 * Handles HTTP communication with the FastAPI service
 */
class MemoryBridgeClient {
  private client: AxiosInstance;
  private config: MemoryBridgeConfig;

  constructor(config: MemoryBridgeConfig) {
    this.config = config;
    this.client = axios.create({
      baseURL: config.baseUrl,
      headers: {
        'Authorization': `Bearer ${config.apiKey}`,
        'Content-Type': 'application/json',
      },
      timeout: 60000, // 60s timeout for LLM calls
    });

    // Add response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        if (error.response) {
          console.error(`❌ Memory Bridge Error: ${error.response.status} - ${error.response.data}`);
        } else if (error.request) {
          console.error('❌ Memory Bridge Error: No response received');
        } else {
          console.error('❌ Memory Bridge Error:', error.message);
        }
        return Promise.reject(error);
      }
    );
  }

  /**
   * Save a memory by ingesting narrative text
   */
  async saveMemory(narrative: string): Promise<SaveMemoryResponse> {
    const response = await this.client.post('/ingest', {
      agent_id: this.config.agentId,
      session_id: this.config.sessionId,
      narrative,
    });

    return {
      success: response.data.success,
      triplesExtracted: response.data.triples_extracted,
      totalTokens: response.data.total_tokens,
      message: response.data.message,
    };
  }

  /**
   * Get compressed context for the session
   */
  async getContext(maxTokens?: number): Promise<GetContextResponse> {
    const params = maxTokens ? { max_tokens: maxTokens } : {};
    const response = await this.client.get(
      `/context/${this.config.agentId}`,
      {
        params: {
          ...params,
          session_id: this.config.sessionId,
        },
      }
    );

    return {
      context: response.data.context,
      tokenCount: response.data.token_count,
      rawTriplesCount: response.data.raw_triples_count,
      dailySummariesCount: response.data.daily_summaries_count,
      weeklySummariesCount: response.data.weekly_summaries_count,
    };
  }

  /**
   * Send a chat message with automatic memory context injection
   */
  async chat(request: ChatRequest): Promise<ChatResponse> {
    const response = await this.client.post('/chat', {
      agent_id: this.config.agentId,
      session_id: this.config.sessionId,
      message: request.message,
      tier: request.tier || this.config.defaultTier || 'FAST',
      system_prompt: request.systemPrompt,
      max_tokens: request.maxTokens,
      temperature: request.temperature,
    });

    return {
      response: response.data.response,
      tierUsed: response.data.tier_used,
      modelUsed: response.data.model_used,
      tokensUsed: response.data.tokens_used,
      tokensSaved: response.data.tokens_saved,
      compressionRatio: response.data.compression_ratio,
    };
  }

  /**
   * Clear all memories for this session (session dump)
   */
  async clearMemory(): Promise<boolean> {
    const response = await this.client.delete(`/memory/${this.config.agentId}`, {
      params: {
        session_id: this.config.sessionId,
      },
    });

    return response.data.success;
  }

  /**
   * Get memory statistics
   */
  async getStats(): Promise<any> {
    const response = await this.client.get(`/stats/${this.config.agentId}`, {
      params: {
        session_id: this.config.sessionId,
      },
    });

    return response.data;
  }
}

/**
 * Skill: Save Memory
 * Allows OpenClaw agents to save conversation context
 */
export const saveMemory: Skill<SaveMemoryRequest, SaveMemoryResponse> = {
  name: 'saveMemory',
  description: 'Save a memory/narrative to the compressed memory store',
  parameters: {
    type: 'object',
    properties: {
      narrative: {
        type: 'string',
        description: 'The conversation text or narrative to extract facts from',
      },
    },
    required: ['narrative'],
  },

  async execute(request: SaveMemoryRequest, context: SkillContext): Promise<SaveMemoryResponse> {
    // Get configuration from context or environment
    const config: MemoryBridgeConfig = {
      baseUrl: context.config?.memoryBridgeUrl || process.env.MEMORY_BRIDGE_URL || 'http://localhost:8000',
      apiKey: context.config?.memoryBridgeApiKey || process.env.MEMORY_BRIDGE_API_KEY || 'dev-key-change-in-production',
      agentId: context.config?.agentId || 'openclaw-agent',
      sessionId: context.sessionId || 'default-session',
    };

    const client = new MemoryBridgeClient(config);
    
    try {
      const result = await client.saveMemory(request.narrative);
      context.log(`💾 Memory saved: ${result.triplesExtracted} triples extracted`);
      return result;
    } catch (error) {
      context.log('❌ Failed to save memory:', error);
      throw error;
    }
  },
};

/**
 * Skill: Memory Chat
 * Chat with automatic memory-aware context injection
 */
export const memoryChat: Skill<ChatRequest, ChatResponse> = {
  name: 'memoryChat',
  description: 'Send a chat message with automatic memory context via OpenRouter',
  parameters: {
    type: 'object',
    properties: {
      message: {
        type: 'string',
        description: 'The user message to send',
      },
      tier: {
        type: 'string',
        enum: ['FAST', 'DEEP'],
        description: 'Model tier to use (FAST=Mistral 7B, DEEP=DeepSeek R1)',
      },
      systemPrompt: {
        type: 'string',
        description: 'Additional system prompt content',
      },
      maxTokens: {
        type: 'number',
        description: 'Maximum tokens in response',
      },
      temperature: {
        type: 'number',
        description: 'Sampling temperature (0-2)',
      },
    },
    required: ['message'],
  },

  async execute(request: ChatRequest, context: SkillContext): Promise<ChatResponse> {
    const config: MemoryBridgeConfig = {
      baseUrl: context.config?.memoryBridgeUrl || process.env.MEMORY_BRIDGE_URL || 'http://localhost:8000',
      apiKey: context.config?.memoryBridgeApiKey || process.env.MEMORY_BRIDGE_API_KEY || 'dev-key-change-in-production',
      agentId: context.config?.agentId || 'openclaw-agent',
      sessionId: context.sessionId || 'default-session',
      defaultTier: context.config?.defaultTier || 'FAST',
    };

    const client = new MemoryBridgeClient(config);
    
    try {
      const result = await client.chat(request);
      context.log(
        `💬 Chat complete: ${result.tierUsed} tier, ` +
        `${result.tokensUsed} tokens used, ` +
        `${result.compressionRatio * 100}% compression`
      );
      return result;
    } catch (error) {
      context.log('❌ Chat failed:', error);
      throw error;
    }
  },
};

/**
 * Skill: Get Memory Context
 * Retrieve compressed context for system prompts
 */
export const getMemoryContext: Skill<{ maxTokens?: number }, GetContextResponse> = {
  name: 'getMemoryContext',
  description: 'Get compressed memory context for injection into prompts',
  parameters: {
    type: 'object',
    properties: {
      maxTokens: {
        type: 'number',
        description: 'Maximum tokens to return',
      },
    },
  },

  async execute(request: { maxTokens?: number }, context: SkillContext): Promise<GetContextResponse> {
    const config: MemoryBridgeConfig = {
      baseUrl: context.config?.memoryBridgeUrl || process.env.MEMORY_BRIDGE_URL || 'http://localhost:8000',
      apiKey: context.config?.memoryBridgeApiKey || process.env.MEMORY_BRIDGE_API_KEY || 'dev-key-change-in-production',
      agentId: context.config?.agentId || 'openclaw-agent',
      sessionId: context.sessionId || 'default-session',
    };

    const client = new MemoryBridgeClient(config);
    
    try {
      const result = await client.getContext(request.maxTokens);
      context.log(`📚 Context retrieved: ${result.tokenCount} tokens`);
      return result;
    } catch (error) {
      context.log('❌ Failed to get context:', error);
      throw error;
    }
  },
};

/**
 * Skill: Clear Memory (Session Dump)
 * Clear all memories for the current session
 */
export const clearMemory: Skill<{}, { success: boolean; message: string }> = {
  name: 'clearMemory',
  description: 'Clear all memories for the current session (session dump)',
  parameters: {
    type: 'object',
    properties: {},
  },

  async execute(_request: {}, context: SkillContext): Promise<{ success: boolean; message: string }> {
    const config: MemoryBridgeConfig = {
      baseUrl: context.config?.memoryBridgeUrl || process.env.MEMORY_BRIDGE_URL || 'http://localhost:8000',
      apiKey: context.config?.memoryBridgeApiKey || process.env.MEMORY_BRIDGE_API_KEY || 'dev-key-change-in-production',
      agentId: context.config?.agentId || 'openclaw-agent',
      sessionId: context.sessionId || 'default-session',
    };

    const client = new MemoryBridgeClient(config);
    
    try {
      const success = await client.clearMemory();
      const message = success 
        ? 'Memory cleared successfully' 
        : 'Failed to clear memory';
      context.log(`🗑️ ${message}`);
      return { success, message };
    } catch (error) {
      context.log('❌ Failed to clear memory:', error);
      throw error;
    }
  },
};

/**
 * Export all skills as a bundle
 */
export const memoryBridgeSkills = {
  saveMemory,
  memoryChat,
  getMemoryContext,
  clearMemory,
};

export default memoryBridgeSkills;
