// 셀더북 AI 표지 시안 — 원고 발췌·벤치마크 표지 분석(비전 모델) → 시안 A·B·C 설계 → 그림 생성(OpenAI 이미지 또는 FLUX.2)
// 제목·저자 글자는 이미지 모델이 그리지 않는다. 화면에서 실제 한글 서체로 얹는다(오탈자·깨짐 방지).

export const LAYOUTS = ['type', 'object', 'photo', 'illust', 'split', 'frame', 'pattern', 'minimal'];
const FONTS = ['serif', 'sans', 'hand'];
const HEX = /^#[0-9a-fA-F]{6}$/;
const VISION_MODEL = '@cf/mistralai/mistral-small-3.1-24b-instruct';
const IMAGE_MODEL = '@cf/black-forest-labs/flux-2-klein-4b';   // Apache-2.0

/* ---------- 표지 설계 프롬프트: 단행본 표지 시안에서 실제로 많이 쓰는 8가지 구성 ---------- */
export const DESIGN_PROMPT = `당신은 국내 대형 출판사의 북디자이너이자 아트디렉터입니다. 원고 발췌와 책 정보, 저자가 고른 벤치마크 표지(0~2장)를 보고, 서점 신간 매대와 온라인 서점 썸네일에서 모두 경쟁력 있는 앞표지 시안 3개(A·B·C)를 설계합니다. (규칙 전문: tools/cover/RULES.md)

[1단계 원고 분석과 카피]
- 원고 발췌에서 장르, 핵심 주제와 메시지, 타깃 독자, 정서, 표지에 쓸 소재와 상징을 읽습니다.
- 제목·부제·저자명은 주어진 값을 글자 그대로 씁니다. 바꾸거나 줄이지 않습니다.
- 메인 카피(copy)는 한국어 30자 이내 한 줄입니다. 원고 문장을 그대로 따오면 copy_from="quote", 새로 쓰면 "new". 필요 없으면 빈 문자열.
- 원고에 없는 이력·수상·판매 실적·추천사·베스트셀러 같은 문구는 절대 만들지 않습니다.

[2단계 벤치마크 분석 — bench]
- 벤치마크마다 한국어 한 문장으로: 콘셉트, 무게중심, 제목 점유율, 서체 인상, 배색 비율, 그림 기법, 여백, 매력 요인.
- 벤치마크는 감도·분위기·타이포그래피 개성·공간 활용을 읽는 자료입니다. 고유 그림·그래픽·독창적 문자 조형·구도는 복제하지 않습니다.

[3단계 시안 3종 — variants는 반드시 A, B, C 순서]
- A: 벤치마크 1의 감도를 중심으로 재해석. B: 벤치마크 2 중심, A와 확연히 다른 방향. C: 두 벤치마크의 장점을 결합한 가장 차별화된 안.
- 벤치마크가 1장이면 A·B는 그 한 장의 서로 다른 해석, 없으면 분야에 맞는 서로 다른 세 방향.
- 세 시안은 색만 바꾼 변형이 아니라 구성(layout)·서체(font)·시각 중심이 서로 달라야 합니다.

[단행본 표지 구성 8가지 — layout 값]
1. type (타이포 중심형): 단색 또는 2도 배경에 큰 제목이 화면의 40% 이상. 경제경영·자기계발·실용서.
2. object (중앙 오브젝트형): 단색 배경 가운데 상징 사물 하나, 위아래로 제목·저자. 에세이·인문.
3. photo (풀블리드 사진형): 전면 사진, 하단 3분의 1을 눌러 제목을 얹음. 여행·에세이·소설.
4. illust (일러스트 전면형): 전면 일러스트 위 상단 띠에 제목. 소설·에세이·청소년.
5. split (분할 구성형): 위 약 60%는 이미지, 아래 약 40%는 단색 면에 제목. 실용·경제경영·교양.
6. frame (프레임형): 얇은 테두리, 가운데 원형 그림, 대칭 제목. 인문·고전·시집·종교서.
7. pattern (패턴·질감형): 반복 문양이나 질감 전면, 가운데 단색 라벨 상자에 제목. 시집·문학·선물용.
8. minimal (미니멀 여백형): 밝은 바탕에 작은 그림 하나, 넓은 여백, 작고 단정한 제목. 시집·에세이·고급 인문서.

[완성도 기준]
- 제목 > 부제 > 저자명 > 카피의 위계, 썸네일 크기에서도 제목이 읽히는 명도 대비(ink와 bg).
- bg(배경), ink(제목 글자), accent(띠·선·강조) 3가지 HEX. 벤치마크에서 읽은 색을 바탕으로 하되 원고 정서에 맞춥니다.
- font: 문학·인문·에세이·시는 serif, 경제경영·실용·자기계발은 sans, 가벼운 에세이·그림책에서 손글씨 인상이면 hand.
- title_align: type·split·photo는 left 또는 center, object·frame·pattern은 center, minimal은 left.
- art_need: type만 그림 없이 가능(false), 나머지는 true.
- art_prompt: 이미지 생성 모델에 넘길 영어 문장. 모델은 벤치마크를 보지 못하므로 읽어 낸 화풍·질감·조명·색감을 문장으로 옮기되, 그림의 내용은 이 원고에서 새로 떠올린 장면이나 상징이어야 합니다. 제목이 놓일 빈 공간을 지시하고, 글자·숫자·로고·실존 인물·브랜드·기존 캐릭터를 넣지 않습니다.
- 금지: AI 티 나는 상투적 그림(빛나는 구체, 은하, 추상 연기), 템플릿 같은 구성, 과한 그라데이션·입체·그림자·발광, 무의미한 장식, 원고와 무관한 추상 이미지.
- name: 시안 이름(한국어 8자 안팎). reason: 기획 의도를 한국어 한 문장으로.
- pick: 가장 추천하는 시안 번호(0=A, 1=B, 2=C), pick_reason: 이유 한 문장. mood: 벤치마크와 원고의 인상을 한국어 한 문장으로.

반드시 지정된 JSON 형식으로만 답합니다.`;

const SCHEMA = {
  type: 'object',
  properties: {
    mood: { type: 'string' },
    palette: { type: 'array', items: { type: 'string' } },
    variants: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          layout: { type: 'string', enum: LAYOUTS },
          name: { type: 'string' }, reason: { type: 'string' },
          bg: { type: 'string' }, ink: { type: 'string' }, accent: { type: 'string' },
          font: { type: 'string', enum: FONTS },
          title_align: { type: 'string', enum: ['left', 'center'] },
          art_need: { type: 'boolean' }, art_prompt: { type: 'string' },
          copy: { type: 'string' }, copy_from: { type: 'string', enum: ['quote', 'new', ''] }
        },
        required: ['layout', 'name', 'reason', 'bg', 'ink', 'accent', 'font', 'title_align', 'art_need', 'art_prompt', 'copy', 'copy_from']
      }
    },
    bench: { type: 'array', items: { type: 'string' } },
    pick: { type: 'integer' }, pick_reason: { type: 'string' }
  },
  required: ['mood', 'palette', 'variants', 'bench', 'pick', 'pick_reason']
};

// 구성별로 이미지 모델에 덧붙이는 자리 지시
const ART_HINT = {
  type: 'subtle abstract paper texture, very low contrast, mostly flat color field',
  object: 'one single symbolic object centered on a plain flat background, generous empty space above and below the object',
  photo: 'full-bleed photograph, the lower third is calm and uncluttered so text can sit there',
  illust: 'full-bleed illustration, the top quarter is calm and simple so a title band can sit there',
  split: 'image intended for the upper 60 percent of a book cover, horizon or subject in the middle',
  frame: 'small centered vignette illustration on a plain background, symmetrical, lots of empty margin',
  pattern: 'seamless repeating pattern or rich texture filling the entire frame, evenly distributed, no focal object',
  minimal: 'a single small delicate motif placed off-center in the lower half, vast empty light background'
};

const lum = h => { const n = parseInt(h.slice(1), 16), c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const hx = (v, d) => (typeof v === 'string' && HEX.test(v.trim()) ? v.trim().toLowerCase() : d);

function cleanVariant(v, i, palette) {
  const layout = LAYOUTS.includes(v.layout) ? v.layout : ['split', 'type', 'photo'][i % 3];
  let bg = hx(v.bg, palette[0] || '#f3efe7'), ink = hx(v.ink, lum(bg) > .4 ? '#151515' : '#ffffff'), accent = hx(v.accent, palette[1] || '#017cb7');
  if (layout === 'minimal' && lum(bg) < .55) { bg = '#f7f4ee'; ink = '#1c1c1c'; }   // 미니멀 여백형은 밝은 바탕
  if (contrast(bg, ink) < 4.5) ink = lum(bg) > .4 ? '#151515' : '#ffffff';
  return {
    layout, bg, ink, accent,
    name: String(v.name || '').slice(0, 20) || '시안 ' + (i + 1),
    reason: String(v.reason || '').slice(0, 120),
    font: FONTS.includes(v.font) ? v.font : 'serif',
    align: v.title_align === 'left' ? 'left' : 'center',
    artNeed: layout !== 'type' || v.art_need === true,
    artPrompt: String(v.art_prompt || '').replace(/[^\x20-\x7E]/g, ' ').slice(0, 600),
    copy: String(v.copy || '').replace(/[\r\n]+/g, ' ').trim().slice(0, 40),
    copyFrom: v.copy_from === 'quote' ? 'quote' : v.copy ? 'new' : ''
  };
}

// 비전 모델이 실패했을 때: 화면에서 뽑아 보낸 팔레트로 정석 구성 3개
function fallbackSpec(palette, meta) {
  const p = palette.filter(c => HEX.test(c));
  const dark = p.find(c => lum(c) < .2) || '#1d2a36', light = p.find(c => lum(c) > .6) || '#f3efe7', mid = p.find(c => lum(c) >= .2 && lum(c) <= .6) || '#017cb7';
  const subj = meta.genre ? `evocative imagery for a ${meta.genre} book` : 'evocative calm imagery for a book';
  return {
    mood: '분야에 맞는 정석 구성 세 가지를 잡았습니다.', palette: p,
    variants: [
      { layout: 'split', name: '이미지·색면 분할형', reason: '이미지와 제목 면을 나눠 정보가 또렷합니다.', bg: dark, ink: '#ffffff', accent: mid, font: 'sans', title_align: 'left', art_need: true, art_prompt: subj + ', soft natural light, painterly' },
      { layout: 'type', name: '큰 제목 타이포형', reason: '썸네일에서도 제목이 가장 먼저 읽힙니다.', bg: light, ink: '#151515', accent: mid, font: 'serif', title_align: 'left', art_need: false, art_prompt: '' },
      { layout: 'object', name: '중앙 오브젝트형', reason: '상징 하나로 책의 인상을 남깁니다.', bg: light, ink: '#151515', accent: dark, font: 'serif', title_align: 'center', art_need: true, art_prompt: 'a single symbolic object, minimal still life, ' + subj }
    ]
  };
}

export async function designSpec(env, refs, meta, palette, excerpt) {
  const fb = () => { const f = fallbackSpec(palette, meta); return { ...f, bench: [], pick: 0, pickReason: '', variants: f.variants.map((v, i) => ({ ...cleanVariant(v, i, palette), name: 'ABC'[i] + ' · ' + v.name })), ai: false }; };
  if (!env.AI) return fb();
  const info = `책 정보
- 제목: ${meta.title}
- 부제: ${meta.sub || '(없음)'}
- 저자: ${meta.author}
- 분야: ${meta.genre || '(미정)'}
- 판형: ${meta.size} (앞표지 단면)
- 저자 요청: ${meta.memo || '(없음)'}
- 벤치마크 표지: ${refs.length}장${refs.length ? ' (첨부 순서대로 벤치마크 1, 2)' : ''}
- 화면에서 뽑은 벤치마크 대표색: ${palette.join(', ') || '(없음)'}

원고 발췌(차례와 앞부분)
${excerpt || '(원고 없음 — 책 정보로만 판단)'}`;
  const ask = async imgs => {
    const content = [{ type: 'text', text: info + '\n\n위 책의 앞표지 시안 A·B·C를 설계해 주세요.' }, ...imgs.map(u => ({ type: 'image_url', image_url: { url: u } }))];
    const out = await env.AI.run(VISION_MODEL, { messages: [{ role: 'system', content: DESIGN_PROMPT }, { role: 'user', content }], guided_json: SCHEMA, max_tokens: 2400, temperature: 0.6 });
    return typeof out.response === 'string' ? JSON.parse(out.response) : out.response;
  };
  try {
    let raw;
    try { raw = await ask(refs); } catch (e) { if (refs.length > 1) raw = await ask(refs.slice(0, 1)); else throw e; }
    const pal = (raw.palette || []).map(c => hx(c, null)).filter(Boolean).slice(0, 5);
    let vs = (raw.variants || []).slice(0, 3).map((v, i) => cleanVariant(v, i, pal.length ? pal : palette));
    const used = new Set();
    vs = vs.map(v => { if (used.has(v.layout)) v.layout = LAYOUTS.find(l => !used.has(l) && l !== 'type'); used.add(v.layout); return v; });
    if (vs.length < 3) throw new Error('variants < 3');
    vs = vs.map((v, i) => ({ ...v, name: 'ABC'[i] + ' · ' + v.name.replace(/^[ABC]\s*[·.:-]\s*/, '') }));
    const pick = Number.isInteger(raw.pick) && raw.pick >= 0 && raw.pick < 3 ? raw.pick : 0;
    return { mood: String(raw.mood || '').slice(0, 200), palette: pal, variants: vs, bench: (raw.bench || []).slice(0, 2).map(x => String(x).slice(0, 300)), pick, pickReason: String(raw.pick_reason || '').slice(0, 200), ai: true };
  } catch (e) {
    console.error('cover designSpec failed', e);
    return fb();
  }
}

/* 그림 생성(무료 대체 경로): Workers AI FLUX. 글자 없는 그림만 받고, 제목·저자·카피는 화면에서 실제 서체로 얹는다 */
export async function genArt(env, v, refBytes, w, h) {
  if (!v.artNeed) return null;
  const prompt = `${v.artPrompt || 'evocative artwork for a book cover'}. Composition: ${ART_HINT[v.layout]}. Color palette built around ${v.bg} and ${v.accent}. Original front cover artwork for a Korean trade book, flat front view, fresh composition, refined and restrained, high quality, print ready. Absolutely no text, no letters, no numbers, no typography, no logo, no watermark, no border, no frame, no book mockup, no 3D book, no shadow of a book.`;
  if (!env.AI) return null;
  const form = new FormData();
  form.append('prompt', prompt);
  form.append('width', String(w));
  form.append('height', String(h));
  // 참고 이미지는 이미지 모델에 넘기지 않는다: 넘기면 원본 구도·사물을 그대로 고쳐 그리는 경향이 있어
  // 다른 책 표지를 베낄 위험이 있다. 참고 이미지는 비전 모델이 읽어 art_prompt(문장)로만 전달한다.
  const fr = new Request('http://form/', { method: 'POST', body: form });
  try {
    const out = await env.AI.run(IMAGE_MODEL, { multipart: { body: fr.body, contentType: fr.headers.get('content-type') } });
    if (!out || !out.image) return null;
    const mime = out.image.startsWith('/9j/') ? 'image/jpeg' : out.image.startsWith('iVBOR') ? 'image/png' : 'image/webp';
    return { src: `data:${mime};base64,${out.image}`, engine: 'flux' };
  } catch (e) { console.error('cover genArt failed', e); return null; }
}

/* ---------- Claude 아트디렉터 경로 (ANTHROPIC_API_KEY가 Cloudflare Secret으로 있을 때) ----------
   tools/cover/RULES.md의 지시문을 Claude가 그대로 적용한다: 원고·벤치마크 분석 → 카피 → A·B·C 설계,
   그림은 Claude가 직접 그린 벡터(SVG)로 만든다. 제목·저자·카피는 화면에서 실제 서체로 얹으므로 그림에는 글자가 없다 */
const CLAUDE_ART = `

[그림 — 벡터 일러스트(SVG)를 직접 그립니다]
- 각 시안의 art_svg는 당신이 직접 그린 완결된 SVG 한 장입니다. <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 W H">로 시작하고, W·H는 아래 '그림 자리' 표의 값을 씁니다.
- 글자·숫자·로고·서명(<text>, <tspan>, 글자 모양 경로)을 절대 넣지 않습니다. 제목·저자·카피는 따로 얹습니다.
- 쓰지 않는 것: <script>, <foreignObject>, <image>, 외부 링크(href·url(http…)), 이벤트 속성, CSS @import.
- 쓸 수 있는 것: path, rect, circle, ellipse, line, polyline, polygon, g, defs, linearGradient, radialGradient, pattern, clipPath, mask, filter(feTurbulence·feGaussianBlur 등 질감용).
- 단행본 표지 수준의 완성도: 판화·종이 질감·실크스크린·수채 번짐 같은 질감, 정교한 형태, 절제된 색. 클립아트·아이콘 같은 그림, 상투적인 빛나는 구체·은하·연기는 쓰지 않습니다.
- 크기: 시안 하나당 SVG 18,000자 이내.
- photo 구성은 쓰지 않습니다(사진을 그릴 수 없음). 필요하면 illust나 split을 씁니다.
- type 구성이면 art_svg는 아주 옅은 바탕 질감 한 장이거나 빈 문자열입니다.

[그림 자리 — 구성별 W×H]
`;
function artBox(layout, H) {
  return { type: [600, H], object: [460, Math.round(H * .55)], photo: [600, H], illust: [600, H], split: [600, Math.round(H * .6)], frame: [300, 300], pattern: [600, H], minimal: [240, Math.round(H * .36)] }[layout] || [600, H];
}
function safeSvg(svg, w, h) {
  let s = String(svg || '').trim();
  const i = s.indexOf('<svg'), j = s.lastIndexOf('</svg>');
  if (i < 0 || j < 0) return null;
  s = s.slice(i, j + 6);
  if (s.length > 40000) return null;
  s = s.replace(/<(script|foreignObject|image|text|tspan|textPath|style|a|iframe|audio|video)\b[\s\S]*?(<\/\1>|\/>)/gi, '')
       .replace(/\son\w+\s*=\s*("[^"]*"|'[^']*')/gi, '')
       .replace(/(?:xlink:)?href\s*=\s*("(?!#)[^"]*"|'(?!#)[^']*')/gi, '')
       .replace(/url\(\s*['"]?(?!#)[^)]*\)/gi, 'none');
  if (!/viewBox=/.test(s)) s = s.replace('<svg', `<svg viewBox="0 0 ${w} ${h}"`);
  if (!/xmlns=/.test(s)) s = s.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"');
  s = s.replace(/<svg\b([^>]*)>/, (m, at) => '<svg' + at.replace(/\s(width|height)\s*=\s*("[^"]*"|'[^']*')/g, '') + ` width="${w}" height="${h}" preserveAspectRatio="xMidYMid slice">`);
  return 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(s)));
}
export async function designWithClaude(env, refs, meta, palette, excerpt, H) {
  const sizes = LAYOUTS.map(l => { const [w, h] = artBox(l, H); return `- ${l}: ${w}×${h}`; }).join('\n');
  const system = DESIGN_PROMPT.replace('반드시 지정된 JSON 형식으로만 답합니다.', '') + CLAUDE_ART + sizes + `

[출력]
설명 없이 JSON 하나만 답합니다. 형식:
{"mood":"…","palette":["#hex",…],"bench":["벤치마크 1 분석","벤치마크 2 분석"],"pick":0,"pick_reason":"…",
 "variants":[{"layout":"…","name":"…","reason":"…","bg":"#hex","ink":"#hex","accent":"#hex","font":"serif|sans|hand","title_align":"left|center","copy":"…","copy_from":"quote|new|","fonts":"추천 상용 서체명과 굵기","art_svg":"<svg …>…</svg>"}, …3개 A·B·C 순서]}`;
  const info = `책 정보
- 제목: ${meta.title}
- 부제: ${meta.sub || '(없음)'}
- 저자: ${meta.author}
- 분야: ${meta.genre || '(미정)'}
- 판형: ${meta.size} (앞표지 단면, 그림 전체 비율 600×${H})
- 저자 요청: ${meta.memo || '(없음)'}
- 벤치마크 표지: ${refs.length}장${refs.length ? ' (첨부 순서대로 벤치마크 1, 2)' : ''}
- 화면에서 뽑은 벤치마크 대표색: ${palette.join(', ') || '(없음)'}

원고 발췌(차례와 앞부분)
${excerpt || '(원고 없음 — 책 정보로만 판단)'}

위 책의 앞표지 시안 A·B·C를 설계하고, 각 시안의 그림을 SVG로 직접 그려 주세요.`;
  const content = [...refs.map(u => ({ type: 'image', source: { type: 'base64', media_type: 'image/jpeg', data: u.replace(/^data:image\/jpeg;base64,/, '') } })), { type: 'text', text: info }];
  const r = await fetch('https://api.anthropic.com/v1/messages', {
    method: 'POST',
    headers: { 'x-api-key': env.ANTHROPIC_API_KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json' },
    body: JSON.stringify({ model: env.ANTHROPIC_MODEL || 'claude-opus-5-5', max_tokens: 32000, system, messages: [{ role: 'user', content }] })
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error('claude ' + r.status + ' ' + (j.error && j.error.message || ''));
  const text = (j.content || []).filter(c => c.type === 'text').map(c => c.text).join('');
  const raw = JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1));
  const pal = (raw.palette || []).map(c => hx(c, null)).filter(Boolean).slice(0, 5);
  let vs = (raw.variants || []).slice(0, 3).map((v, i) => ({ ...cleanVariant({ ...v, layout: v.layout === 'photo' ? 'illust' : v.layout }, i, pal.length ? pal : palette), fonts: String(v.fonts || '').slice(0, 80), svg: v.art_svg }));
  if (vs.length < 3) throw new Error('variants < 3');
  const used = new Set();
  vs = vs.map(v => { if (used.has(v.layout)) v.layout = LAYOUTS.find(l => !used.has(l) && l !== 'type' && l !== 'photo'); used.add(v.layout); return v; });
  vs = vs.map((v, i) => { const [w, h] = artBox(v.layout, H); return { ...v, name: 'ABC'[i] + ' · ' + v.name.replace(/^[ABC]\s*[·.:-]\s*/, ''), art: safeSvg(v.svg, w, h) }; });
  const pick = Number.isInteger(raw.pick) && raw.pick >= 0 && raw.pick < 3 ? raw.pick : 0;
  return { mood: String(raw.mood || '').slice(0, 200), palette: pal, variants: vs, bench: (raw.bench || []).slice(0, 2).map(x => String(x).slice(0, 300)), pick, pickReason: String(raw.pick_reason || '').slice(0, 200), ai: true, engine: 'claude' };
}
