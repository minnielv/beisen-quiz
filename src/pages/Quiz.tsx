import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { Question, SessionConfig } from "../types";
import { SECTION_META } from "../lib/quiz";
import { addWrong, bumpProgress, removeWrong } from "../lib/storage";
import { assetUrl } from "../lib/assets";

interface FinishStats {
  total: number;
  correct: number;
  wrong: number;
  skipped: number;
  title: string;
}

interface Props {
  session: SessionConfig;
  questionMap: Map<string, Question>;
  onFinish: (stats: FinishStats) => void;
}

export default function Quiz({ session, questionMap, onFinish }: Props) {
  const questions = useMemo(
    () =>
      session.questionIds
        .map((id) => questionMap.get(id))
        .filter((q): q is Question => Boolean(q)),
    [session.questionIds, questionMap],
  );

  const [index, setIndex] = useState(0);
  const [choice, setChoice] = useState<string | null>(null);
  const [revealed, setRevealed] = useState(false);
  const [correctCount, setCorrectCount] = useState(0);
  const [wrongCount, setWrongCount] = useState(0);
  const [answered, setAnswered] = useState<Record<string, { choice: string; correct: boolean }>>({});

  const total = questions.length;
  const q = questions[index];

  useEffect(() => {
    const prev = q ? answered[q.id] : undefined;
    setChoice(prev?.choice ?? null);
    setRevealed(Boolean(prev));
  }, [index, q, answered]);

  if (!q || total === 0) {
    return (
      <div className="boot-error">
        <p>本场没有可用题目。</p>
        <Link to="/">返回首页</Link>
      </div>
    );
  }

  const isCorrect = choice === q.answer;
  const accent = SECTION_META[q.sectionId].accent;
  const progress = ((index + 1) / total) * 100;
  const lockedCorrect = answered[q.id]?.correct === true;

  const finishNow = (nextCorrect: number, nextWrong: number) => {
    onFinish({
      total,
      correct: nextCorrect,
      wrong: nextWrong,
      skipped: Math.max(0, total - nextCorrect - nextWrong),
      title: session.title,
    });
  };

  const goNext = () => {
    if (index >= total - 1) {
      finishNow(correctCount, wrongCount);
      return;
    }
    setIndex((i) => i + 1);
  };

  const goPrev = () => {
    if (index <= 0) return;
    setIndex((i) => i - 1);
  };

  const submit = (key: string) => {
    if (lockedCorrect) return;

    const already = answered[q.id];
    const ok = key === q.answer;

    setChoice(key);
    setRevealed(true);

    let nextCorrect = correctCount;
    let nextWrong = wrongCount;

    if (!already) {
      if (ok) {
        nextCorrect += 1;
        setCorrectCount(nextCorrect);
        bumpProgress(q.sectionId);
        removeWrong(q.id);
      } else {
        nextWrong += 1;
        setWrongCount(nextWrong);
        addWrong(q.id, key);
      }
    } else if (!already.correct && ok) {
      // corrected a previous wrong answer in this session
      nextCorrect += 1;
      nextWrong = Math.max(0, nextWrong - 1);
      setCorrectCount(nextCorrect);
      setWrongCount(nextWrong);
      removeWrong(q.id);
      bumpProgress(q.sectionId);
    } else if (!already.correct && !ok) {
      addWrong(q.id, key);
    }

    setAnswered((prev) => ({
      ...prev,
      [q.id]: { choice: key, correct: ok },
    }));

    if (ok) {
      window.setTimeout(() => {
        if (index >= total - 1) finishNow(nextCorrect, nextWrong);
        else setIndex((i) => i + 1);
      }, 650);
    }
  };

  return (
    <div className="page quiz" style={{ ["--accent" as string]: accent }}>
      <header className="quiz-top">
        <Link to="/" className="back-link">
          ← 退出
        </Link>
        <div className="quiz-meta">
          <span className="quiz-title">{session.title}</span>
          <span className="quiz-pos">
            {index + 1} / {total}
          </span>
        </div>
        <div className="progress-bar">
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div>
        <div className="section-tag">{q.sectionName}</div>
      </header>

      <main className="quiz-main">
        <article className="question-card">
          <h2 className="stem">
            <span className="q-no">第 {index + 1} 题</span>
            {q.stem}
          </h2>

          {q.images.length > 0 && (
            <div
              className={`q-images ${
                q.sectionId === "graph"
                  ? "graph-stem"
                  : q.sectionId === "data"
                    ? "data-charts"
                    : ""
              }`}
            >
              {q.images.map((src) => (
                <button
                  key={src}
                  type="button"
                  className="q-image-btn"
                  onClick={() => window.open(assetUrl(src), "_blank")}
                  title="点击查看大图"
                >
                  <img src={assetUrl(src)} alt="题目配图" loading="lazy" />
                </button>
              ))}
            </div>
          )}

          <div className={`options ${q.optionsAreImages ? "image-options" : ""}`}>
            {q.options.map((opt) => {
              let state = "";
              if (revealed && choice) {
                if (opt.key === q.answer) state = "correct";
                else if (opt.key === choice) state = "wrong";
              }
              return (
                <button
                  key={opt.key}
                  type="button"
                  className={`option ${state} ${opt.image ? "has-image" : ""}`}
                  disabled={lockedCorrect}
                  onClick={() => submit(opt.key)}
                >
                  <span className="opt-key">{opt.key}</span>
                  {opt.image ? (
                    <span className="opt-image-wrap">
                      <img
                        src={assetUrl(opt.image)}
                        alt={`选项 ${opt.key}`}
                        loading="lazy"
                      />
                    </span>
                  ) : (
                    <span className="opt-text">
                      {q.optionsAreImages ? `选项 ${opt.key}` : opt.text}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {revealed && (
            <div className={`feedback ${isCorrect ? "ok" : "bad"}`}>
              <p className="feedback-title">
                {isCorrect ? "回答正确" : "回答错误"}
                <span>正确答案：{q.answer}</span>
              </p>
              {q.explanation ? (
                <p className="feedback-exp">{q.explanation}</p>
              ) : (
                <p className="feedback-exp muted">暂无解析</p>
              )}
              {!isCorrect && (
                <p className="feedback-tip">
                  本题已加入错题库。可重新作答，或点「下一题」继续。
                </p>
              )}
            </div>
          )}
        </article>
      </main>

      <footer className="quiz-nav">
        <button
          type="button"
          className="btn ghost"
          onClick={goPrev}
          disabled={index === 0}
        >
          上一题
        </button>
        <button type="button" className="btn primary" onClick={goNext}>
          {index >= total - 1 ? "完成" : "下一题"}
        </button>
      </footer>
    </div>
  );
}
