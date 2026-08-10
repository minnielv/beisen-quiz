import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { useEffect, useMemo, useState } from "react";
import type { Question, QuestionBank, SessionConfig } from "./types";
import Home from "./pages/Home";
import Quiz from "./pages/Quiz";
import WrongBook from "./pages/WrongBook";
import Result from "./pages/Result";
import { assetUrl } from "./lib/assets";

const SESSION_KEY = "beisen-quiz-session";

export default function App() {
  const [bank, setBank] = useState<QuestionBank | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [session, setSession] = useState<SessionConfig | null>(() => {
    try {
      const raw = sessionStorage.getItem(SESSION_KEY);
      return raw ? (JSON.parse(raw) as SessionConfig) : null;
    } catch {
      return null;
    }
  });
  const navigate = useNavigate();

  useEffect(() => {
    fetch(assetUrl("data/questions.json"))
      .then((r) => {
        if (!r.ok) throw new Error("题库加载失败");
        return r.json();
      })
      .then((data: QuestionBank) => setBank(data))
      .catch((e: Error) => setError(e.message));
  }, []);

  const questionMap = useMemo(() => {
    const m = new Map<string, Question>();
    bank?.questions.forEach((q) => m.set(q.id, q));
    return m;
  }, [bank]);

  const startSession = (config: SessionConfig) => {
    setSession(config);
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(config));
    navigate("/quiz");
  };

  if (error) {
    return (
      <div className="boot-error">
        <p>{error}</p>
        <p>请确认 public/data/questions.json 已生成。</p>
      </div>
    );
  }

  if (!bank) {
    return (
      <div className="boot-loading">
        <div className="spinner" />
        <p>正在加载题库…</p>
      </div>
    );
  }

  return (
    <Routes>
      <Route path="/" element={<Home bank={bank} onStart={startSession} />} />
      <Route
        path="/quiz"
        element={
          session ? (
            <Quiz
              session={session}
              questionMap={questionMap}
              onFinish={(stats) => navigate("/result", { state: stats })}
            />
          ) : (
            <Navigate to="/" replace />
          )
        }
      />
      <Route
        path="/wrong"
        element={<WrongBook bank={bank} onStart={startSession} />}
      />
      <Route path="/result" element={<Result />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
