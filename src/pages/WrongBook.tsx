import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { QuestionBank, SessionConfig } from "../types";
import { buildWrongSession, SECTION_META } from "../lib/quiz";
import {
  clearWrongBook,
  loadWrongBook,
  removeWrong,
} from "../lib/storage";

interface Props {
  bank: QuestionBank;
  onStart: (config: SessionConfig) => void;
}

export default function WrongBook({ bank, onStart }: Props) {
  const [records, setRecords] = useState(() => loadWrongBook());

  const items = useMemo(() => {
    const map = new Map(bank.questions.map((q) => [q.id, q]));
    return records
      .map((r) => ({ record: r, question: map.get(r.questionId) }))
      .filter((x) => x.question);
  }, [bank.questions, records]);

  const startReview = () => {
    const session = buildWrongSession(
      bank.questions,
      records.map((r) => r.questionId),
    );
    if (session) onStart(session);
  };

  return (
    <div className="page wrong-page">
      <header className="sub-hero">
        <Link to="/" className="back-link">
          ← 返回
        </Link>
        <h1>错题库</h1>
        <p className="lede">共 {items.length} 道错题，答对后会自动移出。</p>
      </header>

      <div className="wrong-actions">
        <button
          type="button"
          className="btn primary"
          disabled={!items.length}
          onClick={startReview}
        >
          开始回顾
        </button>
        <button
          type="button"
          className="btn ghost"
          disabled={!items.length}
          onClick={() => {
            if (window.confirm("确定清空全部错题？")) {
              clearWrongBook();
              setRecords([]);
            }
          }}
        >
          清空错题
        </button>
      </div>

      {!items.length ? (
        <div className="empty">还没有错题，去刷几套题吧。</div>
      ) : (
        <ul className="wrong-list">
          {items.map(({ record, question }) => {
            const q = question!;
            const accent = SECTION_META[q.sectionId].accent;
            return (
              <li key={q.id} className="wrong-item" style={{ ["--accent" as string]: accent }}>
                <div className="wrong-item-top">
                  <span className="section-tag">{q.sectionName}</span>
                  <span className="wrong-times">错 {record.wrongCount} 次</span>
                </div>
                <p className="wrong-stem">{q.stem.slice(0, 120)}{q.stem.length > 120 ? "…" : ""}</p>
                <div className="wrong-item-actions">
                  <span>答案 {q.answer}</span>
                  <button
                    type="button"
                    className="text-btn"
                    onClick={() => setRecords(removeWrong(q.id))}
                  >
                    移出
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
