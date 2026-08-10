export type SectionId = "verbal" | "data" | "graph";

export interface Option {
  key: string;
  text: string;
  image?: string;
}

export interface Question {
  id: string;
  sectionId: SectionId;
  sectionName: string;
  number: number;
  stem: string;
  options: Option[];
  answer: string;
  explanation: string;
  images: string[];
  optionsAreImages?: boolean;
}

export interface QuestionBank {
  meta: {
    total: number;
    sections: { id: SectionId; name: string; count: number }[];
  };
  questions: Question[];
}

export type PracticeMode = "module" | "set" | "wrong";

export interface SessionConfig {
  mode: PracticeMode;
  sectionId?: SectionId;
  title: string;
  questionIds: string[];
}

export interface WrongRecord {
  questionId: string;
  wrongCount: number;
  lastWrongAt: string;
  lastChoice?: string;
}
