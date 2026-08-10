import { Link, useLocation } from "react-router-dom";

interface Stats {
  total: number;
  correct: number;
  wrong: number;
  skipped: number;
  title: string;
}

export default function Result() {
  const location = useLocation();
  const stats = (location.state as Stats | null) ?? null;

  if (!stats) {
    return (
      <div className="boot-error">
        <p>没有可展示的成绩。</p>
        <Link to="/">返回首页</Link>
      </div>
    );
  }

  const rate =
    stats.total > 0 ? Math.round((stats.correct / stats.total) * 100) : 0;

  return (
    <div className="page result-page">
      <header className="sub-hero">
        <p className="brand">本场结束</p>
        <h1>{stats.title}</h1>
      </header>

      <div className="result-score">
        <div className="rate">{rate}%</div>
        <p>正确率</p>
      </div>

      <ul className="result-stats">
        <li>
          <strong>{stats.total}</strong>
          <span>总题数</span>
        </li>
        <li>
          <strong>{stats.correct}</strong>
          <span>答对</span>
        </li>
        <li>
          <strong>{stats.wrong}</strong>
          <span>答错</span>
        </li>
        <li>
          <strong>{stats.skipped}</strong>
          <span>未作答</span>
        </li>
      </ul>

      <div className="result-actions">
        <Link className="btn primary" to="/">
          回首页
        </Link>
        <Link className="btn ghost" to="/wrong">
          看错题库
        </Link>
      </div>
    </div>
  );
}
