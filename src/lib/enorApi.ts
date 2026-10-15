// Client for the EnorAI public API (server/). In dev, calls are relative and
// proxied to the backend by Vite (see vite.config.ts); in production set
// VITE_API_BASE to the deployed API origin.

export const API_BASE: string = (import.meta as any).env?.VITE_API_BASE ?? '';

export interface ApiResult {
  status: number;
  body: unknown;
}

// The example request each interactive endpoint sends when you press "Try It"
// (mirrors the documented examples).
const EXAMPLES: Record<string, { method: 'GET' | 'POST'; payload?: unknown }> = {
  '/v1/health': { method: 'GET' },
  '/v1/inbound/tokenize': {
    method: 'POST',
    payload: {
      input_text: 'Patient Tendai Moyo, ID 63-123456A73, phone 0772 123 456, presents with a fever of 39.2C.',
      fhir_context: 'Patient/p-28491',
    },
  },
  '/v1/outbound/validate': {
    method: 'POST',
    payload: {
      llm_output: 'Recommend 500mg Amoxicillin TID for 14 days.',
      clinical_threshold: 0.8,
    },
  },
};

export async function runEndpoint(endpoint: string, apiKey: string): Promise<ApiResult> {
  const spec = EXAMPLES[endpoint] ?? { method: 'POST' as const, payload: {} };
  try {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      method: spec.method,
      headers: {
        Authorization: `Bearer ${apiKey}`,
        ...(spec.method === 'POST' ? { 'Content-Type': 'application/json' } : {}),
      },
      body: spec.method === 'POST' ? JSON.stringify(spec.payload) : undefined,
    });
    let body: unknown;
    try {
      body = await res.json();
    } catch {
      body = { error: 'invalid_response', message: 'The API returned a non-JSON response.' };
    }
    return { status: res.status, body };
  } catch {
    return {
      status: 0,
      body: {
        error: 'network_error',
        message:
          'Could not reach the EnorAI API. Is the backend running? (server/ on http://localhost:8090)',
      },
    };
  }
}
