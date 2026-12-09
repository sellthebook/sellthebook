// 셀더북 AI 표지 시안 — 참고 이미지 분석(비전 모델) → 시안 3종 설계 → 배경 아트 생성(FLUX.2)
// 제목·저자 글자는 이미지 모델이 그리지 않는다. 화면에서 실제 한글 서체로 얹는다(오탈자·깨짐 방지).

export const LAYOUTS = ['type', 'object', 'photo', 'illust', 'split', 'frame', 'pattern', 'minimal'];
const FONTS = ['serif', 'sans', 'hand'];
const HEX = /^#[0-9a-fA-F]{6}$/;
const VISION_MODEL = '@cf/mistralai/mistral-small-3.1-24b-instruct';
const IMAGE_MODEL = '@cf/black-forest-labs/flux-2-klein-4b';   // Apache-2.0

/* ---------- 표지 설계 프롬프트: 단행본 표지 시안에서 실제로 많이 쓰는 8가지 구성 ---------- */
export const DESIGN_PROMPT = `당신은 한국 단행본 출판사의 표지 아트디렉터입니다. 저자가 "이런 느낌이면 좋겠다"며 보낸 참고 이미지와 책 정보를 보고, 서점 매대와 온라인 서점 썸네일에서 모두 잘 읽히는 표지 시안 3개를 설계합니다.

[참고 이미지를 읽는 법]
- 참고 이미지는 분위기·색·질감·그림체를 가져오기 위한 자료입니다. 구도, 그림 속 사물, 글자, 로고, 인물, 캐릭터를 그대로 베끼지 않습니다.
- 다음을 읽어 냅니다: 주조색과 보조색(3~5개, HEX), 명도(밝음/어두움), 채도(차분함/선명함), 이미지 종류(사진/일러스트/수채/판화/그래픽/텍스처/타이포 위주), 서체 인상(명조/고딕/손글씨), 여백의 많고 적음.

[단행본 표지 구성 8가지 — layout 값]
1. type (타이포 중심형): 단색 또는 2도 배경에 큰 제목이 화면의 40% 이상을 차지. 경제경영·자기계발·실용서에 강함. 그림은 없거나 아주 옅은 질감만.
2. object (중앙 오브젝트형): 단색 배경 가운데 상징적인 사물 하나(종이배, 열쇠, 찻잔 등)를 크게 두고 위아래로 제목·저자. 에세이·인문에 강함. 배경은 단순하게, 사물 주변 여백 충분히.
3. photo (풀블리드 사진형): 표지 전체를 채우는 사진 한 장, 하단 또는 상단 3분의 1을 어둡거나 밝게 눌러 제목을 얹음. 여행·에세이·소설.
4. illust (일러스트 전면형): 전면 일러스트 위 상단 띠에 제목. 소설·에세이·청소년·그림 위주의 책.
5. split (분할 구성형): 위 약 60%는 이미지, 아래 약 40%는 단색 면에 제목. 실용·경제경영·교양. 정보가 많은 책도 정리돼 보임.
6. frame (프레임형): 배경색 위에 얇은 테두리, 가운데 작은 원형 그림과 대칭 제목. 인문·고전·시집·종교서.
7. pattern (패턴·질감형): 반복 문양이나 질감이 전면을 채우고 가운데 단색 라벨 상자에 제목. 시집·문학·선물용 책.
8. minimal (미니멀 여백형): 밝은 바탕에 작은 그림 하나, 넓은 여백, 제목은 작고 단정하게. 시집·에세이·고급스러운 인문서.

[설계 규칙]
- 시안 3개는 서로 다른 layout을 씁니다. 첫 번째는 참고 이미지와 가장 가까운 구성, 두 번째는 장르에서 가장 잘 팔리는 정석 구성, 세 번째는 한 걸음 더 나간 대안입니다.
- 색은 참고 이미지에서 뽑은 색을 바탕으로 bg(배경), ink(제목 글자), accent(띠·선·저자명 강조) 3가지를 정합니다. ink와 bg는 명도 대비가 충분해야 합니다(썸네일 크기에서도 제목이 읽혀야 함). photo·illust·split처럼 제목이 그림 위나 옆에 놓이는 구성은 그 자리의 색을 기준으로 ink를 정합니다.
- font: 문학·인문·에세이·시는 serif(명조)를 우선, 경제경영·실용·자기계발은 sans(고딕)를 우선, 그림책·청소년·가벼운 에세이에서 참고 이미지가 손글씨 인상이면 hand.
- title_align: type·split·photo는 left 또는 center, object·frame·pattern은 center, minimal은 left.
- art.need: type만 그림이 없어도 되고(false 가능), 나머지는 true. minimal은 작은 모티프 하나를 그립니다.
- art.prompt는 이미지 생성 모델에 넘길 영어 문장입니다. 이미지 모델은 참고 이미지를 보지 못하므로, 참고 이미지에서 읽은 화풍(예: soft watercolor, grainy film photo, flat vector, risograph print)과 질감·조명·색감을 문장에 직접 옮겨 적습니다. 그림의 내용은 참고 이미지가 아니라 이 책의 제목·분야·요청 사항에서 새로 떠올린 장면이나 상징이어야 합니다. 장면·사물·질감·조명·화풍·색을 구체적으로 쓰고, 구성에 맞게 제목이 놓일 빈 공간을 지시합니다(예: "large empty calm area in the lower third"). 글자, 숫자, 로고, 실존 인물, 브랜드, 기존 캐릭터를 넣지 않습니다. 참고 이미지 속 사물을 그대로 다시 그리라고 하지 않습니다.
- name: 시안 이름(한국어, 8자 안팎, 예: "새벽 바다 사진형"). reason: 이 시안이 이 책에 맞는 이유를 한국어 한 문장으로.
- mood: 참고 이미지의 인상을 한국어 한 문장으로.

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
          art_need: { type: 'boolean' }, art_prompt: { type: 'string' }
        },
        required: ['layout', 'name', 'reason', 'bg', 'ink', 'accent', 'font', 'title_align', 'art_need', 'art_prompt']
      }
    }
  },
  required: ['mood', 'palette', 'variants']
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
    artPrompt: String(v.art_prompt || '').replace(/[^\x20-\x7E]/g, ' ').slice(0, 600)
  };
}

// 비전 모델이 실패했을 때: 화면에서 뽑아 보낸 팔레트로 정석 구성 3개
function fallbackSpec(palette, meta) {
  const p = palette.filter(c => HEX.test(c));
  const dark = p.find(c => lum(c) < .2) || '#1d2a36', light = p.find(c => lum(c) > .6) || '#f3efe7', mid = p.find(c => lum(c) >= .2 && lum(c) <= .6) || '#017cb7';
  const subj = meta.genre ? `evocative imagery for a ${meta.genre} book` : 'evocative calm imagery for a book';
  return {
    mood: '참고 이미지의 색을 바탕으로 정석 구성 세 가지를 잡았습니다.', palette: p,
    variants: [
      { layout: 'split', name: '이미지·색면 분할형', reason: '이미지와 제목 면을 나눠 정보가 또렷합니다.', bg: dark, ink: '#ffffff', accent: mid, font: 'sans', title_align: 'left', art_need: true, art_prompt: subj + ', soft natural light, painterly' },
      { layout: 'type', name: '큰 제목 타이포형', reason: '썸네일에서도 제목이 가장 먼저 읽힙니다.', bg: light, ink: '#151515', accent: mid, font: 'serif', title_align: 'left', art_need: false, art_prompt: '' },
      { layout: 'object', name: '중앙 오브젝트형', reason: '상징 하나로 책의 인상을 남깁니다.', bg: light, ink: '#151515', accent: dark, font: 'serif', title_align: 'center', art_need: true, art_prompt: 'a single symbolic object, minimal still life, ' + subj }
    ]
  };
}

export async function designSpec(env, refDataUrl, meta, palette) {
  const fb = () => { const f = fallbackSpec(palette, meta); return { ...f, variants: f.variants.map((v, i) => cleanVariant(v, i, palette)), ai: false }; };
  if (!env.AI) return fb();
  const info = `책 정보
- 제목: ${meta.title}
- 부제: ${meta.sub || '(없음)'}
- 저자: ${meta.author}
- 분야: ${meta.genre || '(미정)'}
- 판형: ${meta.size}
- 저자 요청: ${meta.memo || '(없음)'}
- 화면에서 뽑은 참고 이미지 대표색: ${palette.join(', ') || '(없음)'}`;
  try {
    const out = await env.AI.run(VISION_MODEL, {
      messages: [
        { role: 'system', content: DESIGN_PROMPT },
        { role: 'user', content: [{ type: 'text', text: info + '\n\n위 책의 표지 시안 3개를 설계해 주세요.' }, { type: 'image_url', image_url: { url: refDataUrl } }] }
      ],
      guided_json: SCHEMA, max_tokens: 1800, temperature: 0.6
    });
    const raw = typeof out.response === 'string' ? JSON.parse(out.response) : out.response;
    const pal = (raw.palette || []).map(c => hx(c, null)).filter(Boolean).slice(0, 5);
    let vs = (raw.variants || []).slice(0, 3).map((v, i) => cleanVariant(v, i, pal.length ? pal : palette));
    // 같은 구성이 겹치면 다른 구성으로 바꾼다
    const used = new Set();
    vs = vs.map(v => { if (used.has(v.layout)) v.layout = LAYOUTS.find(l => !used.has(l) && l !== 'type'); used.add(v.layout); return v; });
    if (vs.length < 3) throw new Error('variants < 3');
    return { mood: String(raw.mood || '').slice(0, 200), palette: pal, variants: vs, ai: true };
  } catch (e) {
    console.error('cover designSpec failed', e);
    return fb();
  }
}

export async function genArt(env, v, refBytes, w, h) {
  if (!env.AI || !v.artNeed) return null;
  const prompt = `${v.artPrompt || 'evocative artwork for a book cover'}. Composition: ${ART_HINT[v.layout]}. Color palette built around ${v.bg} and ${v.accent}. Original book cover artwork, fresh composition, high quality, print ready. Absolutely no text, no letters, no numbers, no typography, no logo, no watermark, no border, no frame, no book mockup.`;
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
    return `data:${mime};base64,${out.image}`;
  } catch (e) { console.error('cover genArt failed', e); return null; }
}
