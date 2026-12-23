let cachedModels = null;
let cachedAt = 0;

function extractVersionScore(id) {
  const m = id.match(/gemini-(\d+(?:\.\d+)?)/i);
  return m ? parseFloat(m[1]) : 0;
}

async function discoverModels(apiKey) {
  const now = Date.now();
  if (cachedModels && now - cachedAt < 10 * 60 * 1000) {
    return cachedModels;
  }

  const fallback = [
    'gemini-3.5-flash-lite',
    'gemini-3.5-flash-lite-preview',
    'gemini-2.5-flash-lite',
    'gemini-3.8-flash',
    'gemini-3.8-flash-preview',
    'gemini-2.5-flash',
    'gemini-3-flash-preview',
  ];

  try {
    const res = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models?pageSize=100&key=${encodeURIComponent(apiKey)}`
    );
    if (!res.ok) return fallback;
    const data = await res.json();
    const excludeRe = /embedding|imagen|veo|tts|audio|live|vision|aqa|robotics|computer-use|deep-research|learnlm|gemma|pro/i;

    const list = (data.models || [])
      .filter((m) => (m.supportedGenerationMethods || []).includes('generateContent'))
      .map((m) => String(m.name || '').replace(/^models\//, ''))
      .filter((id) => /^gemini-/i.test(id) && /flash/i.test(id) && !excludeRe.test(id));

    if (!list.length) return fallback;

    const scoreModel = (id) => {
      const low = id.toLowerCase();
      const ver = extractVersionScore(low);
      let score = ver * 10;
      if (low.includes('flash-lite') || low.includes('lite')) score += 1000;
      else score += 500;
      if (low.includes('exp') || low.includes('thinking')) score -= 20;
      if (/^gemini-3(?:\.0)?-flash(?:-preview)?$/.test(low)) score -= 120;
      return score;
    };

    const unique = [...new Set(list)].sort((a, b) => scoreModel(b) - scoreModel(a));
    cachedModels = unique.slice(0, 8);
    cachedAt = now;
    return cachedModels;
  } catch {
    return fallback;
  }
}

export default {
  async fetch(request, env) {
    const corsHeaders = {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Content-Type': 'application/json; charset=utf-8',
    };

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    const apiKey = (env.GEMINI_API_KEY || '').trim();

    if (request.method === 'GET') {
      const detectedModels = apiKey ? await discoverModels(apiKey) : [];
      return new Response(
        JSON.stringify({
          ok: true,
          service: 'zapzisa-ai-proxy',
          hasKey: Boolean(apiKey),
          detectedModels,
          message: apiKey
            ? '관리자 Gemini API 중계 서버가 정상 작동 중입니다.'
            : 'GEMINI_API_KEY 환경변수가 아직 설정되지 않았습니다.',
        }),
        { status: 200, headers: corsHeaders }
      );
    }

    if (request.method !== 'POST') {
      return new Response(JSON.stringify({ ok: false, error: 'POST 요청만 지원합니다.' }), {
        status: 405,
        headers: corsHeaders,
      });
    }

    if (!apiKey) {
      return new Response(
        JSON.stringify({
          ok: false,
          error: 'Cloudflare Worker 설정(Variables and Secrets)에 GEMINI_API_KEY를 등록해 주세요.',
        }),
        { status: 500, headers: corsHeaders }
      );
    }

    let body;
    try {
      body = await request.json();
    } catch {
      return new Response(JSON.stringify({ ok: false, error: '잘못된 JSON 요청입니다.' }), {
        status: 400,
        headers: corsHeaders,
      });
    }

    const payload = body?.payload || body;
    const useGoogleSearch = body?.useGoogleSearch !== false;
    const models = await discoverModels(apiKey);

    let lastError = 'Gemini 응답 생성에 실패했습니다.';
    let lastStatus = 502;
    const tried = [];

    for (const model of models) {
      const modes = useGoogleSearch ? [true, false] : [false];
      let modelNotFound = false;

      for (const grounded of modes) {
        if (modelNotFound) break;
        try {
          const reqBody = grounded
            ? { ...payload, tools: [{ google_search: {} }] }
            : payload;

          const res = await fetch(
            `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(apiKey)}`,
            {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(reqBody),
            }
          );

          const data = await res.json().catch(() => ({}));

          if (!res.ok) {
            lastStatus = res.status;
            lastError = data?.error?.message || `HTTP ${res.status}`;
            tried.push(`${model}(${grounded ? 'search' : 'plain'}):${res.status}`);
            if (res.status === 404) modelNotFound = true;
            continue;
          }

          const cand = data?.candidates?.[0] || {};
          const parts = cand?.content?.parts || [];
          const text = parts.map((p) => p.text || '').join('').trim();
          const webSources = (cand?.groundingMetadata?.groundingChunks || [])
            .map((c) => c?.web)
            .filter((w) => w && w.uri)
            .slice(0, 6);

          if (text) {
            return new Response(
              JSON.stringify({
                ok: true,
                text,
                grounded: grounded && webSources.length > 0,
                webSources,
                model,
              }),
              { status: 200, headers: corsHeaders }
            );
          }
        } catch (err) {
          lastError = err?.message || '중계 네트워크 오류';
          tried.push(`${model}:err`);
        }
      }
    }

    return new Response(
      JSON.stringify({
        ok: false,
        error: `${lastError} [시도: ${tried.slice(0, 6).join(', ')}]`,
      }),
      { status: lastStatus, headers: corsHeaders }
    );
  },
};
