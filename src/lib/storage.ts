import type { WrongRecord } from "../types";

const WRONG_KEY = "beisen-quiz-wrong-book";
const PROGRESS_KEY = "beisen-quiz-progress";

export function loadWrongBook(): WrongRecord[] {
  try {
    const raw = localStorage.getItem(WRONG_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as WrongRecord[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveWrongBook(records: WrongRecord[]) {
  localStorage.setItem(WRONG_KEY, JSON.stringify(records));
}

export function addWrong(questionId: string, choice: string) {
  const list = loadWrongBook();
  const found = list.find((r) => r.questionId === questionId);
  if (found) {
    found.wrongCount += 1;
    found.lastWrongAt = new Date().toISOString();
    found.lastChoice = choice;
  } else {
    list.unshift({
      questionId,
      wrongCount: 1,
      lastWrongAt: new Date().toISOString(),
      lastChoice: choice,
    });
  }
  saveWrongBook(list);
  return list;
}

export function removeWrong(questionId: string) {
  const list = loadWrongBook().filter((r) => r.questionId !== questionId);
  saveWrongBook(list);
  return list;
}

export function clearWrongBook() {
  saveWrongBook([]);
}

export function loadProgress(): Record<string, number> {
  try {
    const raw = localStorage.getItem(PROGRESS_KEY);
    return raw ? (JSON.parse(raw) as Record<string, number>) : {};
  } catch {
    return {};
  }
}

export function bumpProgress(sectionId: string) {
  const p = loadProgress();
  p[sectionId] = (p[sectionId] ?? 0) + 1;
  localStorage.setItem(PROGRESS_KEY, JSON.stringify(p));
}
