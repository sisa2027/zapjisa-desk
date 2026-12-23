// zapzisa-worker (Gemini AI + Google Docs 2-way sync)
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

function extractGoogleDocId(raw) {
  const s = String(raw || '').trim();
  const m = s.match(/\/document\/d\/([a-zA-Z0-9_-]{15,})/);
  if (m) return m[1];
  if (/^[a-zA-Z0-9_-]{20,}$/.test(s)) return s;
  return '';
}

async function handleGoogleDocFetch(reqUrl, corsHeaders) {
  const rawTarget = reqUrl.searchParams.get('url') || reqUrl.searchParams.get('docId') || '';
  const docId = extractGoogleDocId(rawTarget);
  if (!docId) {
    return new Response(
      JSON.stringify({ ok: false, error: '올바른 구글 독스 URL 또는 문서 ID가 필요합니다.' }),
      { status: 400, headers: corsHeaders }
    );
  }

  const exportUrl = `https://docs.google.com/document/d/${docId}/export?format=txt`;
  try {
    const res = await fetch(exportUrl, {
      redirect: 'follow',
      headers: { 'User-Agent': 'Mozilla/5.0' },
    });
    const text = await res.text();
    const ct = (res.headers.get('content-type') || '').toLowerCase();

    if (!res.ok || ct.includes('text/html') || /^\s*<!doctype html/i.test(text) || /accounts\.google\.com/i.test(res.url || '')) {
      return new Response(
        JSON.stringify({
          ok: false,
          needShare: true,
          error: '구글 독스 공유 설정이 비공개입니다. 문서 우측 상단 [공유]에서 "링크가 있는 모든 사용자(뷰어 또는 편집자)"로 변경해 주세요.',
        }),
        { status: 403, headers: corsHeaders }
      );
    }

    return new Response(
      JSON.stringify({
        ok: true,
        docId,
        text: text.replace(/^\uFEFF/, ''),
        fetchedAt: new Date().toISOString(),
      }),
      { status: 200, headers: corsHeaders }
    );
  } catch (err) {
    return new Response(
      JSON.stringify({ ok: false, error: `구글 독스 불러오기 실패: ${err?.message || '네트워크 오류'}` }),
      { status: 502, headers: corsHeaders }
    );
  }
}


async function handleGoogleDocEdit(request, env, corsHeaders) {
  let body;
  try {
    body = await request.json();
  } catch {
    return new Response(JSON.stringify({ ok: false, error: '잘못된 JSON 요청입니다.' }), { status: 400, headers: corsHeaders });
  }
  const webhookUrl = String(body?.webhookUrl || env.DOC_SYNC_WEBHOOK_URL || '').trim();
  if (!webhookUrl || !/^https:\/\/script\.google\.com\/macros\/s\//i.test(webhookUrl)) {
    return new Response(
      JSON.stringify({ ok: false, needWebhook: true, error: '구글 Apps Script 웹 앱 URL이 설정되지 않았습니다.' }),
      { status: 400, headers: corsHeaders }
    );
  }
  try {
    const res = await fetch(webhookUrl, {
      method: 'POST',
      redirect: 'follow',
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      body: JSON.stringify({
        action: body.action || '',
        topic: body.topic || '',
        rawLine: body.rawLine || '',
        line: body.line || '',
      }),
    });
    const txt = await res.text();
    const ct = (res.headers.get('content-type') || '').toLowerCase();
    if (/accounts\.google\.com/i.test(res.url || '') || (ct.includes('text/html') && /<!doctype html|<html/i.test(txt))) {
      return new Response(
        JSON.stringify({
          ok: false,
          needAuth: true,
          error: 'Apps Script 웹 앱이 로그인을 요구합니다. 배포 설정에서 [액세스 권한이 있는 사용자]를 "모든 사용자"로 변경해 새 배포해 주세요.'
        }),
        { status: 403, headers: corsHeaders }
      );
    }
    let parsed = {};
    try { parsed = JSON.parse(txt); } catch { parsed = { ok: res.ok, raw: txt.slice(0, 200) }; }
    return new Response(JSON.stringify({ ok: Boolean(parsed.ok !== false && res.ok), ...parsed }), {
      status: res.ok ? 200 : 502,
      headers: corsHeaders,
    });
  } catch (err) {
    return new Response(
      JSON.stringify({ ok: false, error: `구글 독스 수정 중계 실패: ${err?.message || '네트워크 오류'}` }),
      { status: 502, headers: corsHeaders }
    );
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

    const reqUrl = new URL(request.url);

    // 1) 구글 독스 회의록 텍스트 실시간 중계: GET /doc?url=...
    if (request.method === 'GET' && reqUrl.pathname.replace(/\/+$/, '') === '/doc') {
      return handleGoogleDocFetch(reqUrl, corsHeaders);
    }

    // 1-2) 구글 독스 회의록 양방향 수정 중계 (주제 추가 / × 삭제): POST /doc-edit
    if (request.method === 'POST' && reqUrl.pathname.replace(/\/+$/, '') === '/doc-edit') {
      return handleGoogleDocEdit(request, env, corsHeaders);
    }

    const apiKey = (env.GEMINI_API_KEY || '').trim();

    if (request.method === 'GET') {
      const detectedModels = apiKey ? await discoverModels(apiKey) : [];
      return new Response(
        JSON.stringify({
          ok: true,
          service: 'zapzisa-ai-proxy',
          hasKey: Boolean(apiKey),
          supportsDocSync: true,
          supportsDocEdit: true,
          detectedModels,
          message: apiKey
            ? '관리자 Gemini API · 회의록 연동 중계 서버가 정상 작동 중입니다.'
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
