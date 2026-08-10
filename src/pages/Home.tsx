import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import type { QuestionBank, SectionId, SessionConfig } from "../types";
import {
  SECTION_META,
  buildModuleSession,
  buildSetSession,
} from "../lib/quiz";
import { loadWrongBook } from "../lib/storage";

interface Props {
  bank: QuestionBank;
  onStart: (config: SessionConfig) => void;
}

export default function Home({ bank, onStart }: Props) {
  const [setSize, setSetSize] = useState(40);
  const [wrongCount, setWrongCount] = useState(0);

  useEffect(() => {
    const refresh = () => setWrongCount(loadWrongBook().length);
    refresh();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  const sections = bank.meta.sections;

  return (
    <div className="page home">
      <header className="home-hero">
        <p className="brand">北森测评刷题</p>
        <h1>按模块精练，或随机组套冲刺</h1>
        <p className="lede">
          题库共 <strong>{bank.meta.total}</strong> 题，答对自动下一题，答错标红并收入错题库。
        </p>
      </header>

      <section className="panel">
        <h2>按模块刷题</h2>
        <div className="module-grid">
          {sections.map((s) => {
            const meta = SECTION_META[s.id as SectionId];
            return (
              <button
                key={s.id}
                type="button"
                className="module-card"
                style={{ ["--accent" as string]: meta.accent }}
                onClick={() =>
                  onStart(buildModuleSession(bank.questions, s.id as SectionId))
                }
              >
                <span className="module-name">{meta.name}</span>
                <span className="module-desc">{meta.desc}</span>
                <span className="module-count">{s.count} 题</span>
              </button>
            );
          })}
        </div>
      </section>

      <section className="panel">
        <h2>按套刷题</h2>
        <p className="hint">
          从三个模块随机抽题组卷，建议 30–50 题。
        </p>
        <div className="set-row">
          <label htmlFor="set-size">题量</label>
          <input
            id="set-size"
            type="range"
            min={30}
            max={50}
            value={setSize}
            onChange={(e) => setSetSize(Number(e.target.value))}
          />
          <span className="set-value">{setSize}</span>
          <button
            type="button"
            className="btn primary"
            onClick={() =>
              onStart(buildSetSession(bank.questions, setSize))
            }
          >
            开始套题
          </button>
        </div>
      </section>

      <section className="panel wrong-entry">
        <div>
          <h2>错题库</h2>
          <p className="hint">做错的题目会自动归入这里，方便回头巩固。</p>
        </div>
        <Link className="btn ghost" to="/wrong">
          查看错题（{wrongCount}）
        </Link>
      </section>

      <footer className="home-foot">来源：北森测评题库（含答案）</footer>
    </div>
  );
}
