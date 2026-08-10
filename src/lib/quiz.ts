import type { Question, SectionId, SessionConfig } from "../types";

export const SECTION_META: Record<
  SectionId,
  { name: string; desc: string; accent: string }
> = {
  verbal: {
    name: "言语理解推理题",
    desc: "主旨概括、词语填空、细节理解",
    accent: "#1f6b4a",
  },
  data: {
    name: "资料分析题",
    desc: "图表解读、增长率与比重计算",
    accent: "#1d4f91",
  },
  graph: {
    name: "图形推理题",
    desc: "规律归纳、图形对比与空间想象",
    accent: "#8a4b12",
  },
};

function shuffle<T>(arr: T[]): T[] {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

export function questionsBySection(
  all: Question[],
  sectionId: SectionId,
): Question[] {
  return all.filter((q) => q.sectionId === sectionId);
}

export function buildModuleSession(
  all: Question[],
  sectionId: SectionId,
): SessionConfig {
  const ids = questionsBySection(all, sectionId).map((q) => q.id);
  return {
    mode: "module",
    sectionId,
    title: SECTION_META[sectionId].name,
    questionIds: ids,
  };
}

/** Random set: mix three modules, target 30–50 questions. */
export function buildSetSession(all: Question[], size = 40): SessionConfig {
  const clamped = Math.min(50, Math.max(30, size));
  const bySection: Record<SectionId, Question[]> = {
    verbal: shuffle(questionsBySection(all, "verbal")),
    data: shuffle(questionsBySection(all, "data")),
    graph: shuffle(questionsBySection(all, "graph")),
  };

  // Prefer balanced mix: ~40% verbal, ~35% data, ~25% graph
  const quotas: [SectionId, number][] = [
    ["verbal", Math.round(clamped * 0.4)],
    ["data", Math.round(clamped * 0.35)],
    ["graph", Math.round(clamped * 0.25)],
  ];

  let picked: Question[] = [];
  for (const [sid, n] of quotas) {
    picked.push(...bySection[sid].slice(0, n));
  }

  // Fix rounding shortfall / overflow
  while (picked.length < clamped) {
    const pool = shuffle(all.filter((q) => !picked.some((p) => p.id === q.id)));
    if (!pool.length) break;
    picked.push(pool[0]);
  }
  if (picked.length > clamped) picked = shuffle(picked).slice(0, clamped);

  return {
    mode: "set",
    title: `随机套题（${picked.length} 题）`,
    questionIds: shuffle(picked).map((q) => q.id),
  };
}

export function buildWrongSession(
  all: Question[],
  wrongIds: string[],
): SessionConfig | null {
  const set = new Set(wrongIds);
  const qs = all.filter((q) => set.has(q.id));
  if (!qs.length) return null;
  return {
    mode: "wrong",
    title: `错题回顾（${qs.length} 题）`,
    questionIds: qs.map((q) => q.id),
  };
}

export function mapQuestions(
  all: Question[],
  ids: string[],
): Question[] {
  const dict = new Map(all.map((q) => [q.id, q]));
  return ids.map((id) => dict.get(id)).filter(Boolean) as Question[];
}
